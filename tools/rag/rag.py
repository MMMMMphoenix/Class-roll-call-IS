"""
Local Hybrid RAG Knowledge Base CLI for Fast Offline Code & Docs Retrieval.

Features:
- Pure Python 3.12 stdlib (SQLite FTS5 BM25 + TF-IDF Cosine Similarity + RRF fusion).
- Zero external API keys, zero cloud cost, millisecond-level offline retrieval.
- Multi-source indexer:
  1) docs          (docs/**/*.md, README.md)
  2) diagrams      (diagrams/mermaid/**/*.mmd)
  3) code          (docs/design/*.sql, backend/**/*.py, frontend/src/**/*.{ts,tsx}, tests/**/*.py, docker/**)

Usage:
  python tools/rag/rag.py build
  python tools/rag/rag.py status
  python tools/rag/rag.py query "动态二维码 HMAC 防代签" --top 5
  python tools/rag/rag.py query "attendance_records" --source code
  python tools/rag/rag.py get <chunk_id>
  python tools/rag/rag.py list --source docs
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import re
import sqlite3
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAG_DIR = ROOT / ".rag"
DB_PATH = RAG_DIR / "kb.sqlite3"

# Ensure UTF-8 stdout on Windows PowerShell
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ASCII_TOKEN_RE = re.compile(r"[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)*")
CJK_RUN_RE = re.compile(r"[\u4e00-\u9fff]+")

STOP_CJK = set("的了是在和与及或也就都把被将对中为以从到上下来去个这那有没不")


def tokenize(text: str) -> list[str]:
    """Mixed Chinese (char bigrams/trigrams + filtered unigrams) & English/identifier tokenizer."""
    tokens: list[str] = []
    # 1. ASCII / code identifiers (keep full identifier + split camelCase/snake_case/dots)
    for m in ASCII_TOKEN_RE.finditer(text):
        raw = m.group(0)
        low = raw.lower()
        tokens.append(low)
        # Split on _ and .
        parts = re.split(r"[_\.]", raw)
        if len(parts) > 1:
            for p in parts:
                if p:
                    tokens.append(p.lower())
        # Split camelCase
        cam = re.findall(r"[A-Z]?[a-z]+|[A-Z]+(?=[A-Z][a-z]|\d|\b)|\d+", raw)
        if len(cam) > 1:
            for c in cam:
                tokens.append(c.lower())

    # 2. Chinese runs -> unigrams (non-stop), bigrams, trigrams
    for m in CJK_RUN_RE.finditer(text):
        run = m.group(0)
        n = len(run)
        if n == 1:
            if run not in STOP_CJK:
                tokens.append(run)
            continue
        for i in range(n - 1):
            tokens.append(run[i : i + 2])
        for i in range(n - 2):
            tokens.append(run[i : i + 3])
        # Also include non-stop unigrams for single-char recall (e.g. "表", "图")
        for ch in run:
            if ch not in STOP_CJK:
                tokens.append(ch)
    return tokens


def fts_space_text(text: str) -> str:
    """Convert text to whitespace-delimited tokens for SQLite FTS5 BM25 indexing."""
    return " ".join(tokenize(text))


def chunk_markdown_file(path: Path, source: str, doc_type: str) -> list[dict]:
    rel = path.relative_to(ROOT).as_posix()
    text = path.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    chunks: list[dict] = []
    cur_heading = path.stem
    cur_lines: list[str] = []
    start_line = 1
    part_idx = 0

    def flush(end_line: int):
        nonlocal cur_lines, part_idx
        body = "\n".join(cur_lines).strip()
        if not body:
            cur_lines = []
            return
        part_idx += 1
        safe_id = re.sub(r"[^a-zA-Z0-9_]+", "_", rel).strip("_")
        chunks.append({
            "chunk_id": f"{source}_{safe_id}_{part_idx:03d}",
            "source": source,
            "doc_type": doc_type,
            "title": cur_heading,
            "section": rel,
            "tags": [source, doc_type, path.stem],
            "meta": {"path": rel, "start_line": start_line, "end_line": end_line},
            "content": body,
        })
        cur_lines = []

    for idx, ln in enumerate(lines, 1):
        if re.match(r"^#{1,3}\s+", ln) and cur_lines:
            flush(idx - 1)
            cur_heading = ln.lstrip("#").strip()
            start_line = idx
        elif sum(len(x) for x in cur_lines) > 1200:
            flush(idx - 1)
            start_line = idx
        cur_lines.append(ln)
    flush(len(lines))
    return chunks


def chunk_code_file(path: Path) -> list[dict]:
    rel = path.relative_to(ROOT).as_posix()
    text = path.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    ext = path.suffix.lower().lstrip(".")
    chunks: list[dict] = []

    # Split by top-level def/class/export/function boundaries or ~80 lines
    boundary_re = re.compile(r"^(?:async\s+def|def|class|export\s+(?:default\s+)?(?:async\s+)?(?:function|const|class|interface|type)|CREATE\s+TABLE)\s+")
    cur_lines: list[str] = []
    start_line = 1
    cur_title = path.name
    idx_part = 0

    def flush(end_line: int):
        nonlocal cur_lines, idx_part
        body = "\n".join(cur_lines).strip()
        if not body:
            cur_lines = []
            return
        idx_part += 1
        safe_id = re.sub(r"[^a-zA-Z0-9_]+", "_", rel).strip("_")
        chunks.append({
            "chunk_id": f"code_{safe_id}_{idx_part:03d}",
            "source": "code",
            "doc_type": f"code_{ext}",
            "title": cur_title,
            "section": rel,
            "tags": ["code", ext, path.stem],
            "meta": {"path": rel, "start_line": start_line, "end_line": end_line},
            "content": body,
        })
        cur_lines = []

    for i, ln in enumerate(lines, 1):
        if boundary_re.match(ln) and len(cur_lines) >= 8:
            flush(i - 1)
            cur_title = f"{path.name}: {ln.strip()[:70]}"
            start_line = i
        elif len(cur_lines) >= 85:
            flush(i - 1)
            cur_title = f"{path.name} (L{i}+)"
            start_line = i
        cur_lines.append(ln)
    flush(len(lines))
    return chunks


def collect_all_chunks() -> list[dict]:
    all_chunks: list[dict] = []

    # 1. Docs markdown & SQL files
    docs_dir = ROOT / "docs"
    if docs_dir.exists():
        for p in sorted(docs_dir.rglob("*.md")):
            all_chunks.extend(chunk_markdown_file(p, "docs", "markdown"))
        for p in sorted(docs_dir.rglob("*.sql")):
            all_chunks.extend(chunk_code_file(p))

    readme = ROOT / "README.md"
    if readme.exists():
        all_chunks.extend(chunk_markdown_file(readme, "docs", "readme"))

    # 3. Mermaid diagrams
    mmd_dir = ROOT / "diagrams" / "mermaid"
    if mmd_dir.exists():
        for p in sorted(mmd_dir.rglob("*")):
            if p.is_file() and p.suffix.lower() in {".mmd", ".mermaid", ".md"}:
                all_chunks.extend(chunk_markdown_file(p, "diagrams", "mermaid"))

    # 4. Codebases (backend, frontend/src, tests, docker, tools/rag)
    code_roots = [
        (ROOT / "backend", {".py", ".sql", ".ini", ".toml"}),
        (ROOT / "frontend" / "src", {".ts", ".tsx", ".css"}),
        (ROOT / "tests", {".py", ".sql"}),
        (ROOT / "docker", {".yml", ".yaml", ".sql", ".conf"}),
    ]
    skip_dirs = {"node_modules", "__pycache__", ".venv", "venv", "dist", ".pytest_cache"}
    for base_dir, exts in code_roots:
        if not base_dir.exists():
            continue
        for p in sorted(base_dir.rglob("*")):
            if any(part in skip_dirs for part in p.parts):
                continue
            if p.is_file() and (p.suffix.lower() in exts or p.name.startswith("Dockerfile")):
                all_chunks.extend(chunk_code_file(p))

    return all_chunks


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript("""
        DROP TABLE IF EXISTS chunks;
        DROP TABLE IF EXISTS chunks_fts;
        DROP TABLE IF EXISTS postings;
        DROP TABLE IF EXISTS vocab;
        DROP TABLE IF EXISTS kb_meta;

        CREATE TABLE kb_meta (
            k TEXT PRIMARY KEY,
            v TEXT NOT NULL
        );

        CREATE TABLE chunks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chunk_id TEXT UNIQUE NOT NULL,
            source TEXT NOT NULL,
            doc_type TEXT NOT NULL,
            title TEXT NOT NULL,
            section TEXT NOT NULL,
            tags TEXT NOT NULL,
            meta_json TEXT NOT NULL,
            content TEXT NOT NULL,
            norm REAL NOT NULL DEFAULT 1.0
        );

        CREATE VIRTUAL TABLE chunks_fts USING fts5(
            chunk_id UNINDEXED,
            title_tok,
            section_tok,
            tags_tok,
            content_tok,
            tokenize='unicode61'
        );

        CREATE TABLE vocab (
            term TEXT PRIMARY KEY,
            df INTEGER NOT NULL,
            idf REAL NOT NULL
        );

        CREATE TABLE postings (
            term TEXT NOT NULL,
            chunk_row_id INTEGER NOT NULL,
            tf_weight REAL NOT NULL,
            PRIMARY KEY (term, chunk_row_id)
        );
        CREATE INDEX idx_postings_term ON postings(term);
    """)


def cmd_build() -> None:
    t0 = time.perf_counter()
    RAG_DIR.mkdir(parents=True, exist_ok=True)
    chunks = collect_all_chunks()

    conn = sqlite3.connect(DB_PATH)
    init_db(conn)

    # First pass: compute document frequencies & per-doc term counts
    doc_tfs: list[tuple[int, Counter[str]]] = []
    df_counter: Counter[str] = Counter()

    cur = conn.cursor()
    for ch in chunks:
        tags_str = ", ".join(ch.get("tags", []))
        meta_json = json.dumps(ch.get("meta", {}), ensure_ascii=False)
        cur.execute(
            """INSERT INTO chunks (chunk_id, source, doc_type, title, section, tags, meta_json, content)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                ch["chunk_id"],
                ch["source"],
                ch["doc_type"],
                ch["title"],
                ch["section"],
                tags_str,
                meta_json,
                ch["content"],
            ),
        )
        row_id = cur.lastrowid
        assert row_id is not None

        title_tok = fts_space_text(ch["title"])
        section_tok = fts_space_text(ch["section"])
        tags_tok = fts_space_text(tags_str)
        content_tok = fts_space_text(ch["content"])

        cur.execute(
            """INSERT INTO chunks_fts (rowid, chunk_id, title_tok, section_tok, tags_tok, content_tok)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (row_id, ch["chunk_id"], title_tok, section_tok, tags_tok, content_tok),
        )

        # Boost title & tags in TF-IDF vector
        all_toks = (
            tokenize(ch["title"]) * 3
            + tokenize(tags_str) * 2
            + tokenize(ch["section"])
            + tokenize(ch["content"])
        )
        tf = Counter(all_toks)
        doc_tfs.append((row_id, tf))
        for term in tf.keys():
            df_counter[term] += 1

    total_docs = max(len(chunks), 1)
    vocab_rows = []
    idf_map: dict[str, float] = {}
    for term, df in df_counter.items():
        idf = math.log((total_docs + 1) / (df + 1)) + 1.0
        idf_map[term] = idf
        vocab_rows.append((term, df, idf))

    cur.executemany("INSERT INTO vocab (term, df, idf) VALUES (?, ?, ?)", vocab_rows)

    posting_rows = []
    norm_updates = []
    for row_id, tf in doc_tfs:
        sq_sum = 0.0
        for term, cnt in tf.items():
            w = (1.0 + math.log(cnt)) * idf_map[term]
            posting_rows.append((term, row_id, w))
            sq_sum += w * w
        norm = math.sqrt(sq_sum) if sq_sum > 0 else 1.0
        norm_updates.append((norm, row_id))

    cur.executemany("INSERT INTO postings (term, chunk_row_id, tf_weight) VALUES (?, ?, ?)", posting_rows)
    cur.executemany("UPDATE chunks SET norm = ? WHERE id = ?", norm_updates)

    now = dt.datetime.now().isoformat(timespec="seconds")
    cur.execute("INSERT INTO kb_meta (k, v) VALUES ('built_at', ?)", (now,))
    cur.execute("INSERT INTO kb_meta (k, v) VALUES ('chunk_count', ?)", (str(len(chunks)),))
    conn.commit()
    conn.close()

    elapsed_ms = (time.perf_counter() - t0) * 1000
    by_src = Counter(c["source"] for c in chunks)
    print(f"RAG index built successfully in {elapsed_ms:.1f} ms -> {DB_PATH.relative_to(ROOT)}")
    print(f"Total chunks: {len(chunks)} | Vocabulary terms: {len(vocab_rows)}")
    for s, cnt in sorted(by_src.items()):
        print(f"  - source={s}: {cnt} chunks")


def cmd_status() -> None:
    if not DB_PATH.exists():
        print("RAG index not built yet. Run: python tools/rag/rag.py build")
        return
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    meta = dict(cur.execute("SELECT k, v FROM kb_meta").fetchall())
    total = cur.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
    vocab = cur.execute("SELECT COUNT(*) FROM vocab").fetchone()[0]
    by_src = cur.execute("SELECT source, COUNT(*) FROM chunks GROUP BY source ORDER BY source").fetchall()
    by_type = cur.execute("SELECT source, doc_type, COUNT(*) FROM chunks GROUP BY source, doc_type ORDER BY source, doc_type").fetchall()
    conn.close()

    size_kb = DB_PATH.stat().st_size / 1024
    print(f"RAG Knowledge Base Status ({DB_PATH.relative_to(ROOT)}, {size_kb:.1f} KB)")
    print(f"  Built at: {meta.get('built_at', 'unknown')}")
    print(f"  Total chunks: {total} | Vocab size: {vocab}")
    print("  By source:")
    for s, c in by_src:
        print(f"    - {s}: {c}")
    print("  By doc_type:")
    for s, t, c in by_type:
        print(f"    - {s}/{t}: {c}")


def cmd_query(query: str, top: int, source: str | None, doc_type: str | None, full: bool) -> None:
    if not DB_PATH.exists():
        print("RAG index not built yet. Run: python tools/rag/rag.py build")
        sys.exit(1)

    t0 = time.perf_counter()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    q_tokens = tokenize(query)
    if not q_tokens:
        print("Empty query after tokenization.")
        return

    # Filter clause
    filter_clauses = []
    filter_params: list[str] = []
    if source:
        filter_clauses.append("c.source = ?")
        filter_params.append(source)
    if doc_type:
        filter_clauses.append("c.doc_type = ?")
        filter_params.append(doc_type)
    where_sql = (" AND " + " AND ".join(filter_clauses)) if filter_clauses else ""

    # Channel 1: FTS5 BM25 (OR query of unique tokens, weighted title > tags > section > content)
    uniq_toks = list(dict.fromkeys(q_tokens))[:25]
    fts_expr = " OR ".join(f'"{t}"' for t in uniq_toks)
    fts_ranks: dict[int, int] = {}
    try:
        rows_fts = cur.execute(
            f"""SELECT c.id, bm25(chunks_fts, 0.0, 4.0, 1.5, 2.5, 1.0) AS score
                FROM chunks_fts
                JOIN chunks c ON c.id = chunks_fts.rowid
                WHERE chunks_fts MATCH ? {where_sql}
                ORDER BY score ASC
                LIMIT 50""",
            [fts_expr, *filter_params],
        ).fetchall()
        for rank, r in enumerate(rows_fts, 1):
            fts_ranks[r["id"]] = rank
    except sqlite3.OperationalError:
        pass

    # Channel 2: TF-IDF Cosine Similarity
    q_tf = Counter(q_tokens)
    placeholders = ",".join("?" for _ in q_tf.keys())
    vocab_rows = cur.execute(
        f"SELECT term, idf FROM vocab WHERE term IN ({placeholders})", list(q_tf.keys())
    ).fetchall()
    q_weights: dict[str, float] = {}
    q_sq = 0.0
    for vr in vocab_rows:
        w = (1.0 + math.log(q_tf[vr["term"]])) * vr["idf"]
        q_weights[vr["term"]] = w
        q_sq += w * w
    q_norm = math.sqrt(q_sq) if q_sq > 0 else 1.0

    tfidf_scores: dict[int, float] = {}
    if q_weights:
        p_placeholders = ",".join("?" for _ in q_weights.keys())
        post_rows = cur.execute(
            f"""SELECT p.chunk_row_id, p.term, p.tf_weight, c.norm
                FROM postings p
                JOIN chunks c ON c.id = p.chunk_row_id
                WHERE p.term IN ({p_placeholders}) {where_sql}""",
            [*q_weights.keys(), *filter_params],
        ).fetchall()
        dots: dict[int, float] = {}
        norms: dict[int, float] = {}
        for pr in post_rows:
            cid = pr["chunk_row_id"]
            dots[cid] = dots.get(cid, 0.0) + pr["tf_weight"] * q_weights[pr["term"]]
            norms[cid] = pr["norm"]
        for cid, dot in dots.items():
            tfidf_scores[cid] = dot / (norms[cid] * q_norm)

    tfidf_ranked = sorted(tfidf_scores.items(), key=lambda x: x[1], reverse=True)[:50]
    tfidf_ranks = {cid: rank for rank, (cid, _) in enumerate(tfidf_ranked, 1)}

    # Reciprocal Rank Fusion (RRF, k=60) + literal substring boost
    candidate_ids = set(fts_ranks.keys()) | set(tfidf_ranks.keys())
    if not candidate_ids:
        print(f"No results for query: {query}")
        return

    cand_ph = ",".join("?" for _ in candidate_ids)
    cand_rows = {
        r["id"]: r
        for r in cur.execute(f"SELECT * FROM chunks WHERE id IN ({cand_ph})", list(candidate_ids)).fetchall()
    }

    q_lower_terms = [p.lower() for p in re.split(r"\s+", query.strip()) if p]
    fused: list[tuple[float, sqlite3.Row]] = []
    for cid in candidate_ids:
        rrf = 0.0
        if cid in fts_ranks:
            rrf += 1.0 / (60 + fts_ranks[cid])
        if cid in tfidf_ranks:
            rrf += 1.0 / (60 + tfidf_ranks[cid])
        row = cand_rows[cid]
        # Exact keyword bonus in title/content
        hay_title = row["title"].lower()
        hay_content = row["content"].lower()
        bonus = 0.0
        for qt in q_lower_terms:
            if qt in hay_title:
                bonus += 0.012
            elif qt in hay_content:
                bonus += 0.004
        fused.append((rrf + bonus, row))

    fused.sort(key=lambda x: x[0], reverse=True)
    elapsed_ms = (time.perf_counter() - t0) * 1000

    print(f"Query: {query!r} | Hits: {len(fused)} | Showing top {min(top, len(fused))} ({elapsed_ms:.1f} ms)")
    print("-" * 78)
    for idx, (score, row) in enumerate(fused[:top], 1):
        meta = json.loads(row["meta_json"])
        loc = meta.get("path", row["section"])
        if "line" in meta:
            loc = f"{loc} (L{meta['line']})"
        elif "start_line" in meta:
            loc = f"{loc} (L{meta['start_line']}-{meta['end_line']})"
        print(f"[{idx}] {row['chunk_id']} | score={score:.4f} | {row['source']}/{row['doc_type']}")
        print(f"    Title: {row['title']}")
        print(f"    Loc:   {loc}")
        body = row["content"]
        if not full and len(body) > 360:
            body = body[:360].rstrip() + " ... [truncated; use `get` for full chunk]"
        for ln in body.splitlines():
            print(f"    | {ln}")
        print()

    conn.close()


def cmd_get(chunk_ids: list[str]) -> None:
    if not DB_PATH.exists():
        print("RAG index not built yet.")
        sys.exit(1)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    for cid in chunk_ids:
        row = cur.execute("SELECT * FROM chunks WHERE chunk_id = ?", (cid,)).fetchone()
        if not row:
            print(f"[NOT FOUND] {cid}")
            continue
        print(f"=== {row['chunk_id']} ({row['source']}/{row['doc_type']}) ===")
        print(f"Title:   {row['title']}")
        print(f"Section: {row['section']}")
        print(f"Tags:    {row['tags']}")
        print(f"Meta:    {row['meta_json']}")
        print("-" * 78)
        print(row["content"])
        print()
    conn.close()


def cmd_list(source: str | None, doc_type: str | None) -> None:
    if not DB_PATH.exists():
        print("RAG index not built yet.")
        sys.exit(1)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    clauses = []
    params: list[str] = []
    if source:
        clauses.append("source = ?")
        params.append(source)
    if doc_type:
        clauses.append("doc_type = ?")
        params.append(doc_type)
    where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    rows = cur.execute(f"SELECT chunk_id, source, doc_type, title FROM chunks {where} ORDER BY id", params).fetchall()
    print(f"Total listed: {len(rows)}")
    for r in rows:
        print(f"  {r['chunk_id']:<34} [{r['source']}/{r['doc_type']}] {r['title']}")
    conn.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Local Hybrid RAG Knowledge Base CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("build", help="Build/rebuild local RAG index")
    sub.add_parser("status", help="Show RAG knowledge base statistics")

    p_q = sub.add_parser("query", help="Hybrid search across knowledge base")
    p_q.add_argument("text", help="Search query")
    p_q.add_argument("--top", type=int, default=5, help="Max results (default 5)")
    p_q.add_argument("--source", default=None, help="Filter by source (report_legacy|docs|diagrams|code)")
    p_q.add_argument("--type", dest="doc_type", default=None, help="Filter by doc_type")
    p_q.add_argument("--full", action="store_true", help="Print full chunk contents without truncation")

    p_g = sub.add_parser("get", help="Fetch full chunk(s) by chunk_id")
    p_g.add_argument("chunk_ids", nargs="+", help="One or more chunk_id values")

    p_l = sub.add_parser("list", help="List indexed chunk IDs and titles")
    p_l.add_argument("--source", default=None)
    p_l.add_argument("--type", dest="doc_type", default=None)

    args = parser.parse_args()
    if args.cmd == "build":
        cmd_build()
    elif args.cmd == "status":
        cmd_status()
    elif args.cmd == "query":
        cmd_query(args.text, args.top, args.source, args.doc_type, args.full)
    elif args.cmd == "get":
        cmd_get(args.chunk_ids)
    elif args.cmd == "list":
        cmd_list(args.source, args.doc_type)


if __name__ == "__main__":
    main()
