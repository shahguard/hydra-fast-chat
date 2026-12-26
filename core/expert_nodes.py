"""
HYDRA Expert Nodes (Phase 3, 5 & 6)
=====================================
Dispatches domain-specific queries to appropriate expert clusters with
automated multi-provider fallbacks and syntax/semantic verification.
"""

import asyncio
from core.config import c
from core.fallback_engine import execute_resilient_cascade
from core.verifier import ResponseVerifier
from core.telemetry import telemetry
from core.cost_estimator import estimate_tokens, estimate_cost


def _run_expert_node(intent: str, query: str, state: dict) -> dict:
    """Synchronous bridge to asynchronous resilient fallback execution or deterministic tools."""
    detail = state.get("routing_detail", {})
    tool_req = detail.get("tool_required", "none")

    # Fast path 1: Deterministic Calculator Tool
    if tool_req == "calculator" or (intent == "math" and any(op in query for op in "+-*/^×÷") and len(query.split()) < 8):
        from core.calculator import calculator
        calc_res = calculator.evaluate_expression(query.replace("What is", "").replace("what is", "").replace("calculate", "").replace("?", "").strip())
        if calc_res.get("success"):
            out_str = f"Result: {calc_res['result']} (Authoritative Deterministic Calculation)"
            state["final_response"] = out_str
            state.setdefault("routing_history", []).append("deterministic_calculator")
            telemetry.log_event(
                intent="math",
                provider="local_python",
                model="core.calculator",
                latency_ms=0.5,
                tokens_in=estimate_tokens(query),
                tokens_out=estimate_tokens(out_str),
                status="available",
                fallback_used=False,
                verification="passed",
                cost=0.0,
            )
            return state

    # Fast path 2: Multi-step Tool Planning
    if intent == "tool_use":
        from core.tool_planner import ToolPlanner
        plan = ToolPlanner.create_plan_for_task(query)
        plan_res = asyncio.run(ToolPlanner.execute_plan(plan))
        out_str = f"Executed Tool Plan ({plan_res['completed_steps']}/{plan_res['total_steps']} steps completed):\n" + "\n".join([f"- {k}: {v['tool']} -> {v['status']}" for k, v in plan_res.get("trace", {}).items()])
        state["final_response"] = out_str
        state.setdefault("routing_history", []).append("tool_planner")
        telemetry.log_event(
            intent="tool_use",
            provider="local_tools",
            model="core.tool_planner",
            latency_ms=plan_res.get("latency_ms", 1.0),
            tokens_in=estimate_tokens(query),
            tokens_out=estimate_tokens(out_str),
            status="available",
            fallback_used=False,
            verification="passed" if plan_res["success"] else "failed",
            cost=0.0,
        )
        return state

    cfg_intent = intent
    messages = [
        {"role": "system", "content": f"You are HYDRA's specialized expert for domain: {intent}."},
        {"role": "user", "content": query},
    ]

    tokens_in = estimate_tokens(query)
    # Execute resilient cascade with verification
    result = asyncio.run(
        execute_resilient_cascade(
            intent=cfg_intent,
            messages=messages,
            custom_verifier=lambda text: (ResponseVerifier.verify_by_intent(intent, text).is_valid, "verifier failure"),
        )
    )

    tokens_out = estimate_tokens(result.content)
    cost = estimate_cost(result.provider, result.model, tokens_in, tokens_out)

    # Log telemetry
    telemetry.log_event(
        intent=intent,
        provider=result.provider,
        model=result.model,
        latency_ms=result.latency_ms,
        tokens_in=tokens_in,
        tokens_out=tokens_out,
        status=result.status,
        fallback_used=result.fallback_count > 0,
        verification="passed" if result.success else "failed",
        cost=cost,
    )

    state["final_response"] = result.content
    state.setdefault("routing_history", []).append(f"{intent}_expert({result.provider}:{result.model})")
    return state


def expert_math_node(state: dict) -> dict:
    return _run_expert_node("math", state.get("specification_query", ""), state)


def expert_code_node(state: dict) -> dict:
    return _run_expert_node("code", state.get("specification_query", ""), state)


def expert_long_context_node(state: dict) -> dict:
    return _run_expert_node("long_context", state.get("specification_query", ""), state)


def expert_local_node(state: dict) -> dict:
    return _run_expert_node("local", state.get("specification_query", ""), state)


def expert_general_node(state: dict) -> dict:
    return _run_expert_node("general", state.get("specification_query", ""), state)


def expert_vision_node(state: dict) -> dict:
    return _run_expert_node("vision", state.get("specification_query", ""), state)


def expert_tool_node(state: dict) -> dict:
    return _run_expert_node("tool_use", state.get("specification_query", ""), state)