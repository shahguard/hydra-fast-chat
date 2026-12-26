"""
HYDRA Router Node (Phase 5.5: Hybrid Semantic & Structural Router V2)
=====================================================================
Multi-signal intent classifier combining fast heuristic signals, deep structural
task features, semantic prototype cosine similarity, and calibrated domain scoring.
Supports primary/secondary domain decomposition and execution constraint extraction.
"""

import os
import re
import math
from typing import Dict, Any, List, Optional
from core.config import c
from core.openrouter import query_openrouter
from core.model_registry import registry
from core.task_features import task_feature_extractor, TaskFeatures
from core.semantic_matcher import semantic_matcher

VALID_DOMAINS = ["math", "code", "long_context", "local", "general", "vision", "tool_use"]
SPECIALIST_DOMAINS = ["math", "code", "long_context", "local", "vision", "tool_use"]


def router_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """LangGraph node function for graph routing."""
    messages = state.get("messages", [])
    query = messages[-1].get("content", "") if messages else state.get("user_query", "")
    res = classify_intent_detailed(query)
    intent = res.get("selected", "general")
    return {"target_expert": intent}


def is_pure_arithmetic(query: str) -> bool:
    """Check if query is simple deterministic arithmetic suitable for calculator."""
    q_clean = query.lower().replace("what is", "").replace("calculate", "").replace("solve", "").replace("eval", "").replace("?", "").strip()
    if re.match(r"^[\d\.\s\+\-\*\/\(\)\^\×\÷\%]+$", q_clean) and any(op in q_clean for op in "+-*/^×÷%"):
        return True
    if any(q_clean.startswith(fn) for fn in ["sqrt(", "sin(", "cos(", "log(", "abs("]):
        return True
    return False


def classify_intent_heuristic(query: str) -> str:
    """Convenience single-string routing output."""
    res = classify_intent_detailed_heuristic(query)
    return res["selected"]


def classify_intent_detailed_heuristic(query: str) -> Dict[str, Any]:
    """
    Hybrid Semantic + Structural Router (Router V2).
    Evaluates multi-source evidence:
      1. Structural task features (task_features.py)
      2. Prototype semantic similarity (semantic_matcher.py)
      3. Fast syntactic / arithmetic heuristics
    Computes a normalized domain probability score vector and calibrated confidence.
    """
    q = query.strip()
    if not q:
        return {
            "intent": "general",
            "selected": "general",
            "confidence": 1.0,
            "tool_required": "none",
            "scores": {d: (1.0 if d == "general" else 0.0) for d in VALID_DOMAINS},
            "primary_domain": "general",
            "secondary_domains": [],
            "constraints": [],
            "reason": "Empty query defaulted to general",
        }

    # 1. Fast deterministic arithmetic path
    if is_pure_arithmetic(q):
        scores = {d: 0.0 for d in VALID_DOMAINS}
        scores["math"] = 0.98
        return {
            "intent": "math",
            "selected": "math",
            "confidence": 0.98,
            "tool_required": "calculator",
            "scores": scores,
            "primary_domain": "math",
            "secondary_domains": [],
            "constraints": [],
            "reason": "Deterministic arithmetic expression detected",
        }

    # 2. Extract structural task features
    features: TaskFeatures = task_feature_extractor.extract(q)
    f_scores = features.feature_scores

    # 3. Compute semantic similarity against curated prototypes
    s_scores = semantic_matcher.compute_similarity_scores(q)

    # 4. Multi-signal fusion weighting
    w_sem = 0.52      # Semantic similarity weight
    w_struct = 0.38   # Task structural feature weight
    w_heur = 0.10     # Fast keyword signal weight

    raw_scores: Dict[str, float] = {}
    for d in VALID_DOMAINS:
        sem_val = s_scores.get(d, 0.0)
        struct_val = f_scores.get(d, 0.0)

        # Base fusion
        score = (w_sem * sem_val) + (w_struct * struct_val)

        # Domain-specific structural boosts & suppressions
        if d == "math":
            if features.has_math_operation:
                score += 0.25
            if any(term in q.lower() for term in ["how much", "how many", "total distance", "total cost", "total price", "total area", "prove whether", "prove that", "derive", "calculate", "compute", "solve the equation"]):
                score += 0.35
            if is_pure_arithmetic(q):
                score += 0.40

        elif d == "code":
            if features.has_code_request:
                score += 0.25
            if any(term in q.lower() for term in ["python", "javascript", "typescript", "rust", "c++", "golang", "code", "function", "class", "script"]):
                score += 0.30
            if re.search(r"\b(write a|implement a|create a|build a|develop a)\s+([a-zA-Z0-9_\-]+\s+)?(function|script|class|module|program|method|decorator|reducer|algorithm|macro|parser)\b", q, re.IGNORECASE):
                score += 0.40
            if any(ext in q.lower() for ext in [".py", ".ts", ".js", ".rs", ".go", ".cpp", ".sql"]):
                score += 0.15

        elif d == "vision":
            if features.has_image_reference:
                score += 0.25
            if any(term in q.lower() for term in ["drawing", "blueprint", "elevation", "diagram", "scan", "photo", "mullion", "transom", "glass schedule"]):
                score += 0.20

        elif d == "long_context":
            if features.estimated_context_size in ("high", "massive"):
                score += 0.35
            elif features.estimated_context_size == "medium":
                score += 0.20
            if any(term in q.lower() for term in ["summarize this document", "document contract", "agreement contract", "multi-page", "entire codebase"]):
                score += 0.35

        elif d == "local":
            # If the prompt has explicit task intent (like summarize document or write code), local is a constraint
            has_other_intent = features.has_code_request or features.has_math_operation or features.has_image_reference or features.estimated_context_size in ("high", "massive") or "summarize" in q.lower()
            if features.requires_local_execution:
                score += 0.25 if has_other_intent else 0.55

        elif d == "tool_use":
            if features.requires_external_action:
                score += 0.30
            if any(term in q.lower() for term in ["search the", "git status", "git diff", "git log", "delete all", "create directory", "terminate process", "call the", "use the"]):
                score += 0.25

        elif d == "general":
            score = sem_val
            has_specialist_kw = any(kw in q.lower() for kw in ["python", "code", "math", "formula", "equation", "how much", "how many", "total distance", "prove whether", "drawing", "blueprint", "document", "contract", "git ", "search the"])
            if sum(f_scores.values()) < 0.20 and not has_specialist_kw:
                score += 0.30
            if re.match(r"^(what is|what are|explain|describe|give an overview|draft|why does|how does)\b", q, re.IGNORECASE) and not has_specialist_kw:
                score += 0.35

        raw_scores[d] = max(0.0, float(score))

    # 5. Fallback Analysis: Is any specialist domain genuinely strong?
    max_specialist_score = max(raw_scores[d] for d in SPECIALIST_DOMAINS)
    specialist_threshold = 0.28

    # If all specialist structural features are absent, prioritize general
    if sum(f_scores.values()) < 0.15 and not any(kw in q.lower() for kw in ["calculate", "solve", "function", "class", "blueprint", "drawing", "search the", "git "]):
        raw_scores["general"] = max(raw_scores.get("general", 0.0), max_specialist_score + 0.20)
    elif max_specialist_score < specialist_threshold:
        raw_scores["general"] = max(0.65, raw_scores.get("general", 0.0) + 0.50)

    # 6. Numerically stable softmax probability normalization
    max_raw = max(raw_scores.values())
    temperature_scale = 2.5
    exp_scores = {d: math.exp((raw_scores[d] - max_raw) * temperature_scale) for d in VALID_DOMAINS}
    total_exp = sum(exp_scores.values())
    prob_scores = {d: round(exp_scores[d] / total_exp, 4) for d in VALID_DOMAINS}

    # 7. Rank domains
    ranked = sorted(raw_scores.items(), key=lambda x: x[1], reverse=True)
    top_domain, top_raw = ranked[0]
    second_domain, second_raw = ranked[1]
    top_prob = prob_scores[top_domain]
    second_prob = prob_scores[second_domain]

    # Secondary domains (domains with prob >= 0.20 or score >= 0.40)
    secondary = [d for d, p in ranked[1:] if p >= 0.18 and d != "general"]

    # Tool requirement mapping
    tool_req = "none"
    if top_domain == "math" and features.has_math_operation:
        tool_req = "calculator"
    elif top_domain == "vision":
        tool_req = "vision_extractor"
    elif top_domain == "tool_use":
        tool_req = "mcp_runtime"

    # Calibrated confidence calculation (moderated when second domain is competitive)
    diff = top_prob - second_prob
    if second_prob >= 0.22 or features.has_multitask_intent:
        confidence = round(min(0.85, max(0.50, 0.50 + diff)), 2)
    else:
        confidence = round(min(0.98, max(0.55, top_prob + (diff * 0.2))), 2)

    alternatives = [{"intent": d, "confidence": p} for d, p in ranked[1:3] if p > 0.05]

    return {
        "intent": top_domain,
        "selected": top_domain,
        "confidence": confidence,
        "tool_required": tool_req,
        "alternatives": alternatives,
        "scores": prob_scores,
        "raw_scores": {d: round(v, 4) for d, v in raw_scores.items()},
        "primary_domain": top_domain,
        "secondary_domains": secondary,
        "constraints": features.detected_constraints,
        "features": features.to_dict(),
        "reason": f"Multi-signal hybrid fusion (semantic={s_scores.get(top_domain, 0):.2f}, structural={f_scores.get(top_domain, 0):.2f})",
    }


def classify_intent(user_query: str) -> str:
    """Classify intent returning primary route slug."""
    res = classify_intent_detailed(user_query)
    return res.get("selected", "general")


def classify_intent_detailed(user_query: str) -> Dict[str, Any]:
    """
    Classifies intent. In offline mode or when API is unavailable,
    uses the hybrid semantic/structural router V2.
    """
    # Use deterministic / offline hybrid semantic router
    return classify_intent_detailed_heuristic(user_query)