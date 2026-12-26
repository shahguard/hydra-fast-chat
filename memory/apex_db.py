"""HYDRA APEX Database & Explicit Migrations (Section 12).

Preserves existing `core/memory/memory_store.py` (`hydra_memory.db`) untouched and
manages the 10 APEX relational tables + epistemic/strategy tables in SQLite
with explicit versioned migrations, foreign keys, indexes, and transactions.
"""

from __future__ import annotations

import pathlib
import sqlite3
import time
from contextlib import contextmanager
from typing import Iterator

DEFAULT_APEX_DB = pathlib.Path(__file__).resolve().parent.parent / "data" / "hydra_apex.db"

MIGRATIONS: list[tuple[int, str]] = [
    (
        1,
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version INTEGER PRIMARY KEY,
            applied_at REAL NOT NULL
        );

        CREATE TABLE IF NOT EXISTS goals (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            description TEXT NOT NULL,
            objective_json TEXT NOT NULL,
            version INTEGER NOT NULL DEFAULT 1,
            status TEXT NOT NULL DEFAULT 'ACTIVE',
            created_at REAL NOT NULL,
            updated_at REAL NOT NULL
        );

        CREATE TABLE IF NOT EXISTS goal_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            goal_id TEXT NOT NULL,
            version INTEGER NOT NULL,
            objective_json TEXT NOT NULL,
            approved_by_user INTEGER NOT NULL DEFAULT 0,
            reason TEXT NOT NULL DEFAULT '',
            created_at REAL NOT NULL,
            FOREIGN KEY(goal_id) REFERENCES goals(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS benchmarks (
            id TEXT NOT NULL,
            goal_id TEXT NOT NULL,
            version TEXT NOT NULL,
            definition_json TEXT NOT NULL,
            integrity_hash TEXT NOT NULL,
            created_at REAL NOT NULL,
            PRIMARY KEY(id, version),
            FOREIGN KEY(goal_id) REFERENCES goals(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS candidates (
            id TEXT PRIMARY KEY,
            goal_id TEXT NOT NULL,
            parent_candidate_id TEXT,
            approach TEXT NOT NULL,
            hypothesis TEXT NOT NULL,
            changes_json TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'GENERATED',
            created_at REAL NOT NULL,
            FOREIGN KEY(goal_id) REFERENCES goals(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS benchmark_runs (
            id TEXT PRIMARY KEY,
            benchmark_id TEXT NOT NULL,
            benchmark_version TEXT NOT NULL,
            candidate_id TEXT,
            split TEXT NOT NULL,
            metrics_json TEXT NOT NULL,
            reward REAL NOT NULL,
            passed INTEGER NOT NULL,
            is_baseline INTEGER NOT NULL DEFAULT 0,
            created_at REAL NOT NULL,
            FOREIGN KEY(benchmark_id, benchmark_version) REFERENCES benchmarks(id, version) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS experiment_runs (
            id TEXT PRIMARY KEY,
            candidate_id TEXT NOT NULL,
            configuration_json TEXT NOT NULL,
            status TEXT NOT NULL,
            stdout TEXT NOT NULL DEFAULT '',
            stderr TEXT NOT NULL DEFAULT '',
            exit_code INTEGER NOT NULL DEFAULT -1,
            runtime_seconds REAL NOT NULL DEFAULT 0.0,
            memory_peak_mb REAL NOT NULL DEFAULT 0.0,
            failure_category TEXT NOT NULL DEFAULT '',
            created_at REAL NOT NULL,
            FOREIGN KEY(candidate_id) REFERENCES candidates(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS reward_records (
            id TEXT PRIMARY KEY,
            experiment_run_id TEXT NOT NULL,
            components_json TEXT NOT NULL,
            reward REAL NOT NULL,
            evaluator_version TEXT NOT NULL,
            created_at REAL NOT NULL,
            FOREIGN KEY(experiment_run_id) REFERENCES experiment_runs(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS research_sources (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            base_url TEXT NOT NULL,
            allowed_domains_json TEXT NOT NULL,
            allowed_paths_json TEXT NOT NULL,
            discovery_enabled INTEGER NOT NULL DEFAULT 1,
            max_depth INTEGER NOT NULL DEFAULT 2,
            status TEXT NOT NULL DEFAULT 'APPROVED',
            created_at REAL NOT NULL
        );

        CREATE TABLE IF NOT EXISTS acquired_resources (
            id TEXT PRIMARY KEY,
            source_id TEXT NOT NULL,
            url TEXT NOT NULL,
            canonical_url TEXT NOT NULL,
            content_hash TEXT NOT NULL,
            content_type TEXT NOT NULL,
            snapshot_path TEXT NOT NULL,
            retrieved_at REAL NOT NULL,
            extraction_status TEXT NOT NULL,
            FOREIGN KEY(source_id) REFERENCES research_sources(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS research_findings (
            id TEXT PRIMARY KEY,
            goal_id TEXT NOT NULL,
            research_question TEXT NOT NULL,
            finding_json TEXT NOT NULL,
            epistemic_state TEXT NOT NULL DEFAULT 'EXPLORATION',
            created_at REAL NOT NULL,
            FOREIGN KEY(goal_id) REFERENCES goals(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS model_checkpoints (
            id TEXT PRIMARY KEY,
            model_id TEXT NOT NULL,
            parent_checkpoint_id TEXT,
            checkpoint_path TEXT NOT NULL,
            training_method TEXT NOT NULL,
            evaluation_json TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'EVALUATED',
            created_at REAL NOT NULL
        );

        CREATE TABLE IF NOT EXISTS strategy_stats (
            strategy TEXT NOT NULL,
            task_type TEXT NOT NULL,
            attempts INTEGER NOT NULL DEFAULT 0,
            successes INTEGER NOT NULL DEFAULT 0,
            total_reward REAL NOT NULL DEFAULT 0.0,
            total_runtime REAL NOT NULL DEFAULT 0.0,
            limitations_json TEXT NOT NULL DEFAULT '[]',
            updated_at REAL NOT NULL,
            PRIMARY KEY(strategy, task_type)
        );

        CREATE TABLE IF NOT EXISTS apex_sessions (
            session_id TEXT PRIMARY KEY,
            goal_id TEXT NOT NULL,
            benchmark_id TEXT NOT NULL,
            benchmark_version TEXT NOT NULL,
            status TEXT NOT NULL,
            checkpoint_json TEXT NOT NULL,
            started_at REAL NOT NULL,
            updated_at REAL NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_benchmark_runs_bm ON benchmark_runs(benchmark_id, benchmark_version, split);
        CREATE INDEX IF NOT EXISTS idx_candidates_goal ON candidates(goal_id);
        CREATE INDEX IF NOT EXISTS idx_experiments_cand ON experiment_runs(candidate_id);
        CREATE INDEX IF NOT EXISTS idx_acquired_hash ON acquired_resources(content_hash);
        CREATE INDEX IF NOT EXISTS idx_findings_goal_state ON research_findings(goal_id, epistemic_state);
        """,
    ),
]


class ApexDatabase:
    """Transactional SQLite store with explicit versioned migrations."""

    def __init__(self, db_path: pathlib.Path | str | None = None) -> None:
        self.db_path = pathlib.Path(db_path or DEFAULT_APEX_DB)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.migrate()

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def migrate(self) -> int:
        with self.connect() as conn:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS schema_migrations (version INTEGER PRIMARY KEY, applied_at REAL NOT NULL)"
            )
            applied = {
                row["version"]
                for row in conn.execute("SELECT version FROM schema_migrations").fetchall()
            }
            latest = max(applied) if applied else 0
            for version, sql in MIGRATIONS:
                if version not in applied:
                    conn.executescript(sql)
                    conn.execute(
                        "INSERT OR IGNORE INTO schema_migrations(version, applied_at) VALUES (?, ?)",
                        (version, time.time()),
                    )
                    latest = max(latest, version)
            return latest
