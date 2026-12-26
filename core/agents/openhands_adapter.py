#!/usr/bin/env python3
"""
OpenHands Software Engineering Agent Adapter (Phase F)
======================================================
Integrates with OpenHands (MIT License) via `OPENHANDS_API_BASE` or `openhands` CLI
when available, and enforces workspace isolation + human approval gates.
If OpenHands runtime (which typically requires Docker/Linux) is unavailable on Windows,
honestly reports status and delegates to HYDRA's native `HydraAutonomousAgent`.
"""

import os
import shutil
import subprocess
from typing import Tuple
import httpx

from core.agents.base import (
    AgentExecutionRequest,
    AgentExecutionResult,
    BaseAgentAdapter,
    check_human_approval_required,
)
from core.agent import HydraAutonomousAgent


class OpenHandsAdapter(BaseAgentAdapter):
    name = "openhands"
    license = "MIT (All-Hands-AI/OpenHands)"

    def is_available(self) -> Tuple[bool, str]:
        if os.environ.get("OPENHANDS_API_BASE"):
            return True, f"OpenHands REST API configured ({os.environ['OPENHANDS_API_BASE']})"
        if shutil.which("openhands"):
            return True, "OpenHands CLI binary found on PATH"
        return False, "OpenHands CLI/API not installed (Docker/WSL2 recommended on Windows); HYDRA native SWE fallback active"

    async def execute(self, req: AgentExecutionRequest) -> AgentExecutionResult:
        needs_approval, msg = check_human_approval_required(req)
        if needs_approval:
            return AgentExecutionResult(
                success=False,
                agent_name=self.name,
                mode="blocked",
                output="",
                requires_approval=True,
                error=msg,
            )

        api_base = os.environ.get("OPENHANDS_API_BASE", "").rstrip("/")
        if api_base and os.environ.get("HYDRA_MODE", "").lower() != "offline":
            try:
                async with httpx.AsyncClient(timeout=req.timeout_sec) as client:
                    r = await client.post(
                        f"{api_base}/api/conversations",
                        json={"initial_user_msg": req.task},
                        headers={"Authorization": f"Bearer {os.environ.get('OPENHANDS_API_KEY', '')}"},
                    )
                if r.status_code in (200, 201):
                    return AgentExecutionResult(
                        success=True,
                        agent_name=self.name,
                        mode="remote_api",
                        output=r.text[:4000],
                    )
            except Exception as err:
                return AgentExecutionResult(
                    success=False,
                    agent_name=self.name,
                    mode="remote_api",
                    output="",
                    error=f"OpenHands API error: {err}",
                )

        # Fallback to HYDRA's native autonomous engineering agent in isolated workspace
        agent = HydraAutonomousAgent(workspace_root=req.workspace_root)
        res = await agent.execute_task(req.task, read_only=req.read_only)
        return AgentExecutionResult(
            success=(res.get("status") == "completed"),
            agent_name=self.name,
            mode="hydra_fallback",
            output=str(res.get("final_answer", "")),
            error="; ".join(res.get("errors", [])),
        )
