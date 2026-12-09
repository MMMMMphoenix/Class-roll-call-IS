"""
Live Full-Stack E2E Smoke Probe:
Boots a real Uvicorn server (serving both FastAPI + built React SPA),
verifies HTML/SPA routes, REST API across all 3 roles, live dynamic QR check-in,
Excel/PDF downloads, and shuts down cleanly.
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
PYTHON_EXE = BACKEND_DIR / ".venv" / "Scripts" / "python.exe"
UVICORN_EXE = BACKEND_DIR / ".venv" / "Scripts" / "uvicorn.exe"
PORT = 18088
BASE = f"http://127.0.0.1:{PORT}"


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        db_url = f"sqlite:///{Path(tmp, 'live_smoke.sqlite3').as_posix()}"
        env = {**os.environ, "DATABASE_URL": db_url, "APP_ENV": "development"}

        # 1. Initialize DB + synthetic demo seed
        subprocess.run([str(PYTHON_EXE), "-m", "app.db.init_db"], cwd=BACKEND_DIR, env=env, check=True)

        # 2. Start live Uvicorn server
        proc = subprocess.Popen(
            [str(UVICORN_EXE), "app.main:app", "--host", "127.0.0.1", "--port", str(PORT), "--log-level", "warning"],
            cwd=BACKEND_DIR,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        try:
            # Wait for /api/v1/health
            ready = False
            for _ in range(30):
                try:
                    r = httpx.get(f"{BASE}/api/v1/health", timeout=1.0)
                    if r.status_code == 200:
                        ready = True
                        break
                except Exception:
                    time.sleep(0.25)
            assert ready, "Live Uvicorn server failed to become healthy"

            # 3. Verify built React SPA HTML routes
            for spa_path in ("/", "/login", "/attendance", "/data-center", "/m/checkin"):
                r = httpx.get(f"{BASE}{spa_path}", timeout=3.0)
                assert r.status_code == 200 and "智慧课堂考勤与教学管理系统" in r.text, f"SPA failed on {spa_path}"

            # 4. Login as teacher & student over real HTTP
            t_tok = httpx.post(f"{BASE}/api/v1/auth/login", json={"username": "T2021001", "password": "Teacher@2026"}).json()["access_token"]
            s_tok = httpx.post(f"{BASE}/api/v1/auth/login", json={"username": "2024010108", "password": "Student@2026"}).json()["access_token"]
            a_tok = httpx.post(f"{BASE}/api/v1/auth/login", json={"username": "admin", "password": "Admin@2026"}).json()["access_token"]

            ht = {"Authorization": f"Bearer {t_tok}"}
            hs = {"Authorization": f"Bearer {s_tok}"}
            ha = {"Authorization": f"Bearer {a_tok}"}

            # 5. Live QR -> Live Student Check-in against seeded live session ATT20260508-LIVE01
            qr = httpx.get(f"{BASE}/api/v1/attendance/sessions/ATT20260508-LIVE01/qr", headers=ht).json()
            assert qr["qr_image_base64"].startswith("data:image/png;base64,")

            ck = httpx.post(
                f"{BASE}/api/v1/attendance/checkin",
                json={
                    "session_code": "ATT20260508-LIVE01",
                    "time_slot": qr["time_slot"],
                    "sig": qr["sig"],
                    "passcode": qr["passcode"],
                    "device_fingerprint": "live-e2e-fp-08",
                },
                headers=hs,
            ).json()
            assert ck["success"] is True and ck["status"] == "present", f"Checkin failed: {ck}"

            # 6. Verify Analytics, PDF, Excel & Zero-SQL Template download over real HTTP
            ov = httpx.get(f"{BASE}/api/v1/reports/overview", headers=ht).json()
            assert ov["summary"]["total_sessions"] == 4
            pdf = httpx.get(f"{BASE}/api/v1/reports/export/pdf", headers=ht)
            assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF-")
            tpl = httpx.get(f"{BASE}/api/v1/data-center/templates/students", headers=ha)
            assert tpl.status_code == 200 and len(tpl.content) > 3000

            print("[PASS] Live Full-Stack E2E Smoke Probe PASSED (SPA + 3-role JWT + Live Dynamic QR Check-in + PDF + Excel Template)")
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()


if __name__ == "__main__":
    main()
