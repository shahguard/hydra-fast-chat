"""
HYDRA — Hierarchical Yielding Dynamic Routing Architecture
==========================================================
LangGraph-based state machine that routes user queries to the
appropriate expert model based on 7-way intent classification.

Graph structure:
    [START] -> router_node
                |
    ┌───────────┼─────────────┬──────────────┬─────────┬─────────┬──────────┐
    v           v             v              v         v         v          v
   math       code      long_context       local    general   vision    tool_use
    |           |             |              |         |         |          |
    └───────────┴─────────────┴──────────────┴─────────┴─────────┴──────────┘
                                     v
                                [END] -> final_response
"""

import os
import sys

from core.config import c
from core.router_node import router_node
from core.expert_nodes import (
    expert_math_node,
    expert_code_node,
    expert_long_context_node,
    expert_local_node,
    expert_general_node,
    expert_vision_node,
    expert_tool_node,
)

# ──────────────────────────────────────────────────────────────────────
# LANGGRAPH IMPORTS
# ──────────────────────────────────────────────────────────────────────
from langgraph.graph import StateGraph, END
from typing import TypedDict, List, Optional


# ──────────────────────────────────────────────────────────────────────
# STATE DEFINITION
# ──────────────────────────────────────────────────────────────────────

class HydraState(TypedDict):
    """Core state dictionary for the HYDRA routing workflow."""
    specification_query: str       # The original user prompt
    target_expert: str             # Destination: math/code/long_context/local/general/vision/tool_use
    routing_history: List[str]     # Traversed nodes for debugging
    final_response: str            # The expert's output


# ──────────────────────────────────────────────────────────────────────
# CONDITIONAL EDGE: ROUTER -> EXPERT
# ──────────────────────────────────────────────────────────────────────

def route_to_expert(state: HydraState) -> str:
    """
    Reads target_expert from state and returns the next node to execute.
    """
    expert = state.get("target_expert", "general")
    valid_nodes = ["math", "code", "long_context", "local", "general", "vision", "tool_use"]
    result = expert if expert in valid_nodes else "general"
    print(f"  {c('CYAN', '[Graph Router]')} Conditional edge -> {c('BOLD', result.upper())}")
    return result


# ──────────────────────────────────────────────────────────────────────
# BUILD THE GRAPH
# ──────────────────────────────────────────────────────────────────────

def build_hydra_graph() -> StateGraph:
    """
    Construct the LangGraph StateGraph with 7 expert branches.
    """
    workflow = StateGraph(HydraState)

    # ── Add nodes ──
    workflow.add_node("router", router_node)
    workflow.add_node("math", expert_math_node)
    workflow.add_node("code", expert_code_node)
    workflow.add_node("long_context", expert_long_context_node)
    workflow.add_node("local", expert_local_node)
    workflow.add_node("general", expert_general_node)
    workflow.add_node("vision", expert_vision_node)
    workflow.add_node("tool_use", expert_tool_node)

    # ── Set entry point ──
    workflow.set_entry_point("router")

    # ── Add conditional routing edges ──
    workflow.add_conditional_edges(
        "router",
        route_to_expert,
        {
            "math": "math",
            "code": "code",
            "long_context": "long_context",
            "local": "local",
            "general": "general",
            "vision": "vision",
            "tool_use": "tool_use",
        },
    )

    # ── All experts route to END ──
    workflow.add_edge("math", END)
    workflow.add_edge("code", END)
    workflow.add_edge("long_context", END)
    workflow.add_edge("local", END)
    workflow.add_edge("general", END)
    workflow.add_edge("vision", END)
    workflow.add_edge("tool_use", END)

    return workflow


# Pre-compiled application instance
hydra_app = build_hydra_graph().compile()