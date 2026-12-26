#!/usr/bin/env python3
"""HYDRA Agent Ecosystem Registry (Phase F)."""

from typing import Dict, Any
from core.agents.base import AgentExecutionRequest, AgentExecutionResult, BaseAgentAdapter
from core.agents.openhands_adapter import OpenHandsAdapter
from core.agents.goose_adapter import GooseAdapter
from core.agents.opencode_mcp_adapter import OpenCodeAdapter, McpEcosystemAdapter


class AgentEcosystem:
    def __init__(self):
        self.adapters: Dict[str, BaseAgentAdapter] = {
            "openhands": OpenHandsAdapter(),
            "goose": GooseAdapter(),
            "opencode": OpenCodeAdapter(),
            "mcp": McpEcosystemAdapter(),
        }

    def status_report(self) -> Dict[str, Dict[str, Any]]:
        out: Dict[str, Dict[str, Any]] = {}
        for name, ad in self.adapters.items():
            ok, msg = ad.is_available()
            out[name] = {"available": ok, "license": ad.license, "status": msg}
        return out

    async def run(self, agent_name: str, req: AgentExecutionRequest) -> AgentExecutionResult:
        ad = self.adapters.get(agent_name.lower())
        if not ad:
            return AgentExecutionResult(
                success=False,
                agent_name=agent_name,
                mode="blocked",
                output="",
                error=f"Unknown agent '{agent_name}'. Available: {list(self.adapters.keys())}",
            )
        return await ad.execute(req)


agent_ecosystem = AgentEcosystem()
