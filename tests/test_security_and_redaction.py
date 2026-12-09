"""
Pre-Publish Security, Privacy Redaction, Broken-Link & Git Hygiene Audit.
Ensures zero personal/PII leakage, zero secrets, zero dead README links,
and zero untracked sensitive artifacts before pushing to GitHub.
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Checked via Unicode codepoints so no raw PII strings exist even in test source
FORBIDDEN_MARKERS = [
    "\u53f6\u9e23\u8f89",
    "\u738b\u96c5",
    "\u94b1\u946b",
    "\u5510\u660e\u4f1f",
]


def main() -> None:
    errors: list[str] = []

    # 1. Verify git never tracks ignored sensitive folders, raw docx, or personal article dir
    res = subprocess.run(
        ["git", "status", "--porcelain"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    for line in res.stdout.splitlines():
        if line.startswith((" D ", "D  ")):
            continue
        path_part = line[3:].strip().strip('"')
        if path_part.endswith((".docx", ".db", ".sqlite3")) or path_part.startswith((".local_source", ".rag", "article", ".env")):
            if not path_part.endswith(".env.example"):
                errors.append(f"Sensitive or temporary file visible to git: {path_part}")

    # 2. Scan all committable text files for any leaked legacy names, real IDs, or private keys
    scan_roots = ["docs", "diagrams", "backend", "frontend/src", "docker", "scripts", "tools", "tests", "README.md"]
    skip_dirs = {"node_modules", ".venv", "__pycache__", "dist", ".pytest_cache"}
    text_exts = {".md", ".py", ".ts", ".tsx", ".sql", ".mmd", ".drawio", ".yml", ".yaml", ".ps1", ".json", ".conf", ".css", ".html"}

    id_card_re = re.compile(r"\b[1-9]\d{5}(?:19|20)\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])\d{3}[\dXx]\b")
    scanned = 0
    for item in scan_roots:
        p = ROOT / item
        if not p.exists():
            continue
        files = [p] if p.is_file() else list(p.rglob("*"))
        for f in files:
            if not f.is_file() or any(s in skip_dirs for s in f.parts):
                continue
            if f.suffix.lower() not in text_exts and not f.name.startswith("Dockerfile"):
                continue
            if f.name == "test_security_and_redaction.py":
                continue
            scanned += 1
            txt = f.read_text(encoding="utf-8", errors="ignore")
            for marker in FORBIDDEN_MARKERS:
                if marker in txt:
                    errors.append(f"Unredacted PII detected in {f.relative_to(ROOT)}")
            if id_card_re.search(txt):
                errors.append(f"Potential national ID number detected in {f.relative_to(ROOT)}")
            if "-----BEGIN RSA PRIVATE KEY-----" in txt or "-----BEGIN PRIVATE KEY-----" in txt:
                errors.append(f"Private key detected in {f.relative_to(ROOT)}")
            if any(h in txt for h in ("C:\\Users\\", "D:\\deepseek", "file:///", "D:/deepseek")):
                errors.append(f"Hardcoded local host path detected in {f.relative_to(ROOT)}")

    # 3. Verify all relative markdown links in README.md resolve to existing repo paths
    readme_txt = (ROOT / "README.md").read_text(encoding="utf-8")
    for m in re.finditer(r"\]\(([^)#]+)\)", readme_txt):
        target = m.group(1).strip()
        if target.startswith(("http://", "https://", "mailto:")):
            continue
        if not (ROOT / target).exists():
            errors.append(f"Broken relative link in README.md: {target}")

    if errors:
        print(f"[FAIL] Security & Redaction Audit found {len(errors)} issue(s):")
        for e in errors:
            print("  -", e)
        sys.exit(1)
    print(f"[PASS] Security, Redaction & Link Audit ({scanned} repo files scanned, 0 leaks, 0 hardcoded host paths, 0 broken README links)")


if __name__ == "__main__":
    main()
