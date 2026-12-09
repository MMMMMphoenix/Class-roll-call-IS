"""
Unified Diagram Generator: builds 100% valid editable Draw.io (.drawio) XML files
and matching layout JSON specs for crisp 2x HD PNG rendering (via GDI+).

Unified Visual Standard (V2.0):
- Font: Microsoft YaHei, crisp clean hierarchy
- Palette: Navy (#1E3A8A), Blue (#2563EB), Indigo (#4F46E5), Emerald (#059669),
           Amber (#D97706), Red (#DC2626), Slate (#475569)
- Strict orthogonal connectors, zero line-through-text, zero canvas gridlines.
"""
from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DRAWIO_DIR = ROOT / "diagrams" / "drawio"
RENDER_DIR = ROOT / "diagrams" / "rendered"
SPEC_DIR = ROOT / ".rag" / "diagram_specs"

STYLES = {
    "root": {"fill": "#1E3A8A", "stroke": "#1E3A8A", "text": "#FFFFFF", "shape": "roundrect", "bold": True},
    "primary": {"fill": "#EFF6FF", "stroke": "#2563EB", "text": "#1E3A8A", "shape": "roundrect", "bold": True},
    "process": {"fill": "#EEF2FF", "stroke": "#4F46E5", "text": "#312E81", "shape": "roundrect", "bold": True},
    "ok": {"fill": "#ECFDF5", "stroke": "#059669", "text": "#065F46", "shape": "roundrect", "bold": True},
    "entity": {"fill": "#FFF7ED", "stroke": "#EA580C", "text": "#9A3412", "shape": "rect", "bold": True},
    "store": {"fill": "#F0FDF4", "stroke": "#16A34A", "text": "#166534", "shape": "cylinder", "bold": True},
    "decision": {"fill": "#FEF3C7", "stroke": "#D97706", "text": "#78350F", "shape": "diamond", "bold": True},
    "err": {"fill": "#FEF2F2", "stroke": "#DC2626", "text": "#991B1B", "shape": "roundrect", "bold": True},
    "neutral": {"fill": "#F8FAFC", "stroke": "#64748B", "text": "#334155", "shape": "roundrect", "bold": False},
    "pill": {"fill": "#1E3A8A", "stroke": "#1E3A8A", "text": "#FFFFFF", "shape": "pill", "bold": True},
    "table": {"fill": "#FFFFFF", "stroke": "#2563EB", "text": "#0F172A", "shape": "table", "bold": False},
}


def mx_style(style_key: str) -> str:
    st = STYLES[style_key]
    base = (
        f"fillColor={st['fill']};strokeColor={st['stroke']};fontColor={st['text']};"
        f"fontFamily=Microsoft YaHei;fontSize=12;whiteSpace=wrap;html=1;strokeWidth=1.5;"
    )
    if st["bold"]:
        base += "fontStyle=1;"
    sh = st["shape"]
    if sh == "roundrect":
        return "rounded=1;arcSize=12;" + base
    if sh == "pill":
        return "rounded=1;arcSize=50;" + base
    if sh == "diamond":
        return "rhombus;" + base
    if sh == "cylinder":
        return "shape=cylinder3;size=10;boundedLbl=1;" + base
    if sh == "table":
        return "rounded=1;arcSize=6;align=left;verticalAlign=top;spacingLeft=8;spacingTop=6;" + base
    return "rounded=0;" + base


def build_drawio_xml(diagram: dict) -> str:
    mxfile = ET.Element("mxfile", host="Antigravity", modified="2026-12-09", version="24.0")
    diag = ET.SubElement(mxfile, "diagram", id=diagram["id"], name=diagram["title"])
    model = ET.SubElement(
        diag,
        "mxGraphModel",
        dx="1200",
        dy="800",
        grid="0",
        gridSize="10",
        guides="1",
        tooltips="1",
        connect="1",
        arrows="1",
        fold="1",
        page="1",
        pageScale="1",
        pageWidth=str(diagram["width"]),
        pageHeight=str(diagram["height"]),
        background="#FFFFFF",
    )
    root = ET.SubElement(model, "root")
    ET.SubElement(root, "mxCell", id="0")
    ET.SubElement(root, "mxCell", id="1", parent="0")

    # Title banner
    tcell = ET.SubElement(
        root,
        "mxCell",
        id="title_banner",
        value=diagram["title"],
        style="text;html=1;align=center;verticalAlign=middle;fontFamily=Microsoft YaHei;fontSize=18;fontStyle=1;fontColor=#0F172A;",
        vertex="1",
        parent="1",
    )
    ET.SubElement(tcell, "mxGeometry", x="20", y="12", width=str(diagram["width"] - 40), height="34", **{"as": "geometry"})

    # Groups / Swimlanes
    for g in diagram.get("groups", []):
        gc = ET.SubElement(
            root,
            "mxCell",
            id=g["id"],
            value=g["label"],
            style=(
                f"rounded=1;arcSize=6;fillColor={g.get('fill', '#F8FAFC')};"
                f"strokeColor={g.get('stroke', '#CBD5E1')};strokeWidth=1.5;dashed={1 if g.get('dashed') else 0};"
                f"verticalAlign=top;align=left;spacingLeft=12;spacingTop=8;"
                f"fontFamily=Microsoft YaHei;fontSize=13;fontStyle=1;fontColor={g.get('text', '#334155')};"
            ),
            vertex="1",
            parent="1",
        )
        ET.SubElement(
            gc,
            "mxGeometry",
            x=str(g["x"]),
            y=str(g["y"]),
            width=str(g["w"]),
            height=str(g["h"]),
            **{"as": "geometry"},
        )

    # Nodes
    for n in diagram["nodes"]:
        val = n["label"].replace("\n", "<br/>")
        nc = ET.SubElement(
            root,
            "mxCell",
            id=n["id"],
            value=val,
            style=mx_style(n.get("style", "primary")),
            vertex="1",
            parent="1",
        )
        ET.SubElement(
            nc,
            "mxGeometry",
            x=str(n["x"]),
            y=str(n["y"]),
            width=str(n["w"]),
            height=str(n["h"]),
            **{"as": "geometry"},
        )

    # Edges
    for idx, e in enumerate(diagram["edges"], 1):
        dashed = "dashed=1;" if e.get("dashed") else ""
        color = e.get("color", "#475569")
        ec = ET.SubElement(
            root,
            "mxCell",
            id=f"edge_{idx}",
            value=e.get("label", ""),
            style=(
                f"edgeStyle=orthogonalEdgeStyle;rounded=1;orthogonalLoop=1;jettySize=auto;html=1;"
                f"strokeColor={color};strokeWidth=1.6;{dashed}"
                f"fontFamily=Microsoft YaHei;fontSize=11;fontColor=#334155;labelBackgroundColor=#FFFFFF;"
            ),
            edge="1",
            parent="1",
            source=e["src"],
            target=e["dst"],
        )
        geo = ET.SubElement(ec, "mxGeometry", relative="1", **{"as": "geometry"})
        if e.get("waypoints"):
            arr = ET.SubElement(geo, "Array", **{"as": "points"})
            for wx, wy in e["waypoints"]:
                ET.SubElement(arr, "mxPoint", x=str(wx), y=str(wy))

    ET.indent(mxfile, space="  ")
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(mxfile, encoding="unicode")


def make_diagrams() -> list[dict]:
    diagrams: list[dict] = []

    # ------------------------------------------------------------------
    # Diagram 01: Organization & Role Responsibility Hierarchy
    # ------------------------------------------------------------------
    diagrams.append({
        "id": "01_org_and_roles",
        "title": "图 01  高校教学组织与系统角色职责结构图（V2.0 规范版）",
        "width": 1160,
        "height": 580,
        "groups": [],
        "nodes": [
            {"id": "u", "label": "高校教学与课堂考勤管理体系", "x": 400, "y": 70, "w": 360, "h": 54, "style": "root"},
            {"id": "o1", "label": "教务处\n（校级教学组织与数据治理）", "x": 60, "y": 175, "w": 300, "h": 62, "style": "primary"},
            {"id": "o2", "label": "二级学院与教研室\n（课程教学实施主体）", "x": 430, "y": 175, "w": 300, "h": 62, "style": "primary"},
            {"id": "o3", "label": "教学班与行政班\n（课堂出勤对象群体）", "x": 800, "y": 175, "w": 300, "h": 62, "style": "primary"},
            {"id": "r1", "label": "E01 教务管理员 (admin)", "x": 85, "y": 290, "w": 250, "h": 46, "style": "ok"},
            {"id": "r2", "label": "E02 任课教师 (teacher)", "x": 455, "y": 290, "w": 250, "h": 46, "style": "ok"},
            {"id": "r3", "label": "E03 在校学生 (student)", "x": 825, "y": 290, "w": 250, "h": 46, "style": "ok"},
            {"id": "d1", "label": "• 学期校历与节假日维护\n• 院系/行政班/师生档案管理\n• 课程与教学班组建及三维度排课冲突检测\n• Excel 批量预检导入、回收站与一键备份", "x": 50, "y": 390, "w": 320, "h": 140, "style": "neutral"},
            {"id": "d2", "label": "• 查看本人课表与教学班在册名单\n• 一键发起动态二维码点名与投影大屏监控\n• 人工修正考勤（强制填理由入审计日志）\n• 审批请假/补签申诉、导出 Excel/PDF 报表", "x": 420, "y": 390, "w": 320, "h": 140, "style": "neutral"},
            {"id": "d3", "label": "• 移动端 H5 扫码 2 秒完成课堂签到\n• 实时获取明确回执（正常/迟到/失败原因）\n• 查阅个人课表、出勤率与低出勤预警\n• 在线提交请假申请与课后补签申诉", "x": 790, "y": 390, "w": 320, "h": 140, "style": "neutral"},
        ],
        "edges": [
            {"src": "u", "dst": "o1", "src_side": "bottom", "dst_side": "top"},
            {"src": "u", "dst": "o2", "src_side": "bottom", "dst_side": "top"},
            {"src": "u", "dst": "o3", "src_side": "bottom", "dst_side": "top"},
            {"src": "o1", "dst": "r1", "src_side": "bottom", "dst_side": "top"},
            {"src": "o2", "dst": "r2", "src_side": "bottom", "dst_side": "top"},
            {"src": "o3", "dst": "r3", "src_side": "bottom", "dst_side": "top"},
            {"src": "r1", "dst": "d1", "src_side": "bottom", "dst_side": "top"},
            {"src": "r2", "dst": "d2", "src_side": "bottom", "dst_side": "top"},
            {"src": "r3", "dst": "d3", "src_side": "bottom", "dst_side": "top"},
        ],
    })

    # ------------------------------------------------------------------
    # Diagram 02: Swimlane Business Process Diagram
    # ------------------------------------------------------------------
    diagrams.append({
        "id": "02_business_process",
        "title": "图 02  重组后四泳道核心业务流程图（V2.0 闭环版）",
        "width": 1340,
        "height": 760,
        "groups": [
            {"id": "g_l1", "label": "泳道 1：教务管理员 (E01)", "x": 30, "y": 65, "w": 1280, "h": 150, "fill": "#F8FAFC", "stroke": "#94A3B8", "text": "#1E3A8A"},
            {"id": "g_l2", "label": "泳道 2：任课教师 (E02)", "x": 30, "y": 230, "w": 1280, "h": 155, "fill": "#EFF6FF", "stroke": "#93C5FD", "text": "#1E3A8A"},
            {"id": "g_l3", "label": "泳道 3：智慧考勤引擎 (System)", "x": 30, "y": 400, "w": 1280, "h": 165, "fill": "#EEF2FF", "stroke": "#A5B4FC", "text": "#312E81"},
            {"id": "g_l4", "label": "泳道 4：在校学生 (E03)", "x": 30, "y": 580, "w": 1280, "h": 150, "fill": "#F0FDF4", "stroke": "#86EFAC", "text": "#065F46"},
        ],
        "nodes": [
            # Lane 1
            {"id": "s0", "label": "开始：学期筹备", "x": 55, "y": 115, "w": 140, "h": 54, "style": "pill"},
            {"id": "a1", "label": "创建学期与校历\n维护节假日/调休", "x": 235, "y": 110, "w": 175, "h": 64, "style": "primary"},
            {"id": "a2", "label": "导入师生/课程档案\n(Excel逐行预检)", "x": 450, "y": 110, "w": 185, "h": 64, "style": "primary"},
            {"id": "a3", "label": "组建教学班并排课\n绑定授课教师与名单", "x": 675, "y": 110, "w": 195, "h": 64, "style": "primary"},
            {"id": "a4", "label": "三维度冲突\n检测通过?", "x": 915, "y": 102, "w": 140, "h": 80, "style": "decision"},
            {"id": "a5", "label": "发布生效课表\n与选课名单", "x": 1100, "y": 110, "w": 185, "h": 64, "style": "ok"},
            # Lane 2
            {"id": "t1", "label": "查阅周课表\n与教学班名单", "x": 85, "y": 280, "w": 180, "h": 64, "style": "primary"},
            {"id": "t2", "label": "发起课堂点名\n设定窗口与防代签", "x": 315, "y": 280, "w": 195, "h": 64, "style": "primary"},
            {"id": "t3", "label": "投影15秒动态二维码\n实时监控签到榜单", "x": 565, "y": 280, "w": 210, "h": 64, "style": "process"},
            {"id": "t4", "label": "审批请假/补签申诉\n或填理由人工修正", "x": 830, "y": 280, "w": 200, "h": 64, "style": "primary"},
            {"id": "t5", "label": "查看预警趋势看板\n导出Excel/PDF报表", "x": 1085, "y": 280, "w": 200, "h": 64, "style": "ok"},
            # Lane 3
            {"id": "e1", "label": "生成唯一会话编码\n与HMAC签名动态码", "x": 315, "y": 455, "w": 195, "h": 66, "style": "process"},
            {"id": "e2", "label": "写原始流水(D08)\n执行6层合规+风控校验", "x": 565, "y": 455, "w": 210, "h": 66, "style": "process"},
            {"id": "e3", "label": "校验通过?", "x": 820, "y": 450, "w": 120, "h": 76, "style": "decision"},
            {"id": "e4", "label": "权威判时写D09(幂等)\nWebSocket秒推大屏\n收口判缺勤并触发统计", "x": 995, "y": 445, "w": 285, "h": 86, "style": "ok"},
            # Lane 4
            {"id": "st1", "label": "手机扫描大屏二维码\n提交登录态签到请求", "x": 565, "y": 630, "w": 210, "h": 64, "style": "primary"},
            {"id": "st2", "label": "即时收到明确回执\n(正常/迟到/失败原因)", "x": 820, "y": 630, "w": 210, "h": 64, "style": "ok"},
            {"id": "st3", "label": "查看个人考勤日历\n提交请假/补签申诉", "x": 1075, "y": 630, "w": 210, "h": 64, "style": "neutral"},
            {"id": "st4", "label": "结束：归档审计", "x": 85, "y": 635, "w": 165, "h": 54, "style": "pill"},
        ],
        "edges": [
            {"src": "s0", "dst": "a1", "src_side": "right", "dst_side": "left"},
            {"src": "a1", "dst": "a2", "src_side": "right", "dst_side": "left"},
            {"src": "a2", "dst": "a3", "src_side": "right", "dst_side": "left"},
            {"src": "a3", "dst": "a4", "src_side": "right", "dst_side": "left"},
            {"src": "a4", "dst": "a5", "src_side": "right", "dst_side": "left", "label": "是"},
            {"src": "a4", "dst": "a3", "src_side": "top", "dst_side": "top", "label": "否(调课)", "color": "#D97706", "waypoints": [(985, 82), (772, 82)]},
            {"src": "a5", "dst": "t1", "src_side": "bottom", "dst_side": "top", "waypoints": [(1192, 222), (175, 222)]},
            {"src": "t1", "dst": "t2", "src_side": "right", "dst_side": "left"},
            {"src": "t2", "dst": "e1", "src_side": "bottom", "dst_side": "top", "label": "F06 发起指令"},
            {"src": "e1", "dst": "t3", "src_side": "right", "dst_side": "left", "dashed": True, "label": "F08 动态码", "waypoints": [(538, 488), (538, 312)]},
            {"src": "t3", "dst": "st1", "src_side": "bottom", "dst_side": "left", "dashed": True, "label": "扫码", "waypoints": [(670, 368), (542, 368), (542, 662)]},
            {"src": "st1", "dst": "e2", "src_side": "top", "dst_side": "bottom", "label": "F09 请求包"},
            {"src": "e2", "dst": "e3", "src_side": "right", "dst_side": "left"},
            {"src": "e3", "dst": "e4", "src_side": "right", "dst_side": "left", "label": "通过"},
            {"src": "e3", "dst": "st2", "src_side": "bottom", "dst_side": "top", "label": "拒绝回执", "color": "#DC2626", "waypoints": [(880, 565), (925, 565)]},
            {"src": "e4", "dst": "st2", "src_side": "bottom", "dst_side": "top", "dashed": True, "label": "成功回执", "color": "#059669", "waypoints": [(1137, 560), (960, 560), (960, 630)]},
            {"src": "e4", "dst": "t5", "src_side": "top", "dst_side": "bottom", "label": "F12 统计预警", "waypoints": [(1137, 392), (1185, 392)]},
            {"src": "st2", "dst": "st3", "src_side": "right", "dst_side": "left"},
            {"src": "st3", "dst": "t4", "src_side": "top", "dst_side": "bottom", "dashed": True, "label": "F10 申诉", "waypoints": [(1180, 574), (930, 574), (930, 344)]},
            {"src": "t4", "dst": "t5", "src_side": "right", "dst_side": "left"},
            {"src": "t5", "dst": "st4", "src_side": "right", "dst_side": "top", "dashed": True, "waypoints": [(1302, 312), (1302, 392), (167, 392)]},
        ],
    })

    # ------------------------------------------------------------------
    # Diagram 03: DFD Level 0 & Level 1 (Consistent with Data Dictionary)
    # ------------------------------------------------------------------
    diagrams.append({
        "id": "03_dfd_level0_and_1",
        "title": "图 03  分层数据流程图 DFD（0 层上下文 + 1 层全系统闭环，编号 100% 对齐数据字典）",
        "width": 1380,
        "height": 860,
        "groups": [
            {"id": "g_lv0", "label": "0 层：系统上下文图 (Context Diagram)", "x": 30, "y": 60, "w": 1320, "h": 165, "fill": "#F8FAFC", "stroke": "#94A3B8", "text": "#1E3A8A"},
            {"id": "g_lv1", "label": "1 层：四大子系统与十大数据存储数据流图（D01~D10 零黑洞）", "x": 30, "y": 240, "w": 1320, "h": 595, "fill": "#FFFFFF", "stroke": "#2563EB", "text": "#1E3A8A"},
        ],
        "nodes": [
            # Level 0
            {"id": "e01_0", "label": "E01 教务管理员", "x": 70, "y": 115, "w": 175, "h": 48, "style": "entity"},
            {"id": "e04_0", "label": "E04 外部教务Excel", "x": 70, "y": 170, "w": 175, "h": 42, "style": "entity"},
            {"id": "sys0", "label": "0.0 智慧课堂考勤与教学管理信息系统", "x": 500, "y": 118, "w": 360, "h": 72, "style": "root"},
            {"id": "e02_0", "label": "E02 任课教师", "x": 1120, "y": 110, "w": 185, "h": 46, "style": "entity"},
            {"id": "e03_0", "label": "E03 在校学生", "x": 1120, "y": 168, "w": 185, "h": 44, "style": "entity"},
            # Level 1 Entities (top row)
            {"id": "e01", "label": "E01 教务管理员", "x": 65, "y": 288, "w": 175, "h": 46, "style": "entity"},
            {"id": "e04", "label": "E04 外部Excel文件", "x": 270, "y": 288, "w": 180, "h": 46, "style": "entity"},
            {"id": "e02", "label": "E02 任课教师", "x": 780, "y": 288, "w": 175, "h": 46, "style": "entity"},
            {"id": "e03", "label": "E03 在校学生", "x": 1120, "y": 288, "w": 175, "h": 46, "style": "entity"},
            # Level 1 Processes (middle row)
            {"id": "p1", "label": "S1 基础档案子系统\nP1.1 认证与RBAC\nP1.2 组织与师生档案\nP1.3 学期与校历", "x": 60, "y": 395, "w": 250, "h": 110, "style": "primary"},
            {"id": "p2", "label": "S2 教学组织子系统\nP2.1 课程与教学班\nP2.2 课表与冲突检测\nP2.3 选课名单维护", "x": 380, "y": 395, "w": 250, "h": 110, "style": "primary"},
            {"id": "p3", "label": "S3 课堂考勤闭环子系统\nP3.1 点名与动态二维码\nP3.2 扫码采集与6层验证\nP3.3 申诉审批 / P3.4 统计", "x": 700, "y": 395, "w": 275, "h": 110, "style": "process"},
            {"id": "p4", "label": "S4 无门槛数据中心\nP4.1 Excel模板预检导入\nP4.2 回收站与一键备份\nP4.3 审计日志追溯", "x": 1045, "y": 395, "w": 265, "h": 110, "style": "ok"},
            # Level 1 Stores (two clean bottom rows: D01~D05, D06~D10)
            {"id": "d01", "label": "D01 用户账号库\n(users)", "x": 65, "y": 585, "w": 215, "h": 76, "style": "store"},
            {"id": "d02", "label": "D02 组织与师生档案\n(dept/class/teacher/stu)", "x": 320, "y": 585, "w": 235, "h": 76, "style": "store"},
            {"id": "d03", "label": "D03 学期与校历库\n(terms/overrides)", "x": 595, "y": 585, "w": 215, "h": 76, "style": "store"},
            {"id": "d04", "label": "D04 课程与教学班库\n(courses/tc/tct)", "x": 850, "y": 585, "w": 215, "h": 76, "style": "store"},
            {"id": "d05", "label": "D05 课表与调停课库\n(slots/adjustments)", "x": 1105, "y": 585, "w": 215, "h": 76, "style": "store"},
            {"id": "d06", "label": "D06 教学班选课名单\n(enrollments)", "x": 65, "y": 715, "w": 215, "h": 76, "style": "store"},
            {"id": "d07", "label": "D07 点名会话库\n(attendance_sessions)", "x": 320, "y": 715, "w": 235, "h": 76, "style": "store"},
            {"id": "d08", "label": "D08 扫码原始流水\n(checkin_attempts)", "x": 595, "y": 715, "w": 215, "h": 76, "style": "store"},
            {"id": "d09", "label": "D09 正式考勤结果\n(attendance_records)", "x": 850, "y": 715, "w": 215, "h": 76, "style": "store"},
            {"id": "d10", "label": "D10 请假申诉与审计\n(appeals/audit_logs)", "x": 1105, "y": 715, "w": 215, "h": 76, "style": "store"},
        ],
        "edges": [
            # Lv0
            {"src": "e01_0", "dst": "sys0", "src_side": "right", "dst_side": "left", "label": "F01-F04,F13,F15 / F05,F12,F14,F16"},
            {"src": "e04_0", "dst": "sys0", "src_side": "right", "dst_side": "left", "label": "F13 / F12,F14,F16"},
            {"src": "sys0", "dst": "e02_0", "src_side": "right", "dst_side": "left", "label": "F06,F07,F11 / F05,F08,F12"},
            {"src": "sys0", "dst": "e03_0", "src_side": "right", "dst_side": "left", "label": "F09,F10 / F05,F08,F11,F12"},
            # Lv1 Entity <-> Subsystem
            {"src": "e01", "dst": "p1", "src_side": "bottom", "dst_side": "top", "label": "F01-F03", "waypoints": [(152, 362), (185, 362)]},
            {"src": "e01", "dst": "p2", "src_side": "right", "dst_side": "top", "label": "F04/F05", "waypoints": [(255, 311), (255, 362), (505, 362)]},
            {"src": "e04", "dst": "p4", "src_side": "bottom", "dst_side": "top", "label": "F13 / F14,F16", "waypoints": [(360, 348), (1140, 348)]},
            {"src": "e02", "dst": "p3", "src_side": "bottom", "dst_side": "top", "label": "F06,F07,F11 / F08,F12", "waypoints": [(867, 374), (815, 374)]},
            {"src": "e03", "dst": "p3", "src_side": "bottom", "dst_side": "top", "label": "F09,F10 / F08,F11,F12", "waypoints": [(1207, 374), (910, 374)]},
            # Subsystem <-> Store highlights (routed cleanly through horizontal bus channels)
            {"src": "p1", "dst": "d01", "src_side": "bottom", "dst_side": "top", "label": "读写D01-D03", "waypoints": [(172, 535)]},
            {"src": "p1", "dst": "d02", "src_side": "bottom", "dst_side": "top", "waypoints": [(185, 535), (437, 535)]},
            {"src": "p1", "dst": "d03", "src_side": "bottom", "dst_side": "top", "waypoints": [(185, 535), (702, 535)]},
            {"src": "p2", "dst": "d04", "src_side": "bottom", "dst_side": "top", "label": "写D04-D06", "waypoints": [(505, 548), (957, 548)]},
            {"src": "p2", "dst": "d05", "src_side": "bottom", "dst_side": "top", "waypoints": [(505, 548), (1212, 548)]},
            {"src": "p2", "dst": "d06", "src_side": "bottom", "dst_side": "top", "waypoints": [(505, 548), (298, 548), (298, 686), (172, 686)]},
            {"src": "p3", "dst": "d07", "src_side": "bottom", "dst_side": "top", "waypoints": [(837, 562), (572, 562), (572, 686), (437, 686)]},
            {"src": "p3", "dst": "d08", "src_side": "bottom", "dst_side": "top", "waypoints": [(837, 562), (828, 562), (828, 686), (702, 686)]},
            {"src": "p3", "dst": "d09", "src_side": "bottom", "dst_side": "top", "label": "考勤闭环D07-D09", "waypoints": [(837, 562), (828, 562), (828, 686), (957, 686)]},
            {"src": "p4", "dst": "d10", "src_side": "bottom", "dst_side": "right", "label": "导入/备份/审计", "waypoints": [(1177, 535), (1336, 535), (1336, 753)]},
        ],
    })

    # ------------------------------------------------------------------
    # Diagram 04: System Architecture Diagram
    # ------------------------------------------------------------------
    diagrams.append({
        "id": "04_system_architecture",
        "title": "图 04  智慧课堂考勤系统总体功能与全栈技术架构图（V2.0）",
        "width": 1240,
        "height": 760,
        "groups": [
            {"id": "g_fe", "label": "展示层 — React 18 + Vite + TypeScript + Tailwind CSS + shadcn/ui + ECharts", "x": 35, "y": 65, "w": 1170, "h": 140, "fill": "#EFF6FF", "stroke": "#3B82F6", "text": "#1E3A8A"},
            {"id": "g_gw", "label": "接入与安全层 — FastAPI + Pydantic v2 + JWT RBAC + WebSocket 实时通道", "x": 35, "y": 230, "w": 1170, "h": 120, "fill": "#EEF2FF", "stroke": "#6366F1", "text": "#312E81"},
            {"id": "g_biz", "label": "核心业务服务层 — Python 3.12 模块化领域服务", "x": 35, "y": 375, "w": 1170, "h": 155, "fill": "#F0FDF4", "stroke": "#16A34A", "text": "#065F46"},
            {"id": "g_db", "label": "持久化与运维层 — Docker Compose 一键编排部署", "x": 35, "y": 555, "w": 1170, "h": 165, "fill": "#FFF7ED", "stroke": "#EA580C", "text": "#9A3412"},
        ],
        "nodes": [
            {"id": "ui1", "label": "教务与无门槛数据中心 (PC)\n引导向导 / 中文下拉 / Excel导入 / 回收站", "x": 65, "y": 110, "w": 345, "h": 74, "style": "primary"},
            {"id": "ui2", "label": "教师工作台 & 教室投影大屏\n15秒动态码 / 实时榜单 / 申诉审批 / 导出", "x": 450, "y": 110, "w": 345, "h": 74, "style": "primary"},
            {"id": "ui3", "label": "学生移动端 H5（扫码即用）\n2秒签到回执 / 考勤日历 / 在线请假申诉", "x": 835, "y": 110, "w": 340, "h": 74, "style": "primary"},
            {"id": "rest", "label": "RESTful API v1\nOpenAPI 自动文档 + 参数校验", "x": 95, "y": 272, "w": 310, "h": 58, "style": "process"},
            {"id": "ws", "label": "WebSocket 实时推送网关\n大屏毫秒级签到更新（附轮询降级）", "x": 465, "y": 272, "w": 310, "h": 58, "style": "process"},
            {"id": "auth", "label": "安全守卫中间件\nJWT + bcrypt + RBAC + 限流审计", "x": 835, "y": 272, "w": 310, "h": 58, "style": "process"},
            {"id": "m1", "label": "S1 身份与基础档案\n用户/院系/行政班\n师生档案/学期校历", "x": 65, "y": 420, "w": 250, "h": 86, "style": "ok"},
            {"id": "m2", "label": "S2 教学组织与排课\n课程/教学班/一课多师\n三维度冲突检测/选课", "x": 350, "y": 420, "w": 250, "h": 86, "style": "ok"},
            {"id": "m3", "label": "S3 智慧考勤闭环\nHMAC动态码/6层校验\n申诉审批/多维统计预警", "x": 635, "y": 420, "w": 255, "h": 86, "style": "ok"},
            {"id": "m4", "label": "S4 无门槛数据中心\nopenpyxl模板预检导入\nExcel/PDF报表/备份审计", "x": 925, "y": 420, "w": 250, "h": 86, "style": "ok"},
            {"id": "mysql", "label": "MySQL 8.0（InnoDB utf8mb4）\n18 张 3NF 规范化数据表\nSQLAlchemy 2.0 + Alembic 迁移", "x": 120, "y": 605, "w": 440, "h": 92, "style": "store"},
            {"id": "fs", "label": "文件与逻辑备份卷存储\nExcel 导入导出 / PDF 考勤报表\n请假佐证附件 / 一键整库快照包", "x": 680, "y": 605, "w": 440, "h": 92, "style": "neutral"},
        ],
        "edges": [
            {"src": "ui1", "dst": "rest", "src_side": "bottom", "dst_side": "top"},
            {"src": "ui2", "dst": "ws", "src_side": "bottom", "dst_side": "top"},
            {"src": "ui3", "dst": "auth", "src_side": "bottom", "dst_side": "top"},
            {"src": "rest", "dst": "m1", "src_side": "bottom", "dst_side": "top"},
            {"src": "rest", "dst": "m2", "src_side": "bottom", "dst_side": "top"},
            {"src": "ws", "dst": "m3", "src_side": "bottom", "dst_side": "top"},
            {"src": "auth", "dst": "m4", "src_side": "bottom", "dst_side": "top"},
            {"src": "m1", "dst": "mysql", "src_side": "bottom", "dst_side": "top"},
            {"src": "m2", "dst": "mysql", "src_side": "bottom", "dst_side": "top"},
            {"src": "m3", "dst": "mysql", "src_side": "bottom", "dst_side": "top"},
            {"src": "m4", "dst": "fs", "src_side": "bottom", "dst_side": "top"},
            {"src": "m3", "dst": "fs", "src_side": "bottom", "dst_side": "top", "dashed": True},
        ],
    })

    # ------------------------------------------------------------------
    # Diagram 05: Core Logic Flows (Fixes Legacy Fig 24 & Fig 25 Bugs)
    # ------------------------------------------------------------------
    diagrams.append({
        "id": "05_core_logic_flows",
        "title": "图 05  核心处理逻辑闭环图（修复原图24正常签到漏写库 & 原图25预警断头缺陷）",
        "width": 1340,
        "height": 820,
        "groups": [
            {"id": "g_f1", "label": "流程 A：学生扫码签到 6 层验证与幂等入库闭环（正常与迟到双分支均汇合写入 D09）", "x": 30, "y": 65, "w": 1280, "h": 415, "fill": "#F8FAFC", "stroke": "#3B82F6", "text": "#1E3A8A"},
            {"id": "g_f2", "label": "流程 B：多维考勤统计、低出勤预警与报表并行汇合（预警不再阻断报表导出）", "x": 30, "y": 505, "w": 1280, "h": 285, "fill": "#F0FDF4", "stroke": "#16A34A", "text": "#065F46"},
        ],
        "nodes": [
            # Flow A
            {"id": "f1s", "label": "开始：接收扫码请求", "x": 55, "y": 140, "w": 150, "h": 54, "style": "pill"},
            {"id": "c1", "label": "JWT与学籍\n有效且会话open?", "x": 245, "y": 122, "w": 165, "h": 90, "style": "decision"},
            {"id": "c2", "label": "动态HMAC未过期\n且口令/围栏匹配?", "x": 455, "y": 122, "w": 170, "h": 90, "style": "decision"},
            {"id": "c3", "label": "本教学班在册\n且未重复签到?", "x": 670, "y": 122, "w": 165, "h": 90, "style": "decision"},
            {"id": "c4", "label": "服务器时间<=\n正常截止线?", "x": 880, "y": 122, "w": 155, "h": 90, "style": "decision"},
            {"id": "ok_p", "label": "判为 present(正常)\n同机多号风控打标", "x": 1085, "y": 132, "w": 195, "h": 68, "style": "ok"},
            {"id": "ok_l", "label": "未超迟到宽限：\n判为 late(迟到)", "x": 865, "y": 265, "w": 185, "h": 62, "style": "primary"},
            {"id": "err_a", "label": "写 D08(rejected+精确原因)\n返回学生明确中文失败回执", "x": 310, "y": 295, "w": 270, "h": 68, "style": "err"},
            {"id": "write_d09", "label": "写 D08(accepted) + 幂等写入 D09 正式考勤表\nWebSocket 秒级推大屏 + 返回学生成功回执", "x": 845, "y": 385, "w": 435, "h": 72, "style": "ok"},
            {"id": "f1e", "label": "结束", "x": 100, "y": 395, "w": 110, "h": 50, "style": "pill"},
            # Flow B
            {"id": "f2s", "label": "开始：读取D09", "x": 55, "y": 605, "w": 140, "h": 52, "style": "pill"},
            {"id": "agg", "label": "按学期/课程/教学班/学生\n多维聚合计算出勤率", "x": 235, "y": 598, "w": 215, "h": 66, "style": "primary"},
            {"id": "warn", "label": "存在出勤率\n< 预警阈值?", "x": 495, "y": 586, "w": 150, "h": 90, "style": "decision"},
            {"id": "wlog", "label": "生成红黄预警清单\n记录预警快照高亮标示", "x": 695, "y": 545, "w": 215, "h": 64, "style": "err"},
            {"id": "merge", "label": "汇合统计数据与预警清单\n生成 ECharts 交互看板", "x": 695, "y": 670, "w": 225, "h": 66, "style": "process"},
            {"id": "exp", "label": "一键导出标准\nExcel / PDF 考勤报表", "x": 970, "y": 670, "w": 195, "h": 66, "style": "ok"},
            {"id": "f2e", "label": "结束", "x": 1195, "y": 678, "w": 90, "h": 50, "style": "pill"},
        ],
        "edges": [
            {"src": "f1s", "dst": "c1", "src_side": "right", "dst_side": "left"},
            {"src": "c1", "dst": "c2", "src_side": "right", "dst_side": "left", "label": "是"},
            {"src": "c2", "dst": "c3", "src_side": "right", "dst_side": "left", "label": "是"},
            {"src": "c3", "dst": "c4", "src_side": "right", "dst_side": "left", "label": "是"},
            {"src": "c4", "dst": "ok_p", "src_side": "right", "dst_side": "left", "label": "是"},
            {"src": "c4", "dst": "ok_l", "src_side": "bottom", "dst_side": "top", "label": "否(迟到窗)"},
            {"src": "c1", "dst": "err_a", "src_side": "bottom", "dst_side": "top", "label": "否", "color": "#DC2626"},
            {"src": "c2", "dst": "err_a", "src_side": "bottom", "dst_side": "top", "label": "否", "color": "#DC2626"},
            {"src": "c3", "dst": "err_a", "src_side": "bottom", "dst_side": "right", "label": "否", "color": "#DC2626"},
            {"src": "ok_p", "dst": "write_d09", "src_side": "bottom", "dst_side": "top", "label": "汇合入库", "color": "#059669"},
            {"src": "ok_l", "dst": "write_d09", "src_side": "bottom", "dst_side": "top", "label": "汇合入库", "color": "#059669"},
            {"src": "err_a", "dst": "f1e", "src_side": "left", "dst_side": "top", "color": "#DC2626"},
            {"src": "write_d09", "dst": "f1e", "src_side": "left", "dst_side": "right", "color": "#059669"},
            # Flow B
            {"src": "f2s", "dst": "agg", "src_side": "right", "dst_side": "left"},
            {"src": "agg", "dst": "warn", "src_side": "right", "dst_side": "left"},
            {"src": "warn", "dst": "wlog", "src_side": "top", "dst_side": "left", "label": "是", "color": "#DC2626"},
            {"src": "warn", "dst": "merge", "src_side": "bottom", "dst_side": "left", "label": "否"},
            {"src": "wlog", "dst": "merge", "src_side": "bottom", "dst_side": "top", "label": "并行汇合", "color": "#059669"},
            {"src": "merge", "dst": "exp", "src_side": "right", "dst_side": "left"},
            {"src": "exp", "dst": "f2e", "src_side": "right", "dst_side": "left"},
        ],
    })

    # ------------------------------------------------------------------
    # Diagram 06: 3NF ER Diagram (All 18 Tables grouped cleanly by 4 Domains)
    # ------------------------------------------------------------------
    diagrams.append({
        "id": "06_er_diagram_3nf",
        "title": "图 06  MySQL 8.0 规范化 3NF E-R 物理模型总图（4 大业务域 · 18 张表）",
        "width": 1440,
        "height": 960,
        "groups": [
            {"id": "d_org", "label": "域一：统一身份与组织档案域（5 张表）", "x": 25, "y": 60, "w": 680, "h": 410, "fill": "#EFF6FF", "stroke": "#3B82F6", "text": "#1E3A8A"},
            {"id": "d_teach", "label": "域二：学期与教学组织域（8 张表，教学班为核心枢纽）", "x": 730, "y": 60, "w": 685, "h": 410, "fill": "#F0FDF4", "stroke": "#16A34A", "text": "#065F46"},
            {"id": "d_att", "label": "域三：动态考勤与请假申诉闭环域（4 张表）", "x": 25, "y": 495, "w": 1030, "h": 435, "fill": "#EEF2FF", "stroke": "#4F46E5", "text": "#312E81"},
            {"id": "d_ops", "label": "域四：全站审计域（1 表）", "x": 1080, "y": 495, "w": 335, "h": 435, "fill": "#FFF7ED", "stroke": "#EA580C", "text": "#9A3412"},
        ],
        "nodes": [
            # Domain 1
            {"id": "t_users", "label": "users（用户账号）\nPK id\nUK username\n   role / password_hash\n   display_name / deleted_at", "x": 45, "y": 102, "w": 200, "h": 115, "style": "table"},
            {"id": "t_depts", "label": "departments（院系）\nPK id\nUK dept_code\n   dept_name / deleted_at", "x": 270, "y": 102, "w": 195, "h": 105, "style": "table"},
            {"id": "t_acls", "label": "admin_classes（行政班）\nPK id\nUK class_code\nFK department_id\n   class_name / grade_year", "x": 490, "y": 102, "w": 195, "h": 115, "style": "table"},
            {"id": "t_teachers", "label": "teachers（教师档案）\nPK id / FK user_id\nUK teacher_no (8位)\nFK department_id\n   teacher_name / title", "x": 85, "y": 295, "w": 235, "h": 125, "style": "table"},
            {"id": "t_students", "label": "students（学生档案）\nPK id / FK user_id\nUK student_no (10位)\nFK department_id, admin_class_id\n   student_name / academic_status", "x": 390, "y": 295, "w": 275, "h": 125, "style": "table"},
            # Domain 2
            {"id": "t_terms", "label": "terms（学期）\nPK id / UK term_code\n   start_date / end_date\n   total_weeks / status", "x": 750, "y": 102, "w": 195, "h": 110, "style": "table"},
            {"id": "t_cal", "label": "term_calendar_overrides\nPK id / FK term_id\n   calendar_date / day_type\n   follow_weekday / label", "x": 965, "y": 102, "w": 210, "h": 110, "style": "table"},
            {"id": "t_courses", "label": "courses（课程主数据）\nPK id / UK course_code\nFK department_id\n   course_name / credits", "x": 1195, "y": 102, "w": 200, "h": 110, "style": "table"},
            {"id": "t_tc", "label": "teaching_classes（教学班枢纽）\nPK id / UK class_instance_code\nFK term_id, course_id\n   display_name / warning_threshold", "x": 750, "y": 245, "w": 250, "h": 105, "style": "ok"},
            {"id": "t_tct", "label": "teaching_class_teachers\nPK id / FK teaching_class_id\nFK teacher_id / teacher_role", "x": 1025, "y": 245, "w": 185, "h": 92, "style": "table"},
            {"id": "t_enroll", "label": "enrollments（选课名单）\nPK id / FK teaching_class_id\nFK student_id / enroll_status", "x": 1225, "y": 245, "w": 175, "h": 92, "style": "table"},
            {"id": "t_slots", "label": "schedule_slots（周课表）\nPK id / FK teaching_class_id\n   weekday / start~end_period\n   start~end_week / week_parity / classroom", "x": 750, "y": 368, "w": 310, "h": 88, "style": "table"},
            {"id": "t_adj", "label": "schedule_adjustments（调停补课）\nPK id / FK teaching_class_id, schedule_slot_id\n   adjust_type / original_date / new_date", "x": 1085, "y": 368, "w": 310, "h": 88, "style": "table"},
            # Domain 3
            {"id": "t_sess", "label": "attendance_sessions（点名会话）\nPK id / UK session_code\nFK teaching_class_id, schedule_slot_id, teacher_id\n   qr_secret / qr_refresh_seconds / passcode\n   started_at / checkin_deadline_at / late_deadline_at / status", "x": 50, "y": 548, "w": 430, "h": 148, "style": "process"},
            {"id": "t_att", "label": "checkin_attempts（扫码原始流水）\nPK id / FK session_id, student_id\n   qr_time_slot / result_status / reject_reason\n   device_fingerprint / client_ip / attempted_at", "x": 540, "y": 548, "w": 480, "h": 148, "style": "table"},
            {"id": "t_rec", "label": "attendance_records（正式考勤结果）\nPK id / UK(session_id, student_id)\nFK session_id, student_id, modified_by\n   status (present/late/excused_leave/absent/early_leave)\n   checkin_time / source / risk_flagged / remark", "x": 50, "y": 745, "w": 460, "h": 152, "style": "ok"},
            {"id": "t_app", "label": "leave_appeals（请假与补签申诉）\nPK id / FK teaching_class_id, session_id, student_id, reviewer_id\n   appeal_type (leave/makeup_checkin) / target_date\n   reason / attachment_url / status / review_comment", "x": 540, "y": 745, "w": 480, "h": 152, "style": "table"},
            # Domain 4
            {"id": "t_audit", "label": "audit_logs（全站操作审计）\nPK id\nFK operator_id\n   operator_role\n   module / action\n   target_table / target_id\n   summary（通俗中文摘要）\n   before_json / after_json\n   client_ip / created_at", "x": 1105, "y": 560, "w": 285, "h": 265, "style": "entity"},
        ],
        "edges": [
            {"src": "t_users", "dst": "t_teachers", "src_side": "bottom", "dst_side": "top", "label": "1:1"},
            {"src": "t_users", "dst": "t_students", "src_side": "bottom", "dst_side": "top", "label": "1:1"},
            {"src": "t_depts", "dst": "t_acls", "src_side": "right", "dst_side": "left", "label": "1:N"},
            {"src": "t_depts", "dst": "t_teachers", "src_side": "bottom", "dst_side": "top", "label": "1:N"},
            {"src": "t_acls", "dst": "t_students", "src_side": "bottom", "dst_side": "top", "label": "1:N"},
            {"src": "t_terms", "dst": "t_cal", "src_side": "right", "dst_side": "left", "label": "1:N"},
            {"src": "t_terms", "dst": "t_tc", "src_side": "bottom", "dst_side": "top", "label": "1:N"},
            {"src": "t_courses", "dst": "t_tc", "src_side": "bottom", "dst_side": "top", "label": "1:N"},
            {"src": "t_tc", "dst": "t_tct", "src_side": "right", "dst_side": "left", "label": "1:N"},
            {"src": "t_tc", "dst": "t_enroll", "src_side": "right", "dst_side": "top", "label": "1:N", "waypoints": [(1012, 297), (1012, 232), (1312, 232)]},
            {"src": "t_tc", "dst": "t_slots", "src_side": "bottom", "dst_side": "top", "label": "1:N"},
            {"src": "t_slots", "dst": "t_adj", "src_side": "right", "dst_side": "left", "label": "1:N"},
            {"src": "t_tc", "dst": "t_sess", "src_side": "left", "dst_side": "top", "label": "1:N 发起点名", "waypoints": [(718, 297), (718, 482), (265, 482)]},
            {"src": "t_sess", "dst": "t_att", "src_side": "right", "dst_side": "left", "label": "1:N 流水"},
            {"src": "t_sess", "dst": "t_rec", "src_side": "bottom", "dst_side": "top", "label": "1:N 正式考勤"},
            {"src": "t_sess", "dst": "t_app", "src_side": "bottom", "dst_side": "top", "label": "1:N 申诉", "waypoints": [(265, 720), (780, 720)]},
            {"src": "t_rec", "dst": "t_audit", "src_side": "right", "dst_side": "left", "dashed": True, "label": "人工修正留痕", "waypoints": [(522, 821), (522, 912), (1065, 912), (1065, 692)]},
        ],
    })

    return diagrams


def main() -> None:
    DRAWIO_DIR.mkdir(parents=True, exist_ok=True)
    RENDER_DIR.mkdir(parents=True, exist_ok=True)
    SPEC_DIR.mkdir(parents=True, exist_ok=True)

    diagrams = make_diagrams()
    for d in diagrams:
        # 1. Write valid .drawio XML
        xml_text = build_drawio_xml(d)
        drawio_path = DRAWIO_DIR / f"{d['id']}.drawio"
        drawio_path.write_text(xml_text, encoding="utf-8")

        # 2. Write layout spec JSON for GDI+ 2x HD PNG renderer
        spec = {**d, "styles": STYLES}
        spec_path = SPEC_DIR / f"{d['id']}.json"
        spec_path.write_text(json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Generated {drawio_path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
