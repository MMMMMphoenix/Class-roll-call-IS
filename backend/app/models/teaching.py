from __future__ import annotations

import datetime as dt
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    SmallInteger,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, FK_TYPE, PK_TYPE


class Term(Base):
    __tablename__ = "terms"
    __table_args__ = (
        Index("idx_terms_status", "status"),
        CheckConstraint("end_date > start_date", name="chk_terms_dates"),
        CheckConstraint("status IN ('planned', 'active', 'archived')", name="chk_terms_status"),
        {"comment": "学期基础信息表"},
    )

    id: Mapped[int] = mapped_column(PK_TYPE, primary_key=True, autoincrement=True, comment="物理代理主键")
    term_code: Mapped[str] = mapped_column(String(16), unique=True, nullable=False, comment="学期编码（CD01）")
    term_name: Mapped[str] = mapped_column(String(64), nullable=False, comment="学期中文名称")
    start_date: Mapped[dt.date] = mapped_column(Date, nullable=False, comment="开学日期")
    end_date: Mapped[dt.date] = mapped_column(Date, nullable=False, comment="结课日期")
    total_weeks: Mapped[int] = mapped_column(SmallInteger, nullable=False, comment="学期总教学周数")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="planned", comment="学期状态")
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, nullable=False, server_default=func.now(), comment="创建时间")
    updated_at: Mapped[dt.datetime] = mapped_column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now(), comment="更新时间")
    deleted_at: Mapped[dt.datetime | None] = mapped_column(DateTime, nullable=True, comment="软删除时间戳")

    calendar_overrides: Mapped[list["TermCalendarOverride"]] = relationship(back_populates="term", cascade="all, delete-orphan")
    teaching_classes: Mapped[list["TeachingClass"]] = relationship(back_populates="term")


class TermCalendarOverride(Base):
    __tablename__ = "term_calendar_overrides"
    __table_args__ = (
        UniqueConstraint("term_id", "calendar_date", name="uk_term_cal_date"),
        CheckConstraint("day_type IN ('holiday', 'makeup_workday', 'exam_day')", name="chk_term_cal_type"),
        CheckConstraint("follow_weekday IS NULL OR (follow_weekday BETWEEN 1 AND 7)", name="chk_term_cal_follow"),
        {"comment": "学期校历节假日与调休覆盖表"},
    )

    id: Mapped[int] = mapped_column(PK_TYPE, primary_key=True, autoincrement=True, comment="物理代理主键")
    term_id: Mapped[int] = mapped_column(FK_TYPE, ForeignKey("terms.id", onupdate="CASCADE", ondelete="CASCADE"), nullable=False, comment="所属学期ID")
    calendar_date: Mapped[dt.date] = mapped_column(Date, nullable=False, comment="具体日期")
    day_type: Mapped[str] = mapped_column(String(24), nullable=False, comment="日类型")
    follow_weekday: Mapped[int | None] = mapped_column(SmallInteger, nullable=True, comment="调休补上星期几课表（1-7）")
    label: Mapped[str] = mapped_column(String(64), nullable=False, comment="标注名称")
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, nullable=False, server_default=func.now(), comment="创建时间")
    updated_at: Mapped[dt.datetime] = mapped_column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now(), comment="更新时间")

    term: Mapped["Term"] = relationship(back_populates="calendar_overrides")


class Course(Base):
    __tablename__ = "courses"
    __table_args__ = (
        Index("idx_courses_dept", "department_id"),
        CheckConstraint("course_type IN ('required', 'elective', 'practice')", name="chk_courses_type"),
        CheckConstraint("credits > 0", name="chk_courses_credits"),
        {"comment": "课程主数据表（跨学期复用）"},
    )

    id: Mapped[int] = mapped_column(PK_TYPE, primary_key=True, autoincrement=True, comment="物理代理主键")
    course_code: Mapped[str] = mapped_column(String(24), unique=True, nullable=False, comment="课程主编码（CD04）")
    course_name: Mapped[str] = mapped_column(String(100), nullable=False, comment="课程名称")
    department_id: Mapped[int] = mapped_column(FK_TYPE, ForeignKey("departments.id", onupdate="CASCADE", ondelete="RESTRICT"), nullable=False, comment="开课院系ID")
    course_type: Mapped[str] = mapped_column(String(16), nullable=False, default="required", comment="课程性质")
    credits: Mapped[Decimal] = mapped_column(Numeric(3, 1), nullable=False, default=Decimal("2.0"), comment="学分")
    total_hours: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=32, comment="总学时")
    description: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="课程大纲简介")
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, nullable=False, server_default=func.now(), comment="创建时间")
    updated_at: Mapped[dt.datetime] = mapped_column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now(), comment="更新时间")
    deleted_at: Mapped[dt.datetime | None] = mapped_column(DateTime, nullable=True, comment="软删除时间戳")

    teaching_classes: Mapped[list["TeachingClass"]] = relationship(back_populates="course")


class TeachingClass(Base):
    __tablename__ = "teaching_classes"
    __table_args__ = (
        Index("idx_tc_term_course", "term_id", "course_id"),
        CheckConstraint("warning_threshold >= 0 AND warning_threshold <= 100", name="chk_tc_threshold"),
        CheckConstraint("status IN ('active', 'closed')", name="chk_tc_status"),
        {"comment": "教学班表（支持合班授课与跨专业选修）"},
    )

    id: Mapped[int] = mapped_column(PK_TYPE, primary_key=True, autoincrement=True, comment="物理代理主键")
    class_instance_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, comment="教学班编码（CD05）")
    term_id: Mapped[int] = mapped_column(FK_TYPE, ForeignKey("terms.id", onupdate="CASCADE", ondelete="RESTRICT"), nullable=False, comment="开课学期ID")
    course_id: Mapped[int] = mapped_column(FK_TYPE, ForeignKey("courses.id", onupdate="CASCADE", ondelete="RESTRICT"), nullable=False, comment="关联课程主数据ID")
    display_name: Mapped[str] = mapped_column(String(120), nullable=False, comment="教学班展示名")
    capacity: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=60, comment="选课容量上限")
    warning_threshold: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False, default=Decimal("80.00"), comment="低出勤率预警阈值")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active", comment="教学班状态")
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, nullable=False, server_default=func.now(), comment="创建时间")
    updated_at: Mapped[dt.datetime] = mapped_column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now(), comment="更新时间")
    deleted_at: Mapped[dt.datetime | None] = mapped_column(DateTime, nullable=True, comment="软删除时间戳")

    term: Mapped["Term"] = relationship(back_populates="teaching_classes")
    course: Mapped["Course"] = relationship(back_populates="teaching_classes")
    teacher_links: Mapped[list["TeachingClassTeacher"]] = relationship(back_populates="teaching_class", cascade="all, delete-orphan")
    enrollments: Mapped[list["Enrollment"]] = relationship(back_populates="teaching_class", cascade="all, delete-orphan")
    schedule_slots: Mapped[list["ScheduleSlot"]] = relationship(back_populates="teaching_class", cascade="all, delete-orphan")


class TeachingClassTeacher(Base):
    __tablename__ = "teaching_class_teachers"
    __table_args__ = (
        UniqueConstraint("teaching_class_id", "teacher_id", name="uk_tct_class_teacher"),
        Index("idx_tct_teacher", "teacher_id"),
        CheckConstraint("teacher_role IN ('primary', 'lab', 'assistant')", name="chk_tct_role"),
        {"comment": "教学班与授课教师多对多关联表"},
    )

    id: Mapped[int] = mapped_column(PK_TYPE, primary_key=True, autoincrement=True, comment="物理代理主键")
    teaching_class_id: Mapped[int] = mapped_column(FK_TYPE, ForeignKey("teaching_classes.id", onupdate="CASCADE", ondelete="CASCADE"), nullable=False, comment="教学班ID")
    teacher_id: Mapped[int] = mapped_column(FK_TYPE, ForeignKey("teachers.id", onupdate="CASCADE", ondelete="RESTRICT"), nullable=False, comment="授课教师ID")
    teacher_role: Mapped[str] = mapped_column(String(16), nullable=False, default="primary", comment="授课角色")
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, nullable=False, server_default=func.now(), comment="创建时间")

    teaching_class: Mapped["TeachingClass"] = relationship(back_populates="teacher_links")


class Enrollment(Base):
    __tablename__ = "enrollments"
    __table_args__ = (
        UniqueConstraint("teaching_class_id", "student_id", name="uk_enroll_class_student"),
        Index("idx_enroll_student_status", "student_id", "enroll_status"),
        CheckConstraint("enroll_status IN ('active', 'dropped', 'audit')", name="chk_enroll_status"),
        {"comment": "教学班学生选课名单多对多关联表"},
    )

    id: Mapped[int] = mapped_column(PK_TYPE, primary_key=True, autoincrement=True, comment="物理代理主键")
    teaching_class_id: Mapped[int] = mapped_column(FK_TYPE, ForeignKey("teaching_classes.id", onupdate="CASCADE", ondelete="CASCADE"), nullable=False, comment="教学班ID")
    student_id: Mapped[int] = mapped_column(FK_TYPE, ForeignKey("students.id", onupdate="CASCADE", ondelete="RESTRICT"), nullable=False, comment="学生ID")
    enroll_status: Mapped[str] = mapped_column(String(16), nullable=False, default="active", comment="选课状态")
    enrolled_at: Mapped[dt.datetime] = mapped_column(DateTime, nullable=False, server_default=func.now(), comment="选课入班时间")
    updated_at: Mapped[dt.datetime] = mapped_column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now(), comment="更新时间")

    teaching_class: Mapped["TeachingClass"] = relationship(back_populates="enrollments")


class ScheduleSlot(Base):
    __tablename__ = "schedule_slots"
    __table_args__ = (
        Index("idx_slots_class", "teaching_class_id"),
        Index("idx_slots_room_time", "classroom", "weekday", "start_period", "end_period"),
        CheckConstraint("weekday BETWEEN 1 AND 7", name="chk_slots_weekday"),
        CheckConstraint("start_period >= 1 AND end_period <= 14 AND start_period <= end_period", name="chk_slots_periods"),
        CheckConstraint("start_week >= 1 AND start_week <= end_week", name="chk_slots_weeks"),
        CheckConstraint("week_parity IN ('all', 'odd', 'even')", name="chk_slots_parity"),
        {"comment": "周课表排课规则表"},
    )

    id: Mapped[int] = mapped_column(PK_TYPE, primary_key=True, autoincrement=True, comment="物理代理主键")
    teaching_class_id: Mapped[int] = mapped_column(FK_TYPE, ForeignKey("teaching_classes.id", onupdate="CASCADE", ondelete="CASCADE"), nullable=False, comment="教学班ID")
    weekday: Mapped[int] = mapped_column(SmallInteger, nullable=False, comment="星期几（1-7）")
    start_period: Mapped[int] = mapped_column(SmallInteger, nullable=False, comment="开始节次")
    end_period: Mapped[int] = mapped_column(SmallInteger, nullable=False, comment="结束节次")
    start_week: Mapped[int] = mapped_column(SmallInteger, nullable=False, comment="起始教学周")
    end_week: Mapped[int] = mapped_column(SmallInteger, nullable=False, comment="结束教学周")
    week_parity: Mapped[str] = mapped_column(String(8), nullable=False, default="all", comment="单双周规则")
    classroom: Mapped[str] = mapped_column(String(64), nullable=False, comment="上课教室")
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, nullable=False, server_default=func.now(), comment="创建时间")
    updated_at: Mapped[dt.datetime] = mapped_column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now(), comment="更新时间")
    deleted_at: Mapped[dt.datetime | None] = mapped_column(DateTime, nullable=True, comment="软删除时间戳")

    teaching_class: Mapped["TeachingClass"] = relationship(back_populates="schedule_slots")


class ScheduleAdjustment(Base):
    __tablename__ = "schedule_adjustments"
    __table_args__ = (
        Index("idx_adj_class_date", "teaching_class_id", "original_date", "new_date"),
        CheckConstraint("adjust_type IN ('cancel', 'reschedule', 'makeup')", name="chk_adj_type"),
        {"comment": "临时调课、停课与补课异动表"},
    )

    id: Mapped[int] = mapped_column(PK_TYPE, primary_key=True, autoincrement=True, comment="物理代理主键")
    teaching_class_id: Mapped[int] = mapped_column(FK_TYPE, ForeignKey("teaching_classes.id", onupdate="CASCADE", ondelete="CASCADE"), nullable=False, comment="教学班ID")
    schedule_slot_id: Mapped[int | None] = mapped_column(FK_TYPE, ForeignKey("schedule_slots.id", onupdate="CASCADE", ondelete="SET NULL"), nullable=True, comment="关联原排课规则ID")
    adjust_type: Mapped[str] = mapped_column(String(16), nullable=False, comment="异动类型")
    original_date: Mapped[dt.date | None] = mapped_column(Date, nullable=True, comment="原上课日期")
    new_date: Mapped[dt.date | None] = mapped_column(Date, nullable=True, comment="新上课日期")
    new_start_period: Mapped[int | None] = mapped_column(SmallInteger, nullable=True, comment="新开始节次")
    new_end_period: Mapped[int | None] = mapped_column(SmallInteger, nullable=True, comment="新结束节次")
    new_classroom: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="新教室")
    reason: Mapped[str] = mapped_column(String(255), nullable=False, comment="调停补课说明")
    created_by: Mapped[int] = mapped_column(FK_TYPE, ForeignKey("users.id", onupdate="CASCADE", ondelete="RESTRICT"), nullable=False, comment="发起人用户ID")
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, nullable=False, server_default=func.now(), comment="创建时间")
