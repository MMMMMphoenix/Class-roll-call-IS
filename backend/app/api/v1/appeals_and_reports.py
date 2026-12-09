from __future__ import annotations

import datetime as dt
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_student_for_user, get_teacher_for_user, require_roles
from app.db.base import get_db
from app.models import (
    AttendanceRecord,
    AttendanceSession,
    LeaveAppeal,
    Student,
    TeachingClass,
    TeachingClassTeacher,
    User,
)
from app.services.audit import write_audit_log
from app.services.reporting import (
    build_attendance_excel_report,
    build_attendance_pdf_report,
    compute_attendance_analytics,
)

router = APIRouter(tags=["请假申诉与考勤统计报表"])


# ==============================================================================
# Leave & Makeup Appeals (P3.3)
# ==============================================================================
class AppealCreateRequest(BaseModel):
    teaching_class_id: int
    session_id: int | None = None
    appeal_type: str = Field(..., pattern="^(leave|makeup_checkin)$")
    target_date: dt.date
    reason: str = Field(..., min_length=4, max_length=500)
    attachment_url: str | None = None


class AppealReviewRequest(BaseModel):
    decision: str = Field(..., pattern="^(approved|rejected)$")
    review_comment: str = Field(default="", max_length=255)


@router.post("/appeals")
def submit_leave_appeal(
    req: AppealCreateRequest,
    user: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
):
    stu = get_student_for_user(db, user)
    if not stu:
        raise HTTPException(status_code=404, detail="未找到学生档案")
    if req.appeal_type == "makeup_checkin" and req.session_id is None:
        raise HTTPException(status_code=400, detail="课后补签申诉必须关联对应的点名场次")

    ap = LeaveAppeal(
        teaching_class_id=req.teaching_class_id,
        session_id=req.session_id,
        student_id=stu.id,
        appeal_type=req.appeal_type,
        target_date=req.target_date,
        reason=req.reason.strip(),
        attachment_url=req.attachment_url,
        status="pending",
    )
    db.add(ap)
    db.flush()
    write_audit_log(
        db,
        module="appeals",
        action="submit_appeal",
        target_table="leave_appeals",
        target_id=ap.id,
        summary=f"学生「{stu.student_name}」提交{ '课前请假' if req.appeal_type == 'leave' else '补签申诉' }",
        operator_id=user.id,
        operator_role=user.role,
    )
    db.commit()
    return {"id": ap.id, "status": ap.status}


@router.get("/appeals")
def list_appeals(
    status_filter: str | None = Query(default=None, alias="status"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(LeaveAppeal).order_by(LeaveAppeal.created_at.desc())
    if status_filter:
        stmt = stmt.where(LeaveAppeal.status == status_filter)

    if current_user.role == "student":
        stu = get_student_for_user(db, current_user)
        stmt = stmt.where(LeaveAppeal.student_id == (stu.id if stu else -1))
    elif current_user.role == "teacher":
        t = get_teacher_for_user(db, current_user)
        tc_ids = db.scalars(select(TeachingClassTeacher.teaching_class_id).where(TeachingClassTeacher.teacher_id == (t.id if t else -1))).all()
        stmt = stmt.where(LeaveAppeal.teaching_class_id.in_(tc_ids or [-1]))

    rows = db.scalars(stmt.limit(100)).all()
    tc_map = {t.id: t.display_name for t in db.scalars(select(TeachingClass)).all()}
    stu_map = {s.id: s for s in db.scalars(select(Student)).all()}
    sess_map = {s.id: s for s in db.scalars(select(AttendanceSession)).all()}

    return [
        {
            "id": a.id,
            "teaching_class_id": a.teaching_class_id,
            "teaching_class_name": tc_map.get(a.teaching_class_id, ""),
            "session_id": a.session_id,
            "session_title": sess_map[a.session_id].session_title if a.session_id in sess_map else None,
            "student_id": a.student_id,
            "student_no": stu_map[a.student_id].student_no if a.student_id in stu_map else "",
            "student_name": stu_map[a.student_id].student_name if a.student_id in stu_map else "",
            "appeal_type": a.appeal_type,
            "target_date": a.target_date.isoformat(),
            "reason": a.reason,
            "status": a.status,
            "review_comment": a.review_comment,
            "reviewed_at": a.reviewed_at.isoformat() if a.reviewed_at else None,
            "created_at": a.created_at.isoformat(),
        }
        for a in rows
    ]


@router.post("/appeals/{appeal_id}/review")
def review_appeal(
    appeal_id: int,
    req: AppealReviewRequest,
    user: User = Depends(require_roles("admin", "teacher")),
    db: Session = Depends(get_db),
):
    ap = db.get(LeaveAppeal, appeal_id)
    if not ap:
        raise HTTPException(status_code=404, detail="申诉记录不存在")
    if ap.status != "pending":
        raise HTTPException(status_code=400, detail="该申诉已审批完成，无需重复操作")

    now = dt.datetime.now().replace(microsecond=0)
    ap.status = req.decision
    ap.reviewer_id = user.id
    ap.review_comment = req.review_comment.strip() or ("批准通过" if req.decision == "approved" else "不符合条件驳回")
    ap.reviewed_at = now

    synced_record_status = None
    if req.decision == "approved" and ap.session_id is not None:
        target_status = "excused_leave" if ap.appeal_type == "leave" else "present"
        rec = db.scalar(
            select(AttendanceRecord).where(
                AttendanceRecord.session_id == ap.session_id,
                AttendanceRecord.student_id == ap.student_id,
            )
        )
        if rec:
            rec.status = target_status
            rec.source = "appeal_approved"
            rec.remark = f"申诉通过自动更新：{ap.review_comment}"
            rec.modified_by = user.id
        else:
            db.add(
                AttendanceRecord(
                    session_id=ap.session_id,
                    student_id=ap.student_id,
                    status=target_status,
                    checkin_time=now if target_status == "present" else None,
                    source="appeal_approved",
                    remark=f"申诉通过自动补登：{ap.review_comment}",
                    modified_by=user.id,
                )
            )
        synced_record_status = target_status

    write_audit_log(
        db,
        module="appeals",
        action=f"review_{req.decision}",
        target_table="leave_appeals",
        target_id=ap.id,
        summary=f"{user.display_name} 审批申诉 ID={ap.id} 为 {req.decision}" + (f"（同步更新考勤为 {synced_record_status}）" if synced_record_status else ""),
        operator_id=user.id,
        operator_role=user.role,
    )
    db.commit()
    return {"id": ap.id, "status": ap.status, "synced_record_status": synced_record_status}


# ==============================================================================
# Analytics Overview & Excel / PDF Reports (P3.4)
# ==============================================================================
@router.get("/reports/overview")
def get_reports_overview(
    teaching_class_id: int | None = Query(default=None),
    term_id: int | None = Query(default=None),
    warning_threshold: float | None = Query(default=None, ge=0, le=100),
    user: User = Depends(require_roles("admin", "teacher")),
    db: Session = Depends(get_db),
):
    teacher_id = None
    if user.role == "teacher":
        t = get_teacher_for_user(db, user)
        teacher_id = t.id if t else -1
    return compute_attendance_analytics(
        db,
        teaching_class_id=teaching_class_id,
        term_id=term_id,
        teacher_id=teacher_id,
        warning_threshold_override=warning_threshold,
    )


@router.get("/reports/export/excel")
def export_report_excel(
    teaching_class_id: int | None = Query(default=None),
    term_id: int | None = Query(default=None),
    user: User = Depends(require_roles("admin", "teacher")),
    db: Session = Depends(get_db),
):
    teacher_id = None
    if user.role == "teacher":
        t = get_teacher_for_user(db, user)
        teacher_id = t.id if t else -1
    analytics = compute_attendance_analytics(db, teaching_class_id=teaching_class_id, term_id=term_id, teacher_id=teacher_id)
    scope = "全部教学班"
    if teaching_class_id:
        tc = db.get(TeachingClass, teaching_class_id)
        if tc:
            scope = tc.display_name
    content = build_attendance_excel_report(analytics, scope)
    fname = quote(f"考勤统计报表_{dt.date.today().isoformat()}.xlsx")
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{fname}"},
    )


@router.get("/reports/export/pdf")
def export_report_pdf(
    teaching_class_id: int | None = Query(default=None),
    term_id: int | None = Query(default=None),
    user: User = Depends(require_roles("admin", "teacher")),
    db: Session = Depends(get_db),
):
    teacher_id = None
    if user.role == "teacher":
        t = get_teacher_for_user(db, user)
        teacher_id = t.id if t else -1
    analytics = compute_attendance_analytics(db, teaching_class_id=teaching_class_id, term_id=term_id, teacher_id=teacher_id)
    scope = "全部教学班"
    if teaching_class_id:
        tc = db.get(TeachingClass, teaching_class_id)
        if tc:
            scope = tc.display_name
    content = build_attendance_pdf_report(analytics, scope)
    fname = quote(f"考勤统计报表_{dt.date.today().isoformat()}.pdf")
    return Response(
        content=content,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{fname}"},
    )
