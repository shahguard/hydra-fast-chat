"""HYDRA APEX Local Dashboard API Router (Section 15).

Exposes read/control endpoints for the APEX UI without allowing silent
objective modification or model-weight training.
"""

from __future__ import annotations

import json
import pathlib
from typing import Any, Dict, List, Optional

from learning.session_manager import SessionConfig, SessionManager, get_host_ram_status
from memory.apex_db import ApexDatabase

REPORTS_DIR = pathlib.Path(__file__).resolve().parent.parent / "reports"


def get_apex_dashboard_state(db: Optional[ApexDatabase] = None) -> Dict[str, Any]:
    db = db or ApexDatabase()
    with db.connect() as conn:
        goal = conn.execute("SELECT * FROM goals ORDER BY updated_at DESC LIMIT 1").fetchone()
        bm = conn.execute("SELECT id, version, created_at FROM benchmarks ORDER BY created_at DESC LIMIT 1").fetchone()
        base = conn.execute(
            "SELECT reward, metrics_json FROM benchmark_runs WHERE is_baseline = 1 ORDER BY created_at DESC LIMIT 1"
        ).fetchone()
        sess = conn.execute("SELECT * FROM apex_sessions ORDER BY updated_at DESC LIMIT 1").fetchone()
        exps = conn.execute(
            "SELECT id, candidate_id, status, exit_code, runtime_seconds, memory_peak_mb, failure_category, created_at FROM experiment_runs ORDER BY created_at DESC LIMIT 20"
        ).fetchall()
        cands = conn.execute(
            "SELECT id, approach, hypothesis, status, created_at FROM candidates ORDER BY created_at DESC LIMIT 20"
        ).fetchall()
        srcs = conn.execute("SELECT id, name, base_url, status FROM research_sources ORDER BY created_at DESC").fetchall()
        strats = conn.execute("SELECT * FROM strategy_stats ORDER BY updated_at DESC").fetchall()

    reports: List[str] = []
    if REPORTS_DIR.exists():
        reports = sorted([p.name for p in REPORTS_DIR.glob("session_*.json")], reverse=True)[:10]

    sess_ckpt = json.loads(sess["checkpoint_json"]) if sess else {}
    return {
        "goal": json.loads(goal["objective_json"]) if goal else None,
        "benchmark": dict(bm) if bm else None,
        "baseline_score": base["reward"] if base else None,
        "session": {
            "session_id": sess["session_id"],
            "status": sess["status"],
            "checkpoint": sess_ckpt,
        } if sess else None,
        "experiments": [dict(r) for r in exps],
        "candidates": [dict(r) for r in cands],
        "sources": [dict(r) for r in srcs],
        "strategies": [dict(r) for r in strats],
        "reports": reports,
        "ram": get_host_ram_status(),
        "model_weights_updated": False,
    }


def handle_apex_api(method: str, path: str, body: Dict[str, Any], db: Optional[ApexDatabase] = None) -> tuple[int, Dict[str, Any]]:
    db = db or ApexDatabase()
    sm = SessionManager(db)

    if method == "GET" and path == "/api/apex/state":
        return 200, get_apex_dashboard_state(db)

    if method == "GET" and path == "/api/apex/reports":
        name = str(body.get("name", ""))
        if name and "/" not in name and "\\" not in name:
            p = REPORTS_DIR / name
            if p.exists():
                return 200, json.loads(p.read_text(encoding="utf-8"))
        files = sorted([p.name for p in REPORTS_DIR.glob("session_*.json")], reverse=True) if REPORTS_DIR.exists() else []
        return 200, {"reports": files}

    if method == "POST" and path == "/api/apex/session/control":
        action = str(body.get("action", "")).lower()
        sid = str(body.get("session_id", ""))
        if action == "start":
            goal_id = str(body.get("goal_id", "")).strip()
            bm_id = str(body.get("benchmark_id", "")).strip()
            bm_ver = str(body.get("benchmark_version", "1.0")).strip()
            if not goal_id or not bm_id:
                return 400, {"error": "goal_id and benchmark_id are required"}
            sess = sm.create_session(goal_id=goal_id, benchmark_id=bm_id, benchmark_version=bm_ver, config=SessionConfig())
            return 200, sess
        if not sid:
            return 400, {"error": "session_id is required"}
        if action == "pause":
            return 200, sm.pause(sid)
        if action == "resume":
            return 200, sm.resume(sid)
        if action == "stop":
            return 200, sm.stop(sid, reason=str(body.get("reason", "Stopped from dashboard")))
        return 400, {"error": f"Unknown action: {action}"}

    return 404, {"error": "Not found"}
