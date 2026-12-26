#!/usr/bin/env python3
"""
HYDRA Agent Ecosystem Base & Permission Boundary (Phase F)
==========================================================
Defines the common adapter contract, human-approval gates for sensitive
operations, and workspace-isolated execution policies.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple
import pathlib

SENSITIVE_PATTERNS = ("write", "delete", "remove", "rm ", "drop ", "git push", "install", "exec", "shell")


@dataclass
class AgentExecutionRequest:
    task: str
    workspace_root: pathlib.Path
    read_only: bool = True
    approved_by_human: bool = False
    timeout_sec: float = 60.0
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class AgentExecutionResult:
    success: bool
    agent_name: str
    mode: str  # native_cli | remote_api | hydra_fallback | blocked
    output: str
    requires_approval: bool = False
    error: str = ""
    artifacts: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "success": self.success,
            "agent_name": self.agent_name,
            "mode": self.mode,
            "output": self.output,
            "requires_approval": self.requires_approval,
            "error": self.error,
            "artifacts": self.artifacts,
        }


def check_human_approval_required(req: AgentExecutionRequest) -> Tuple[bool, str]:
    """Enforce human approval gate for mutating or shell-level requests."""
    if not req.read_only and not req.approved_by_human:
        return True, "Mutating agent execution requires explicit human approval (`approved_by_human=True`)."
    t_lower = req.task.lower()
    if any(p in t_lower for p in SENSITIVE_PATTERNS) and not req.approved_by_human:
        return True, f"Sensitive operation detected in task; human approval required before execution."
    return False, ""


class BaseAgentAdapter(ABC):
    name: str = "base"
    license: str = "unknown"

    @abstractmethod
    def is_available(self) -> Tuple[bool, str]:
        pass

    @abstractmethod
    async def execute(self, req: AgentExecutionRequest) -> AgentExecutionResult:
        pass
