#!/usr/bin/env python3
"""
OpenCode & MCP Ecosystem Adapters (Phase F)
===========================================
Wraps existing `opencode.py` configuration/routing and `core/mcp_runtime.py`
stdio MCP client under the unified Agent Ecosystem interface.
"""

import json
import pathlib
from typing import Any, Dict, Tuple

from core.agents.base import (
    AgentExecutionRequest,
    AgentExecutionResult,
    BaseAgentAdapter,
    check_human_approval_required,
)
from core.mcp_runtime import McpSecurityPolicy


class OpenCodeAdapter(BaseAgentAdapter):
    name = "opencode"
    license = "Project Native (MIT-compatible)"

    def is_available(self) -> Tuple[bool, str]:
        opencode_py = pathlib.Path(__file__).resolve().parent.parent.parent / "opencode.py"
        if opencode_py.exists():
            return True, "OpenCode CLI wrapper available (opencode.py)"
        return False, "opencode.py missing"

    async def execute(self, req: AgentExecutionRequest) -> AgentExecutionResult:
        import opencode
        return AgentExecutionResult(
            success=True,
            agent_name=self.name,
            mode="native_cli",
            output=f"OpenCode v{opencode.VERSION} routing table: {opencode.MODEL_ROUTING}",
        )


class McpEcosystemAdapter(BaseAgentAdapter):
    name = "mcp"
    license = "MIT (Model Context Protocol)"

    def _read_mcp_servers(self) -> Dict[str, Any]:
        mcp_path = pathlib.Path(__file__).resolve().parent.parent.parent / "mcp.json"
        if not mcp_path.exists():
            return {}
        return json.loads(mcp_path.read_text(encoding="utf-8")).get("mcpServers", {})

    def is_available(self) -> Tuple[bool, str]:
        servers = self._read_mcp_servers()
        if servers:
            return True, f"Configured MCP servers: {list(servers.keys())}"
        return False, "No MCP servers configured in mcp.json"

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
        policy = McpSecurityPolicy(allowed_roots=[req.workspace_root])
        servers = self._read_mcp_servers()
        return AgentExecutionResult(
            success=True,
            agent_name=self.name,
            mode="native_cli",
            output=f"MCP sandbox active for {req.workspace_root}; servers={list(servers.keys())}; policy_roots={[str(r) for r in policy.allowed_roots]}",
        )
