"""
Phase 5 Full-Stack Backend API Integration & Concurrency Verification Suite.
"""
from __future__ import annotations

import concurrent.futures
import io
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook, load_workbook
from sqlalchemy import func, select
from sqlalchemy.orm import sessionmaker

ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.db.base import Base, build_engine, get_db  # noqa: E402
from app.db.seed import seed_demo_data  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models import AttendanceRecord, AttendanceSession  # noqa: E402


@pytest.fixture()
def api_env(tmp_path: Path):
    db_file = tmp_path / "phase5_api.sqlite3"
    engine = build_engine(f"sqlite:///{db_file.as_posix()}")
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    with SessionLocal() as db:
        seed_demo_data(db)

    app = create_app()

    def override_get_db():
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)
    yield client, SessionLocal
    engine.dispose()


def _login(client: TestClient, username: str, password: str) -> dict[str, str]:
    resp = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_auth_rbac_and_options(api_env):
    client, _ = api_env
    assert client.get("/api/v1/health").status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 401

    h_admin = _login(client, "admin", "Admin@2026")
    h_teacher = _login(client, "T2021001", "Teacher@2026")
    h_student = _login(client, "2024010101", "Student@2026")

    assert client.get("/api/v1/auth/me", headers=h_teacher).json()["teacher"]["teacher_no"] == "T2021001"
    assert client.get("/api/v1/auth/me", headers=h_student).json()["student"]["student_no"] == "2024010101"

    # RBAC: student cannot access recycle bin or create courses
    assert client.get("/api/v1/data-center/recycle-bin", headers=h_student).status_code == 403
    assert client.post("/api/v1/attendance/sessions", json={"teaching_class_id": 1}, headers=h_student).status_code == 403

    # Non-tech options endpoint returns rich Chinese dropdowns
    opts = client.get("/api/v1/academics/options", headers=h_admin).json()
    assert len(opts["departments"]) == 2
    assert len(opts["teaching_classes"]) == 3


def test_3d_schedule_conflict_detection(api_env):
    client, _ = api_env
    h_admin = _login(client, "admin", "Admin@2026")
    tcs = client.get("/api/v1/academics/teaching-classes", headers=h_admin).json()
    tc_db = next(t for t in tcs if "数据库系统原理" in t["display_name"])

    # 1. Classroom conflict: tc_ds occupies 信息楼-A301 on Mon period 1-2 weeks 1-16
    r_room = client.post(
        "/api/v1/academics/schedule-slots",
        json={
            "teaching_class_id": tc_db["id"],
            "weekday": 1,
            "start_period": 1,
            "end_period": 2,
            "start_week": 1,
            "end_week": 16,
            "week_parity": "all",
            "classroom": "信息楼-A301",
        },
        headers=h_admin,
    )
    assert r_room.status_code == 409
    assert "教室冲突" in r_room.json()["detail"]["message"]

    # 2. Teacher conflict: 陈致远 teaches both tc_ds and tc_db, so Mon 1-2 in a DIFFERENT room still conflicts!
    r_teacher = client.post(
        "/api/v1/academics/schedule-slots",
        json={
            "teaching_class_id": tc_db["id"],
            "weekday": 1,
            "start_period": 2,
            "end_period": 3,
            "start_week": 4,
            "end_week": 8,
            "week_parity": "all",
            "classroom": "信息楼-Z999",
        },
        headers=h_admin,
    )
    assert r_teacher.status_code == 409
    assert "教师时间冲突" in r_teacher.json()["detail"]["message"]

    # 3. Non-conflicting Friday afternoon slot succeeds
    r_ok = client.post(
        "/api/v1/academics/schedule-slots",
        json={
            "teaching_class_id": tc_db["id"],
            "weekday": 5,
            "start_period": 7,
            "end_period": 8,
            "start_week": 1,
            "end_week": 8,
            "week_parity": "odd",
            "classroom": "信息楼-B205",
        },
        headers=h_admin,
    )
    assert r_ok.status_code == 200


def test_dynamic_attendance_lifecycle_and_anti_proxy(api_env):
    client, _ = api_env
    h_teacher = _login(client, "T2021001", "Teacher@2026")
    h_stu1 = _login(client, "2024010101", "Student@2026")  # enrolled in tc_ds
    h_stu2 = _login(client, "2024010102", "Student@2026")  # enrolled in tc_ds
    h_outsider = _login(client, "2024020105", "Student@2026")  # IM2401, NOT enrolled in tc_ds

    tcs = client.get("/api/v1/academics/teaching-classes", headers=h_teacher).json()
    tc_ds = next(t for t in tcs if "数据结构" in t["display_name"])

    # Teacher starts dynamic QR session with passcode
    sess = client.post(
        "/api/v1/attendance/sessions",
        json={"teaching_class_id": tc_ds["id"], "duration_minutes": 10, "late_grace_minutes": 15, "passcode": "8866"},
        headers=h_teacher,
    ).json()
    scode = sess["session_code"]
    qr = client.get(f"/api/v1/attendance/sessions/{scode}/qr", headers=h_teacher).json()
    assert qr["qr_image_base64"].startswith("data:image/png;base64,")

    # 1. Wrong passcode rejected
    r_bad_pw = client.post(
        "/api/v1/attendance/checkin",
        json={"session_code": scode, "time_slot": qr["time_slot"], "sig": qr["sig"], "passcode": "0000"},
        headers=h_stu1,
    ).json()
    assert not r_bad_pw["success"] and r_bad_pw["reject_reason"] == "PASSCODE_MISMATCH"

    # 2. Forged signature rejected
    r_bad_sig = client.post(
        "/api/v1/attendance/checkin",
        json={"session_code": scode, "time_slot": qr["time_slot"], "sig": "deadbeefdeadbeef", "passcode": "8866"},
        headers=h_stu1,
    ).json()
    assert not r_bad_sig["success"] and r_bad_sig["reject_reason"] == "QR_EXPIRED_OR_INVALID"

    # 3. Non-enrolled student rejected
    r_out = client.post(
        "/api/v1/attendance/checkin",
        json={"session_code": scode, "time_slot": qr["time_slot"], "sig": qr["sig"], "passcode": "8866"},
        headers=h_outsider,
    ).json()
    assert not r_out["success"] and r_out["reject_reason"] == "NOT_ENROLLED"

    # 4. Valid check-in by stu1 succeeds
    r_ok1 = client.post(
        "/api/v1/attendance/checkin",
        json={"session_code": scode, "time_slot": qr["time_slot"], "sig": qr["sig"], "passcode": "8866", "device_fingerprint": "phone-shared-xyz"},
        headers=h_stu1,
    ).json()
    assert r_ok1["success"] and r_ok1["status"] == "present" and not r_ok1["risk_flagged"]

    # 5. Duplicate check-in by stu1 rejected
    r_dup = client.post(
        "/api/v1/attendance/checkin",
        json={"session_code": scode, "time_slot": qr["time_slot"], "sig": qr["sig"], "passcode": "8866", "device_fingerprint": "phone-shared-xyz"},
        headers=h_stu1,
    ).json()
    assert not r_dup["success"] and r_dup["reject_reason"] == "DUPLICATE_CHECKIN"

    # 6. Proxy-checkin detection: stu2 submits with IDENTICAL device_fingerprint -> risk_flagged=True!
    r_ok2 = client.post(
        "/api/v1/attendance/checkin",
        json={"session_code": scode, "time_slot": qr["time_slot"], "sig": qr["sig"], "passcode": "8866", "device_fingerprint": "phone-shared-xyz"},
        headers=h_stu2,
    ).json()
    assert r_ok2["success"] and r_ok2["risk_flagged"] is True

    # 7. Teacher closes session -> remaining 12 students auto-marked absent
    closed = client.post(f"/api/v1/attendance/sessions/{scode}/close", headers=h_teacher).json()
    assert closed["status"] == "closed"
    assert closed["auto_absent"] == 12


def test_concurrent_checkin_idempotency_stress(api_env):
    """Simulate simultaneous classroom check-in surge + duplicate race attacks."""
    client, SessionLocal = api_env
    h_teacher = _login(client, "T2021001", "Teacher@2026")
    tcs = client.get("/api/v1/academics/teaching-classes", headers=h_teacher).json()
    tc_ds = next(t for t in tcs if "数据结构" in t["display_name"])

    sess = client.post(
        "/api/v1/attendance/sessions",
        json={"teaching_class_id": tc_ds["id"], "duration_minutes": 10},
        headers=h_teacher,
    ).json()
    scode = sess["session_code"]
    qr = sess["qr"]

    # 10 distinct enrolled students + student #1 firing 5 concurrent duplicate requests = 14 parallel HTTP calls
    student_nos = [f"202401010{i}" for i in range(1, 9)] + ["2024010201", "2024010202"]
    tokens = {sno: _login(client, sno, "Student@2026") for sno in student_nos}

    tasks = [(sno, f"dev-{sno}") for sno in student_nos] + [("2024010101", "dev-dup")] * 4

    def _submit(item):
        sno, dev = item
        r = client.post(
            "/api/v1/attendance/checkin",
            json={"session_code": scode, "time_slot": qr["time_slot"], "sig": qr["sig"], "device_fingerprint": dev},
            headers=tokens[sno],
        )
        assert r.status_code == 200
        return r.json()

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        results = list(ex.map(_submit, tasks))

    successes = [r for r in results if r["success"]]
    assert len(successes) == 10  # Exactly 10 unique students succeeded, 4 duplicates cleanly rejected

    with SessionLocal() as db:
        s_obj = db.scalar(select(AttendanceSession).where(AttendanceSession.session_code == scode))
        rec_cnt = db.scalar(select(func.count(AttendanceRecord.id)).where(AttendanceRecord.session_id == s_obj.id))
        assert rec_cnt == 10


def test_appeals_analytics_excel_pdf_and_datacenter_api(api_env):
    client, _ = api_env
    h_admin = _login(client, "admin", "Admin@2026")
    h_teacher = _login(client, "T2021001", "Teacher@2026")

    # 1. Approve seeded pending makeup appeal -> atomically flips attendance_record to present
    appeals = client.get("/api/v1/appeals?status=pending", headers=h_teacher).json()
    makeup = next(a for a in appeals if a["appeal_type"] == "makeup_checkin")
    rev = client.post(
        f"/api/v1/appeals/{makeup['id']}/review",
        json={"decision": "approved", "review_comment": "已核验校医院病假条，同意补登"},
        headers=h_teacher,
    )
    assert rev.status_code == 200
    assert rev.json()["synced_record_status"] == "present"

    # 2. Analytics overview returns both warnings AND session trends (fixing legacy Fig 25 bug)
    ov = client.get("/api/v1/reports/overview", headers=h_teacher).json()
    assert ov["summary"]["total_sessions"] >= 4
    assert len(ov["session_trends"]) >= 4
    assert ov["summary"]["warning_count"] >= 1

    # 3. Export Excel & Chinese PDF reports
    r_xlsx = client.get("/api/v1/reports/export/excel", headers=h_teacher)
    assert r_xlsx.status_code == 200
    wb = load_workbook(io.BytesIO(r_xlsx.content))
    assert wb.sheetnames == ["学生出勤汇总表", "课堂点名场次汇总", "异常出勤预警名单"]

    r_pdf = client.get("/api/v1/reports/export/pdf", headers=h_teacher)
    assert r_pdf.status_code == 200
    assert r_pdf.content.startswith(b"%PDF-") and len(r_pdf.content) > 1500

    # 4. Data Center REST API: template download + preview/commit + JSON backup + audit logs
    r_tpl = client.get("/api/v1/data-center/templates/courses", headers=h_admin)
    assert r_tpl.status_code == 200

    wb_up = Workbook()
    ws = wb_up.active
    ws.append(["课程主编码*", "课程名称*", "开课院系*", "课程性质*", "学分*", "总学时*", "简介"])
    ws.append(["CS01-X099", "云计算与容器技术", "计算机科学与技术学院", "选修", 2.0, 32, "Docker与云原生"])
    buf = io.BytesIO()
    wb_up.save(buf)

    r_prev = client.post(
        "/api/v1/data-center/import/courses/preview",
        files={"file": ("courses.xlsx", buf.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        headers=h_admin,
    )
    assert r_prev.status_code == 200 and r_prev.json()["valid_count"] == 1

    r_commit = client.post(
        "/api/v1/data-center/import/courses/commit",
        files={"file": ("courses.xlsx", buf.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        headers=h_admin,
    )
    assert r_commit.status_code == 200 and r_commit.json()["inserted"] == 1

    r_bak = client.get("/api/v1/data-center/backup/json", headers=h_admin)
    assert r_bak.status_code == 200 and b"password_hash" not in r_bak.content

    logs = client.get("/api/v1/data-center/audit-logs", headers=h_admin).json()
    assert len(logs) >= 3
