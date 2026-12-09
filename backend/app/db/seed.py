"""
Idempotent realistic (100% synthetic/redacted) Demo Seed Data generator.

Demo Accounts:
  - 教务管理员: admin / Admin@2026
  - 任课教师:   T2021001 / Teacher@2026 (陈致远 副教授)
  - 在校学生:   2024010101 / Student@2026 (林晨)
"""
from __future__ import annotations

import datetime as dt
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import generate_qr_secret, hash_password
from app.models import (
    AdminClass,
    AttendanceRecord,
    AttendanceSession,
    AuditLog,
    CheckinAttempt,
    Course,
    Department,
    Enrollment,
    LeaveAppeal,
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


def seed_demo_data(db: Session) -> dict[str, int]:
    """Populate rich synthetic demo data idempotently. Returns summary counts."""
    existing_admin = db.scalar(select(User).where(User.username == "admin"))
    if existing_admin is not None:
        return {"skipped": 1, "users": db.query(User).count()}

    # 1. Departments
    dept_cs = Department(dept_code="CS01", dept_name="计算机科学与技术学院", description="计算机、软件工程与人工智能系")
    dept_im = Department(dept_code="IM02", dept_name="信息管理与数据科学学院", description="信息管理与信息系统、大数据系")
    db.add_all([dept_cs, dept_im])
    db.flush()

    # 2. Admin Classes
    cls_cs1 = AdminClass(class_code="CS2401", class_name="计算机2401班", department_id=dept_cs.id, grade_year=2024, major_name="计算机科学与技术")
    cls_cs2 = AdminClass(class_code="CS2402", class_name="计算机2402班", department_id=dept_cs.id, grade_year=2024, major_name="计算机科学与技术")
    cls_im1 = AdminClass(class_code="IM2401", class_name="信管2401班", department_id=dept_im.id, grade_year=2024, major_name="信息管理与信息系统")
    db.add_all([cls_cs1, cls_cs2, cls_im1])
    db.flush()

    # 3. Users: Admin + 3 Teachers + 20 Synthetic Students
    admin_pwd = hash_password("Admin@2026")
    teacher_pwd = hash_password("Teacher@2026")
    student_pwd = hash_password("Student@2026")

    u_admin = User(
        username="admin",
        password_hash=admin_pwd,
        role="admin",
        display_name="教务系统管理员",
        email="admin@demo-campus.edu",
        phone="13800000001",
    )
    db.add(u_admin)

    teacher_specs = [
        ("T2021001", "陈致远", dept_cs.id, "副教授", "male", "信息楼B402", "数据库系统、分布式计算与教学数字化"),
        ("T2022002", "林思涵", dept_im.id, "讲师", "female", "经管楼C305", "信息系统分析与设计、企业架构建模"),
        ("T2023003", "周明轩", dept_cs.id, "实验师", "male", "实验楼A208", "算法实践与全栈工程实验指导"),
    ]
    teachers: list[Teacher] = []
    for tno, tname, did, title, gender, office, bio in teacher_specs:
        u = User(username=tno, password_hash=teacher_pwd, role="teacher", display_name=tname, email=f"{tno.lower()}@demo-campus.edu")
        db.add(u)
        db.flush()
        t = Teacher(
            user_id=u.id,
            teacher_no=tno,
            teacher_name=tname,
            department_id=did,
            title=title,
            gender=gender,
            office_location=office,
            bio=bio,
        )
        db.add(t)
        teachers.append(t)

    student_specs = [
        # CS2401 (8 students)
        ("2024010101", "林晨", dept_cs.id, cls_cs1.id, "male"),
        ("2024010102", "苏婉清", dept_cs.id, cls_cs1.id, "female"),
        ("2024010103", "顾明泽", dept_cs.id, cls_cs1.id, "male"),
        ("2024010104", "沈知夏", dept_cs.id, cls_cs1.id, "female"),
        ("2024010105", "陆景行", dept_cs.id, cls_cs1.id, "male"),
        ("2024010106", "许嘉禾", dept_cs.id, cls_cs1.id, "female"),
        ("2024010107", "程宇轩", dept_cs.id, cls_cs1.id, "male"),
        ("2024010108", "宋清欢", dept_cs.id, cls_cs1.id, "female"),
        # CS2402 (6 students)
        ("2024010201", "江逾白", dept_cs.id, cls_cs2.id, "male"),
        ("2024010202", "唐若初", dept_cs.id, cls_cs2.id, "female"),
        ("2024010203", "韩子墨", dept_cs.id, cls_cs2.id, "male"),
        ("2024010204", "叶舒桐", dept_cs.id, cls_cs2.id, "female"),
        ("2024010205", "傅承安", dept_cs.id, cls_cs2.id, "male"),
        ("2024010206", "温南乔", dept_cs.id, cls_cs2.id, "female"),
        # IM2401 (6 students)
        ("2024020101", "梁牧之", dept_im.id, cls_im1.id, "male"),
        ("2024020102", "谢知微", dept_im.id, cls_im1.id, "female"),
        ("2024020103", "萧砚辞", dept_im.id, cls_im1.id, "male"),
        ("2024020104", "白芷宁", dept_im.id, cls_im1.id, "female"),
        ("2024020105", "季临风", dept_im.id, cls_im1.id, "male"),
        ("2024020106", "夏星晚", dept_im.id, cls_im1.id, "female"),
    ]
    students: list[Student] = []
    for sno, sname, did, cid, gender in student_specs:
        u = User(username=sno, password_hash=student_pwd, role="student", display_name=sname, email=f"s{sno}@demo-campus.edu")
        db.add(u)
        db.flush()
        s = Student(
            user_id=u.id,
            student_no=sno,
            student_name=sname,
            department_id=did,
            admin_class_id=cid,
            gender=gender,
            enrollment_year=2024,
            academic_status="enrolled",
        )
        db.add(s)
        students.append(s)
    db.flush()

    # 4. Terms & Calendar Overrides
    term_prev = Term(
        term_code="2025-2026-1",
        term_name="2025-2026学年秋季学期",
        start_date=dt.date(2025, 9, 1),
        end_date=dt.date(2026, 1, 16),
        total_weeks=20,
        status="archived",
    )
    term_curr = Term(
        term_code="2025-2026-2",
        term_name="2025-2026学年春季学期",
        start_date=dt.date(2026, 3, 2),
        end_date=dt.date(2026, 7, 10),
        total_weeks=19,
        status="active",
    )
    db.add_all([term_prev, term_curr])
    db.flush()

    db.add_all([
        TermCalendarOverride(term_id=term_curr.id, calendar_date=dt.date(2026, 5, 1), day_type="holiday", label="劳动节法定假期"),
        TermCalendarOverride(term_id=term_curr.id, calendar_date=dt.date(2026, 5, 9), day_type="makeup_workday", follow_weekday=5, label="五一调休补周五课"),
        TermCalendarOverride(term_id=term_curr.id, calendar_date=dt.date(2026, 6, 22), day_type="exam_day", label="期末考试周开始"),
    ])

    # 5. Courses (Reusable across terms)
    c_ds = Course(course_code="CS01-B001", course_name="数据结构与算法", department_id=dept_cs.id, course_type="required", credits=Decimal("4.0"), total_hours=64, description="线性表、树、图与经典算法分析")
    c_db = Course(course_code="CS01-B002", course_name="数据库系统原理", department_id=dept_cs.id, course_type="required", credits=Decimal("3.5"), total_hours=56, description="关系代数、SQL、规范化设计与事务并发")
    c_is = Course(course_code="IM02-B001", course_name="信息系统分析与设计", department_id=dept_im.id, course_type="required", credits=Decimal("3.0"), total_hours=48, description="业务流程重组、DFD、数据字典与架构建模")
    c_py = Course(course_code="CS01-X012", course_name="Python 全栈工程实践", department_id=dept_cs.id, course_type="elective", credits=Decimal("2.0"), total_hours=32, description="FastAPI、React 与现代容器化工程实践")
    db.add_all([c_ds, c_db, c_is, c_py])
    db.flush()

    # 6. Teaching Classes (Demonstrating combined classes, multi-teacher, cross-major elective)
    tc_ds = TeachingClass(
        class_instance_code="2025-2026-2-CS01-B001-01",
        term_id=term_curr.id,
        course_id=c_ds.id,
        display_name="数据结构与算法（计科2401/2402合班）",
        capacity=80,
        warning_threshold=Decimal("80.00"),
    )
    tc_db = TeachingClass(
        class_instance_code="2025-2026-2-CS01-B002-01",
        term_id=term_curr.id,
        course_id=c_db.id,
        display_name="数据库系统原理（计科2401班）",
        capacity=50,
        warning_threshold=Decimal("80.00"),
    )
    tc_is = TeachingClass(
        class_instance_code="2025-2026-2-IM02-B001-01",
        term_id=term_curr.id,
        course_id=c_is.id,
        display_name="信息系统分析与设计（信管2401+跨选）",
        capacity=50,
        warning_threshold=Decimal("85.00"),
    )
    db.add_all([tc_ds, tc_db, tc_is])
    db.flush()

    # Multi-teacher assignment: tc_ds has primary teacher (陈致远) + lab teacher (周明轩)
    db.add_all([
        TeachingClassTeacher(teaching_class_id=tc_ds.id, teacher_id=teachers[0].id, teacher_role="primary"),
        TeachingClassTeacher(teaching_class_id=tc_ds.id, teacher_id=teachers[2].id, teacher_role="lab"),
        TeachingClassTeacher(teaching_class_id=tc_db.id, teacher_id=teachers[0].id, teacher_role="primary"),
        TeachingClassTeacher(teaching_class_id=tc_is.id, teacher_id=teachers[1].id, teacher_role="primary"),
    ])

    # Enrollments
    # tc_ds: all CS2401 + CS2402 (14 students)
    for st in students[:14]:
        db.add(Enrollment(teaching_class_id=tc_ds.id, student_id=st.id, enroll_status="active"))
    # tc_db: CS2401 (8 students) + 2 cross-major from IM2401
    for st in students[:8] + students[14:16]:
        db.add(Enrollment(teaching_class_id=tc_db.id, student_id=st.id, enroll_status="active"))
    # tc_is: IM2401 (6 students) + 2 cross-major from CS2401
    for st in students[14:20] + students[:2]:
        db.add(Enrollment(teaching_class_id=tc_is.id, student_id=st.id, enroll_status="active"))

    # 7. Schedule Slots (including odd/even week lab slot) + 1 adjustment
    slot_ds_lec = ScheduleSlot(teaching_class_id=tc_ds.id, weekday=1, start_period=1, end_period=2, start_week=1, end_week=16, week_parity="all", classroom="信息楼-A301")
    slot_ds_lab = ScheduleSlot(teaching_class_id=tc_ds.id, weekday=3, start_period=5, end_period=6, start_week=2, end_week=16, week_parity="even", classroom="实验楼-C204")
    slot_db_lec = ScheduleSlot(teaching_class_id=tc_db.id, weekday=2, start_period=3, end_period=4, start_week=1, end_week=16, week_parity="all", classroom="信息楼-B201")
    slot_is_lec = ScheduleSlot(teaching_class_id=tc_is.id, weekday=4, start_period=1, end_period=2, start_week=1, end_week=16, week_parity="all", classroom="经管楼-D105")
    db.add_all([slot_ds_lec, slot_ds_lab, slot_db_lec, slot_is_lec])
    db.flush()

    db.add(
        ScheduleAdjustment(
            teaching_class_id=tc_ds.id,
            schedule_slot_id=slot_ds_lec.id,
            adjust_type="reschedule",
            original_date=dt.date(2026, 4, 6),
            new_date=dt.date(2026, 4, 8),
            new_start_period=3,
            new_end_period=4,
            new_classroom="信息楼-A305",
            reason="清明节放假调课至周三第3-4节",
            created_by=u_admin.id,
        )
    )

    # 8. Historical Closed Attendance Sessions (3 sessions for tc_ds) -> rich analytics & low-attendance alerts
    now = dt.datetime.now().replace(microsecond=0)
    session_dates = [
        (dt.date(2026, 4, 13), "ATT20260413-DS0101", "第7周周一第1-2节课堂点名"),
        (dt.date(2026, 4, 20), "ATT20260420-DS0102", "第8周周一第1-2节课堂点名"),
        (dt.date(2026, 4, 27), "ATT20260427-DS0103", "第9周周一第1-2节课堂点名"),
    ]
    closed_sessions: list[AttendanceSession] = []
    for idx, (sdate, scode, stitle) in enumerate(session_dates):
        st_at = dt.datetime.combine(sdate, dt.time(8, 0, 0))
        sess = AttendanceSession(
            session_code=scode,
            teaching_class_id=tc_ds.id,
            schedule_slot_id=slot_ds_lec.id,
            teacher_id=teachers[0].id,
            session_date=sdate,
            session_title=stitle,
            qr_secret=generate_qr_secret(),
            qr_refresh_seconds=15,
            started_at=st_at,
            checkin_deadline_at=st_at + dt.timedelta(minutes=10),
            late_deadline_at=st_at + dt.timedelta(minutes=25),
            ended_at=st_at + dt.timedelta(minutes=30),
            status="closed",
        )
        db.add(sess)
        db.flush()
        closed_sessions.append(sess)

        # Populate realistic records for the 14 enrolled students
        for s_i, stu in enumerate(students[:14]):
            # Make students index 4 & 10 have low attendance (< 80%) to showcase warnings
            if s_i == 4 and idx in (0, 2):
                status, src, ctime = "absent", "auto_close", None
            elif s_i == 10 and idx in (1, 2):
                status, src, ctime = "absent", "auto_close", None
            elif s_i == 2 and idx == 1:
                status, src, ctime = "excused_leave", "appeal_approved", None
            elif s_i == 6 and idx == 2:
                status, src, ctime = "late", "qr_scan", st_at + dt.timedelta(minutes=14)
            else:
                status, src, ctime = "present", "qr_scan", st_at + dt.timedelta(seconds=30 + s_i * 7)

            db.add(
                AttendanceRecord(
                    session_id=sess.id,
                    student_id=stu.id,
                    status=status,
                    checkin_time=ctime,
                    source=src,
                )
            )
            if src == "qr_scan":
                db.add(
                    CheckinAttempt(
                        session_id=sess.id,
                        student_id=stu.id,
                        submitted_student_no=stu.student_no,
                        result_status="accepted",
                        reject_reason="NONE",
                        device_fingerprint=f"demo-dev-{stu.student_no}",
                        client_ip="10.20.1.100",
                        attempted_at=ctime or st_at,
                    )
                )

    # 9. One Live Open Session (for immediate classroom screen demo)
    live_sess = AttendanceSession(
        session_code="ATT20260508-LIVE01",
        teaching_class_id=tc_ds.id,
        schedule_slot_id=slot_ds_lec.id,
        teacher_id=teachers[0].id,
        session_date=now.date(),
        session_title="数据结构与算法 · 实时演示课堂点名",
        qr_secret=generate_qr_secret(),
        qr_refresh_seconds=15,
        passcode="2408",
        started_at=now - dt.timedelta(minutes=2),
        checkin_deadline_at=now + dt.timedelta(minutes=18),
        late_deadline_at=now + dt.timedelta(minutes=35),
        status="open",
    )
    db.add(live_sess)
    db.flush()

    # Pre-check-in 5 students into live session so the projection board looks alive
    for s_i, stu in enumerate(students[:5]):
        ct = now - dt.timedelta(seconds=60 - s_i * 8)
        db.add(AttendanceRecord(session_id=live_sess.id, student_id=stu.id, status="present", checkin_time=ct, source="qr_scan"))
        db.add(CheckinAttempt(session_id=live_sess.id, student_id=stu.id, submitted_student_no=stu.student_no, result_status="accepted", reject_reason="NONE", device_fingerprint=f"demo-dev-{stu.student_no}", attempted_at=ct))

    # 10. Pending Leave & Makeup Appeals
    db.add_all([
        LeaveAppeal(
            teaching_class_id=tc_ds.id,
            session_id=closed_sessions[2].id,
            student_id=students[4].id,
            appeal_type="makeup_checkin",
            target_date=dt.date(2026, 4, 27),
            reason="当天发烧在校医院就诊，未能到场扫码，申请补登请假记录",
            status="pending",
        ),
        LeaveAppeal(
            teaching_class_id=tc_db.id,
            session_id=None,
            student_id=students[1].id,
            appeal_type="leave",
            target_date=now.date() + dt.timedelta(days=2),
            reason="代表学院参加省级程序设计竞赛，申请公假一次",
            status="pending",
        ),
    ])

    # 11. Initial Audit Log Entry
    db.add(
        AuditLog(
            operator_id=u_admin.id,
            operator_role="admin",
            module="system",
            action="seed_demo",
            target_table="terms",
            target_id=term_curr.id,
            summary="系统初始化：导入2025-2026学年春季学期脱敏演示数据（2院系、3行政班、3教师、20学生、3教学班）",
        )
    )

    db.commit()
    return {
        "departments": 2,
        "admin_classes": 3,
        "teachers": len(teachers),
        "students": len(students),
        "terms": 2,
        "courses": 4,
        "teaching_classes": 3,
        "attendance_sessions": 4,
    }
