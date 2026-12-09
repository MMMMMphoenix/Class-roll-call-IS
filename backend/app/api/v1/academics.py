from __future__ import annotations

import datetime as dt
import re
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_student_for_user, get_teacher_for_user, require_roles
from app.core.security import hash_password
from app.db.base import get_db
from app.models import (
    AdminClass,
    Course,
    Department,
    Enrollment,
    ScheduleAdjustment,
    ScheduleSlot,
    Student,
    Teacher,
    TeachingClass,
    TeachingClassTeacher,
    Term,
    TermCalendarOverride,
    User,
)
from app.services.audit import write_audit_log
from app.services.conflict_detector import detect_schedule_conflicts
from app.services.data_center import RE_COURSE_CODE, RE_STUDENT_NO, RE_TEACHER_NO, soft_delete_record

router = APIRouter(prefix="/academics", tags=["基础档案与教学组织"])

RE_TERM_CODE = re.compile(r"^\d{4}-\d{4}-[123]$")


# ==============================================================================
# Non-Tech UI Dropdown Options (Zero raw IDs!)
# ==============================================================================
@router.get("/options")
def get_lookup_options(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return human-friendly Chinese lookup lists for all dropdown selectors."""
    depts = db.scalars(select(Department).where(Department.deleted_at.is_(None)).order_by(Department.dept_code)).all()
    acls = db.scalars(select(AdminClass).where(AdminClass.deleted_at.is_(None)).order_by(AdminClass.class_code)).all()
    terms = db.scalars(select(Term).where(Term.deleted_at.is_(None)).order_by(Term.start_date.desc())).all()
    courses = db.scalars(select(Course).where(Course.deleted_at.is_(None)).order_by(Course.course_code)).all()
    teachers = db.scalars(select(Teacher).where(Teacher.deleted_at.is_(None)).order_by(Teacher.teacher_no)).all()

    tc_stmt = select(TeachingClass).where(TeachingClass.deleted_at.is_(None)).order_by(TeachingClass.id.desc())
    if current_user.role == "teacher":
        t = get_teacher_for_user(db, current_user)
        if t:
            tc_ids = db.scalars(select(TeachingClassTeacher.teaching_class_id).where(TeachingClassTeacher.teacher_id == t.id)).all()
            tc_stmt = tc_stmt.where(TeachingClass.id.in_(tc_ids or [-1]))
    elif current_user.role == "student":
        s = get_student_for_user(db, current_user)
        if s:
            tc_ids = db.scalars(select(Enrollment.teaching_class_id).where(Enrollment.student_id == s.id, Enrollment.enroll_status == "active")).all()
            tc_stmt = tc_stmt.where(TeachingClass.id.in_(tc_ids or [-1]))

    tcs = db.scalars(tc_stmt).all()
    return {
        "departments": [{"id": d.id, "code": d.dept_code, "name": d.dept_name} for d in depts],
        "admin_classes": [{"id": c.id, "code": c.class_code, "name": c.class_name, "department_id": c.department_id, "grade_year": c.grade_year} for c in acls],
        "terms": [{"id": t.id, "code": t.term_code, "name": t.term_name, "status": t.status, "total_weeks": t.total_weeks} for t in terms],
        "courses": [{"id": c.id, "code": c.course_code, "name": c.course_name, "credits": float(c.credits), "course_type": c.course_type} for c in courses],
        "teachers": [{"id": t.id, "teacher_no": t.teacher_no, "name": t.teacher_name, "title": t.title} for t in teachers],
        "teaching_classes": [{"id": tc.id, "code": tc.class_instance_code, "name": tc.display_name, "term_id": tc.term_id, "course_id": tc.course_id} for tc in tcs],
    }


# ==============================================================================
# Departments & Admin Classes
# ==============================================================================
class DepartmentCreate(BaseModel):
    dept_code: str = Field(..., min_length=2, max_length=16)
    dept_name: str = Field(..., min_length=2, max_length=64)
    description: str | None = None


@router.get("/departments")
def list_departments(_: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Department).where(Department.deleted_at.is_(None)).order_by(Department.dept_code)).all()
    return [{"id": d.id, "dept_code": d.dept_code, "dept_name": d.dept_name, "description": d.description} for d in rows]


@router.post("/departments")
def create_department(req: DepartmentCreate, user: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    code = req.dept_code.strip().upper()
    if db.scalar(select(Department).where(Department.dept_code == code)):
        raise HTTPException(status_code=400, detail=f"院系编码 {code} 已存在")
    dept = Department(dept_code=code, dept_name=req.dept_name.strip(), description=req.description)
    db.add(dept)
    db.flush()
    write_audit_log(db, module="academics", action="create", target_table="departments", target_id=dept.id, summary=f"新增院系「{dept.dept_name}」", operator_id=user.id, operator_role=user.role)
    db.commit()
    return {"id": dept.id, "dept_code": dept.dept_code, "dept_name": dept.dept_name}


class AdminClassCreate(BaseModel):
    class_code: str = Field(..., min_length=4, max_length=24)
    class_name: str = Field(..., min_length=2, max_length=64)
    department_id: int
    grade_year: int = Field(..., ge=2000, le=2100)
    major_name: str = Field(..., min_length=2, max_length=64)


@router.get("/admin-classes")
def list_admin_classes(_: User = Depends(get_current_user), db: Session = Depends(get_db)):
    dept_map = {d.id: d.dept_name for d in db.scalars(select(Department)).all()}
    rows = db.scalars(select(AdminClass).where(AdminClass.deleted_at.is_(None)).order_by(AdminClass.class_code)).all()
    stu_counts = dict(db.execute(select(Student.admin_class_id, func.count(Student.id)).where(Student.deleted_at.is_(None)).group_by(Student.admin_class_id)).all())
    return [
        {
            "id": c.id,
            "class_code": c.class_code,
            "class_name": c.class_name,
            "department_id": c.department_id,
            "department_name": dept_map.get(c.department_id, ""),
            "grade_year": c.grade_year,
            "major_name": c.major_name,
            "student_count": stu_counts.get(c.id, 0),
        }
        for c in rows
    ]


@router.post("/admin-classes")
def create_admin_class(req: AdminClassCreate, user: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    code = req.class_code.strip().upper()
    if db.scalar(select(AdminClass).where(AdminClass.class_code == code)):
        raise HTTPException(status_code=400, detail=f"行政班编码 {code} 已存在")
    ac = AdminClass(class_code=code, class_name=req.class_name.strip(), department_id=req.department_id, grade_year=req.grade_year, major_name=req.major_name.strip())
    db.add(ac)
    db.flush()
    write_audit_log(db, module="academics", action="create", target_table="admin_classes", target_id=ac.id, summary=f"新增行政班「{ac.class_name}」", operator_id=user.id, operator_role=user.role)
    db.commit()
    return {"id": ac.id, "class_code": ac.class_code, "class_name": ac.class_name}


# ==============================================================================
# Terms & Calendar Overrides
# ==============================================================================
class TermCreate(BaseModel):
    term_code: str
    term_name: str
    start_date: dt.date
    end_date: dt.date
    total_weeks: int = Field(..., ge=1, le=30)
    status: str = Field(default="planned")


class CalendarOverrideCreate(BaseModel):
    calendar_date: dt.date
    day_type: str = Field(..., pattern="^(holiday|makeup_workday|exam_day)$")
    follow_weekday: int | None = Field(default=None, ge=1, le=7)
    label: str = Field(..., min_length=1, max_length=64)


@router.get("/terms")
def list_terms(_: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Term).where(Term.deleted_at.is_(None)).order_by(Term.start_date.desc())).all()
    out = []
    for t in rows:
        overrides = db.scalars(select(TermCalendarOverride).where(TermCalendarOverride.term_id == t.id).order_by(TermCalendarOverride.calendar_date)).all()
        out.append({
            "id": t.id,
            "term_code": t.term_code,
            "term_name": t.term_name,
            "start_date": t.start_date.isoformat(),
            "end_date": t.end_date.isoformat(),
            "total_weeks": t.total_weeks,
            "status": t.status,
            "calendar_overrides": [
                {
                    "id": o.id,
                    "calendar_date": o.calendar_date.isoformat(),
                    "day_type": o.day_type,
                    "follow_weekday": o.follow_weekday,
                    "label": o.label,
                }
                for o in overrides
            ],
        })
    return out


@router.post("/terms")
def create_term(req: TermCreate, user: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    code = req.term_code.strip()
    if not RE_TERM_CODE.fullmatch(code):
        raise HTTPException(status_code=400, detail="学期编码须符合 CD01 规范，如 2025-2026-2")
    if req.end_date <= req.start_date:
        raise HTTPException(status_code=400, detail="结课日期必须晚于开学日期")
    if db.scalar(select(Term).where(Term.term_code == code)):
        raise HTTPException(status_code=400, detail=f"学期编码 {code} 已存在")
    if req.status == "active":
        # Demote any previously active term to archived
        for old in db.scalars(select(Term).where(Term.status == "active")).all():
            old.status = "archived"
    term = Term(
        term_code=code,
        term_name=req.term_name.strip(),
        start_date=req.start_date,
        end_date=req.end_date,
        total_weeks=req.total_weeks,
        status=req.status,
    )
    db.add(term)
    db.flush()
    write_audit_log(db, module="academics", action="create", target_table="terms", target_id=term.id, summary=f"创建学期「{term.term_name}」", operator_id=user.id, operator_role=user.role)
    db.commit()
    return {"id": term.id, "term_code": term.term_code, "term_name": term.term_name, "status": term.status}


@router.post("/terms/{term_id}/activate")
def activate_term(term_id: int, user: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    term = db.get(Term, term_id)
    if term is None or term.deleted_at is not None:
        raise HTTPException(status_code=404, detail="学期不存在")
    for old in db.scalars(select(Term).where(Term.status == "active", Term.id != term_id)).all():
        old.status = "archived"
    term.status = "active"
    write_audit_log(db, module="academics", action="activate", target_table="terms", target_id=term.id, summary=f"切换当前生效学期为「{term.term_name}」", operator_id=user.id, operator_role=user.role)
    db.commit()
    return {"id": term.id, "status": term.status}


@router.post("/terms/{term_id}/calendar-overrides")
def add_calendar_override(
    term_id: int,
    req: CalendarOverrideCreate,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    term = db.get(Term, term_id)
    if term is None or term.deleted_at is not None:
        raise HTTPException(status_code=404, detail="学期不存在")
    ov = TermCalendarOverride(
        term_id=term_id,
        calendar_date=req.calendar_date,
        day_type=req.day_type,
        follow_weekday=req.follow_weekday,
        label=req.label.strip(),
    )
    db.add(ov)
    db.flush()
    write_audit_log(db, module="academics", action="create", target_table="term_calendar_overrides", target_id=ov.id, summary=f"为「{term.term_name}」添加校历特殊日：{ov.label}", operator_id=user.id, operator_role=user.role)
    db.commit()
    return {"id": ov.id, "calendar_date": ov.calendar_date.isoformat(), "label": ov.label}


# ==============================================================================
# Teachers & Students CRUD (auto-creates User login accounts)
# ==============================================================================
class TeacherCreate(BaseModel):
    teacher_no: str
    teacher_name: str
    department_id: int
    title: str | None = "讲师"
    gender: str | None = None
    office_location: str | None = None
    bio: str | None = None
    password: str = "Teacher@2026"


@router.get("/teachers")
def list_teachers(
    q: str | None = Query(default=None),
    _: User = Depends(require_roles("admin", "teacher")),
    db: Session = Depends(get_db),
):
    dept_map = {d.id: d.dept_name for d in db.scalars(select(Department)).all()}
    stmt = select(Teacher).where(Teacher.deleted_at.is_(None)).order_by(Teacher.teacher_no)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where((Teacher.teacher_name.like(like)) | (Teacher.teacher_no.like(like)))
    rows = db.scalars(stmt).all()
    return [
        {
            "id": t.id,
            "teacher_no": t.teacher_no,
            "teacher_name": t.teacher_name,
            "department_id": t.department_id,
            "department_name": dept_map.get(t.department_id, ""),
            "title": t.title,
            "gender": t.gender,
            "office_location": t.office_location,
            "bio": t.bio,
        }
        for t in rows
    ]


@router.post("/teachers")
def create_teacher(req: TeacherCreate, user: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    tno = req.teacher_no.strip().upper()
    if not RE_TEACHER_NO.fullmatch(tno):
        raise HTTPException(status_code=400, detail="教师工号须符合 CD06 规范（T + 7位数字，如 T2025008）")
    if db.scalar(select(Teacher).where(Teacher.teacher_no == tno)) or db.scalar(select(User).where(User.username == tno)):
        raise HTTPException(status_code=400, detail=f"工号 {tno} 已存在")
    u = User(username=tno, password_hash=hash_password(req.password), role="teacher", display_name=req.teacher_name.strip())
    db.add(u)
    db.flush()
    t = Teacher(
        user_id=u.id,
        teacher_no=tno,
        teacher_name=req.teacher_name.strip(),
        department_id=req.department_id,
        title=req.title,
        gender=req.gender,
        office_location=req.office_location,
        bio=req.bio,
    )
    db.add(t)
    db.flush()
    write_audit_log(db, module="academics", action="create", target_table="teachers", target_id=t.id, summary=f"新增教师「{t.teacher_name}({t.teacher_no})」并开通登录账号", operator_id=user.id, operator_role=user.role)
    db.commit()
    return {"id": t.id, "teacher_no": t.teacher_no, "teacher_name": t.teacher_name}


class StudentCreate(BaseModel):
    student_no: str
    student_name: str
    department_id: int
    admin_class_id: int
    enrollment_year: int = Field(..., ge=2000, le=2100)
    gender: str | None = None
    password: str = "Student@2026"


@router.get("/students")
def list_students(
    q: str | None = Query(default=None),
    admin_class_id: int | None = Query(default=None),
    _: User = Depends(require_roles("admin", "teacher")),
    db: Session = Depends(get_db),
):
    dept_map = {d.id: d.dept_name for d in db.scalars(select(Department)).all()}
    cls_map = {c.id: c.class_name for c in db.scalars(select(AdminClass)).all()}
    stmt = select(Student).where(Student.deleted_at.is_(None)).order_by(Student.student_no)
    if admin_class_id:
        stmt = stmt.where(Student.admin_class_id == admin_class_id)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where((Student.student_name.like(like)) | (Student.student_no.like(like)))
    rows = db.scalars(stmt).all()
    return [
        {
            "id": s.id,
            "student_no": s.student_no,
            "student_name": s.student_name,
            "department_id": s.department_id,
            "department_name": dept_map.get(s.department_id, ""),
            "admin_class_id": s.admin_class_id,
            "admin_class_name": cls_map.get(s.admin_class_id, ""),
            "enrollment_year": s.enrollment_year,
            "gender": s.gender,
            "academic_status": s.academic_status,
        }
        for s in rows
    ]


@router.post("/students")
def create_student(req: StudentCreate, user: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    sno = req.student_no.strip()
    if not RE_STUDENT_NO.fullmatch(sno):
        raise HTTPException(status_code=400, detail="学生学号须符合 CD07 规范（10位纯数字）")
    if db.scalar(select(Student).where(Student.student_no == sno)) or db.scalar(select(User).where(User.username == sno)):
        raise HTTPException(status_code=400, detail=f"学号 {sno} 已存在")
    u = User(username=sno, password_hash=hash_password(req.password), role="student", display_name=req.student_name.strip())
    db.add(u)
    db.flush()
    s = Student(
        user_id=u.id,
        student_no=sno,
        student_name=req.student_name.strip(),
        department_id=req.department_id,
        admin_class_id=req.admin_class_id,
        enrollment_year=req.enrollment_year,
        gender=req.gender,
        academic_status="enrolled",
    )
    db.add(s)
    db.flush()
    write_audit_log(db, module="academics", action="create", target_table="students", target_id=s.id, summary=f"新增学生「{s.student_name}({s.student_no})」并开通登录账号", operator_id=user.id, operator_role=user.role)
    db.commit()
    return {"id": s.id, "student_no": s.student_no, "student_name": s.student_name}


# ==============================================================================
# Courses & Teaching Classes (Multi-teacher + Bulk Enrollment)
# ==============================================================================
class CourseCreate(BaseModel):
    course_code: str
    course_name: str
    department_id: int
    course_type: str = Field(default="required", pattern="^(required|elective|practice)$")
    credits: Decimal = Field(default=Decimal("2.0"), gt=0)
    total_hours: int = Field(default=32, gt=0)
    description: str | None = None


@router.get("/courses")
def list_courses(_: User = Depends(get_current_user), db: Session = Depends(get_db)):
    dept_map = {d.id: d.dept_name for d in db.scalars(select(Department)).all()}
    rows = db.scalars(select(Course).where(Course.deleted_at.is_(None)).order_by(Course.course_code)).all()
    return [
        {
            "id": c.id,
            "course_code": c.course_code,
            "course_name": c.course_name,
            "department_id": c.department_id,
            "department_name": dept_map.get(c.department_id, ""),
            "course_type": c.course_type,
            "credits": float(c.credits),
            "total_hours": c.total_hours,
            "description": c.description,
        }
        for c in rows
    ]


@router.post("/courses")
def create_course(req: CourseCreate, user: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    code = req.course_code.strip().upper()
    if not RE_COURSE_CODE.fullmatch(code):
        raise HTTPException(status_code=400, detail="课程主编码须符合 CD04 规范，如 CS01-B001")
    if db.scalar(select(Course).where(Course.course_code == code)):
        raise HTTPException(status_code=400, detail=f"课程编码 {code} 已存在")
    c = Course(
        course_code=code,
        course_name=req.course_name.strip(),
        department_id=req.department_id,
        course_type=req.course_type,
        credits=req.credits,
        total_hours=req.total_hours,
        description=req.description,
    )
    db.add(c)
    db.flush()
    write_audit_log(db, module="academics", action="create", target_table="courses", target_id=c.id, summary=f"新增课程「{c.course_name}({c.course_code})」", operator_id=user.id, operator_role=user.role)
    db.commit()
    return {"id": c.id, "course_code": c.course_code, "course_name": c.course_name}


class TeachingClassCreate(BaseModel):
    term_id: int
    course_id: int
    display_name: str = Field(..., min_length=2, max_length=120)
    capacity: int = Field(default=60, ge=1, le=500)
    warning_threshold: Decimal = Field(default=Decimal("80.00"), ge=0, le=100)
    teacher_ids: list[int] = Field(default_factory=list)
    admin_class_ids: list[int] = Field(default_factory=list, description="可选：按行政班一键整班导入学生")


@router.get("/teaching-classes")
def list_teaching_classes(
    term_id: int | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    term_map = {t.id: t for t in db.scalars(select(Term)).all()}
    course_map = {c.id: c for c in db.scalars(select(Course)).all()}
    teacher_map = {t.id: t for t in db.scalars(select(Teacher)).all()}

    stmt = select(TeachingClass).where(TeachingClass.deleted_at.is_(None)).order_by(TeachingClass.id.desc())
    if term_id:
        stmt = stmt.where(TeachingClass.term_id == term_id)
    if current_user.role == "teacher":
        t = get_teacher_for_user(db, current_user)
        t_tc_ids = db.scalars(select(TeachingClassTeacher.teaching_class_id).where(TeachingClassTeacher.teacher_id == (t.id if t else -1))).all()
        stmt = stmt.where(TeachingClass.id.in_(t_tc_ids or [-1]))
    elif current_user.role == "student":
        s = get_student_for_user(db, current_user)
        s_tc_ids = db.scalars(select(Enrollment.teaching_class_id).where(Enrollment.student_id == (s.id if s else -1), Enrollment.enroll_status == "active")).all()
        stmt = stmt.where(TeachingClass.id.in_(s_tc_ids or [-1]))

    rows = db.scalars(stmt).all()
    enroll_counts = dict(
        db.execute(
            select(Enrollment.teaching_class_id, func.count(Enrollment.id))
            .where(Enrollment.enroll_status == "active")
            .group_by(Enrollment.teaching_class_id)
        ).all()
    )
    out = []
    for tc in rows:
        t_links = db.scalars(select(TeachingClassTeacher).where(TeachingClassTeacher.teaching_class_id == tc.id)).all()
        t_list = [
            {
                "teacher_id": lk.teacher_id,
                "teacher_name": teacher_map[lk.teacher_id].teacher_name if lk.teacher_id in teacher_map else "",
                "teacher_no": teacher_map[lk.teacher_id].teacher_no if lk.teacher_id in teacher_map else "",
                "teacher_role": lk.teacher_role,
            }
            for lk in t_links
        ]
        tm = term_map.get(tc.term_id)
        cr = course_map.get(tc.course_id)
        out.append({
            "id": tc.id,
            "class_instance_code": tc.class_instance_code,
            "term_id": tc.term_id,
            "term_name": tm.term_name if tm else "",
            "course_id": tc.course_id,
            "course_code": cr.course_code if cr else "",
            "course_name": cr.course_name if cr else "",
            "display_name": tc.display_name,
            "capacity": tc.capacity,
            "enrolled_count": enroll_counts.get(tc.id, 0),
            "warning_threshold": float(tc.warning_threshold),
            "status": tc.status,
            "teachers": t_list,
        })
    return out


@router.post("/teaching-classes")
def create_teaching_class(req: TeachingClassCreate, user: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    term = db.get(Term, req.term_id)
    course = db.get(Course, req.course_id)
    if not term or not course:
        raise HTTPException(status_code=404, detail="学期或课程不存在")

    # Auto-generate CD05 compliant class_instance_code
    prefix = f"{term.term_code}-{course.course_code}-"
    existing_cnt = db.scalar(select(func.count(TeachingClass.id)).where(TeachingClass.class_instance_code.like(f"{prefix}%"))) or 0
    code = f"{prefix}{existing_cnt + 1:02d}"

    tc = TeachingClass(
        class_instance_code=code,
        term_id=req.term_id,
        course_id=req.course_id,
        display_name=req.display_name.strip(),
        capacity=req.capacity,
        warning_threshold=req.warning_threshold,
    )
    db.add(tc)
    db.flush()

    for idx, tid in enumerate(dict.fromkeys(req.teacher_ids)):
        db.add(TeachingClassTeacher(teaching_class_id=tc.id, teacher_id=tid, teacher_role="primary" if idx == 0 else "lab"))

    added_students = 0
    if req.admin_class_ids:
        stus = db.scalars(
            select(Student).where(
                Student.admin_class_id.in_(req.admin_class_ids),
                Student.deleted_at.is_(None),
                Student.academic_status == "enrolled",
            )
        ).all()
        for s in stus:
            db.add(Enrollment(teaching_class_id=tc.id, student_id=s.id, enroll_status="active"))
            added_students += 1

    write_audit_log(
        db,
        module="academics",
        action="create",
        target_table="teaching_classes",
        target_id=tc.id,
        summary=f"组建教学班「{tc.display_name}({code})」，自动入班学生 {added_students} 人",
        operator_id=user.id,
        operator_role=user.role,
    )
    db.commit()
    return {"id": tc.id, "class_instance_code": code, "display_name": tc.display_name, "enrolled_count": added_students}


@router.get("/teaching-classes/{tc_id}/enrollments")
def list_class_enrollments(tc_id: int, _: User = Depends(require_roles("admin", "teacher")), db: Session = Depends(get_db)):
    cls_map = {c.id: c.class_name for c in db.scalars(select(AdminClass)).all()}
    stmt = (
        select(Enrollment, Student)
        .join(Student, Enrollment.student_id == Student.id)
        .where(Enrollment.teaching_class_id == tc_id, Student.deleted_at.is_(None))
        .order_by(Student.student_no)
    )
    return [
        {
            "enrollment_id": en.id,
            "student_id": st.id,
            "student_no": st.student_no,
            "student_name": st.student_name,
            "admin_class_name": cls_map.get(st.admin_class_id, ""),
            "enroll_status": en.enroll_status,
            "academic_status": st.academic_status,
        }
        for en, st in db.execute(stmt).all()
    ]


class EnrollStudentsRequest(BaseModel):
    student_ids: list[int] = Field(default_factory=list)
    admin_class_id: int | None = None


@router.post("/teaching-classes/{tc_id}/enrollments")
def add_class_enrollments(
    tc_id: int,
    req: EnrollStudentsRequest,
    user: User = Depends(require_roles("admin", "teacher")),
    db: Session = Depends(get_db),
):
    tc = db.get(TeachingClass, tc_id)
    if not tc or tc.deleted_at is not None:
        raise HTTPException(status_code=404, detail="教学班不存在")

    target_ids = set(req.student_ids)
    if req.admin_class_id:
        cls_sids = db.scalars(
            select(Student.id).where(Student.admin_class_id == req.admin_class_id, Student.deleted_at.is_(None))
        ).all()
        target_ids.update(cls_sids)

    existing = set(db.scalars(select(Enrollment.student_id).where(Enrollment.teaching_class_id == tc_id)).all())
    added = 0
    for sid in target_ids:
        if sid not in existing:
            db.add(Enrollment(teaching_class_id=tc_id, student_id=sid, enroll_status="active"))
            added += 1

    write_audit_log(
        db,
        module="academics",
        action="enroll",
        target_table="enrollments",
        target_id=tc_id,
        summary=f"向教学班「{tc.display_name}」补录学生 {added} 人",
        operator_id=user.id,
        operator_role=user.role,
    )
    db.commit()
    return {"teaching_class_id": tc_id, "added": added}


@router.delete("/teaching-classes/{tc_id}/enrollments/{student_id}")
def drop_class_enrollment(
    tc_id: int,
    student_id: int,
    user: User = Depends(require_roles("admin", "teacher")),
    db: Session = Depends(get_db),
):
    en = db.scalar(select(Enrollment).where(Enrollment.teaching_class_id == tc_id, Enrollment.student_id == student_id))
    if not en:
        raise HTTPException(status_code=404, detail="选课记录不存在")
    en.enroll_status = "dropped"
    write_audit_log(db, module="academics", action="drop_enrollment", target_table="enrollments", target_id=en.id, summary=f"将学生 ID={student_id} 从教学班 ID={tc_id} 标记退选", operator_id=user.id, operator_role=user.role)
    db.commit()
    return {"message": "已退选"}


# ==============================================================================
# Schedule Slots + 3D Conflict Detection + Weekly Timetable
# ==============================================================================
class ScheduleSlotCreate(BaseModel):
    teaching_class_id: int
    weekday: int = Field(..., ge=1, le=7)
    start_period: int = Field(..., ge=1, le=14)
    end_period: int = Field(..., ge=1, le=14)
    start_week: int = Field(..., ge=1, le=30)
    end_week: int = Field(..., ge=1, le=30)
    week_parity: str = Field(default="all", pattern="^(all|odd|even)$")
    classroom: str = Field(..., min_length=2, max_length=64)
    ignore_student_warnings: bool = False


@router.post("/schedule-slots/check-conflicts")
def check_slot_conflicts(
    req: ScheduleSlotCreate,
    _: User = Depends(require_roles("admin", "teacher")),
    db: Session = Depends(get_db),
):
    if req.start_period > req.end_period or req.start_week > req.end_week:
        raise HTTPException(status_code=400, detail="开始节次/周次不能大于结束节次/周次")
    conflicts = detect_schedule_conflicts(
        db,
        teaching_class_id=req.teaching_class_id,
        weekday=req.weekday,
        start_period=req.start_period,
        end_period=req.end_period,
        start_week=req.start_week,
        end_week=req.end_week,
        week_parity=req.week_parity,
        classroom=req.classroom,
    )
    return {
        "has_hard_conflict": any(c["severity"] == "error" for c in conflicts),
        "conflict_count": len(conflicts),
        "conflicts": conflicts,
    }


@router.post("/schedule-slots")
def create_schedule_slot(
    req: ScheduleSlotCreate,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    if req.start_period > req.end_period or req.start_week > req.end_week:
        raise HTTPException(status_code=400, detail="开始节次/周次不能大于结束节次/周次")
    conflicts = detect_schedule_conflicts(
        db,
        teaching_class_id=req.teaching_class_id,
        weekday=req.weekday,
        start_period=req.start_period,
        end_period=req.end_period,
        start_week=req.start_week,
        end_week=req.end_week,
        week_parity=req.week_parity,
        classroom=req.classroom,
    )
    hard = [c for c in conflicts if c["severity"] == "error"]
    if hard:
        raise HTTPException(status_code=409, detail={"message": hard[0]["message"], "conflicts": conflicts})
    if conflicts and not req.ignore_student_warnings:
        raise HTTPException(status_code=409, detail={"message": conflicts[0]["message"], "conflicts": conflicts})

    slot = ScheduleSlot(
        teaching_class_id=req.teaching_class_id,
        weekday=req.weekday,
        start_period=req.start_period,
        end_period=req.end_period,
        start_week=req.start_week,
        end_week=req.end_week,
        week_parity=req.week_parity,
        classroom=req.classroom.strip(),
    )
    db.add(slot)
    db.flush()
    write_audit_log(
        db,
        module="schedule",
        action="create",
        target_table="schedule_slots",
        target_id=slot.id,
        summary=f"新增排课：周{slot.weekday}第{slot.start_period}-{slot.end_period}节 @ {slot.classroom}",
        operator_id=user.id,
        operator_role=user.role,
    )
    db.commit()
    return {"id": slot.id, "classroom": slot.classroom, "warnings": conflicts}


@router.get("/timetable")
def get_weekly_timetable(
    term_id: int | None = Query(default=None),
    week: int | None = Query(default=None, ge=1, le=30),
    teacher_id: int | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Role-aware weekly timetable cards + term calendar overrides + schedule adjustments."""
    if term_id is None:
        active_term = db.scalar(select(Term).where(Term.status == "active", Term.deleted_at.is_(None)))
        term_id = active_term.id if active_term else None

    stmt = (
        select(ScheduleSlot, TeachingClass, Course)
        .join(TeachingClass, ScheduleSlot.teaching_class_id == TeachingClass.id)
        .join(Course, TeachingClass.course_id == Course.id)
        .where(ScheduleSlot.deleted_at.is_(None), TeachingClass.deleted_at.is_(None))
    )
    if term_id:
        stmt = stmt.where(TeachingClass.term_id == term_id)

    if current_user.role == "teacher":
        t = get_teacher_for_user(db, current_user)
        tc_ids = db.scalars(select(TeachingClassTeacher.teaching_class_id).where(TeachingClassTeacher.teacher_id == (t.id if t else -1))).all()
        stmt = stmt.where(TeachingClass.id.in_(tc_ids or [-1]))
    elif current_user.role == "student":
        s = get_student_for_user(db, current_user)
        tc_ids = db.scalars(select(Enrollment.teaching_class_id).where(Enrollment.student_id == (s.id if s else -1), Enrollment.enroll_status == "active")).all()
        stmt = stmt.where(TeachingClass.id.in_(tc_ids or [-1]))
    elif teacher_id:
        tc_ids = db.scalars(select(TeachingClassTeacher.teaching_class_id).where(TeachingClassTeacher.teacher_id == teacher_id)).all()
        stmt = stmt.where(TeachingClass.id.in_(tc_ids or [-1]))

    teacher_map = {t.id: t.teacher_name for t in db.scalars(select(Teacher)).all()}
    slots_out = []
    tc_ids_seen = set()
    for slot, tc, course in db.execute(stmt.order_by(ScheduleSlot.weekday, ScheduleSlot.start_period)).all():
        if week is not None:
            if not (slot.start_week <= week <= slot.end_week):
                continue
            if slot.week_parity == "odd" and week % 2 == 0:
                continue
            if slot.week_parity == "even" and week % 2 == 1:
                continue
        tc_ids_seen.add(tc.id)
        t_ids = db.scalars(select(TeachingClassTeacher.teacher_id).where(TeachingClassTeacher.teaching_class_id == tc.id)).all()
        slots_out.append({
            "slot_id": slot.id,
            "teaching_class_id": tc.id,
            "class_instance_code": tc.class_instance_code,
            "display_name": tc.display_name,
            "course_name": course.course_name,
            "course_code": course.course_code,
            "teachers": [teacher_map.get(tid, "") for tid in t_ids],
            "weekday": slot.weekday,
            "start_period": slot.start_period,
            "end_period": slot.end_period,
            "start_week": slot.start_week,
            "end_week": slot.end_week,
            "week_parity": slot.week_parity,
            "classroom": slot.classroom,
        })

    adjs = []
    if tc_ids_seen:
        for a in db.scalars(select(ScheduleAdjustment).where(ScheduleAdjustment.teaching_class_id.in_(tc_ids_seen)).order_by(ScheduleAdjustment.created_at.desc())).all():
            adjs.append({
                "id": a.id,
                "teaching_class_id": a.teaching_class_id,
                "adjust_type": a.adjust_type,
                "original_date": a.original_date.isoformat() if a.original_date else None,
                "new_date": a.new_date.isoformat() if a.new_date else None,
                "new_classroom": a.new_classroom,
                "reason": a.reason,
            })

    return {"term_id": term_id, "week": week, "slots": slots_out, "adjustments": adjs}


# Unified soft-delete endpoint for safe non-tech administration
@router.delete("/{table_key}/{record_id}")
def soft_delete_academic_entity(
    table_key: str,
    record_id: int,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    try:
        return soft_delete_record(db, table_key, record_id, operator_id=user.id, operator_role=user.role)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
