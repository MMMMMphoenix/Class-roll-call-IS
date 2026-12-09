from __future__ import annotations

import datetime as dt

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, get_current_user, get_student_for_user, get_teacher_for_user
from app.core.config import get_settings
from app.core.security import create_access_token, hash_password, verify_password
from app.db.base import get_db
from app.models import AdminClass, Department, User
from app.services.audit import write_audit_log

router = APIRouter(prefix="/auth", tags=["身份认证与权限"])


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=2, max_length=64, description="账号/工号/学号")
    password: str = Field(..., min_length=4, max_length=128, description="登录密码")


class ChangePasswordRequest(BaseModel):
    old_password: str = Field(..., min_length=4)
    new_password: str = Field(..., min_length=6, max_length=64)


def _build_user_profile(db: Session, user: User) -> dict:
    profile: dict = {
        "id": user.id,
        "username": user.username,
        "role": user.role,
        "display_name": user.display_name,
        "email": user.email,
        "phone": user.phone,
        "last_login_at": user.last_login_at.isoformat() if user.last_login_at else None,
    }
    if user.role == "teacher":
        t = get_teacher_for_user(db, user)
        if t:
            dept = db.get(Department, t.department_id)
            profile["teacher"] = {
                "id": t.id,
                "teacher_no": t.teacher_no,
                "title": t.title,
                "department_name": dept.dept_name if dept else "",
                "office_location": t.office_location,
                "bio": t.bio,
            }
    elif user.role == "student":
        s = get_student_for_user(db, user)
        if s:
            dept = db.get(Department, s.department_id)
            acl = db.get(AdminClass, s.admin_class_id)
            profile["student"] = {
                "id": s.id,
                "student_no": s.student_no,
                "department_name": dept.dept_name if dept else "",
                "admin_class_name": acl.class_name if acl else "",
                "enrollment_year": s.enrollment_year,
                "academic_status": s.academic_status,
            }
    return profile


@router.post("/login")
def login(req: LoginRequest, request: Request, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.username == req.username.strip(), User.deleted_at.is_(None)))
    if user is None or not verify_password(req.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="账号或密码错误，请检查后重试")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="该账号已被停用，请联系教务管理员")

    user.last_login_at = dt.datetime.now()
    write_audit_log(
        db,
        module="auth",
        action="login",
        target_table="users",
        target_id=user.id,
        summary=f"{user.display_name}（{user.role}）登录系统",
        operator_id=user.id,
        operator_role=user.role,
        client_ip=get_client_ip(request),
    )
    db.commit()

    token = create_access_token(subject=user.username, role=user.role, user_id=user.id)
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": _build_user_profile(db, user),
    }


@router.get("/me")
def get_me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _build_user_profile(db, current_user)


@router.post("/change-password")
def change_password(
    req: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(req.old_password, current_user.password_hash):
        raise HTTPException(status_code=400, detail="原密码不正确")
    current_user.password_hash = hash_password(req.new_password)
    write_audit_log(
        db,
        module="auth",
        action="change_password",
        target_table="users",
        target_id=current_user.id,
        summary=f"{current_user.display_name} 修改了个人登录密码",
        operator_id=current_user.id,
        operator_role=current_user.role,
    )
    db.commit()
    return {"message": "密码修改成功"}


@router.get("/demo-accounts")
def demo_accounts():
    """Return synthetic demo credentials when running in non-production mode for frictionless UX."""
    if get_settings().APP_ENV == "production":
        return {"enabled": False, "accounts": []}
    return {
        "enabled": True,
        "accounts": [
            {"role": "admin", "label": "教务管理员（全校管理与数据中心）", "username": "admin", "password": "Admin@2026"},
            {"role": "teacher", "label": "任课教师（陈致远 · 点名大屏与统计）", "username": "T2021001", "password": "Teacher@2026"},
            {"role": "student", "label": "在校学生（林晨 · 扫码签到与请假）", "username": "2024010101", "password": "Student@2026"},
        ],
    }
