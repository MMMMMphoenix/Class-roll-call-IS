"""
Multi-Dimensional Attendance Analytics, Low-Attendance Warning Engine,
and Standard Excel / Chinese PDF Report Generators (Phase 5).
"""
from __future__ import annotations

import datetime as dt
import io
from collections import defaultdict
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    AdminClass,
    AttendanceRecord,
    AttendanceSession,
    Enrollment,
    LeaveAppeal,
    Student,
    TeachingClass,
    TeachingClassTeacher,
)

STATUS_LABELS = {
    "present": "正常出勤",
    "late": "迟到",
    "excused_leave": "请假",
    "absent": "缺勤",
    "early_leave": "早退",
}


def compute_attendance_analytics(
    db: Session,
    *,
    teaching_class_id: int | None = None,
    term_id: int | None = None,
    teacher_id: int | None = None,
    warning_threshold_override: float | None = None,
) -> dict[str, Any]:
    """
    Parallel aggregation of KPI summary, session trend, per-student rates,
    and low-attendance warnings (never blocks report generation!).
    """
    tc_stmt = select(TeachingClass).where(TeachingClass.deleted_at.is_(None))
    if teaching_class_id:
        tc_stmt = tc_stmt.where(TeachingClass.id == teaching_class_id)
    if term_id:
        tc_stmt = tc_stmt.where(TeachingClass.term_id == term_id)
    if teacher_id:
        my_tc_ids = db.scalars(select(TeachingClassTeacher.teaching_class_id).where(TeachingClassTeacher.teacher_id == teacher_id)).all()
        tc_stmt = tc_stmt.where(TeachingClass.id.in_(my_tc_ids or [-1]))

    tcs = db.scalars(tc_stmt).all()
    tc_map = {t.id: t for t in tcs}
    tc_ids = list(tc_map.keys())
    if not tc_ids:
        return {
            "summary": {"total_sessions": 0, "total_records": 0, "present": 0, "late": 0, "excused_leave": 0, "absent": 0, "early_leave": 0, "overall_rate": 100.0, "warning_count": 0, "pending_appeals": 0},
            "session_trends": [],
            "student_rankings": [],
            "warnings": [],
        }

    sessions = db.scalars(
        select(AttendanceSession)
        .where(AttendanceSession.teaching_class_id.in_(tc_ids), AttendanceSession.status != "cancelled")
        .order_by(AttendanceSession.session_date.asc(), AttendanceSession.started_at.asc())
    ).all()
    sess_ids = [s.id for s in sessions]

    records = (
        db.scalars(select(AttendanceRecord).where(AttendanceRecord.session_id.in_(sess_ids))).all()
        if sess_ids
        else []
    )
    pending_appeals = db.query(LeaveAppeal).filter(
        LeaveAppeal.teaching_class_id.in_(tc_ids), LeaveAppeal.status == "pending"
    ).count()

    # Aggregate overall & per-session & per-student
    overall = {"present": 0, "late": 0, "excused_leave": 0, "absent": 0, "early_leave": 0}
    by_sess: dict[int, dict[str, int]] = defaultdict(lambda: {"present": 0, "late": 0, "excused_leave": 0, "absent": 0, "early_leave": 0, "total": 0})
    by_stu_tc: dict[tuple[int, int], dict[str, int]] = defaultdict(lambda: {"present": 0, "late": 0, "excused_leave": 0, "absent": 0, "early_leave": 0, "total": 0})
    sess_tc = {s.id: s.teaching_class_id for s in sessions}

    for r in records:
        overall[r.status] = overall.get(r.status, 0) + 1
        by_sess[r.session_id][r.status] += 1
        by_sess[r.session_id]["total"] += 1
        key = (r.student_id, sess_tc[r.session_id])
        by_stu_tc[key][r.status] += 1
        by_stu_tc[key]["total"] += 1

    session_trends = []
    for s in sessions:
        c = by_sess[s.id]
        eff = c["total"] - c["excused_leave"]
        rate = round(((c["present"] + c["late"] * 0.5) / eff * 100.0), 1) if eff > 0 else 100.0
        session_trends.append({
            "session_code": s.session_code,
            "session_date": s.session_date.isoformat(),
            "session_title": s.session_title,
            "teaching_class_name": tc_map[s.teaching_class_id].display_name,
            "status": s.status,
            "present": c["present"],
            "late": c["late"],
            "excused_leave": c["excused_leave"],
            "absent": c["absent"],
            "total": c["total"],
            "attendance_rate": rate,
        })

    stu_ids = list({k[0] for k in by_stu_tc.keys()})
    stu_map = {s.id: s for s in db.scalars(select(Student).where(Student.id.in_(stu_ids or [-1]))).all()}
    cls_map = {c.id: c.class_name for c in db.scalars(select(AdminClass)).all()}

    student_rankings = []
    warnings = []
    for (sid, tcid), c in by_stu_tc.items():
        stu = stu_map.get(sid)
        tc = tc_map.get(tcid)
        if not stu or not tc:
            continue
        eff = c["total"] - c["excused_leave"]
        rate = round(((c["present"] + c["late"] * 0.5) / eff * 100.0), 1) if eff > 0 else 100.0
        threshold = warning_threshold_override if warning_threshold_override is not None else float(tc.warning_threshold)
        is_warn = eff > 0 and rate < threshold
        entry = {
            "student_id": stu.id,
            "student_no": stu.student_no,
            "student_name": stu.student_name,
            "admin_class_name": cls_map.get(stu.admin_class_id, ""),
            "teaching_class_id": tc.id,
            "teaching_class_name": tc.display_name,
            "total_sessions": c["total"],
            "present": c["present"],
            "late": c["late"],
            "excused_leave": c["excused_leave"],
            "absent": c["absent"],
            "early_leave": c["early_leave"],
            "attendance_rate": rate,
            "warning_threshold": threshold,
            "is_warning": is_warn,
            "warning_level": "critical" if rate < 60.0 else ("warning" if is_warn else "normal"),
        }
        student_rankings.append(entry)
        if is_warn:
            warnings.append(entry)

    student_rankings.sort(key=lambda x: (x["attendance_rate"], x["student_no"]))
    warnings.sort(key=lambda x: (x["attendance_rate"], x["student_no"]))

    total_rec = len(records)
    eff_all = total_rec - overall["excused_leave"]
    overall_rate = round(((overall["present"] + overall["late"] * 0.5) / eff_all * 100.0), 1) if eff_all > 0 else 100.0

    return {
        "generated_at": dt.datetime.now().isoformat(timespec="seconds"),
        "summary": {
            "total_sessions": len(sessions),
            "total_records": total_rec,
            **overall,
            "overall_rate": overall_rate,
            "warning_count": len(warnings),
            "pending_appeals": pending_appeals,
        },
        "session_trends": session_trends,
        "student_rankings": student_rankings,
        "warnings": warnings,
    }


def build_attendance_excel_report(analytics: dict[str, Any], scope_title: str) -> bytes:
    """Generate a publication-grade 3-sheet Excel attendance & warning report."""
    wb = Workbook()
    hdr_fill = PatternFill("solid", fgColor="1E3A8A")
    warn_fill = PatternFill("solid", fgColor="FEE2E2")
    hdr_font = Font(name="Microsoft YaHei", size=11, bold=True, color="FFFFFF")

    def style_sheet(ws, headers: list[str], widths: list[int]):
        ws.append(headers)
        for i in range(1, len(headers) + 1):
            c = ws.cell(row=1, column=i)
            c.fill = hdr_fill
            c.font = hdr_font
            c.alignment = Alignment(horizontal="center", vertical="center")
            ws.column_dimensions[c.column_letter].width = widths[i - 1]
        ws.row_dimensions[1].height = 26

    # Sheet 1: Student Attendance Summary
    ws1 = wb.active
    assert ws1 is not None
    ws1.title = "学生出勤汇总表"
    style_sheet(
        ws1,
        ["学号", "姓名", "行政班", "教学班", "应考勤次数", "正常", "迟到", "请假", "缺勤", "出勤率(%)", "预警状态"],
        [15, 12, 16, 30, 12, 8, 8, 8, 8, 12, 14],
    )
    for row in analytics["student_rankings"]:
        ws1.append([
            row["student_no"],
            row["student_name"],
            row["admin_class_name"],
            row["teaching_class_name"],
            row["total_sessions"],
            row["present"],
            row["late"],
            row["excused_leave"],
            row["absent"],
            row["attendance_rate"],
            "低出勤预警" if row["is_warning"] else "正常",
        ])
        if row["is_warning"]:
            for col_i in range(1, 12):
                ws1.cell(row=ws1.max_row, column=col_i).fill = warn_fill

    # Sheet 2: Session Trends
    ws2 = wb.create_sheet("课堂点名场次汇总")
    style_sheet(
        ws2,
        ["会话编码", "日期", "场次标题", "教学班", "状态", "正常", "迟到", "请假", "缺勤", "出勤率(%)"],
        [22, 14, 30, 30, 10, 8, 8, 8, 8, 12],
    )
    for tr in analytics["session_trends"]:
        ws2.append([
            tr["session_code"],
            tr["session_date"],
            tr["session_title"],
            tr["teaching_class_name"],
            tr["status"],
            tr["present"],
            tr["late"],
            tr["excused_leave"],
            tr["absent"],
            tr["attendance_rate"],
        ])

    # Sheet 3: Low-Attendance Warning List & Metadata
    ws3 = wb.create_sheet("异常出勤预警名单")
    style_sheet(ws3, ["学号", "姓名", "行政班", "教学班", "缺勤次数", "当前出勤率(%)", "预警阈值(%)"], [15, 12, 16, 30, 10, 14, 14])
    for w in analytics["warnings"]:
        ws3.append([w["student_no"], w["student_name"], w["admin_class_name"], w["teaching_class_name"], w["absent"], w["attendance_rate"], w["warning_threshold"]])
    ws3.append([])
    ws3.append([f"统计范围：{scope_title}", f"生成时间：{analytics['generated_at']}", f"总体出勤率：{analytics['summary']['overall_rate']}%"])

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def build_attendance_pdf_report(analytics: dict[str, Any], scope_title: str) -> bytes:
    """Generate a clean printable Chinese PDF attendance report using built-in CID font."""
    pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=36, rightMargin=36, topMargin=40, bottomMargin=36)

    title_style = ParagraphStyle("CNTitle", fontName="STSong-Light", fontSize=16, leading=22, alignment=1, textColor=colors.HexColor("#1E3A8A"))
    meta_style = ParagraphStyle("CNMeta", fontName="STSong-Light", fontSize=9.5, leading=14, textColor=colors.HexColor("#475569"))
    h2_style = ParagraphStyle("CNH2", fontName="STSong-Light", fontSize=12, leading=18, textColor=colors.HexColor("#0F172A"))

    s = analytics["summary"]
    story = [
        Paragraph("智慧课堂考勤统计与预警报表", title_style),
        Spacer(1, 8),
        Paragraph(
            f"统计范围：{scope_title} ｜ 生成时间：{analytics['generated_at']} ｜ "
            f"点名场次：{s['total_sessions']} ｜ 总体出勤率：{s['overall_rate']}% ｜ 低出勤预警人数：{s['warning_count']}",
            meta_style,
        ),
        Spacer(1, 14),
        Paragraph("一、学生个人出勤汇总明细", h2_style),
        Spacer(1, 6),
    ]

    table_data = [["学号", "姓名", "行政班", "总次", "正常", "迟到", "请假", "缺勤", "出勤率", "状态"]]
    for row in analytics["student_rankings"][:80]:
        table_data.append([
            row["student_no"],
            row["student_name"],
            row["admin_class_name"],
            str(row["total_sessions"]),
            str(row["present"]),
            str(row["late"]),
            str(row["excused_leave"]),
            str(row["absent"]),
            f"{row['attendance_rate']}%",
            "预警" if row["is_warning"] else "正常",
        ])

    tbl = Table(table_data, repeatRows=1, colWidths=[68, 48, 76, 32, 32, 32, 32, 32, 48, 38])
    ts = TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), "STSong-Light"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A8A")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ])
    for idx, row in enumerate(analytics["student_rankings"][:80], start=1):
        if row["is_warning"]:
            ts.add("BACKGROUND", (0, idx), (-1, idx), colors.HexColor("#FEE2E2"))
            ts.add("TEXTCOLOR", (9, idx), (9, idx), colors.HexColor("#991B1B"))
    tbl.setStyle(ts)
    story.append(tbl)

    doc.build(story)
    return buf.getvalue()
