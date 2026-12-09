"""
Core 6-Layer Dynamic Classroom Attendance Engine (Phase 5).

Implements docs/design/03_data_dictionary.md Decision Table A:
  1. Student JWT & active academic_status check
  2. Session status == 'open' check
  3. Dynamic HMAC-SHA256 QR token signature & time-slot check + optional passcode + optional Haversine geofence
  4. Active enrollment check in teaching_class
  5. Idempotent duplicate check-in interception (backed by UNIQUE(session_id, student_id))
  6. Server-authoritative time grading (present vs late) + same-device multi-account risk detection
"""
from __future__ import annotations

import datetime as dt
import math
import secrets
import string
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import build_dynamic_qr_payload, generate_qr_secret, verify_dynamic_qr_token
from app.models import (
    AdminClass,
    AttendanceRecord,
    AttendanceSession,
    CheckinAttempt,
    Enrollment,
    LeaveAppeal,
    Student,
    Teacher,
    TeachingClass,
    User,
)
from app.services.audit import write_audit_log


def haversine_meters(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6_371_000.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlmb = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlmb / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def generate_session_code(session_date: dt.date) -> str:
    alphabet = string.ascii_uppercase + string.digits
    suffix = "".join(secrets.choice(alphabet) for _ in range(6))
    return f"ATT{session_date.strftime('%Y%m%d')}-{suffix}"


def _log_attempt(
    db: Session,
    *,
    session_id: int,
    student: Student | None,
    qr_time_slot: int | None,
    result_status: str,
    reject_reason: str,
    device_fingerprint: str | None,
    client_ip: str | None,
    client_lat: float | None,
    client_lng: float | None,
    user_agent: str | None,
    now: dt.datetime,
) -> CheckinAttempt:
    att = CheckinAttempt(
        session_id=session_id,
        student_id=student.id if student else None,
        submitted_student_no=student.student_no if student else None,
        qr_time_slot=qr_time_slot,
        result_status=result_status,
        reject_reason=reject_reason,
        device_fingerprint=device_fingerprint,
        client_ip=client_ip,
        client_lat=client_lat,
        client_lng=client_lng,
        user_agent=user_agent[:255] if user_agent else None,
        attempted_at=now,
    )
    db.add(att)
    return att


def process_student_checkin(
    db: Session,
    *,
    student: Student,
    session_code: str,
    time_slot: int,
    sig: str,
    passcode: str | None = None,
    device_fingerprint: str | None = None,
    client_ip: str | None = None,
    client_lat: float | None = None,
    client_lng: float | None = None,
    user_agent: str | None = None,
    now_dt: dt.datetime | None = None,
    now_ts: float | None = None,
) -> dict[str, Any]:
    """Execute 6-layer verification and atomically persist attempt + formal attendance record."""
    now = now_dt or dt.datetime.now().replace(microsecond=0)
    settings = get_settings()

    session = db.scalar(select(AttendanceSession).where(AttendanceSession.session_code == session_code.strip()))
    if session is None:
        return {"success": False, "reject_reason": "SESSION_CLOSED", "message": "点名会话不存在，请确认二维码是否正确"}

    def reject(reason: str, msg: str) -> dict[str, Any]:
        _log_attempt(
            db,
            session_id=session.id,
            student=student,
            qr_time_slot=time_slot,
            result_status="rejected",
            reject_reason=reason,
            device_fingerprint=device_fingerprint,
            client_ip=client_ip,
            client_lat=client_lat,
            client_lng=client_lng,
            user_agent=user_agent,
            now=now,
        )
        db.commit()
        return {"success": False, "reject_reason": reason, "message": msg, "session_code": session.session_code}

    # Layer 1: Academic status check
    if student.academic_status != "enrolled" or student.deleted_at is not None:
        return reject("STUDENT_INACTIVE", "当前学籍状态异常，无法完成签到，请联系教务处核实")

    # Layer 2: Session open check
    if session.status != "open":
        return reject("SESSION_CLOSED", "本次课堂点名已结束，无法继续签到")

    # Layer 3a: Dynamic HMAC QR token verification
    if not verify_dynamic_qr_token(
        session.session_code,
        session.qr_secret,
        time_slot,
        sig,
        refresh_seconds=session.qr_refresh_seconds,
        allowed_drift_slots=settings.QR_ALLOWED_DRIFT_SLOTS,
        now_ts=now_ts,
    ):
        return reject("QR_EXPIRED_OR_INVALID", "动态二维码已刷新过期或无效，请重新扫描教室大屏最新二维码")

    # Layer 3b: Optional classroom passcode check
    if session.passcode:
        if not passcode or passcode.strip() != session.passcode.strip():
            return reject("PASSCODE_MISMATCH", "课堂口令不正确，请查看教室大屏所示口令")

    # Layer 3c: Optional GPS geofence check
    if session.geofence_enabled and session.geofence_lat is not None and session.geofence_lng is not None:
        if client_lat is None or client_lng is None:
            return reject("OUT_OF_GEOFENCE", "本场点名已开启教室定位核验，请允许浏览器获取位置信息后重试")
        dist = haversine_meters(float(session.geofence_lat), float(session.geofence_lng), client_lat, client_lng)
        radius = session.geofence_radius_m or 150
        if dist > radius:
            return reject("OUT_OF_GEOFENCE", f"当前距离教室约 {int(dist)} 米，超出允许范围（{radius} 米）")

    # Layer 4: Enrollment check
    enrolled = db.scalar(
        select(Enrollment).where(
            Enrollment.teaching_class_id == session.teaching_class_id,
            Enrollment.student_id == student.id,
            Enrollment.enroll_status == "active",
        )
    )
    if enrolled is None:
        return reject("NOT_ENROLLED", "您不在本教学班在册选课名单中，无法签到（如有漏选请联系任课教师补录）")

    # Layer 5: Duplicate check-in fast check
    existing_rec = db.scalar(
        select(AttendanceRecord).where(
            AttendanceRecord.session_id == session.id,
            AttendanceRecord.student_id == student.id,
        )
    )
    if existing_rec is not None and existing_rec.status in ("present", "late"):
        return reject("DUPLICATE_CHECKIN", "您已完成本次课堂签到，请勿重复扫码")

    # Layer 6a: Server-authoritative time grading
    if now <= session.checkin_deadline_at:
        final_status = "present"
        status_label = "正常出勤"
    elif now <= session.late_deadline_at:
        final_status = "late"
        status_label = "迟到"
    else:
        return reject("SESSION_CLOSED", "已超过本次点名最晚签到时间，如需说明请提交补签申诉")

    # Layer 6b: Anti-proxy same-device multi-student risk detection
    risk_flagged = False
    risk_remark = None
    if device_fingerprint:
        other_stu = db.scalar(
            select(CheckinAttempt.student_id).where(
                CheckinAttempt.session_id == session.id,
                CheckinAttempt.device_fingerprint == device_fingerprint,
                CheckinAttempt.result_status == "accepted",
                CheckinAttempt.student_id != student.id,
            )
        )
        if other_stu is not None:
            risk_flagged = True
            risk_remark = "风控提醒：同一设备在本场点名中为多名学生提交签到，请教师核查是否存在代签"

    # Atomic persistence (fixing legacy Fig 24 missing-write bug + concurrency safety)
    _log_attempt(
        db,
        session_id=session.id,
        student=student,
        qr_time_slot=time_slot,
        result_status="accepted",
        reject_reason="NONE",
        device_fingerprint=device_fingerprint,
        client_ip=client_ip,
        client_lat=client_lat,
        client_lng=client_lng,
        user_agent=user_agent,
        now=now,
    )

    try:
        if existing_rec is not None:
            existing_rec.status = final_status
            existing_rec.checkin_time = now
            existing_rec.source = "qr_scan"
            existing_rec.risk_flagged = risk_flagged
            existing_rec.remark = risk_remark
            rec = existing_rec
        else:
            rec = AttendanceRecord(
                session_id=session.id,
                student_id=student.id,
                status=final_status,
                checkin_time=now,
                source="qr_scan",
                risk_flagged=risk_flagged,
                remark=risk_remark,
            )
            db.add(rec)
        db.commit()
    except IntegrityError:
        db.rollback()
        return reject("DUPLICATE_CHECKIN", "检测到并发重复提交，您已完成签到，请勿重复扫码")

    return {
        "success": True,
        "reject_reason": "NONE",
        "status": final_status,
        "status_label": status_label,
        "checkin_time": now.isoformat(),
        "risk_flagged": risk_flagged,
        "message": f"签到成功（{status_label}）" + (" [同设备风控已标记]" if risk_flagged else ""),
        "student_no": student.student_no,
        "student_name": student.student_name,
        "session_code": session.session_code,
    }


def close_attendance_session(
    db: Session,
    *,
    session: AttendanceSession,
    operator: User,
) -> dict[str, Any]:
    """Close session and atomically settle remaining un-checked students as absent (respecting approved leaves)."""
    if session.status != "open":
        raise ValueError("该点名会话已结束，无需重复关闭")

    now = dt.datetime.now().replace(microsecond=0)
    session.status = "closed"
    session.ended_at = now

    enrolled_sids = db.scalars(
        select(Enrollment.student_id).where(
            Enrollment.teaching_class_id == session.teaching_class_id,
            Enrollment.enroll_status == "active",
        )
    ).all()
    existing_sids = set(
        db.scalars(select(AttendanceRecord.student_id).where(AttendanceRecord.session_id == session.id)).all()
    )

    # Check pre-approved leave appeals for this class & date
    approved_leave_sids = set(
        db.scalars(
            select(LeaveAppeal.student_id).where(
                LeaveAppeal.teaching_class_id == session.teaching_class_id,
                LeaveAppeal.target_date == session.session_date,
                LeaveAppeal.appeal_type == "leave",
                LeaveAppeal.status == "approved",
            )
        ).all()
    )

    auto_absent = 0
    auto_leave = 0
    for sid in enrolled_sids:
        if sid in existing_sids:
            continue
        if sid in approved_leave_sids:
            db.add(AttendanceRecord(session_id=session.id, student_id=sid, status="excused_leave", source="appeal_approved", remark="课前请假已批准"))
            auto_leave += 1
        else:
            db.add(AttendanceRecord(session_id=session.id, student_id=sid, status="absent", source="auto_close"))
            auto_absent += 1

    write_audit_log(
        db,
        module="attendance",
        action="close_session",
        target_table="attendance_sessions",
        target_id=session.id,
        summary=f"结束点名会话「{session.session_title}」：自动判缺勤 {auto_absent} 人，自动核销已批请假 {auto_leave} 人",
        operator_id=operator.id,
        operator_role=operator.role,
    )
    db.commit()
    return {
        "session_code": session.session_code,
        "status": "closed",
        "ended_at": now.isoformat(),
        "auto_absent": auto_absent,
        "auto_leave": auto_leave,
    }


def build_session_live_board(db: Session, session: AttendanceSession) -> dict[str, Any]:
    """Assemble full live board state for teacher projection screen & monitoring page."""
    tc = db.get(TeachingClass, session.teaching_class_id)
    teacher = db.get(Teacher, session.teacher_id)
    cls_map = {c.id: c.class_name for c in db.scalars(select(AdminClass)).all()}

    enrolled_rows = db.execute(
        select(Enrollment, Student)
        .join(Student, Enrollment.student_id == Student.id)
        .where(
            Enrollment.teaching_class_id == session.teaching_class_id,
            Enrollment.enroll_status == "active",
            Student.deleted_at.is_(None),
        )
        .order_by(Student.student_no)
    ).all()

    rec_map = {
        r.student_id: r
        for r in db.scalars(select(AttendanceRecord).where(AttendanceRecord.session_id == session.id)).all()
    }

    roster = []
    counts = {"total": len(enrolled_rows), "present": 0, "late": 0, "excused_leave": 0, "absent": 0, "early_leave": 0, "pending": 0, "risk_flagged": 0}
    for _, stu in enrolled_rows:
        rec = rec_map.get(stu.id)
        st = rec.status if rec else "pending"
        counts[st] = counts.get(st, 0) + 1
        if rec and rec.risk_flagged:
            counts["risk_flagged"] += 1
        roster.append({
            "record_id": rec.id if rec else None,
            "student_id": stu.id,
            "student_no": stu.student_no,
            "student_name": stu.student_name,
            "admin_class_name": cls_map.get(stu.admin_class_id, ""),
            "status": st,
            "checkin_time": rec.checkin_time.isoformat() if (rec and rec.checkin_time) else None,
            "source": rec.source if rec else None,
            "risk_flagged": bool(rec.risk_flagged) if rec else False,
            "remark": rec.remark if rec else None,
        })

    # Recent 15 check-in attempts for live feed
    stu_map = {s.id: s for _, s in enrolled_rows}
    recent_attempts = db.scalars(
        select(CheckinAttempt)
        .where(CheckinAttempt.session_id == session.id)
        .order_by(CheckinAttempt.attempted_at.desc())
        .limit(15)
    ).all()
    live_feed = [
        {
            "id": a.id,
            "student_no": a.submitted_student_no or (stu_map[a.student_id].student_no if a.student_id in stu_map else ""),
            "student_name": stu_map[a.student_id].student_name if a.student_id in stu_map else "未知",
            "result_status": a.result_status,
            "reject_reason": a.reject_reason,
            "attempted_at": a.attempted_at.strftime("%H:%M:%S"),
        }
        for a in recent_attempts
    ]

    checked_in = counts["present"] + counts["late"]
    rate = round((checked_in / counts["total"] * 100.0), 1) if counts["total"] > 0 else 0.0

    qr_payload = (
        build_dynamic_qr_payload(session.session_code, session.qr_secret, session.qr_refresh_seconds)
        if session.status == "open"
        else None
    )

    return {
        "id": session.id,
        "session_code": session.session_code,
        "session_title": session.session_title,
        "session_date": session.session_date.isoformat(),
        "teaching_class_id": session.teaching_class_id,
        "teaching_class_name": tc.display_name if tc else "",
        "teacher_name": teacher.teacher_name if teacher else "",
        "status": session.status,
        "passcode": session.passcode,
        "geofence_enabled": session.geofence_enabled,
        "started_at": session.started_at.isoformat(),
        "checkin_deadline_at": session.checkin_deadline_at.isoformat(),
        "late_deadline_at": session.late_deadline_at.isoformat(),
        "ended_at": session.ended_at.isoformat() if session.ended_at else None,
        "counts": {**counts, "checked_in": checked_in, "attendance_rate": rate},
        "qr": qr_payload,
        "live_feed": live_feed,
        "roster": roster,
    }
