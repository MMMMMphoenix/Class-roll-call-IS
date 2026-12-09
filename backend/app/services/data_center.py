"""
Zero-SQL Non-Technical User Data Interaction Layer (Phase 4).

Designed specifically for educators & academic administrators without CS/SQL background:
1. Standard Excel template generator (Chinese headers + live reference sheets).
2. Row-by-row dry-run preview & transactional Excel importer supporting BOTH
   Chinese names and business codes (never forcing users to memorize numeric DB IDs).
3. Soft-delete Recycle Bin (list & one-click restore with audit trail).
4. One-click Logical Backup (JSON snapshot + Multi-sheet readable Excel ledger).
"""
from __future__ import annotations

import datetime as dt
import io
import json
import re
from decimal import Decimal
from typing import Any

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models import (
    AdminClass,
    AttendanceRecord,
    AttendanceSession,
    Course,
    Department,
    Enrollment,
    ScheduleSlot,
    Student,
    Teacher,
    TeachingClass,
    Term,
    User,
)
from app.services.audit import write_audit_log

# Regex rules strictly aligned with docs/design/02_code_design_standard.md
RE_COURSE_CODE = re.compile(r"^[A-Z0-9]{2,6}-[BXS]\d{3}$")
RE_TEACHER_NO = re.compile(r"^T\d{7}$")
RE_STUDENT_NO = re.compile(r"^\d{10}$")

ENTITY_META: dict[str, dict[str, Any]] = {
    "students": {
        "label": "学生档案",
        "headers": ["学号*", "姓名*", "所属院系(名称或代码)*", "所属行政班(名称或代码)*", "入学年份*", "性别(男/女)", "初始密码(留空默认Student@2026)"],
        "example": ["2024010199", "王明哲", "计算机科学与技术学院", "计算机2401班", 2024, "男", ""],
        "widths": [16, 14, 26, 24, 12, 12, 28],
    },
    "teachers": {
        "label": "教师档案",
        "headers": ["教师工号*", "姓名*", "所属院系(名称或代码)*", "职称", "性别(男/女)", "办公地点", "初始密码(留空默认Teacher@2026)"],
        "example": ["T2025008", "赵清扬", "计算机科学与技术学院", "讲师", "女", "信息楼B308", ""],
        "widths": [16, 14, 26, 14, 12, 18, 28],
    },
    "courses": {
        "label": "课程主数据",
        "headers": ["课程主编码*", "课程名称*", "开课院系(名称或代码)*", "课程性质(必修/选修/实践)*", "学分*", "总学时*", "课程简介"],
        "example": ["CS01-B009", "操作系统原理", "计算机科学与技术学院", "必修", 3.5, 56, "进程管理、内存与文件系统"],
        "widths": [16, 24, 26, 24, 10, 10, 32],
    },
    "enrollments": {
        "label": "教学班选课名单",
        "headers": ["教学班(编码或名称)*", "学生学号*", "选课状态(在册/旁听)"],
        "example": ["2025-2026-2-CS01-B001-01", "2024010101", "在册"],
        "widths": [34, 16, 20],
    },
}

RECYCLE_REGISTRY: dict[str, tuple[type, str, str]] = {
    "departments": (Department, "dept_name", "院系"),
    "admin_classes": (AdminClass, "class_name", "行政班"),
    "teachers": (Teacher, "teacher_name", "教师档案"),
    "students": (Student, "student_name", "学生档案"),
    "terms": (Term, "term_name", "学期"),
    "courses": (Course, "course_name", "课程主数据"),
    "teaching_classes": (TeachingClass, "display_name", "教学班"),
    "schedule_slots": (ScheduleSlot, "classroom", "周课表排课"),
}


def _style_header_row(ws, headers: list[str], widths: list[int]) -> None:
    hdr_fill = PatternFill("solid", fgColor="1E3A8A")
    hdr_font = Font(name="Microsoft YaHei", size=11, bold=True, color="FFFFFF")
    ws.append(headers)
    for col_idx, _ in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = hdr_fill
        cell.font = hdr_font
        cell.alignment = Alignment(horizontal="center", vertical="center")
        ws.column_dimensions[cell.column_letter].width = widths[col_idx - 1]
    ws.row_dimensions[1].height = 28


def generate_excel_template(db: Session, entity_type: str) -> bytes:
    """Generate a user-friendly Excel template with live reference lists."""
    if entity_type not in ENTITY_META:
        raise ValueError(f"不支持的模板类型：{entity_type}")
    meta = ENTITY_META[entity_type]

    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = f"导入{meta['label']}"

    _style_header_row(ws, meta["headers"], meta["widths"])

    # Row 2: gentle example row
    ws.append(meta["example"])
    ex_font = Font(name="Microsoft YaHei", size=10, italic=True, color="64748B")
    ex_fill = PatternFill("solid", fgColor="F8FAFC")
    for col_idx in range(1, len(meta["headers"]) + 1):
        c = ws.cell(row=2, column=col_idx)
        c.font = ex_font
        c.fill = ex_fill

    # Sheet 2: Live reference lookup sheet (so non-tech users never guess codes!)
    ref = wb.create_sheet("填写说明与参考代码")
    ref.append(["填写说明：带 * 为必填项。支持直接填写中文名称或代码；第 2 行为示例行，导入前请删除或覆盖。"])
    ref["A1"].font = Font(name="Microsoft YaHei", size=11, bold=True, color="1E3A8A")
    ref.append([])

    ref.append(["【现有院系列表】院系代码", "院系名称"])
    for d in db.scalars(select(Department).where(Department.deleted_at.is_(None)).order_by(Department.dept_code)):
        ref.append([d.dept_code, d.dept_name])
    ref.append([])

    ref.append(["【现有行政班列表】班级代码", "班级名称", "年级"])
    for ac in db.scalars(select(AdminClass).where(AdminClass.deleted_at.is_(None)).order_by(AdminClass.class_code)):
        ref.append([ac.class_code, ac.class_name, ac.grade_year])
    ref.append([])

    ref.append(["【现有教学班列表】教学班编码", "教学班名称"])
    for tc in db.scalars(select(TeachingClass).where(TeachingClass.deleted_at.is_(None)).order_by(TeachingClass.class_instance_code)):
        ref.append([tc.class_instance_code, tc.display_name])

    for col in ("A", "B", "C"):
        ref.column_dimensions[col].width = 32

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _norm_str(val: Any) -> str:
    if val is None:
        return ""
    if isinstance(val, float) and val.is_integer():
        return str(int(val))
    return str(val).strip()


def _parse_gender(raw: str) -> str | None:
    if not raw:
        return None
    mapping = {"男": "male", "male": "male", "m": "male", "女": "female", "female": "female", "f": "female"}
    return mapping.get(raw.lower())


def preview_excel_import(db: Session, entity_type: str, file_bytes: bytes) -> dict[str, Any]:
    """Dry-run validate every row in an uploaded .xlsx file without touching the DB."""
    if entity_type not in ENTITY_META:
        raise ValueError(f"不支持的导入类型：{entity_type}")

    wb = load_workbook(io.BytesIO(file_bytes), data_only=True)
    ws = wb.active
    assert ws is not None

    # Build lookup dicts by both code and Chinese name
    depts = db.scalars(select(Department).where(Department.deleted_at.is_(None))).all()
    dept_lookup = {d.dept_code.upper(): d for d in depts} | {d.dept_name: d for d in depts}

    acls = db.scalars(select(AdminClass).where(AdminClass.deleted_at.is_(None))).all()
    cls_lookup = {c.class_code.upper(): c for c in acls} | {c.class_name: c for c in acls}

    tcs = db.scalars(select(TeachingClass).where(TeachingClass.deleted_at.is_(None))).all()
    tc_lookup = {t.class_instance_code.upper(): t for t in tcs} | {t.display_name: t for t in tcs}

    existing_student_nos = set(db.scalars(select(Student.student_no)).all())
    existing_teacher_nos = set(db.scalars(select(Teacher.teacher_no)).all())
    existing_course_codes = set(db.scalars(select(Course.course_code)).all())
    existing_usernames = set(db.scalars(select(User.username)).all())
    student_by_no = {s.student_no: s for s in db.scalars(select(Student).where(Student.deleted_at.is_(None))).all()}
    existing_enroll_pairs = set(db.execute(select(Enrollment.teaching_class_id, Enrollment.student_id)).all())

    valid_rows: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    seen_keys: set[str] = set()
    total_rows = 0

    for row_idx, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
        vals = [_norm_str(v) for v in row]
        if not any(vals):
            continue
        total_rows += 1
        row_errs: list[str] = []

        if entity_type == "students":
            sno, sname, dept_raw, cls_raw, year_raw, gender_raw, pwd_raw = (vals + [""] * 7)[:7]
            if not sno or not RE_STUDENT_NO.fullmatch(sno):
                row_errs.append("学号格式错误：必须为 10 位纯数字（CD07 规范）")
            elif sno in seen_keys:
                row_errs.append(f"学号 {sno} 在表格中重复出现")
            elif sno in existing_student_nos or sno in existing_usernames:
                row_errs.append(f"学号 {sno} 在系统中已存在")

            if not sname:
                row_errs.append("学生姓名不能为空")

            dept = dept_lookup.get(dept_raw.upper()) or dept_lookup.get(dept_raw)
            if not dept:
                row_errs.append(f"未找到院系“{dept_raw}”，请核对参考表")

            acl = cls_lookup.get(cls_raw.upper()) or cls_lookup.get(cls_raw)
            if not acl:
                row_errs.append(f"未找到行政班“{cls_raw}”，请核对参考表")

            try:
                year_int = int(year_raw)
                if not (2000 <= year_int <= 2100):
                    raise ValueError
            except ValueError:
                year_int = 0
                row_errs.append(f"入学年份“{year_raw}”无效，请填 4 位年份如 2024")

            if row_errs:
                errors.append({"row": row_idx, "raw": vals[:6], "reasons": row_errs})
            else:
                seen_keys.add(sno)
                valid_rows.append({
                    "row": row_idx,
                    "student_no": sno,
                    "student_name": sname,
                    "department_id": dept.id,
                    "department_name": dept.dept_name,
                    "admin_class_id": acl.id,
                    "admin_class_name": acl.class_name,
                    "enrollment_year": year_int,
                    "gender": _parse_gender(gender_raw),
                    "password": pwd_raw or "Student@2026",
                })

        elif entity_type == "teachers":
            tno, tname, dept_raw, title_raw, gender_raw, office_raw, pwd_raw = (vals + [""] * 7)[:7]
            tno_u = tno.upper()
            if not tno_u or not RE_TEACHER_NO.fullmatch(tno_u):
                row_errs.append("教师工号格式错误：必须为 T + 7位数字（如 T2025008，CD06 规范）")
            elif tno_u in seen_keys:
                row_errs.append(f"工号 {tno_u} 在表格中重复")
            elif tno_u in existing_teacher_nos or tno_u in existing_usernames:
                row_errs.append(f"工号 {tno_u} 在系统中已存在")

            if not tname:
                row_errs.append("教师姓名不能为空")

            dept = dept_lookup.get(dept_raw.upper()) or dept_lookup.get(dept_raw)
            if not dept:
                row_errs.append(f"未找到院系“{dept_raw}”")

            if row_errs:
                errors.append({"row": row_idx, "raw": vals[:6], "reasons": row_errs})
            else:
                seen_keys.add(tno_u)
                valid_rows.append({
                    "row": row_idx,
                    "teacher_no": tno_u,
                    "teacher_name": tname,
                    "department_id": dept.id,
                    "department_name": dept.dept_name,
                    "title": title_raw or "讲师",
                    "gender": _parse_gender(gender_raw),
                    "office_location": office_raw or None,
                    "password": pwd_raw or "Teacher@2026",
                })

        elif entity_type == "courses":
            ccode, cname, dept_raw, ctype_raw, credits_raw, hours_raw, desc_raw = (vals + [""] * 7)[:7]
            ccode_u = ccode.upper()
            if not ccode_u or not RE_COURSE_CODE.fullmatch(ccode_u):
                row_errs.append("课程编码格式错误：须符合如 CS01-B001（CD04 规范）")
            elif ccode_u in seen_keys:
                row_errs.append(f"课程编码 {ccode_u} 在表格中重复")
            elif ccode_u in existing_course_codes:
                row_errs.append(f"课程编码 {ccode_u} 在系统中已存在")

            if not cname:
                row_errs.append("课程名称不能为空")

            dept = dept_lookup.get(dept_raw.upper()) or dept_lookup.get(dept_raw)
            if not dept:
                row_errs.append(f"未找到开课院系“{dept_raw}”")

            ctype_map = {"必修": "required", "required": "required", "选修": "elective", "elective": "elective", "实践": "practice", "practice": "practice"}
            ctype = ctype_map.get(ctype_raw.lower())
            if not ctype:
                row_errs.append(f"课程性质“{ctype_raw}”无效，请填：必修 / 选修 / 实践")

            try:
                credits_val = Decimal(credits_raw)
                if credits_val <= 0 or credits_val > 20:
                    raise ValueError
            except Exception:
                credits_val = Decimal("0")
                row_errs.append(f"学分“{credits_raw}”无效，须为大于 0 的数字")

            try:
                hours_int = int(float(hours_raw))
                if hours_int <= 0 or hours_int > 400:
                    raise ValueError
            except Exception:
                hours_int = 0
                row_errs.append(f"总学时“{hours_raw}”无效，须为正整数")

            if row_errs:
                errors.append({"row": row_idx, "raw": vals[:6], "reasons": row_errs})
            else:
                seen_keys.add(ccode_u)
                valid_rows.append({
                    "row": row_idx,
                    "course_code": ccode_u,
                    "course_name": cname,
                    "department_id": dept.id,
                    "department_name": dept.dept_name,
                    "course_type": ctype,
                    "credits": float(credits_val),
                    "total_hours": hours_int,
                    "description": desc_raw or None,
                })

        elif entity_type == "enrollments":
            tc_raw, sno, status_raw = (vals + [""] * 3)[:3]
            tc = tc_lookup.get(tc_raw.upper()) or tc_lookup.get(tc_raw)
            if not tc:
                row_errs.append(f"未找到教学班“{tc_raw}”")
            stu = student_by_no.get(sno)
            if not stu:
                row_errs.append(f"未找到学号为“{sno}”的在籍学生")

            st_map = {"": "active", "在册": "active", "active": "active", "旁听": "audit", "audit": "audit"}
            est = st_map.get(status_raw.lower())
            if not est:
                row_errs.append(f"选课状态“{status_raw}”无效，请填：在册 或 旁听")

            if tc and stu:
                pair_key = f"{tc.id}:{stu.id}"
                if pair_key in seen_keys:
                    row_errs.append("该学生在本教学班的选课记录在表格中重复")
                elif (tc.id, stu.id) in existing_enroll_pairs:
                    row_errs.append("该学生已在目标教学班选课名单中，无需重复导入")

            if row_errs:
                errors.append({"row": row_idx, "raw": vals[:3], "reasons": row_errs})
            else:
                assert tc is not None and stu is not None
                seen_keys.add(f"{tc.id}:{stu.id}")
                valid_rows.append({
                    "row": row_idx,
                    "teaching_class_id": tc.id,
                    "teaching_class_name": tc.display_name,
                    "student_id": stu.id,
                    "student_no": stu.student_no,
                    "student_name": stu.student_name,
                    "enroll_status": est,
                })

    return {
        "entity_type": entity_type,
        "entity_label": ENTITY_META[entity_type]["label"],
        "total_rows": total_rows,
        "valid_count": len(valid_rows),
        "error_count": len(errors),
        "can_commit": len(valid_rows) > 0,
        "valid_rows": valid_rows,
        "errors": errors,
    }


def commit_excel_import(
    db: Session,
    entity_type: str,
    file_bytes: bytes,
    *,
    operator_id: int | None = None,
    operator_role: str | None = None,
    skip_errors: bool = False,
) -> dict[str, Any]:
    """Commit validated rows atomically in a single transaction with full audit trail."""
    preview = preview_excel_import(db, entity_type, file_bytes)
    if preview["error_count"] > 0 and not skip_errors:
        raise ValueError(f"表格存在 {preview['error_count']} 行错误，请修正后再导入（或勾选跳过错误行）")
    if preview["valid_count"] == 0:
        raise ValueError("没有可导入的有效数据行")

    inserted = 0
    if entity_type == "students":
        for item in preview["valid_rows"]:
            u = User(
                username=item["student_no"],
                password_hash=hash_password(item["password"]),
                role="student",
                display_name=item["student_name"],
            )
            db.add(u)
            db.flush()
            db.add(
                Student(
                    user_id=u.id,
                    student_no=item["student_no"],
                    student_name=item["student_name"],
                    department_id=item["department_id"],
                    admin_class_id=item["admin_class_id"],
                    enrollment_year=item["enrollment_year"],
                    gender=item["gender"],
                    academic_status="enrolled",
                )
            )
            inserted += 1
    elif entity_type == "teachers":
        for item in preview["valid_rows"]:
            u = User(
                username=item["teacher_no"],
                password_hash=hash_password(item["password"]),
                role="teacher",
                display_name=item["teacher_name"],
            )
            db.add(u)
            db.flush()
            db.add(
                Teacher(
                    user_id=u.id,
                    teacher_no=item["teacher_no"],
                    teacher_name=item["teacher_name"],
                    department_id=item["department_id"],
                    title=item["title"],
                    gender=item["gender"],
                    office_location=item["office_location"],
                )
            )
            inserted += 1
    elif entity_type == "courses":
        for item in preview["valid_rows"]:
            db.add(
                Course(
                    course_code=item["course_code"],
                    course_name=item["course_name"],
                    department_id=item["department_id"],
                    course_type=item["course_type"],
                    credits=Decimal(str(item["credits"])),
                    total_hours=item["total_hours"],
                    description=item["description"],
                )
            )
            inserted += 1
    elif entity_type == "enrollments":
        for item in preview["valid_rows"]:
            db.add(
                Enrollment(
                    teaching_class_id=item["teaching_class_id"],
                    student_id=item["student_id"],
                    enroll_status=item["enroll_status"],
                )
            )
            inserted += 1

    write_audit_log(
        db,
        module="data_center",
        action="import_excel",
        target_table=entity_type,
        summary=f"Excel 批量导入{preview['entity_label']}：成功入库 {inserted} 条，跳过错误 {preview['error_count']} 条",
        operator_id=operator_id,
        operator_role=operator_role,
        after_json={"inserted": inserted, "skipped_errors": preview["error_count"]},
    )
    db.commit()
    return {
        "entity_type": entity_type,
        "inserted": inserted,
        "skipped_errors": preview["error_count"],
        "errors": preview["errors"],
    }


def soft_delete_record(
    db: Session,
    table_key: str,
    record_id: int,
    *,
    operator_id: int | None = None,
    operator_role: str | None = None,
) -> dict[str, Any]:
    if table_key not in RECYCLE_REGISTRY:
        raise ValueError(f"不支持软删除的表：{table_key}")
    model, label_attr, cn_name = RECYCLE_REGISTRY[table_key]
    obj = db.get(model, record_id)
    if obj is None or obj.deleted_at is not None:
        raise LookupError(f"未找到可删除的{cn_name}记录（ID={record_id}）")
    obj.deleted_at = dt.datetime.now()
    display = getattr(obj, label_attr, str(record_id))
    write_audit_log(
        db,
        module="recycle_bin",
        action="soft_delete",
        target_table=table_key,
        target_id=record_id,
        summary=f"将{cn_name}「{display}」移入回收站（可随时一键还原）",
        operator_id=operator_id,
        operator_role=operator_role,
    )
    db.commit()
    return {"table": table_key, "id": record_id, "label": display, "deleted_at": obj.deleted_at.isoformat()}


def list_recycle_bin(db: Session, table_key: str | None = None) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    targets = {table_key: RECYCLE_REGISTRY[table_key]} if (table_key and table_key in RECYCLE_REGISTRY) else RECYCLE_REGISTRY
    for key, (model, label_attr, cn_name) in targets.items():
        rows = db.scalars(select(model).where(model.deleted_at.is_not(None)).order_by(model.deleted_at.desc())).all()
        for r in rows:
            items.append({
                "table": key,
                "entity_label": cn_name,
                "id": r.id,
                "display_name": getattr(r, label_attr, str(r.id)),
                "deleted_at": r.deleted_at.isoformat() if r.deleted_at else None,
            })
    items.sort(key=lambda x: x["deleted_at"] or "", reverse=True)
    return items


def restore_record(
    db: Session,
    table_key: str,
    record_id: int,
    *,
    operator_id: int | None = None,
    operator_role: str | None = None,
) -> dict[str, Any]:
    if table_key not in RECYCLE_REGISTRY:
        raise ValueError(f"不支持恢复的表：{table_key}")
    model, label_attr, cn_name = RECYCLE_REGISTRY[table_key]
    obj = db.get(model, record_id)
    if obj is None or obj.deleted_at is None:
        raise LookupError(f"回收站中未找到该{cn_name}记录（ID={record_id}）")
    obj.deleted_at = None
    display = getattr(obj, label_attr, str(record_id))
    write_audit_log(
        db,
        module="recycle_bin",
        action="restore",
        target_table=table_key,
        target_id=record_id,
        summary=f"从回收站一键还原{cn_name}「{display}」",
        operator_id=operator_id,
        operator_role=operator_role,
    )
    db.commit()
    return {"table": table_key, "id": record_id, "label": display, "restored": True}


def _serialize_value(v: Any) -> Any:
    if isinstance(v, (dt.datetime, dt.date)):
        return v.isoformat()
    if isinstance(v, Decimal):
        return float(v)
    return v


def export_logical_backup_json(
    db: Session,
    *,
    operator_id: int | None = None,
    operator_role: str | None = None,
) -> bytes:
    """Export a portable, DB-agnostic logical snapshot JSON (excluding password hashes)."""
    tables_to_dump = [
        ("departments", Department),
        ("admin_classes", AdminClass),
        ("teachers", Teacher),
        ("students", Student),
        ("terms", Term),
        ("courses", Course),
        ("teaching_classes", TeachingClass),
        ("enrollments", Enrollment),
        ("schedule_slots", ScheduleSlot),
        ("attendance_sessions", AttendanceSession),
        ("attendance_records", AttendanceRecord),
    ]
    payload: dict[str, Any] = {
        "schema_version": "2.0",
        "exported_at": dt.datetime.now().isoformat(timespec="seconds"),
        "counts": {},
        "data": {},
    }
    for name, model in tables_to_dump:
        rows = db.scalars(select(model)).all()
        cols = [c.name for c in model.__table__.columns if c.name not in ("password_hash", "qr_secret")]
        serialized = [{col: _serialize_value(getattr(r, col)) for col in cols} for r in rows]
        payload["counts"][name] = len(serialized)
        payload["data"][name] = serialized

    write_audit_log(
        db,
        module="backup",
        action="export_backup_json",
        target_table="all",
        summary=f"导出一键整库逻辑备份快照（涵盖 {len(tables_to_dump)} 张核心业务表）",
        operator_id=operator_id,
        operator_role=operator_role,
        after_json=payload["counts"],
    )
    db.commit()
    return json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")


def export_readable_excel_bundle(db: Session) -> bytes:
    """Export a human-friendly multi-sheet Excel ledger of all core academic & attendance data."""
    wb = Workbook()
    ws0 = wb.active
    assert ws0 is not None
    ws0.title = "学生档案"
    _style_header_row(ws0, ["学号", "姓名", "院系", "行政班", "入学年份", "学籍状态"], [16, 14, 24, 18, 12, 12])
    dept_map = {d.id: d.dept_name for d in db.scalars(select(Department)).all()}
    cls_map = {c.id: c.class_name for c in db.scalars(select(AdminClass)).all()}
    for s in db.scalars(select(Student).where(Student.deleted_at.is_(None)).order_by(Student.student_no)):
        ws0.append([s.student_no, s.student_name, dept_map.get(s.department_id, ""), cls_map.get(s.admin_class_id, ""), s.enrollment_year, s.academic_status])

    ws1 = wb.create_sheet("教师档案")
    _style_header_row(ws1, ["教师工号", "姓名", "院系", "职称", "办公地点"], [16, 14, 24, 14, 18])
    for t in db.scalars(select(Teacher).where(Teacher.deleted_at.is_(None)).order_by(Teacher.teacher_no)):
        ws1.append([t.teacher_no, t.teacher_name, dept_map.get(t.department_id, ""), t.title or "", t.office_location or ""])

    ws2 = wb.create_sheet("教学班与课程")
    _style_header_row(ws2, ["教学班编码", "教学班名称", "容量", "预警阈值(%)", "状态"], [30, 32, 10, 14, 12])
    for tc in db.scalars(select(TeachingClass).where(TeachingClass.deleted_at.is_(None))):
        ws2.append([tc.class_instance_code, tc.display_name, tc.capacity, float(tc.warning_threshold), tc.status])

    ws3 = wb.create_sheet("正式考勤明细")
    _style_header_row(ws3, ["会话编码", "考勤日期", "学号", "学生姓名", "考勤状态", "签到时间", "来源"], [22, 14, 16, 14, 14, 20, 16])
    sess_map = {s.id: s for s in db.scalars(select(AttendanceSession)).all()}
    stu_map = {s.id: s for s in db.scalars(select(Student)).all()}
    status_cn = {"present": "正常出勤", "late": "迟到", "excused_leave": "请假", "absent": "缺勤", "early_leave": "早退"}
    for rec in db.scalars(select(AttendanceRecord).order_by(AttendanceRecord.id)):
        ss = sess_map.get(rec.session_id)
        st = stu_map.get(rec.student_id)
        ws3.append([
            ss.session_code if ss else "",
            ss.session_date.isoformat() if ss else "",
            st.student_no if st else "",
            st.student_name if st else "",
            status_cn.get(rec.status, rec.status),
            rec.checkin_time.strftime("%Y-%m-%d %H:%M:%S") if rec.checkin_time else "-",
            rec.source,
        ])

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
