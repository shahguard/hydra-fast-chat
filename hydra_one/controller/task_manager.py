"""HYDRA ONE SQLite Task-State Persistence (`hydra_one/controller/task_manager.py`)."""

from __future__ import annotations

import json
import pathlib
import sqlite3
import time
from contextlib import contextmanager
from typing import Any, Dict, Iterator, Optional

DEFAULT_TASKS_DB = pathlib.Path(__file__).resolve().parent.parent.parent / "data" / "hydra_one_tasks.db"


class TaskManager:
    """Persists active task state in SQLite across model unload/load cycles."""

    def __init__(self, db_path: Optional[pathlib.Path | str] = None) -> None:
        self.db_path = pathlib.Path(db_path or DEFAULT_TASKS_DB)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS hydra_one_tasks (
                    task_id TEXT PRIMARY KEY,
                    objective TEXT NOT NULL,
                    state TEXT NOT NULL,
                    active_model TEXT NOT NULL,
                    plan_text TEXT NOT NULL DEFAULT '',
                    specialist_result_json TEXT NOT NULL DEFAULT '{}',
                    final_result TEXT NOT NULL DEFAULT '',
                    metrics_json TEXT NOT NULL DEFAULT '{}',
                    updated_at REAL NOT NULL
                )
                """
            )

    def save_state(
        self,
        *,
        task_id: str,
        objective: str,
        state: str,
        active_model: str,
        plan_text: str = "",
        specialist_result: Optional[Dict[str, Any]] = None,
        final_result: str = "",
        metrics: Optional[Dict[str, Any]] = None,
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO hydra_one_tasks(
                    task_id, objective, state, active_model, plan_text,
                    specialist_result_json, final_result, metrics_json, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    task_id,
                    objective,
                    state,
                    active_model,
                    plan_text,
                    json.dumps(specialist_result or {}),
                    final_result,
                    json.dumps(metrics or {}),
                    time.time(),
                ),
            )

    def get_task(self, task_id: str) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM hydra_one_tasks WHERE task_id = ?", (task_id,)).fetchone()
            if not row:
                return None
            return {
                "task_id": row["task_id"],
                "objective": row["objective"],
                "state": row["state"],
                "active_model": row["active_model"],
                "plan_text": row["plan_text"],
                "specialist_result": json.loads(row["specialist_result_json"]),
                "final_result": row["final_result"],
                "metrics": json.loads(row["metrics_json"]),
                "updated_at": row["updated_at"],
            }
