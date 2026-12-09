from __future__ import annotations

import datetime as dt
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    JSON,
    Numeric,
    SmallInteger,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, FK_TYPE, PK_TYPE


class AttendanceSession(Base):
    __tablename__ = "attendance_sessions"
    __table_args__ = (
        Index("idx_sessions_class_date", "teaching_class_id", "session_date"),
        Index("idx_sessions_teacher_status", "teacher_id", "status"),
        CheckConstraint("status IN ('open', 'closed', 'cancelled')", name="chk_sessions_status"),
        CheckConstraint("started_at < checkin_deadline_at AND checkin_deadline_at <= late_deadline_at", name="chk_sessions_times"),
        {"comment": "课堂点名会话主表（支持动态防代签二维码策略）"},
    )

    id: Mapped[int] = mapped_column(PK_TYPE, primary_key=True, autoincrement=True, comment="物理代理主键")
    session_code: Mapped[str] = mapped_column(String(24), unique=True, nullable=False, comment="点名会话编码（CD08）")
    teaching_class_id: Mapped[int] = mapped_column(FK_TYPE, ForeignKey("teaching_classes.id", onupdate="CASCADE", ondelete="RESTRICT"), nullable=False, comment="关联教学班ID")
    schedule_slot_id: Mapped[int | None] = mapped_column(FK_TYPE, ForeignKey("schedule_slots.id", onupdate="CASCADE", ondelete="SET NULL"), nullable=True, comment="关联排课槽ID")
    teacher_id: Mapped[int] = mapped_column(FK_TYPE, ForeignKey("teachers.id", onupdate="CASCADE", ondelete="RESTRICT"), nullable=False, comment="发起点名教师ID")
    session_date: Mapped[dt.date] = mapped_column(Date, nullable=False, comment="考勤日期")
    session_title: Mapped[str] = mapped_column(String(120), nullable=False, comment="点名场次标题")
    qr_secret: Mapped[str] = mapped_column(String(64), nullable=False, comment="HMAC-SHA256 动态二维码独立随机密钥")
    qr_refresh_seconds: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=15, comment="动态二维码刷新周期（秒）")
    passcode: Mapped[str | None] = mapped_column(String(8), nullable=True, comment="可选4~6位课堂随机口令")
    geofence_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, comment="是否启用地理围栏校验")
    geofence_lat: Mapped[Decimal | None] = mapped_column(Numeric(10, 7), nullable=True, comment="教室参考纬度")
    geofence_lng: Mapped[Decimal | None] = mapped_column(Numeric(10, 7), nullable=True, comment="教室参考经度")
    geofence_radius_m: Mapped[int | None] = mapped_column(SmallInteger, nullable=True, default=150, comment="允许签到半径（米）")
    started_at: Mapped[dt.datetime] = mapped_column(DateTime, nullable=False, comment="点名开始时间")
    checkin_deadline_at: Mapped[dt.datetime] = mapped_column(DateTime, nullable=False, comment="正常签到截止时间")
    late_deadline_at: Mapped[dt.datetime] = mapped_column(DateTime, nullable=False, comment="迟到签到截止时间")
    ended_at: Mapped[dt.datetime | None] = mapped_column(DateTime, nullable=True, comment="实际结束收口时间")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="open", comment="会话状态")
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, nullable=False, server_default=func.now(), comment="创建时间")
    updated_at: Mapped[dt.datetime] = mapped_column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now(), comment="更新时间")

    attempts: Mapped[list["CheckinAttempt"]] = relationship(back_populates="session", cascade="all, delete-orphan")
    records: Mapped[list["AttendanceRecord"]] = relationship(back_populates="session", cascade="all, delete-orphan")


class CheckinAttempt(Base):
    __tablename__ = "checkin_attempts"
    __table_args__ = (
        Index("idx_attempts_session_time", "session_id", "attempted_at"),
        Index("idx_attempts_session_device", "session_id", "device_fingerprint"),
        Index("idx_attempts_student", "student_id"),
        CheckConstraint("result_status IN ('accepted', 'rejected')", name="chk_attempts_result"),
        {"comment": "学生扫码签到原始请求流水与防代签风控日志表"},
    )

    id: Mapped[int] = mapped_column(PK_TYPE, primary_key=True, autoincrement=True, comment="物理代理主键")
    session_id: Mapped[int] = mapped_column(FK_TYPE, ForeignKey("attendance_sessions.id", onupdate="CASCADE", ondelete="CASCADE"), nullable=False, comment="点名会话ID")
    student_id: Mapped[int | None] = mapped_column(FK_TYPE, ForeignKey("students.id", onupdate="CASCADE", ondelete="SET NULL"), nullable=True, comment="关联学生ID")
    submitted_student_no: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="请求携带学号")
    qr_time_slot: Mapped[int | None] = mapped_column(BigInteger, nullable=True, comment="扫码解析的动态二维码时间槽")
    result_status: Mapped[str] = mapped_column(String(16), nullable=False, comment="校验结果")
    reject_reason: Mapped[str] = mapped_column(String(40), nullable=False, default="NONE", comment="拒绝原因标准枚举")
    device_fingerprint: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="客户端设备指纹哈希")
    client_ip: Mapped[str | None] = mapped_column(String(45), nullable=True, comment="客户端IP")
    client_lat: Mapped[Decimal | None] = mapped_column(Numeric(10, 7), nullable=True, comment="客户端上报纬度")
    client_lng: Mapped[Decimal | None] = mapped_column(Numeric(10, 7), nullable=True, comment="客户端上报经度")
    user_agent: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="移动端浏览器UA")
    attempted_at: Mapped[dt.datetime] = mapped_column(DateTime, nullable=False, server_default=func.now(), comment="服务器接收时间")

    session: Mapped["AttendanceSession"] = relationship(back_populates="attempts")


class AttendanceRecord(Base):
    __tablename__ = "attendance_records"
    __table_args__ = (
        UniqueConstraint("session_id", "student_id", name="uk_records_session_student"),
        Index("idx_records_student_status", "student_id", "status"),
        Index("idx_records_session_status", "session_id", "status"),
        CheckConstraint("status IN ('present', 'late', 'excused_leave', 'absent', 'early_leave')", name="chk_records_status"),
        CheckConstraint("source IN ('qr_scan', 'manual_teacher', 'appeal_approved', 'auto_close')", name="chk_records_source"),
        {"comment": "课堂正式考勤结果表（单会话单学生唯一）"},
    )

    id: Mapped[int] = mapped_column(PK_TYPE, primary_key=True, autoincrement=True, comment="物理代理主键")
    session_id: Mapped[int] = mapped_column(FK_TYPE, ForeignKey("attendance_sessions.id", onupdate="CASCADE", ondelete="CASCADE"), nullable=False, comment="点名会话ID")
    student_id: Mapped[int] = mapped_column(FK_TYPE, ForeignKey("students.id", onupdate="CASCADE", ondelete="RESTRICT"), nullable=False, comment="学生ID")
    status: Mapped[str] = mapped_column(String(20), nullable=False, comment="正式考勤状态")
    checkin_time: Mapped[dt.datetime | None] = mapped_column(DateTime, nullable=True, comment="有效签到时间")
    source: Mapped[str] = mapped_column(String(24), nullable=False, default="qr_scan", comment="记录来源")
    risk_flagged: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, comment="是否触发防代签风控关注标记")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="教师修改理由或风控备注")
    modified_by: Mapped[int | None] = mapped_column(FK_TYPE, ForeignKey("users.id", onupdate="CASCADE", ondelete="SET NULL"), nullable=True, comment="最后人工修改人用户ID")
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, nullable=False, server_default=func.now(), comment="创建时间")
    updated_at: Mapped[dt.datetime] = mapped_column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now(), comment="更新时间")

    session: Mapped["AttendanceSession"] = relationship(back_populates="records")


class LeaveAppeal(Base):
    __tablename__ = "leave_appeals"
    __table_args__ = (
        Index("idx_appeals_class_status", "teaching_class_id", "status"),
        Index("idx_appeals_student", "student_id", "status"),
        CheckConstraint("appeal_type IN ('leave', 'makeup_checkin')", name="chk_appeals_type"),
        CheckConstraint("status IN ('pending', 'approved', 'rejected', 'withdrawn')", name="chk_appeals_status"),
        {"comment": "学生请假与补签申诉审批表"},
    )

    id: Mapped[int] = mapped_column(PK_TYPE, primary_key=True, autoincrement=True, comment="物理代理主键")
    teaching_class_id: Mapped[int] = mapped_column(FK_TYPE, ForeignKey("teaching_classes.id", onupdate="CASCADE", ondelete="CASCADE"), nullable=False, comment="所属教学班ID")
    session_id: Mapped[int | None] = mapped_column(FK_TYPE, ForeignKey("attendance_sessions.id", onupdate="CASCADE", ondelete="SET NULL"), nullable=True, comment="关联点名会话ID")
    student_id: Mapped[int] = mapped_column(FK_TYPE, ForeignKey("students.id", onupdate="CASCADE", ondelete="RESTRICT"), nullable=False, comment="申请学生ID")
    appeal_type: Mapped[str] = mapped_column(String(24), nullable=False, comment="申诉类型")
    target_date: Mapped[dt.date] = mapped_column(Date, nullable=False, comment="请假或补签对应上课日期")
    reason: Mapped[str] = mapped_column(String(500), nullable=False, comment="请假/补签原因说明")
    attachment_url: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="证明材料附件路径")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending", comment="审批状态")
    reviewer_id: Mapped[int | None] = mapped_column(FK_TYPE, ForeignKey("users.id", onupdate="CASCADE", ondelete="SET NULL"), nullable=True, comment="审批人用户ID")
    review_comment: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="审批意见")
    reviewed_at: Mapped[dt.datetime | None] = mapped_column(DateTime, nullable=True, comment="审批时间")
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, nullable=False, server_default=func.now(), comment="提交时间")
    updated_at: Mapped[dt.datetime] = mapped_column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now(), comment="更新时间")


class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("idx_audit_module_time", "module", "created_at"),
        Index("idx_audit_operator", "operator_id", "created_at"),
        Index("idx_audit_target", "target_table", "target_id"),
        {"comment": "全站关键操作审计日志表"},
    )

    id: Mapped[int] = mapped_column(PK_TYPE, primary_key=True, autoincrement=True, comment="物理代理主键")
    operator_id: Mapped[int | None] = mapped_column(FK_TYPE, ForeignKey("users.id", onupdate="CASCADE", ondelete="SET NULL"), nullable=True, comment="操作人用户ID")
    operator_role: Mapped[str | None] = mapped_column(String(16), nullable=True, comment="操作时角色快照")
    module: Mapped[str] = mapped_column(String(40), nullable=False, comment="所属模块")
    action: Mapped[str] = mapped_column(String(40), nullable=False, comment="操作动作")
    target_table: Mapped[str] = mapped_column(String(64), nullable=False, comment="目标表名")
    target_id: Mapped[int | None] = mapped_column(FK_TYPE, nullable=True, comment="目标记录ID")
    summary: Mapped[str] = mapped_column(String(255), nullable=False, comment="通俗中文操作摘要")
    before_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True, comment="变更前关键字段快照")
    after_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True, comment="变更后关键字段快照")
    client_ip: Mapped[str | None] = mapped_column(String(45), nullable=True, comment="操作来源IP")
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, nullable=False, server_default=func.now(), comment="操作时间")
