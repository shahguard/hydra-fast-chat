"""HYDRA ONE Mathematics Knowledge Library & Rebuildable SQLite FTS5 Store.

Markdown files (with YAML frontmatter) under `knowledge/` and `worked_examples/`
are the single source of truth. The SQLite database (`data/hydra_one_math.db`)
is strictly a rebuildable index, completely separate from general memory.
"""

from __future__ import annotations

from contextlib import closing
from fractions import Fraction
import json
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import yaml

from hydra_one.mathematics.schema import (
    KnowledgeEntry,
    SchemaValidationError,
    VerificationEvidence,
    VerificationGateError,
    WorkedExample,
    verify_completing_the_square_exact,
    verify_quadratic_roots_exact,
    verify_symbolic_rule,
)

DEFAULT_MATH_ROOT = Path(__file__).resolve().parent
DEFAULT_DB_PATH = Path("data/hydra_one_math.db")


def parse_markdown_frontmatter(path: Path) -> Tuple[Dict[str, Any], str]:
    """Parse YAML frontmatter (`--- ... ---`) and markdown body from a file."""
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---"):
        raise SchemaValidationError(f"{path}: Missing YAML frontmatter opening '---'")
    parts = text.split("---", 2)
    if len(parts) < 3:
        raise SchemaValidationError(f"{path}: Unclosed YAML frontmatter '---'")
    try:
        meta = yaml.safe_load(parts[1])
    except yaml.YAMLError as exc:
        raise SchemaValidationError(f"{path}: Malformed YAML frontmatter: {exc}") from exc
    if not isinstance(meta, dict):
        raise SchemaValidationError(f"{path}: Frontmatter must parse to a mapping")
    body = parts[2].strip()
    return meta, body


def _verify_markdown_claim(meta: Dict[str, Any], raw_ev: Any) -> Optional[VerificationEvidence]:
    """Execute a live deterministic verifier rather than trusting YAML passed=True."""
    if raw_ev is None:
        return None
    if not isinstance(raw_ev, dict):
        raise SchemaValidationError("verification_evidence must be a mapping")
    check_method = str(raw_ev.get("check_method", ""))
    if check_method in {
        "exact_rational_sympy_identity",
        "sympy_symbolic_substitution_and_vieta",
        "sympy_symbolic_diff",
    }:
        return verify_symbolic_rule(check_method)
    if check_method == "verify_quadratic_roots_exact":
        params = meta.get("verification_params")
        if not isinstance(params, dict):
            raise VerificationGateError(
                "verify_quadratic_roots_exact requires verification_params {a, b, c, roots} for live re-verification."
            )
        a = Fraction(str(params["a"]))
        b = Fraction(str(params["b"]))
        c = Fraction(str(params["c"]))
        roots = [Fraction(str(r)) for r in params["roots"]]
        ev_roots = verify_quadratic_roots_exact(a, b, c, roots)
        if not ev_roots.passed:
            return ev_roots
        ev_cts = verify_completing_the_square_exact(a, b, c)
        if not ev_cts.passed:
            return ev_cts
        return ev_roots
    raise VerificationGateError(f"Unregistered verification check_method '{check_method}' cannot be trusted.")


def load_knowledge_entry(path: Path) -> KnowledgeEntry:
    """Load and validate a KnowledgeEntry from a Markdown file."""
    meta, body = parse_markdown_frontmatter(path)
    statement = str(meta.get("statement") or body)
    status = str(meta.get("verification_status", "CANDIDATE"))
    evidence = (
        _verify_markdown_claim(meta, meta.get("verification_evidence"))
        if status == "VERIFIED"
        else None
    )
    entry = KnowledgeEntry(
        id=str(meta.get("id", "")),
        level=str(meta.get("level", "")),
        class_range=str(meta.get("class_range", "")),
        subject=str(meta.get("subject", "")),
        topic=str(meta.get("topic", "")),
        knowledge_type=str(meta.get("knowledge_type", "")),
        title=str(meta.get("title", "")),
        statement=statement,
        assumptions=list(meta.get("assumptions", [])),
        conditions_of_validity=list(meta.get("conditions_of_validity", [])),
        verification_rule=str(meta.get("verification_rule", "")),
        source=str(meta.get("source", "")),
        license=str(meta.get("license", "")),
        verification_status=status,
        verification_evidence=evidence,
        prerequisites=list(meta.get("prerequisites", [])),
    )
    entry.validate()
    return entry


def load_worked_example(path: Path) -> WorkedExample:
    """Load and validate a WorkedExample from a Markdown file."""
    meta, _ = parse_markdown_frontmatter(path)
    status = str(meta.get("verification_status", "CANDIDATE"))
    evidence = (
        _verify_markdown_claim(meta, meta.get("verification_evidence"))
        if status == "VERIFIED"
        else None
    )
    example = WorkedExample(
        id=str(meta.get("id", "")),
        level=str(meta.get("level", "")),
        class_range=str(meta.get("class_range", "")),
        subject=str(meta.get("subject", "")),
        topic=str(meta.get("topic", "")),
        problem=str(meta.get("problem", "")),
        methods=list(meta.get("methods", [])),
        expected_answer=str(meta.get("expected_answer", "")),
        source=str(meta.get("source", "")),
        license=str(meta.get("license", "")),
        verification_status=status,
        verification_evidence=evidence,
    )
    example.validate()
    return example


class MathKnowledgeLibrary:
    """Rebuildable SQLite FTS5 index backed by Markdown source-of-truth files."""

    def __init__(
        self,
        root_dir: Path | str = DEFAULT_MATH_ROOT,
        db_path: Path | str = DEFAULT_DB_PATH,
    ) -> None:
        self.root_dir = Path(root_dir)
        self.knowledge_dir = self.root_dir / "knowledge"
        self.examples_dir = self.root_dir / "worked_examples"
        self.db_path = Path(db_path)

    def _connect(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def load_all_from_markdown(self) -> Tuple[List[KnowledgeEntry], List[WorkedExample]]:
        """Read and validate every knowledge and worked-example Markdown file."""
        seen_ids: Dict[str, Path] = {}
        entries: List[KnowledgeEntry] = []
        if self.knowledge_dir.exists():
            for md in sorted(self.knowledge_dir.rglob("*.md")):
                entry = load_knowledge_entry(md)
                if entry.id in seen_ids:
                    raise SchemaValidationError(
                        f"Duplicate ID '{entry.id}' in {md} (already defined in {seen_ids[entry.id]})"
                    )
                seen_ids[entry.id] = md
                entries.append(entry)

        examples: List[WorkedExample] = []
        if self.examples_dir.exists():
            for md in sorted(self.examples_dir.rglob("*.md")):
                ex = load_worked_example(md)
                if ex.id in seen_ids:
                    raise SchemaValidationError(
                        f"Duplicate ID '{ex.id}' in {md} (already defined in {seen_ids[ex.id]})"
                    )
                seen_ids[ex.id] = md
                examples.append(ex)

        return entries, examples

    def rebuild_index(self) -> Dict[str, int]:
        """Drop and rebuild the SQLite tables and FTS5 index from Markdown files."""
        entries, examples = self.load_all_from_markdown()

        with closing(self._connect()) as conn, conn:
            conn.executescript(
                """
                DROP TABLE IF EXISTS math_fts;
                DROP TABLE IF EXISTS knowledge_entries;
                DROP TABLE IF EXISTS worked_examples;

                CREATE TABLE knowledge_entries (
                    id TEXT PRIMARY KEY,
                    level TEXT NOT NULL,
                    class_range TEXT NOT NULL,
                    subject TEXT NOT NULL,
                    topic TEXT NOT NULL,
                    knowledge_type TEXT NOT NULL,
                    title TEXT NOT NULL,
                    statement TEXT NOT NULL,
                    assumptions_json TEXT NOT NULL,
                    conditions_json TEXT NOT NULL,
                    verification_rule TEXT NOT NULL,
                    source TEXT NOT NULL,
                    license TEXT NOT NULL,
                    verification_status TEXT NOT NULL,
                    evidence_json TEXT,
                    prerequisites_json TEXT NOT NULL
                );

                CREATE TABLE worked_examples (
                    id TEXT PRIMARY KEY,
                    level TEXT NOT NULL,
                    class_range TEXT NOT NULL,
                    subject TEXT NOT NULL,
                    topic TEXT NOT NULL,
                    problem TEXT NOT NULL,
                    methods_json TEXT NOT NULL,
                    expected_answer TEXT NOT NULL,
                    source TEXT NOT NULL,
                    license TEXT NOT NULL,
                    verification_status TEXT NOT NULL,
                    evidence_json TEXT
                );

                CREATE VIRTUAL TABLE math_fts USING fts5(
                    item_kind,
                    item_id,
                    level,
                    subject,
                    topic,
                    knowledge_type,
                    title,
                    content,
                    verification_status
                );
                """
            )

            for e in entries:
                ev_json = (
                    json.dumps(
                        {
                            "check_method": e.verification_evidence.check_method,
                            "passed": e.verification_evidence.passed,
                            "details": e.verification_evidence.details,
                            "exact_arithmetic": e.verification_evidence.exact_arithmetic,
                        }
                    )
                    if e.verification_evidence
                    else None
                )
                conn.execute(
                    """
                    INSERT INTO knowledge_entries VALUES (
                        ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
                    )
                    """,
                    (
                        e.id,
                        e.level,
                        e.class_range,
                        e.subject,
                        e.topic,
                        e.knowledge_type,
                        e.title,
                        e.statement,
                        json.dumps(e.assumptions),
                        json.dumps(e.conditions_of_validity),
                        e.verification_rule,
                        e.source,
                        e.license,
                        e.verification_status,
                        ev_json,
                        json.dumps(e.prerequisites),
                    ),
                )
                conn.execute(
                    "INSERT INTO math_fts VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        "knowledge",
                        e.id,
                        e.level,
                        e.subject,
                        e.topic,
                        e.knowledge_type,
                        e.title,
                        f"{e.title}\n{e.topic}\n{e.statement}\n{e.verification_rule}",
                        e.verification_status,
                    ),
                )

            for ex in examples:
                ev_json = (
                    json.dumps(
                        {
                            "check_method": ex.verification_evidence.check_method,
                            "passed": ex.verification_evidence.passed,
                            "details": ex.verification_evidence.details,
                            "exact_arithmetic": ex.verification_evidence.exact_arithmetic,
                        }
                    )
                    if ex.verification_evidence
                    else None
                )
                conn.execute(
                    """
                    INSERT INTO worked_examples VALUES (
                        ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
                    )
                    """,
                    (
                        ex.id,
                        ex.level,
                        ex.class_range,
                        ex.subject,
                        ex.topic,
                        ex.problem,
                        json.dumps(ex.methods),
                        ex.expected_answer,
                        ex.source,
                        ex.license,
                        ex.verification_status,
                        ev_json,
                    ),
                )
                methods_text = " ".join(
                    f"{m.get('name', '')} {' '.join(m.get('steps', []))}"
                    for m in ex.methods
                )
                conn.execute(
                    "INSERT INTO math_fts VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        "worked_example",
                        ex.id,
                        ex.level,
                        ex.subject,
                        ex.topic,
                        "worked_example",
                        ex.problem,
                        f"{ex.problem}\n{methods_text}\n{ex.expected_answer}",
                        ex.verification_status,
                    ),
                )

        return {"knowledge_entries": len(entries), "worked_examples": len(examples)}

    def search(
        self,
        query: str,
        level: Optional[str] = None,
        subject: Optional[str] = None,
        knowledge_type: Optional[str] = None,
        limit: int = 10,
    ) -> List[Dict[str, Any]]:
        """Search the FTS5 index with optional level/subject/type filters."""
        if not self.db_path.exists():
            self.rebuild_index()

        # Sanitize FTS5 query into safe OR/AND tokens
        tokens = [t.strip() for t in query.replace("-", " ").split() if t.strip()]
        if not tokens:
            return []
        fts_query = " OR ".join(f'"{t.replace(chr(34), "")}"' for t in tokens)

        sql = [
            "SELECT item_kind, item_id, level, subject, topic, knowledge_type, title, verification_status, bm25(math_fts) AS rank",
            "FROM math_fts",
            "WHERE math_fts MATCH ?",
        ]
        params: List[Any] = [fts_query]

        if level:
            sql.append("AND level = ?")
            params.append(level)
        if subject:
            sql.append("AND subject = ?")
            params.append(subject)
        if knowledge_type:
            sql.append("AND knowledge_type = ?")
            params.append(knowledge_type)

        sql.append("ORDER BY rank LIMIT ?")
        params.append(limit)

        with closing(self._connect()) as conn:
            rows = conn.execute(" ".join(sql), params).fetchall()
        return [dict(r) for r in rows]
