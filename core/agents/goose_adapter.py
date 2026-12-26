#!/usr/bin/env python3
"""
Goose General-Purpose Tool Agent Adapter (Phase F)
==================================================
Integrates with Block's Goose CLI (Apache-2.0 License) when installed,
enforcing read-only / human-approval boundaries and workspace isolation.
Falls back to HYDRA's `ToolPlanner` when Goose CLI is not installed.
"""

import shutil
import subprocess
from typing import Tuple

from core.agents.base import (
    AgentExecutionRequest,
    AgentExecutionResult,
    BaseAgentAdapter,
    check_human_approval_required,
)
from core.tool_planner import ToolPlanner


class GooseAdapter(BaseAgentAdapter):
    name = "goose"
    license = "Apache-2.0 (block/goose)"

    def is_available(self) -> Tuple[bool, str]:
        if shutil.which("goose"):
            return True, "Goose CLI binary found on PATH"
        return False, "Goose CLI not installed on PATH; HYDRA ToolPlanner fallback active"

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

        goose_bin = shutil.which("goose")
        if goose_bin and not req.read_only:
            try:
                proc = subprocess.run(
                    [goose_bin, "run", "--text", req.task],
                    cwd=str(req.workspace_root),
                    capture_output=True,
                    text=True,
                    timeout=req.timeout_sec,
                )
                return AgentExecutionResult(
                    success=(proc.returncode == 0),
                    agent_name=self.name,
                    mode="native_cli",
                    output=proc.stdout[:4000],
                    error=proc.stderr[:1000] if proc.returncode != 0 else "",
                )
            except Exception as err:
                return AgentExecutionResult(
                    success=False,
                    agent_name=self.name,
                    mode="native_cli",
                    output="",
                    error=str(err),
                )

        plan = ToolPlanner.create_plan_for_task(req.task)
        res = await ToolPlanner.execute_plan(plan)
        return AgentExecutionResult(
            success=bool(res.get("success")),
            agent_name=self.name,
            mode="hydra_fallback",
            output=f"ToolPlanner completed {res.get('completed_steps')}/{res.get('total_steps')} steps.",
        )
