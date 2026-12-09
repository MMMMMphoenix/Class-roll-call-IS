"""Three-dimensional schedule conflict detection engine (Classroom / Teacher / Admin-Class)."""
from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    Course,
    Enrollment,
    ScheduleSlot,
    Student,
    Teacher,
    TeachingClass,
    TeachingClassTeacher,
)


def _weeks_overlap(s1: int, e1: int, p1: str, s2: int, e2: int, p2: str) -> bool:
    lo = max(s1, s2)
    hi = min(e1, e2)
    if lo > hi:
        return False
    for w in range(lo, hi + 1):
        ok1 = p1 == "all" or (p1 == "odd" and w % 2 == 1) or (p1 == "even" and w % 2 == 0)
        ok2 = p2 == "all" or (p2 == "odd" and w % 2 == 1) or (p2 == "even" and w % 2 == 0)
        if ok1 and ok2:
            return True
    return False


def _periods_overlap(sp1: int, ep1: int, sp2: int, ep2: int) -> bool:
    return max(sp1, sp2) <= min(ep1, ep2)


def detect_schedule_conflicts(
    db: Session,
    *,
    teaching_class_id: int,
    weekday: int,
    start_period: int,
    end_period: int,
    start_week: int,
    end_week: int,
    week_parity: str,
    classroom: str,
    exclude_slot_id: int | None = None,
) -> list[dict[str, Any]]:
    """
    Detect all conflicts within the same term across 3 dimensions:
      1. Classroom conflict (hard)
      2. Teacher conflict (hard)
      3. Student/Admin-Class overlap conflict (warning/hard)
    """
    target_tc = db.get(TeachingClass, teaching_class_id)
    if target_tc is None or target_tc.deleted_at is not None:
        raise LookupError("目标教学班不存在")

    target_teacher_ids = set(
        db.scalars(select(TeachingClassTeacher.teacher_id).where(TeachingClassTeacher.teaching_class_id == teaching_class_id)).all()
    )
    target_student_ids = set(
        db.scalars(
            select(Enrollment.student_id).where(
                Enrollment.teaching_class_id == teaching_class_id,
                Enrollment.enroll_status == "active",
            )
        ).all()
    )

    # Fetch all active slots in the same term on the same weekday
    stmt = (
        select(ScheduleSlot, TeachingClass, Course)
        .join(TeachingClass, ScheduleSlot.teaching_class_id == TeachingClass.id)
        .join(Course, TeachingClass.course_id == Course.id)
        .where(
            TeachingClass.term_id == target_tc.term_id,
            TeachingClass.deleted_at.is_(None),
            ScheduleSlot.deleted_at.is_(None),
            ScheduleSlot.weekday == weekday,
        )
    )
    if exclude_slot_id is not None:
        stmt = stmt.where(ScheduleSlot.id != exclude_slot_id)

    conflicts: list[dict[str, Any]] = []
    for slot, other_tc, other_course in db.execute(stmt).all():
        if not _periods_overlap(start_period, end_period, slot.start_period, slot.end_period):
            continue
        if not _weeks_overlap(start_week, end_week, week_parity, slot.start_week, slot.end_week, slot.week_parity):
            continue

        time_desc = f"周{weekday} 第{slot.start_period}-{slot.end_period}节（第{slot.start_week}-{slot.end_week}周）"

        # 1. Classroom conflict
        if slot.classroom.strip().lower() == classroom.strip().lower():
            conflicts.append({
                "dimension": "classroom",
                "severity": "error",
                "message": f"教室冲突：教室「{classroom}」在 {time_desc} 已被「{other_tc.display_name}」占用",
                "conflict_slot_id": slot.id,
                "conflict_class": other_tc.display_name,
            })

        # 2. Teacher conflict
        if target_teacher_ids and other_tc.id != teaching_class_id:
            other_tids = set(
                db.scalars(select(TeachingClassTeacher.teacher_id).where(TeachingClassTeacher.teaching_class_id == other_tc.id)).all()
            )
            overlap_tids = target_teacher_ids & other_tids
            if overlap_tids:
                tnames = db.scalars(select(Teacher.teacher_name).where(Teacher.id.in_(overlap_tids))).all()
                conflicts.append({
                    "dimension": "teacher",
                    "severity": "error",
                    "message": f"教师时间冲突：教师「{'、'.join(tnames)}」在 {time_desc} 已有「{other_course.course_name}」授课安排",
                    "conflict_slot_id": slot.id,
                    "conflict_class": other_tc.display_name,
                })

        # 3. Student overlap conflict
        if target_student_ids and other_tc.id != teaching_class_id:
            other_sids = set(
                db.scalars(
                    select(Enrollment.student_id).where(
                        Enrollment.teaching_class_id == other_tc.id,
                        Enrollment.enroll_status == "active",
                    )
                ).all()
            )
            overlap_sids = target_student_ids & other_sids
            if overlap_sids:
                sample_names = db.scalars(select(Student.student_name).where(Student.id.in_(list(overlap_sids)[:3]))).all()
                conflicts.append({
                    "dimension": "student",
                    "severity": "warning",
                    "message": f"学生课表冲突：共有 {len(overlap_sids)} 名学生（如 {'、'.join(sample_names)}）在 {time_desc} 同时选修了「{other_tc.display_name}」",
                    "conflict_slot_id": slot.id,
                    "conflict_class": other_tc.display_name,
                })

    return conflicts
