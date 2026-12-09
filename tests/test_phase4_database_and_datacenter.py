"""
Phase 4 Verification Suite:
- Alembic migration upgrade/downgrade cycle across all 18 3NF tables
- Idempotent synthetic demo seeding
- Relational 3NF constraints (multi-course enrollments, multi-teacher, unique idempotency, CHECKs)
- Zero-SQL non-technical Excel templates, Chinese-name dry-run preview & transactional import
- Soft-delete Recycle Bin & one-click restore
- One-click Logical JSON backup (zero secret leakage) & multi-sheet readable Excel ledger
- Dynamic QR HMAC signing, drift tolerance, and expiry rejection
"""
from __future__ import annotations

import datetime as dt
import io
import json
import sys
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from openpyxl import Workbook, load_workbook
from sqlalchemy import inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.security import build_dynamic_qr_payload, generate_qr_secret, verify_dynamic_qr_token, verify_password  # noqa: E402
from app.db.base import Base, build_engine  # noqa: E402
from app.db.seed import seed_demo_data  # noqa: E402
from app.models import (  # noqa: E402
    AttendanceRecord,
    AttendanceSession,
    AuditLog,
    Course,
    Enrollment,
    Student,
    Teacher,
    TeachingClass,
    Term,
    User,
)
from app.services.data_center import (  # noqa: E402
    commit_excel_import,
    export_logical_backup_json,
    export_readable_excel_bundle,
    generate_excel_template,
    list_recycle_bin,
    preview_excel_import,
    restore_record,
    soft_delete_record,
)


@pytest.fixture()
def db_session(tmp_path: Path):
    db_file = tmp_path / "phase4_test.sqlite3"
    engine = build_engine(f"sqlite:///{db_file.as_posix()}")
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    db = SessionLocal()
    try:
        seed_demo_data(db)
        yield db
    finally:
        db.close()
        engine.dispose()


def test_alembic_upgrade_downgrade_cycle(tmp_path: Path):
    db_file = tmp_path / "alembic_cycle.sqlite3"
    url = f"sqlite:///{db_file.as_posix()}"
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.set_main_option("sqlalchemy.url", url)

    command.upgrade(cfg, "head")
    eng = build_engine(url)
    tables = set(inspect(eng).get_table_names())
    assert len(tables - {"alembic_version"}) == 18
    eng.dispose()

    command.downgrade(cfg, "base")
    eng2 = build_engine(url)
    remaining = set(inspect(eng2).get_table_names()) - {"alembic_version"}
    assert len(remaining) == 0
    eng2.dispose()

    command.upgrade(cfg, "head")


def test_seed_idempotency_and_3nf_relations(db_session):
    # Re-running seed must be idempotent
    res2 = seed_demo_data(db_session)
    assert res2.get("skipped") == 1

    # Verify demo accounts & password hashes
    admin = db_session.scalar(select(User).where(User.username == "admin"))
    assert admin is not None and verify_password("Admin@2026", admin.password_hash)

    # Verify 3NF multi-course enrollment (student 2024010101 is enrolled in 3 teaching classes!)
    stu = db_session.scalar(select(Student).where(Student.student_no == "2024010101"))
    assert stu is not None
    enrolls = db_session.scalars(select(Enrollment).where(Enrollment.student_id == stu.id)).all()
    assert len(enrolls) == 3

    # Verify multi-teacher teaching class (tc_ds has 2 teachers: primary + lab)
    tc_ds = db_session.scalar(select(TeachingClass).where(TeachingClass.class_instance_code == "2025-2026-2-CS01-B001-01"))
    assert tc_ds is not None and len(tc_ds.teacher_links) == 2

    # Verify duplicate formal attendance record is blocked by UNIQUE(session_id, student_id)
    live_sess = db_session.scalar(select(AttendanceSession).where(AttendanceSession.session_code == "ATT20260508-LIVE01"))
    assert live_sess is not None
    db_session.add(AttendanceRecord(session_id=live_sess.id, student_id=stu.id, status="present", source="qr_scan"))
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    # Verify CHECK constraint: term end_date must be > start_date
    db_session.add(
        Term(
            term_code="2027-2028-1",
            term_name="非法日期学期",
            start_date=dt.date(2027, 9, 10),
            end_date=dt.date(2027, 9, 1),
            total_weeks=18,
            status="planned",
        )
    )
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_zero_sql_excel_templates_and_chinese_name_import(db_session):
    # 1. All 4 templates generate cleanly with 2 sheets (import + live reference codes)
    for etype in ("students", "teachers", "courses", "enrollments"):
        raw = generate_excel_template(db_session, etype)
        wb = load_workbook(io.BytesIO(raw))
        assert len(wb.sheetnames) == 2
        assert "参考代码" in wb.sheetnames[1]

    # 2. Build an Excel upload with 2 valid rows (including leading-zero student_no & Chinese dept/class names!)
    #    and 2 invalid rows (duplicate student_no & non-existent class)
    wb = Workbook()
    ws = wb.active
    ws.append(["学号*", "姓名*", "所属院系*", "所属行政班*", "入学年份*", "性别", "密码"])
    ws.append(["0124010191", "周浅予", "计算机科学与技术学院", "计算机2401班", 2024, "女", ""])
    ws.append(["2024010192", "陆星河", "CS01", "CS2402", 2024, "男", "Custom@123"])
    ws.append(["2024010101", "重复学号", "CS01", "CS2401", 2024, "男", ""])
    ws.append(["2024999999", "无效班级", "CS01", "不存在的班", 2024, "女", ""])
    buf = io.BytesIO()
    wb.save(buf)
    raw_xlsx = buf.getvalue()

    # Dry-run preview must catch exactly 2 errors & 2 valid rows without mutating DB
    prev = preview_excel_import(db_session, "students", raw_xlsx)
    assert prev["total_rows"] == 4
    assert prev["valid_count"] == 2
    assert prev["error_count"] == 2
    assert prev["errors"][0]["row"] == 4
    assert "已存在" in prev["errors"][0]["reasons"][0]
    assert prev["errors"][1]["row"] == 5
    assert "未找到行政班" in prev["errors"][1]["reasons"][0]

    # Strict commit (skip_errors=False) must refuse
    with pytest.raises(ValueError, match="2 行错误"):
        commit_excel_import(db_session, "students", raw_xlsx, skip_errors=False)

    # Commit with skip_errors=True imports both valid rows & preserves leading zero '0124010191'!
    res = commit_excel_import(db_session, "students", raw_xlsx, skip_errors=True)
    assert res["inserted"] == 2
    assert res["skipped_errors"] == 2
    s_leading_zero = db_session.scalar(select(Student).where(Student.student_no == "0124010191"))
    assert s_leading_zero is not None and s_leading_zero.student_name == "周浅予"
    u_custom = db_session.scalar(select(User).where(User.username == "2024010192"))
    assert u_custom is not None and verify_password("Custom@123", u_custom.password_hash)


def test_recycle_bin_and_logical_backups(db_session):
    course = db_session.scalar(select(Course).where(Course.course_code == "CS01-X012"))
    assert course is not None

    # Soft delete -> visible in recycle bin -> restore -> gone from recycle bin
    soft_delete_record(db_session, "courses", course.id)
    trash = list_recycle_bin(db_session)
    assert any(item["table"] == "courses" and item["id"] == course.id for item in trash)

    restore_record(db_session, "courses", course.id)
    trash_after = list_recycle_bin(db_session)
    assert not any(item["table"] == "courses" and item["id"] == course.id for item in trash_after)

    # Audit logs recorded both soft_delete & restore
    actions = set(db_session.scalars(select(AuditLog.action)).all())
    assert {"soft_delete", "restore"}.issubset(actions)

    # Logical JSON backup must NOT leak password_hash or qr_secret
    backup_bytes = export_logical_backup_json(db_session)
    backup_text = backup_bytes.decode("utf-8")
    assert "password_hash" not in backup_text
    assert "qr_secret" not in backup_text
    parsed = json.loads(backup_text)
    assert parsed["schema_version"] == "2.0"
    assert parsed["counts"]["students"] == 20
    assert parsed["counts"]["attendance_sessions"] == 4

    # Readable Excel bundle has 4 Chinese sheets
    excel_bytes = export_readable_excel_bundle(db_session)
    wb = load_workbook(io.BytesIO(excel_bytes))
    assert wb.sheetnames == ["学生档案", "教师档案", "教学班与课程", "正式考勤明细"]
    assert wb["学生档案"].max_row == 21  # header + 20 students


def test_dynamic_qr_hmac_security():
    secret = generate_qr_secret()
    code = "ATT20260508-TEST01"
    t0 = 1_780_000_005.0  # exact 15s slot boundary (t0 % 15 == 0)
    payload = build_dynamic_qr_payload(code, secret, refresh_seconds=15, now_ts=t0)

    # Valid within current slot (t0+10) and within 1 drift slot (t0+25)
    assert verify_dynamic_qr_token(code, secret, payload["time_slot"], payload["sig"], 15, 1, now_ts=t0 + 10)
    assert verify_dynamic_qr_token(code, secret, payload["time_slot"], payload["sig"], 15, 1, now_ts=t0 + 25)
    # Expired once 2+ slots have elapsed (t0+35)
    assert not verify_dynamic_qr_token(code, secret, payload["time_slot"], payload["sig"], 15, 1, now_ts=t0 + 35)
    # Tampered signature rejected
    assert not verify_dynamic_qr_token(code, secret, payload["time_slot"], "0000000000000000", 15, 1, now_ts=t0)
