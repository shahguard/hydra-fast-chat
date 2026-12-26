#!/usr/bin/env python3
"""
HYDRA V3.2 Unified Agent Orchestrator (Phase 5 & Phase 9)
=========================================================
Integrates all V3.2 subsystems into one coherent workflow:
  USER REQUEST -> INTENT & REQUIREMENTS -> TASK CLASSIFICATION -> SKILL DISCOVERY ->
  PLANNING & TASK LEDGER -> MODEL & AGENT ROUTING -> TOOL EXECUTION ->
  RESEARCH / CODING / MATHEMATICS -> INDEPENDENT VERIFICATION ->
  ERROR CORRECTION -> FINAL ANSWER WITH EVIDENCE.
"""

import asyncio
import pathlib
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from core.architecture_router import multi_arch_router, RoutingConstraints
from core.task_ledger import TaskLedger, LedgerTask, enforce_quality_first_model
from core.skill_registry import skill_registry
from core.providers import provider_manager
from core.providers.base import ProviderRequest
from core.verification_engine import verification_engine, VerificationReport
from core.math_engine import math_engine
from core.research_engine import research_engine
from core.semantic_code import semantic_code_engine
from core.integrations.context7_client import context7_client
from core.tools.filesystem_tools import execute_python_sandboxed


@dataclass
class AgentSpec:
    role: str
    responsibility: str
    allowed_tools: List[str]
    preferred_provider: str  # qwen | deepseek | local_python
    acceptance_criteria: str
    handoff_target: str = "verifier"


SPECIALIZED_AGENTS: Dict[str, AgentSpec] = {
    "architect": AgentSpec(
        role="architect",
        responsibility="System design, requirements analysis, and subtask decomposition",
        allowed_tools=["semantic_code", "memory_store"],
        preferred_provider="qwen",
        acceptance_criteria="Produces explicit subtask plan with non-empty acceptance criteria.",
    ),
    "software_engineer": AgentSpec(
        role="software_engineer",
        responsibility="TDD implementation, minimal diffs, and unit test execution",
        allowed_tools=["semantic_code", "context7_docs", "sandboxed_python_runner"],
        preferred_provider="qwen",
        acceptance_criteria="Valid Python AST and passing sandboxed execution tests.",
    ),
    "debugger": AgentSpec(
        role="debugger",
        responsibility="Reproduce failure, trace root cause, and verify minimal fix",
        allowed_tools=["semantic_code", "sandboxed_python_runner"],
        preferred_provider="qwen",
        acceptance_criteria="Root cause identified and reproduction test passes.",
    ),
    "researcher": AgentSpec(
        role="researcher",
        responsibility="Primary-source academic & technical retrieval with citation provenance",
        allowed_tools=["research_engine", "context7_docs"],
        preferred_provider="qwen",
        acceptance_criteria="All citations match retrieved SourceRecords; unknowns flagged.",
    ),
    "mathematician": AgentSpec(
        role="mathematician",
        responsibility="Symbolic algebra, SMT proofs, counterexamples, and numeric checks",
        allowed_tools=["math_engine", "calculator"],
        preferred_provider="deepseek",
        acceptance_criteria="Checked via SymPy, Z3, or AST calculator with explicit evidence_level.",
    ),
    "verifier": AgentSpec(
        role="verifier",
        responsibility="Independent claim verification, contradiction detection, and abstention",
        allowed_tools=["verification_engine", "math_engine"],
        preferred_provider="qwen",
        acceptance_criteria="VerificationReport lists checks_performed and claim statuses.",
        handoff_target="lead_synthesizer",
    ),
    "security_auditor": AgentSpec(
        role="security_auditor",
        responsibility="Auth, RBAC, path traversal, injection, and credential redaction checks",
        allowed_tools=["semantic_code", "security_policy"],
        preferred_provider="qwen",
        acceptance_criteria="Security boundaries verified without secret exposure.",
    ),
    "browser_tester": AgentSpec(
        role="browser_tester",
        responsibility="Isolated Playwright MCP UI inspection and DOM verification",
        allowed_tools=["playwright_mcp"],
        preferred_provider="qwen",
        acceptance_criteria="Zero uncaught console errors and expected DOM elements verified.",
    ),
}


class HydraV32Orchestrator:
    """Single coherent orchestrator unifying planning, skills, agents, tools, and verification."""

    def __init__(self, workspace_root: Optional[pathlib.Path] = None):
        self.workspace_root = pathlib.Path(workspace_root or pathlib.Path(__file__).resolve().parent.parent)

    def _select_agent(self, intent: str, query: str) -> AgentSpec:
        q = query.lower()
        if any(k in q for k in ("debug", "traceback", "failing", "crash", "bug")):
            return SPECIALIZED_AGENTS["debugger"]
        if any(k in q for k in ("research", "paper", "arxiv", "citation", "literature")):
            return SPECIALIZED_AGENTS["researcher"]
        if any(k in q for k in ("security", "vulnerability", "traversal", "injection", "rbac")):
            return SPECIALIZED_AGENTS["security_auditor"]
        if any(k in q for k in ("browser", "playwright", "screenshot", "ui test")):
            return SPECIALIZED_AGENTS["browser_tester"]
        if intent == "math" or any(k in q for k in ("prove", "counterexample", "equation", "solve")):
            return SPECIALIZED_AGENTS["mathematician"]
        if intent == "code" or any(k in q for k in ("write", "implement", "function", "refactor")):
            return SPECIALIZED_AGENTS["software_engineer"]
        return SPECIALIZED_AGENTS["architect"]

    async def execute(
        self,
        user_request: str,
        require_evidence: bool = False,
        read_only: bool = True,
        provider_override: Optional[str] = None,
    ) -> Dict[str, Any]:
        t0 = time.time()

        # 1-3. Intent, Classification & Skill Discovery
        route = multi_arch_router.route(user_request, RoutingConstraints())
        agent = self._select_agent(route.intent, user_request)
        active_skills = skill_registry.activate_for_request(user_request, intent=route.intent, max_skills=2)

        # 4. Planning & Task Ledger (Plan-Gate)
        ledger = TaskLedger(objective=user_request, constraints=["read_only=" + str(read_only)])
        ledger.add_task(LedgerTask(
            task_id="T1",
            title=f"Execute {agent.role} task",
            acceptance_criteria=agent.acceptance_criteria,
            assigned_agent=agent.role,
            required_tools=agent.allowed_tools,
        ))
        ledger.add_task(LedgerTask(
            task_id="T2",
            title="Independent verification",
            acceptance_criteria="IndependentVerificationEngine produces VerificationReport with checks_performed.",
            assigned_agent="verifier",
            required_tools=["verification_engine"],
            depends_on=["T1"],
        ))
        ok_gate, gate_msg = ledger.validate_plan_gate()
        if not ok_gate:
            return {"success": False, "error": gate_msg}

        # 5. Tool & Domain Pre-Grounding (Research / Semantic Code / Math)
        ledger.start_task("T1")
        sources: List[Dict[str, Any]] = []
        oracle_notes: List[str] = []

        if agent.role == "researcher":
            from core.offline_guard import is_offline_only
            rep = await research_engine.compile_research_report(
                user_request,
                workspace_root=self.workspace_root,
                include_online=(not is_offline_only()),
            )
            sources = rep["sources"]
            oracle_notes.append(f"Retrieved {len(sources)} {'local-only' if is_offline_only() else 'primary/local'} sources.")
        elif agent.role in ("software_engineer", "debugger"):
            idx_stats = semantic_code_engine.index_workspace()
            oracle_notes.append(f"SemanticCodeEngine indexed {idx_stats['files']} files / {idx_stats['symbols']} symbols.")

        # 6. Model Selection (consolidated to single local llamacpp provider)
        chosen_provider = provider_override if (provider_override and provider_override in provider_manager.adapters) else "llamacpp"
        skill_ctx = "\n\n".join(s.to_prompt_block() for s in active_skills)
        src_ctx = "\n".join(f"- [{s['id']}] {s['title']} ({s['publication_date']}): {s['url']}" for s in sources[:3])
        sys_msg = (
            f"You are HYDRA's {agent.role}. Responsibility: {agent.responsibility}.\n"
            f"Acceptance criteria: {agent.acceptance_criteria}\n"
            + (f"\nActive Skills:\n{skill_ctx}\n" if skill_ctx else "")
            + (f"\nRetrieved Sources (cite ONLY these):\n{src_ctx}\n" if src_ctx else "")
        )

        adapter = provider_manager.get_adapter(chosen_provider)
        req_timeout = 90.0 if chosen_provider == "llamacpp" else 30.0
        resp = await adapter.generate(
            ProviderRequest(
                messages=[{"role": "system", "content": sys_msg}, {"role": "user", "content": user_request}],
                max_tokens=500,
                timeout=req_timeout,
            ),
            max_retries=1,
        )
        if not resp.success:
            ledger.fail_task("T1", resp.error_message)
            return {
                "success": False,
                "error": resp.error_message,
                "ledger": ledger.completion_summary(),
            }

        ledger.complete_task("T1", evidence=[f"{resp.provider}/{resp.model} generated response ({resp.usage.total_tokens} tokens)"])

        # 7. Independent Verification & Error Correction
        ledger.start_task("T2")
        vrep: VerificationReport = verification_engine.verify_response(
            resp.content,
            sources=sources,
            require_evidence=require_evidence,
        )

        # Single bounded error-correction pass if disputed
        final_answer = resp.content
        if vrep.overall_status == "disputed_or_contradictory" and not vrep.abstained:
            fix_prompt = (
                f"Independent verification found issues in your draft:\n"
                f"Contradictions: {vrep.contradictions}\n"
                f"Claims: {[c.notes for c in vrep.claims if c.notes]}\n"
                f"Revise your answer to resolve these errors.\n\nOriginal request: {user_request}\nDraft:\n{resp.content}"
            )
            fix_resp = await adapter.generate(ProviderRequest(messages=[{"role": "user", "content": fix_prompt}], max_tokens=500, timeout=30.0))
            if fix_resp.success:
                final_answer = fix_resp.content
                vrep = verification_engine.verify_response(final_answer, sources=sources, require_evidence=require_evidence)

        is_verified = (not vrep.abstained) and (vrep.overall_status in ("verified_independently", "supported_by_evidence"))
        if is_verified:
            ledger.complete_task("T1", evidence=vrep.checks_performed, verified=True)
        ledger.complete_task("T2", evidence=vrep.checks_performed, verified=is_verified)

        return {
            "success": True,
            "agent_role": agent.role,
            "provider": resp.provider,
            "model": resp.model,
            "active_skills": [s.name for s in active_skills],
            "oracle_notes": oracle_notes,
            "sources": sources,
            "final_answer": final_answer,
            "verification": vrep.to_dict(),
            "ledger": ledger.completion_summary(),
            "latency_ms": round((time.time() - t0) * 1000, 2),
        }


orchestrator_v32 = HydraV32Orchestrator()
