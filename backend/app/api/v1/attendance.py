from __future__ import annotations

import base64
import datetime as dt
import io

import qrcode
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import (
    get_client_ip,
    get_current_user,
    get_student_for_user,
    get_teacher_for_user,
    require_roles,
)
from app.core.security import build_dynamic_qr_payload, generate_qr_secret
from app.db.base import get_db
from app.models import (
    AttendanceRecord,
    AttendanceSession,
    Enrollment,
    Teacher,
    TeachingClass,
    TeachingClassTeacher,
    User,
)
from app.services.attendance_engine import (
    build_session_live_board,
    close_attendance_session,
    generate_session_code,
    process_student_checkin,
)
from app.services.audit import write_audit_log
from app.services.ws_manager import ws_manager

router = APIRouter(prefix="/attendance", tags=["智慧课堂动态考勤"])


class CreateSessionRequest(BaseModel):
    teaching_class_id: int
    schedule_slot_id: int | None = None
    session_title: str | None = None
    duration_minutes: int = Field(default=10, ge=1, le=120, description="正常签到有效时长（分钟）")
    late_grace_minutes: int = Field(default=15, ge=0, le=120, description="迟到宽限时长（分钟）")
    qr_refresh_seconds: int = Field(default=15, ge=5, le=120, description="动态二维码刷新周期（秒）")
    passcode: str | None = Field(default=None, max_length=8)
    geofence_enabled: bool = False
    geofence_lat: float | None = None
    geofence_lng: float | None = None
    geofence_radius_m: int = Field(default=150, ge=20, le=2000)


class CheckinSubmitRequest(BaseModel):
    session_code: str = Field(..., min_length=6, max_length=32)
    time_slot: int
    sig: str = Field(..., min_length=8, max_length=64)
    passcode: str | None = None
    device_fingerprint: str | None = Field(default=None, max_length=128)
    client_lat: float | None = None
    client_lng: float | None = None


class ManualRecordRequest(BaseModel):
    student_id: int
    status: str = Field(..., pattern="^(present|late|excused_leave|absent|early_leave)$")
    remark: str = Field(..., min_length=2, max_length=255, description="必填：人工修改考勤理由（写入审计日志）")


def _render_qr_base64(text: str) -> str:
    img = qrcode.make(text)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


@router.post("/sessions")
def start_attendance_session(
    req: CreateSessionRequest,
    user: User = Depends(require_roles("admin", "teacher")),
    db: Session = Depends(get_db),
):
    tc = db.get(TeachingClass, req.teaching_class_id)
    if tc is None or tc.deleted_at is not None:
        raise HTTPException(status_code=404, detail="目标教学班不存在")

    teacher = get_teacher_for_user(db, user)
    if user.role == "teacher":
        if teacher is None:
            raise HTTPException(status_code=403, detail="未绑定教师档案")
        link = db.scalar(
            select(TeachingClassTeacher).where(
                TeachingClassTeacher.teaching_class_id == tc.id,
                TeachingClassTeacher.teacher_id == teacher.id,
            )
        )
        if link is None:
            raise HTTPException(status_code=403, detail="仅能为本人任教的教学班发起课堂点名")
        teacher_id = teacher.id
    else:
        # Admin fallback: pick primary teacher of teaching class
        link = db.scalar(select(TeachingClassTeacher).where(TeachingClassTeacher.teaching_class_id == tc.id))
        if link is None:
            first_t = db.scalar(select(Teacher).where(Teacher.deleted_at.is_(None)))
            if first_t is None:
                raise HTTPException(status_code=400, detail="系统中尚无可用教师档案")
            teacher_id = first_t.id
        else:
            teacher_id = link.teacher_id

    now = dt.datetime.now().replace(microsecond=0)
    scode = generate_session_code(now.date())
    title = req.session_title.strip() if req.session_title else f"{tc.display_name} · {now.strftime('%m月%d日 %H:%M')} 课堂点名"

    sess = AttendanceSession(
        session_code=scode,
        teaching_class_id=tc.id,
        schedule_slot_id=req.schedule_slot_id,
        teacher_id=teacher_id,
        session_date=now.date(),
        session_title=title[:120],
        qr_secret=generate_qr_secret(),
        qr_refresh_seconds=req.qr_refresh_seconds,
        passcode=req.passcode.strip() if req.passcode else None,
        geofence_enabled=req.geofence_enabled,
        geofence_lat=req.geofence_lat,
        geofence_lng=req.geofence_lng,
        geofence_radius_m=req.geofence_radius_m,
        started_at=now,
        checkin_deadline_at=now + dt.timedelta(minutes=req.duration_minutes),
        late_deadline_at=now + dt.timedelta(minutes=req.duration_minutes + req.late_grace_minutes),
        status="open",
    )
    db.add(sess)
    db.flush()
    write_audit_log(
        db,
        module="attendance",
        action="start_session",
        target_table="attendance_sessions",
        target_id=sess.id,
        summary=f"发起动态二维码课堂点名「{sess.session_title}」({scode})",
        operator_id=user.id,
        operator_role=user.role,
    )
    db.commit()
    return build_session_live_board(db, sess)


@router.get("/sessions")
def list_attendance_sessions(
    teaching_class_id: int | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(AttendanceSession).order_by(AttendanceSession.started_at.desc())
    if teaching_class_id:
        stmt = stmt.where(AttendanceSession.teaching_class_id == teaching_class_id)
    if status_filter:
        stmt = stmt.where(AttendanceSession.status == status_filter)

    if current_user.role == "teacher":
        t = get_teacher_for_user(db, current_user)
        tc_ids = db.scalars(select(TeachingClassTeacher.teaching_class_id).where(TeachingClassTeacher.teacher_id == (t.id if t else -1))).all()
        stmt = stmt.where(AttendanceSession.teaching_class_id.in_(tc_ids or [-1]))
    elif current_user.role == "student":
        s = get_student_for_user(db, current_user)
        tc_ids = db.scalars(select(Enrollment.teaching_class_id).where(Enrollment.student_id == (s.id if s else -1), Enrollment.enroll_status == "active")).all()
        stmt = stmt.where(AttendanceSession.teaching_class_id.in_(tc_ids or [-1]))

    tc_map = {t.id: t.display_name for t in db.scalars(select(TeachingClass)).all()}
    sessions = db.scalars(stmt.limit(100)).all()
    out = []
    for s in sessions:
        recs = db.scalars(select(AttendanceRecord).where(AttendanceRecord.session_id == s.id)).all()
        total = db.query(Enrollment).filter(Enrollment.teaching_class_id == s.teaching_class_id, Enrollment.enroll_status == "active").count()
        present = sum(1 for r in recs if r.status == "present")
        late = sum(1 for r in recs if r.status == "late")
        leave = sum(1 for r in recs if r.status == "excused_leave")
        absent = sum(1 for r in recs if r.status == "absent")
        out.append({
            "id": s.id,
            "session_code": s.session_code,
            "session_title": s.session_title,
            "teaching_class_id": s.teaching_class_id,
            "teaching_class_name": tc_map.get(s.teaching_class_id, ""),
            "session_date": s.session_date.isoformat(),
            "status": s.status,
            "started_at": s.started_at.isoformat(),
            "ended_at": s.ended_at.isoformat() if s.ended_at else None,
            "passcode": s.passcode if current_user.role != "student" else None,
            "stats": {
                "total": total,
                "present": present,
                "late": late,
                "excused_leave": leave,
                "absent": absent,
                "attendance_rate": round(((present + late) / total * 100.0), 1) if total > 0 else 0.0,
            },
        })
    return out


@router.get("/sessions/{session_code}")
def get_session_detail(
    session_code: str,
    _: User = Depends(require_roles("admin", "teacher")),
    db: Session = Depends(get_db),
):
    sess = db.scalar(select(AttendanceSession).where(AttendanceSession.session_code == session_code))
    if not sess:
        raise HTTPException(status_code=404, detail="点名会话不存在")
    return build_session_live_board(db, sess)


@router.get("/sessions/{session_code}/qr")
def get_session_dynamic_qr(
    session_code: str,
    origin: str = Query(default="http://localhost:5173"),
    include_image: bool = Query(default=True),
    _: User = Depends(require_roles("admin", "teacher")),
    db: Session = Depends(get_db),
):
    sess = db.scalar(select(AttendanceSession).where(AttendanceSession.session_code == session_code))
    if not sess:
        raise HTTPException(status_code=404, detail="点名会话不存在")
    if sess.status != "open":
        raise HTTPException(status_code=400, detail="点名会话已结束，二维码已失效")
    payload = build_dynamic_qr_payload(sess.session_code, sess.qr_secret, sess.qr_refresh_seconds)
    full_url = f"{origin.rstrip('/')}{payload['qr_path']}"
    payload["full_url"] = full_url
    payload["passcode"] = sess.passcode
    if include_image:
        payload["qr_image_base64"] = _render_qr_base64(full_url)
    return payload


@router.post("/sessions/{session_code}/close")
async def close_session_endpoint(
    session_code: str,
    user: User = Depends(require_roles("admin", "teacher")),
    db: Session = Depends(get_db),
):
    sess = db.scalar(select(AttendanceSession).where(AttendanceSession.session_code == session_code))
    if not sess:
        raise HTTPException(status_code=404, detail="点名会话不存在")
    try:
        result = close_attendance_session(db, session=sess, operator=user)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    await ws_manager.broadcast(session_code, {"type": "session_closed", "data": result})
    return result


@router.post("/checkin")
async def student_checkin_endpoint(
    req: CheckinSubmitRequest,
    request: Request,
    user: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
):
    student = get_student_for_user(db, user)
    if student is None:
        raise HTTPException(status_code=404, detail="未找到绑定的学生档案")

    result = process_student_checkin(
        db,
        student=student,
        session_code=req.session_code,
        time_slot=req.time_slot,
        sig=req.sig,
        passcode=req.passcode,
        device_fingerprint=req.device_fingerprint,
        client_ip=get_client_ip(request),
        client_lat=req.client_lat,
        client_lng=req.client_lng,
        user_agent=request.headers.get("user-agent"),
    )

    if result["success"]:
        sess = db.scalar(select(AttendanceSession).where(AttendanceSession.session_code == req.session_code))
        if sess:
            board = build_session_live_board(db, sess)
            await ws_manager.broadcast(
                req.session_code,
                {"type": "checkin_update", "event": result, "counts": board["counts"], "live_feed": board["live_feed"]},
            )
    return result


@router.post("/sessions/{session_code}/manual-record")
async def manual_override_attendance(
    session_code: str,
    req: ManualRecordRequest,
    user: User = Depends(require_roles("admin", "teacher")),
    db: Session = Depends(get_db),
):
    sess = db.scalar(select(AttendanceSession).where(AttendanceSession.session_code == session_code))
    if not sess:
        raise HTTPException(status_code=404, detail="点名会话不存在")

    rec = db.scalar(
        select(AttendanceRecord).where(
            AttendanceRecord.session_id == sess.id,
            AttendanceRecord.student_id == req.student_id,
        )
    )
    old_status = rec.status if rec else "pending"
    now = dt.datetime.now().replace(microsecond=0)
    if rec is None:
        rec = AttendanceRecord(
            session_id=sess.id,
            student_id=req.student_id,
            status=req.status,
            checkin_time=now if req.status in ("present", "late") else None,
            source="manual_teacher",
            remark=req.remark.strip(),
            modified_by=user.id,
        )
        db.add(rec)
    else:
        rec.status = req.status
        if req.status in ("present", "late") and rec.checkin_time is None:
            rec.checkin_time = now
        rec.source = "manual_teacher"
        rec.remark = req.remark.strip()
        rec.modified_by = user.id

    db.flush()
    write_audit_log(
        db,
        module="attendance",
        action="override_attendance",
        target_table="attendance_records",
        target_id=rec.id,
        summary=f"教师/管理员人工修正考勤（会话 {session_code}，学生ID={req.student_id}：{old_status} → {req.status}，理由：{req.remark.strip()}）",
        operator_id=user.id,
        operator_role=user.role,
        before_json={"status": old_status},
        after_json={"status": req.status, "remark": req.remark.strip()},
    )
    db.commit()

    board = build_session_live_board(db, sess)
    await ws_manager.broadcast(session_code, {"type": "manual_override", "counts": board["counts"]})
    return {"record_id": rec.id, "student_id": req.student_id, "status": rec.status, "remark": rec.remark}


@router.get("/my-records")
def get_my_attendance_records(
    user: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
):
    student = get_student_for_user(db, user)
    if not student:
        raise HTTPException(status_code=404, detail="未找到学生档案")

    tc_map = {t.id: t for t in db.scalars(select(TeachingClass)).all()}
    rows = db.execute(
        select(AttendanceRecord, AttendanceSession)
        .join(AttendanceSession, AttendanceRecord.session_id == AttendanceSession.id)
        .where(AttendanceRecord.student_id == student.id)
        .order_by(AttendanceSession.started_at.desc())
    ).all()

    items = []
    stats = {"total": len(rows), "present": 0, "late": 0, "excused_leave": 0, "absent": 0, "early_leave": 0}
    for rec, sess in rows:
        stats[rec.status] = stats.get(rec.status, 0) + 1
        tc = tc_map.get(sess.teaching_class_id)
        items.append({
            "record_id": rec.id,
            "session_id": sess.id,
            "session_code": sess.session_code,
            "session_title": sess.session_title,
            "session_date": sess.session_date.isoformat(),
            "teaching_class_id": sess.teaching_class_id,
            "teaching_class_name": tc.display_name if tc else "",
            "status": rec.status,
            "checkin_time": rec.checkin_time.isoformat() if rec.checkin_time else None,
            "source": rec.source,
            "remark": rec.remark,
        })

    effective_total = stats["total"] - stats["excused_leave"]
    rate = round(((stats["present"] + stats["late"] * 0.5) / effective_total * 100.0), 1) if effective_total > 0 else 100.0
    return {
        "student_no": student.student_no,
        "student_name": student.student_name,
        "summary": {**stats, "attendance_rate": rate, "low_attendance_warning": rate < 80.0},
        "records": items,
    }
