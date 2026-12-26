"""HYDRA APEX Session Manager & Five-Hour Resource Guard (Section 11).

Supports configurable runtime/experiment limits, RAM monitoring, pause/resume/stop,
and durable checkpointing & recovery in SQLite (`apex_sessions`).
"""

from __future__ import annotations

import ctypes
import json
import time
import uuid
from dataclasses import asdict, dataclass
from typing import Any, Dict, Optional

from memory.apex_db import ApexDatabase


@dataclass
class SessionConfig:
    max_runtime_seconds: int = 18000
    max_experiments: int = 100
    max_concurrent_experiments: int = 1
    max_candidate_generation: int = 5
    checkpoint_interval_seconds: int = 300
    allow_model_weight_updates: bool = False
    allow_network_access: bool = True
    require_approved_sources: bool = True
    max_ram_pct: float = 95.0


class _MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [
        ("dwLength", ctypes.c_ulong),
        ("dwMemoryLoad", ctypes.c_ulong),
        ("ullTotalPhys", ctypes.c_ulonglong),
        ("ullAvailPhys", ctypes.c_ulonglong),
        ("ullTotalPageFile", ctypes.c_ulonglong),
        ("ullAvailPageFile", ctypes.c_ulonglong),
        ("ullTotalVirtual", ctypes.c_ulonglong),
        ("ullAvailVirtual", ctypes.c_ulonglong),
        ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
    ]


def get_host_ram_status() -> Dict[str, Any]:
    try:
        stat = _MEMORYSTATUSEX()
        stat.dwLength = ctypes.sizeof(_MEMORYSTATUSEX)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat))
        total_mb = round(stat.ullTotalPhys / (1024 * 1024), 1)
        avail_mb = round(stat.ullAvailPhys / (1024 * 1024), 1)
        used_mb = round(total_mb - avail_mb, 1)
        return {"total_mb": total_mb, "used_mb": used_mb, "avail_mb": avail_mb, "load_pct": int(stat.dwMemoryLoad)}
    except Exception:
        return {"total_mb": 0.0, "used_mb": 0.0, "avail_mb": 0.0, "load_pct": 0}


class SessionManager:
    """Manages resumable APEX learning sessions and resource stop conditions."""

    def __init__(self, db: Optional[ApexDatabase] = None) -> None:
        self.db = db or ApexDatabase()

    def create_session(
        self,
        *,
        goal_id: str,
        benchmark_id: str,
        benchmark_version: str,
        config: Optional[SessionConfig] = None,
        session_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        sid = session_id or f"APEX-{uuid.uuid4().hex[:8].upper()}"
        cfg = config or SessionConfig()
        now = time.time()
        checkpoint = {
            "config": asdict(cfg),
            "experiments_completed": 0,
            "experiments_failed": 0,
            "best_candidate_id": None,
            "best_score": None,
            "baseline_score": None,
            "iteration": 0,
            "active_research_question": "",
            "stop_reason": "",
            "elapsed_before_pause": 0.0,
        }
        with self.db.connect() as conn:
            conn.execute(
                """
                INSERT INTO apex_sessions(session_id, goal_id, benchmark_id, benchmark_version, status, checkpoint_json, started_at, updated_at)
                VALUES (?, ?, ?, ?, 'RUNNING', ?, ?, ?)
                """,
                (sid, goal_id, benchmark_id, benchmark_version, json.dumps(checkpoint), now, now),
            )
        return self.get_session(sid) or {}

    def get_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        with self.db.connect() as conn:
            row = conn.execute("SELECT * FROM apex_sessions WHERE session_id = ?", (session_id,)).fetchone()
            if not row:
                return None
            return {
                "session_id": row["session_id"],
                "goal_id": row["goal_id"],
                "benchmark_id": row["benchmark_id"],
                "benchmark_version": row["benchmark_version"],
                "status": row["status"],
                "checkpoint": json.loads(row["checkpoint_json"]),
                "started_at": row["started_at"],
                "updated_at": row["updated_at"],
            }

    def save_checkpoint(self, session_id: str, updates: Dict[str, Any], status: Optional[str] = None) -> Dict[str, Any]:
        sess = self.get_session(session_id)
        if not sess:
            raise KeyError(f"Session {session_id} not found")
        ckpt = {**sess["checkpoint"], **updates}
        new_status = status or sess["status"]
        with self.db.connect() as conn:
            conn.execute(
                "UPDATE apex_sessions SET status = ?, checkpoint_json = ?, updated_at = ? WHERE session_id = ?",
                (new_status, json.dumps(ckpt), time.time(), session_id),
            )
        return self.get_session(session_id) or {}

    def pause(self, session_id: str) -> Dict[str, Any]:
        return self.save_checkpoint(session_id, {}, status="PAUSED")

    def resume(self, session_id: str) -> Dict[str, Any]:
        return self.save_checkpoint(session_id, {}, status="RUNNING")

    def stop(self, session_id: str, reason: str = "Stopped by user") -> Dict[str, Any]:
        return self.save_checkpoint(session_id, {"stop_reason": reason}, status="STOPPED")

    def check_stop_condition(self, session_id: str, *, simulated_elapsed_seconds: Optional[float] = None) -> tuple[bool, str]:
        sess = self.get_session(session_id)
        if not sess:
            return True, "Session not found"
        if sess["status"] in {"PAUSED", "STOPPED", "COMPLETED"}:
            return True, f"Session status is {sess['status']}"

        ckpt = sess["checkpoint"]
        cfg = ckpt.get("config", {})
        elapsed = simulated_elapsed_seconds if simulated_elapsed_seconds is not None else (time.time() - sess["started_at"])
        if elapsed >= float(cfg.get("max_runtime_seconds", 18000)):
            return True, f"Runtime limit reached ({round(elapsed, 1)}s >= {cfg.get('max_runtime_seconds')}s)"
        if int(ckpt.get("experiments_completed", 0)) >= int(cfg.get("max_experiments", 100)):
            return True, f"Experiment limit reached ({ckpt.get('experiments_completed')} >= {cfg.get('max_experiments')})"
        ram = get_host_ram_status()
        if ram["load_pct"] > 0 and ram["load_pct"] >= float(cfg.get("max_ram_pct", 99.0)):
            return True, f"RAM limit reached ({ram['load_pct']}%)"
        return False, ""
