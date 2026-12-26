"""
HYDRA Artifact & Task State Persistence Manager (Phase 4)
==========================================================
Provides serializable state tracking, artifact storage, and trace reconstruction
for autonomous engineering workflows.
"""

import os
import sys
import json
import time
import uuid
import pathlib
from dataclasses import dataclass, asdict, field
from typing import List, Dict, Any, Optional

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent
TASKS_DIR = PROJECT_ROOT / "data" / "tasks"
ARTIFACTS_DIR = PROJECT_ROOT / "data" / "artifacts"


@dataclass
class Artifact:
    artifact_id: str
    task_id: str
    created_at: float
    source: str  # e.g., 'calculator', 'mcp_filesystem', 'vision_extractor', 'code_model'
    artifact_type: str  # e.g., 'calculation', 'file_content', 'extracted_schedule', 'code_snippet'
    status: str  # e.g., 'created', 'verified', 'rejected'
    verification: Dict[str, Any]
    payload: Any

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class PlanStep:
    step_id: int
    tool_name: str
    action_description: str
    params: Dict[str, Any]
    depends_on: List[int] = field(default_factory=list)
    status: str = "pending"  # pending, running, completed, failed, skipped, replanned
    output: Optional[Any] = None
    verification: Optional[Dict[str, Any]] = None
    latency_ms: float = 0.0
    error: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class TaskState:
    task_id: str
    user_request: str
    intent: str
    confidence: float
    security_level: int = 0  # 0 = READ_ONLY, 1 = CONTROLLED_WRITE, 2 = EXTERNAL_SIDE_EFFECT
    plan: List[PlanStep] = field(default_factory=list)
    current_step: int = 0
    artifacts: List[Artifact] = field(default_factory=list)
    tool_results: List[Dict[str, Any]] = field(default_factory=list)
    model_results: List[Dict[str, Any]] = field(default_factory=list)
    verification: List[Dict[str, Any]] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    loop_detected: bool = False
    status: str = "initialized"  # initialized, planning, executing, verifying, completed, failed, partial
    created_at: float = field(default_factory=time.time)
    completed_at: Optional[float] = None

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        return data


class TaskStateManager:
    """Manages serialization, disk persistence, and replay of task execution states."""

    def __init__(self):
        TASKS_DIR.mkdir(parents=True, exist_ok=True)
        ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)

    def create_task(self, user_request: str, intent: str = "general", confidence: float = 1.0, security_level: int = 0) -> TaskState:
        task_id = f"task_{uuid.uuid4().hex[:10]}"
        state = TaskState(
            task_id=task_id,
            user_request=user_request,
            intent=intent,
            confidence=confidence,
            security_level=security_level,
        )
        self.save_state(state)
        return state

    def save_state(self, state: TaskState) -> pathlib.Path:
        from core.telemetry import _scrub_secrets
        path = TASKS_DIR / f"{state.task_id}.json"
        raw_json = json.dumps(state.to_dict(), indent=2)
        scrubbed = _scrub_secrets(raw_json)
        path.write_text(scrubbed, encoding="utf-8")
        return path

    def load_state(self, task_id: str) -> Optional[TaskState]:
        clean_id = task_id if task_id.endswith(".json") else f"{task_id}.json"
        path = TASKS_DIR / clean_id
        if not path.exists():
            return None

        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            plan_steps = [PlanStep(**s) for s in data.get("plan", [])]
            artifacts = [Artifact(**a) for a in data.get("artifacts", [])]
            
            data["plan"] = plan_steps
            data["artifacts"] = artifacts
            return TaskState(**data)
        except Exception as e:
            print(f"  [!] Failed to load state for {task_id}: {e}")
            return None

    def add_artifact(
        self,
        state: TaskState,
        source: str,
        artifact_type: str,
        payload: Any,
        verification: Optional[Dict[str, Any]] = None,
    ) -> Artifact:
        art_id = f"art_{uuid.uuid4().hex[:8]}"
        art = Artifact(
            artifact_id=art_id,
            task_id=state.task_id,
            created_at=time.time(),
            source=source,
            artifact_type=artifact_type,
            status="verified" if (verification and verification.get("is_valid")) else "created",
            verification=verification or {"is_valid": True, "verifier": "none"},
            payload=payload,
        )
        state.artifacts.append(art)
        self.save_state(state)
        return art

    def list_recent_tasks(self, limit: int = 15) -> List[Dict[str, Any]]:
        tasks = []
        for p in sorted(TASKS_DIR.glob("task_*.json"), key=os.path.getmtime, reverse=True)[:limit]:
            try:
                d = json.loads(p.read_text(encoding="utf-8"))
                tasks.append({
                    "task_id": d.get("task_id"),
                    "request": d.get("user_request"),
                    "intent": d.get("intent"),
                    "status": d.get("status"),
                    "created_at": d.get("created_at"),
                    "steps": len(d.get("plan", [])),
                })
            except Exception:
                continue
        return tasks


# Global state manager
task_manager = TaskStateManager()
