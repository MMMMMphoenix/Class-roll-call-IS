from __future__ import annotations

import datetime as dt
import hashlib
import hmac
import secrets
import time
from typing import Any

import bcrypt
import jwt

from app.core.config import get_settings


def hash_password(plain_password: str) -> str:
    salt = bcrypt.gensalt(rounds=10)
    return bcrypt.hashpw(plain_password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), password_hash.encode("utf-8"))
    except Exception:
        return False


def create_access_token(subject: str, role: str, user_id: int, expires_minutes: int | None = None) -> str:
    settings = get_settings()
    expire_min = expires_minutes or settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES
    now = dt.datetime.now(dt.timezone.utc)
    payload: dict[str, Any] = {
        "sub": subject,
        "uid": user_id,
        "role": role,
        "iat": int(now.timestamp()),
        "exp": int((now + dt.timedelta(minutes=expire_min)).timestamp()),
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> dict[str, Any]:
    settings = get_settings()
    return jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])


def generate_qr_secret() -> str:
    return secrets.token_hex(32)


def compute_qr_signature(qr_secret: str, session_code: str, time_slot: int) -> str:
    msg = f"{session_code}|{time_slot}".encode("utf-8")
    return hmac.new(qr_secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()[:16]


def build_dynamic_qr_payload(
    session_code: str,
    qr_secret: str,
    refresh_seconds: int = 15,
    now_ts: float | None = None,
) -> dict[str, Any]:
    ts = now_ts if now_ts is not None else time.time()
    slot = int(ts // refresh_seconds)
    sig = compute_qr_signature(qr_secret, session_code, slot)
    expires_in = refresh_seconds - (int(ts) % refresh_seconds)
    return {
        "session_code": session_code,
        "time_slot": slot,
        "sig": sig,
        "refresh_seconds": refresh_seconds,
        "expires_in_seconds": expires_in,
        "qr_path": f"/m/checkin?s={session_code}&t={slot}&sig={sig}",
    }


def verify_dynamic_qr_token(
    session_code: str,
    qr_secret: str,
    submitted_slot: int,
    submitted_sig: str,
    refresh_seconds: int = 15,
    allowed_drift_slots: int = 1,
    now_ts: float | None = None,
) -> bool:
    ts = now_ts if now_ts is not None else time.time()
    current_slot = int(ts // refresh_seconds)
    if submitted_slot > current_slot + 1 or submitted_slot < current_slot - allowed_drift_slots:
        return False
    expected = compute_qr_signature(qr_secret, session_code, submitted_slot)
    return hmac.compare_digest(expected, submitted_sig)
