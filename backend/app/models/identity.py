from __future__ import annotations

import datetime as dt

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    SmallInteger,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, FK_TYPE, PK_TYPE


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        Index("idx_users_role_active", "role", "is_active"),
        CheckConstraint("role IN ('admin', 'teacher', 'student')", name="chk_users_role"),
        {"comment": "统一用户账号与认证表"},
    )

    id: Mapped[int] = mapped_column(PK_TYPE, primary_key=True, autoincrement=True, comment="物理代理主键")
    username: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, comment="登录账号")
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False, comment="bcrypt 加盐密码哈希")
    role: Mapped[str] = mapped_column(String(16), nullable=False, comment="系统角色：admin / teacher / student")
    display_name: Mapped[str] = mapped_column(String(64), nullable=False, comment="界面展示姓名")
    email: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="电子邮箱")
    phone: Mapped[str | None] = mapped_column(String(24), nullable=True, comment="联系电话")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, comment="是否启用")
    last_login_at: Mapped[dt.datetime | None] = mapped_column(DateTime, nullable=True, comment="最后登录时间")
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, nullable=False, server_default=func.now(), comment="创建时间")
    updated_at: Mapped[dt.datetime] = mapped_column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now(), comment="更新时间")
    deleted_at: Mapped[dt.datetime | None] = mapped_column(DateTime, nullable=True, comment="软删除时间戳")

    teacher_profile: Mapped["Teacher | None"] = relationship(back_populates="user", uselist=False)
    student_profile: Mapped["Student | None"] = relationship(back_populates="user", uselist=False)


class Department(Base):
    __tablename__ = "departments"
    __table_args__ = ({"comment": "高校院系组织表"},)

    id: Mapped[int] = mapped_column(PK_TYPE, primary_key=True, autoincrement=True, comment="物理代理主键")
    dept_code: Mapped[str] = mapped_column(String(16), unique=True, nullable=False, comment="院系编码（CD02）")
    dept_name: Mapped[str] = mapped_column(String(64), nullable=False, comment="院系名称")
    description: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="院系简介")
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, nullable=False, server_default=func.now(), comment="创建时间")
    updated_at: Mapped[dt.datetime] = mapped_column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now(), comment="更新时间")
    deleted_at: Mapped[dt.datetime | None] = mapped_column(DateTime, nullable=True, comment="软删除时间戳")

    admin_classes: Mapped[list["AdminClass"]] = relationship(back_populates="department")
    teachers: Mapped[list["Teacher"]] = relationship(back_populates="department")
    students: Mapped[list["Student"]] = relationship(back_populates="department")


class AdminClass(Base):
    __tablename__ = "admin_classes"
    __table_args__ = (
        Index("idx_admin_classes_dept_grade", "department_id", "grade_year"),
        {"comment": "行政班基础表"},
    )

    id: Mapped[int] = mapped_column(PK_TYPE, primary_key=True, autoincrement=True, comment="物理代理主键")
    class_code: Mapped[str] = mapped_column(String(24), unique=True, nullable=False, comment="行政班编码（CD03）")
    class_name: Mapped[str] = mapped_column(String(64), nullable=False, comment="行政班名称")
    department_id: Mapped[int] = mapped_column(FK_TYPE, ForeignKey("departments.id", onupdate="CASCADE", ondelete="RESTRICT"), nullable=False, comment="所属院系ID")
    grade_year: Mapped[int] = mapped_column(SmallInteger, nullable=False, comment="入学年级")
    major_name: Mapped[str] = mapped_column(String(64), nullable=False, comment="专业名称")
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, nullable=False, server_default=func.now(), comment="创建时间")
    updated_at: Mapped[dt.datetime] = mapped_column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now(), comment="更新时间")
    deleted_at: Mapped[dt.datetime | None] = mapped_column(DateTime, nullable=True, comment="软删除时间戳")

    department: Mapped["Department"] = relationship(back_populates="admin_classes")
    students: Mapped[list["Student"]] = relationship(back_populates="admin_class")


class Teacher(Base):
    __tablename__ = "teachers"
    __table_args__ = (
        Index("idx_teachers_dept", "department_id"),
        {"comment": "教师档案表"},
    )

    id: Mapped[int] = mapped_column(PK_TYPE, primary_key=True, autoincrement=True, comment="物理代理主键")
    user_id: Mapped[int] = mapped_column(FK_TYPE, ForeignKey("users.id", onupdate="CASCADE", ondelete="RESTRICT"), unique=True, nullable=False, comment="关联统一账号ID")
    teacher_no: Mapped[str] = mapped_column(String(16), unique=True, nullable=False, comment="教师工号（CD06）")
    teacher_name: Mapped[str] = mapped_column(String(64), nullable=False, comment="教师姓名")
    department_id: Mapped[int] = mapped_column(FK_TYPE, ForeignKey("departments.id", onupdate="CASCADE", ondelete="RESTRICT"), nullable=False, comment="所属院系ID")
    title: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="职称")
    gender: Mapped[str | None] = mapped_column(String(8), nullable=True, comment="性别")
    office_location: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="办公地点")
    bio: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="教师简介与研究方向")
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, nullable=False, server_default=func.now(), comment="创建时间")
    updated_at: Mapped[dt.datetime] = mapped_column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now(), comment="更新时间")
    deleted_at: Mapped[dt.datetime | None] = mapped_column(DateTime, nullable=True, comment="软删除时间戳")

    user: Mapped["User"] = relationship(back_populates="teacher_profile")
    department: Mapped["Department"] = relationship(back_populates="teachers")


class Student(Base):
    __tablename__ = "students"
    __table_args__ = (
        Index("idx_students_class", "admin_class_id"),
        Index("idx_students_dept_status", "department_id", "academic_status"),
        CheckConstraint("academic_status IN ('enrolled', 'suspended', 'graduated', 'withdrawn')", name="chk_students_status"),
        {"comment": "学生档案表"},
    )

    id: Mapped[int] = mapped_column(PK_TYPE, primary_key=True, autoincrement=True, comment="物理代理主键")
    user_id: Mapped[int] = mapped_column(FK_TYPE, ForeignKey("users.id", onupdate="CASCADE", ondelete="RESTRICT"), unique=True, nullable=False, comment="关联统一账号ID")
    student_no: Mapped[str] = mapped_column(String(16), unique=True, nullable=False, comment="学生学号（CD07）")
    student_name: Mapped[str] = mapped_column(String(64), nullable=False, comment="学生姓名")
    department_id: Mapped[int] = mapped_column(FK_TYPE, ForeignKey("departments.id", onupdate="CASCADE", ondelete="RESTRICT"), nullable=False, comment="所属院系ID")
    admin_class_id: Mapped[int] = mapped_column(FK_TYPE, ForeignKey("admin_classes.id", onupdate="CASCADE", ondelete="RESTRICT"), nullable=False, comment="所属行政班ID")
    gender: Mapped[str | None] = mapped_column(String(8), nullable=True, comment="性别")
    enrollment_year: Mapped[int] = mapped_column(SmallInteger, nullable=False, comment="入学年份")
    academic_status: Mapped[str] = mapped_column(String(20), nullable=False, default="enrolled", comment="学籍状态")
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, nullable=False, server_default=func.now(), comment="创建时间")
    updated_at: Mapped[dt.datetime] = mapped_column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now(), comment="更新时间")
    deleted_at: Mapped[dt.datetime | None] = mapped_column(DateTime, nullable=True, comment="软删除时间戳")

    user: Mapped["User"] = relationship(back_populates="student_profile")
    department: Mapped["Department"] = relationship(back_populates="students")
    admin_class: Mapped["AdminClass"] = relationship(back_populates="students")
