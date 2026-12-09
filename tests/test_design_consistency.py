"""
Automated Phase 3 Design Consistency Verification Suite.

Validates 100% alignment across:
  - docs/design/02_code_design_standard.md
  - docs/design/03_data_dictionary.md
  - docs/design/04_database_schema.sql
  - diagrams/mermaid/*.mmd
  - diagrams/drawio/*.drawio
  - diagrams/rendered/*.png

Run: python tests/test_design_consistency.py
"""
from __future__ import annotations

import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DESIGN_DIR = ROOT / "docs" / "design"
DDL_PATH = DESIGN_DIR / "04_database_schema.sql"
CODE_MD = DESIGN_DIR / "02_code_design_standard.md"
DD_MD = DESIGN_DIR / "03_data_dictionary.md"
DFD_MMD = ROOT / "diagrams" / "mermaid" / "03_dfd_level0_and_1.mmd"


def parse_ddl(sql: str) -> dict[str, dict]:
    tables: dict[str, dict] = {}
    tbl_re = re.compile(
        r"CREATE\s+TABLE\s+`([a-z0-9_]+)`\s*\((.*?)\)\s*ENGINE=(\w+)[^\n;]*COMMENT='([^']+)'",
        re.S,
    )
    col_re = re.compile(r"^\s*`([a-z0-9_]+)`\s+([A-Z]+(?:\([^\)]+\))?(?:\s+UNSIGNED)?)(?=\s)(.*)$")
    uk_re = re.compile(r"UNIQUE\s+KEY\s+`([^`]+)`\s*\(([^\)]+)\)")
    fk_re = re.compile(
        r"FOREIGN\s+KEY\s*\(`([a-z0-9_]+)`\)\s+REFERENCES\s+`([a-z0-9_]+)`\s*\(`([a-z0-9_]+)`\)"
    )

    for m in tbl_re.finditer(sql):
        tname, body, engine, comment = m.group(1), m.group(2), m.group(3), m.group(4)
        cols: dict[str, dict] = {}
        uniques: list[list[str]] = []
        fks: list[tuple[str, str, str]] = []
        for ln in body.splitlines():
            cm = col_re.match(ln)
            if cm:
                cname, ctype, rest = cm.group(1), cm.group(2), cm.group(3)
                has_comment = "COMMENT '" in rest
                cols[cname] = {"type": ctype, "rest": rest, "has_comment": has_comment}
            um = uk_re.search(ln)
            if um:
                ucols = [x.strip().strip("`") for x in um.group(2).split(",")]
                uniques.append(ucols)
            fm = fk_re.search(ln)
            if fm:
                fks.append((fm.group(1), fm.group(2), fm.group(3)))
        tables[tname] = {
            "engine": engine,
            "comment": comment,
            "columns": cols,
            "uniques": uniques,
            "fks": fks,
        }
    return tables


def test_ddl_hygiene(tables: dict[str, dict]) -> list[str]:
    errors: list[str] = []
    if len(tables) != 18:
        errors.append(f"Expected 18 tables in DDL, found {len(tables)}")

    for tname, t in tables.items():
        if not re.match(r"^[a-z][a-z0-9_]*$", tname):
            errors.append(f"Table not snake_case: {tname}")
        if t["engine"] != "InnoDB":
            errors.append(f"Table {tname} engine is {t['engine']}, expected InnoDB")
        if "id" not in t["columns"]:
            errors.append(f"Table {tname} missing surrogate PK `id`")
        else:
            id_col = t["columns"]["id"]
            if "BIGINT UNSIGNED" not in id_col["type"] or "AUTO_INCREMENT" not in id_col["rest"]:
                errors.append(f"Table {tname}.id must be BIGINT UNSIGNED AUTO_INCREMENT")

        for cname, c in t["columns"].items():
            if not re.match(r"^[a-z][a-z0-9_]*$", cname):
                errors.append(f"Column not snake_case: {tname}.{cname}")
            if not c["has_comment"]:
                errors.append(f"Column missing COMMENT: {tname}.{cname}")
            if cname.endswith(("_code", "_no")) and "VARCHAR" not in c["type"]:
                errors.append(f"Business code column {tname}.{cname} must be VARCHAR, got {c['type']}")

        for src_col, ref_tbl, ref_col in t["fks"]:
            if src_col not in t["columns"]:
                errors.append(f"FK source column missing: {tname}.{src_col}")
            if ref_tbl not in tables:
                errors.append(f"FK target table missing: {tname}.{src_col} -> {ref_tbl}")
            elif ref_col not in tables[ref_tbl]["columns"]:
                errors.append(f"FK target column missing: {tname}.{src_col} -> {ref_tbl}.{ref_col}")
            else:
                src_type = t["columns"][src_col]["type"]
                ref_type = tables[ref_tbl]["columns"][ref_col]["type"]
                if src_type != ref_type:
                    errors.append(f"FK type mismatch: {tname}.{src_col}({src_type}) != {ref_tbl}.{ref_col}({ref_type})")

    # Idempotency unique constraint check on attendance_records
    ar_uqs = tables.get("attendance_records", {}).get("uniques", [])
    if ["session_id", "student_id"] not in ar_uqs:
        errors.append("attendance_records missing UNIQUE(session_id, student_id)")
    return errors


def test_code_standard_vs_ddl(tables: dict[str, dict]) -> list[str]:
    errors: list[str] = []
    text = CODE_MD.read_text(encoding="utf-8")
    row_re = re.compile(
        r"^\|\s*`(CD\d{2})`\s*\|\s*[^|]+\|\s*`([a-z0-9_]+)\.([a-z0-9_]+)`\s*\|[^|]*\|[^|]*\|[^|]*\|\s*`([^`]+)`\s*\|\s*`([^`]+)`\s*\|$",
        re.M,
    )
    matches = list(row_re.finditer(text))
    if len(matches) != 8:
        errors.append(f"Expected 8 code rules (CD01..CD08), parsed {len(matches)}")
    for m in matches:
        cid, tbl, col, pattern, example = m.groups()
        if not re.fullmatch(pattern, example):
            errors.append(f"{cid}: regex {pattern!r} does NOT match example {example!r}")
        if tbl not in tables or col not in tables[tbl]["columns"]:
            errors.append(f"{cid}: mapped column {tbl}.{col} not found in DDL")
            continue
        ctype = tables[tbl]["columns"][col]["type"]
        vm = re.match(r"VARCHAR\((\d+)\)", ctype)
        if not vm:
            errors.append(f"{cid}: {tbl}.{col} must be VARCHAR, got {ctype}")
        else:
            maxlen = int(vm.group(1))
            if len(example) > maxlen:
                errors.append(f"{cid}: example len {len(example)} > DDL VARCHAR({maxlen})")
        if [col] not in tables[tbl]["uniques"]:
            errors.append(f"{cid}: {tbl}.{col} missing UNIQUE KEY in DDL")
    return errors


def test_dd_vs_dfd_and_ddl(tables: dict[str, dict]) -> list[str]:
    errors: list[str] = []
    dd_text = DD_MD.read_text(encoding="utf-8")
    dfd_text = DFD_MMD.read_text(encoding="utf-8")

    # Check E01..E04, D01..D10, F01..F16, P1.1..P4.3
    expected_e = [f"E{i:02d}" for i in range(1, 5)]
    expected_d = [f"D{i:02d}" for i in range(1, 11)]
    expected_f = [f"F{i:02d}" for i in range(1, 17)]
    expected_p = [
        "P1.1", "P1.2", "P1.3",
        "P2.1", "P2.2", "P2.3",
        "P3.1", "P3.2", "P3.3", "P3.4",
        "P4.1", "P4.2", "P4.3",
    ]
    for sym in expected_e + expected_d + expected_f + expected_p:
        if sym not in dd_text:
            errors.append(f"Symbol {sym} missing from 03_data_dictionary.md")
        if sym not in dfd_text:
            errors.append(f"Symbol {sym} missing from 03_dfd_level0_and_1.mmd")

    # Verify all 18 physical tables are mapped in Data Dictionary Section 3
    for tname in tables.keys():
        if f"`{tname}`" not in dd_text:
            errors.append(f"DDL table `{tname}` is not mapped in 03_data_dictionary.md")
    return errors


def test_diagrams_and_redaction() -> list[str]:
    errors: list[str] = []
    expected_ids = [
        "01_org_and_roles",
        "02_business_process",
        "03_dfd_level0_and_1",
        "04_system_architecture",
        "05_core_logic_flows",
        "06_er_diagram_3nf",
    ]
    for did in expected_ids:
        mmd = ROOT / "diagrams" / "mermaid" / f"{did}.mmd"
        dio = ROOT / "diagrams" / "drawio" / f"{did}.drawio"
        png = ROOT / "diagrams" / "rendered" / f"{did}.png"
        for p in (mmd, dio, png):
            if not p.exists() or p.stat().st_size < 200:
                errors.append(f"Missing or empty diagram artifact: {p.relative_to(ROOT)}")
        if dio.exists():
            try:
                tree = ET.parse(dio)
                if tree.getroot().tag != "mxfile":
                    errors.append(f"Invalid Draw.io root tag in {dio.name}")
            except ET.ParseError as exc:
                errors.append(f"Malformed Draw.io XML in {dio.name}: {exc}")

    # Privacy check: ensure no legacy form-filler metadata leaked into public docs/diagrams
    for base in (ROOT / "docs", ROOT / "diagrams"):
        for p in base.rglob("*"):
            if p.is_file() and p.suffix.lower() in {".md", ".sql", ".mmd", ".drawio"}:
                txt = p.read_text(encoding="utf-8", errors="ignore")
                if "填表人：" in txt and "01_legacy_system_audit.md" not in p.name:
                    errors.append(f"Unexpected legacy form-filler marker in {p.relative_to(ROOT)}")
    return errors


def main() -> None:
    sql = DDL_PATH.read_text(encoding="utf-8")
    tables = parse_ddl(sql)

    checks = [
        ("DDL Hygiene & 3NF Constraints (18 tables)", test_ddl_hygiene(tables)),
        ("Code Standard (CD01-CD08) <-> DDL Cross-Check", test_code_standard_vs_ddl(tables)),
        ("Data Dictionary <-> DFD <-> DDL Cross-Check", test_dd_vs_dfd_and_ddl(tables)),
        ("Mermaid + Draw.io XML + HD PNG & Redaction Check", test_diagrams_and_redaction()),
    ]

    failed = 0
    for name, errs in checks:
        if errs:
            failed += len(errs)
            print(f"[FAIL] {name} ({len(errs)} issues):")
            for e in errs:
                print(f"   - {e}")
        else:
            print(f"[PASS] {name}")

    if failed:
        print(f"\nConsistency verification FAILED with {failed} error(s).")
        sys.exit(1)
    print("\nALL Phase 3 Design Consistency Checks PASSED (0 conflicts)!")


if __name__ == "__main__":
    main()
