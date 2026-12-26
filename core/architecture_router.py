#!/usr/bin/env python3
"""
HYDRA Multi-Architecture Intelligence Router (Phase D)
======================================================
Extends HYDRA Router V2 (`core/router_node.py`) with architecture-aware model
selection across:
  - Qwen (standard_transformer)
  - DeepSeek (reasoning_moe)
  - Inkling 2 Mini (looped_transformer)

Considers: task category, complexity, model capability, architecture type,
context length, cost, latency, available compute, and router confidence.
Implements intelligent single-model-first escalation instead of calling all
models for every request.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from core.router_node import classify_intent_detailed_heuristic
from core.providers import provider_manager
from core.providers.base import ModelCapabilities


@dataclass
class RoutingConstraints:
    max_cost_usd: Optional[float] = None
    max_latency_ms: Optional[int] = None
    prefer_local: bool = False
    require_tools: bool = False
    require_streaming: bool = True
    available_vram_gb: float = 0.0  # 8GB Windows CPU-only host defaults to 0.0 VRAM
    allow_escalation: bool = True


@dataclass
class ArchitectureRouteDecision:
    intent: str
    confidence: float
    complexity: str  # low | medium | high
    estimated_tokens: int
    selected_provider: str
    selected_model: str
    selected_architecture: str
    escalation_tier: int  # 0=deterministic, 1=primary_single, 2=reasoning_escalation, 3=multi_model_collab
    fallback_chain: List[Dict[str, str]] = field(default_factory=list)
    rationale: str = ""
    requires_collaboration: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "intent": self.intent,
            "confidence": self.confidence,
            "complexity": self.complexity,
            "estimated_tokens": self.estimated_tokens,
            "selected_provider": self.selected_provider,
            "selected_model": self.selected_model,
            "selected_architecture": self.selected_architecture,
            "escalation_tier": self.escalation_tier,
            "fallback_chain": self.fallback_chain,
            "rationale": self.rationale,
            "requires_collaboration": self.requires_collaboration,
        }


def estimate_task_complexity(query: str, intent: str, confidence: float, est_tokens: int) -> str:
    """Estimate task complexity from structural cues, length, and ambiguity."""
    q_lower = query.lower()
    high_cues = [
        "prove", "derive", "architecture", "multi-step", "optimize", "security audit",
        "compare", "trade-off", "refactor", "distributed", "verify", "critical",
    ]
    if est_tokens > 3000 or sum(1 for k in high_cues if k in q_lower) >= 2 or confidence < 0.62:
        return "high"
    if est_tokens > 400 or intent in ("math", "code", "tool_use") or any(k in q_lower for k in high_cues):
        return "medium"
    return "low"


class MultiArchitectureRouter:
    """Selects optimal model & architecture with intelligent escalation."""

    def route(
        self,
        query: str,
        constraints: Optional[RoutingConstraints] = None,
        context_tokens: int = 0,
    ) -> ArchitectureRouteDecision:
        cfg = constraints or RoutingConstraints()
        v2 = classify_intent_detailed_heuristic(query)
        intent = v2.get("selected", "general")
        confidence = float(v2.get("confidence", 0.7))
        est_tokens = max(1, len(query) // 4) + context_tokens
        complexity = estimate_task_complexity(query, intent, confidence, est_tokens)

        # Tier 0: Pure deterministic calculator fast-path
        if v2.get("tool_required") == "calculator" and complexity in ("low", "medium"):
            return ArchitectureRouteDecision(
                intent=intent,
                confidence=confidence,
                complexity=complexity,
                estimated_tokens=est_tokens,
                selected_provider="local_python",
                selected_model="core.calculator",
                selected_architecture="deterministic_ast",
                escalation_tier=0,
                fallback_chain=[{"provider": "llamacpp", "model": "Qwen3-1.7B-Q4_K_M"}],
                rationale="Deterministic arithmetic routed to zero-cost AST calculator (Tier 0).",
            )

        # Offline-first strict guard: route strictly to local llamacpp (zero cloud fallback)
        from core.offline_guard import is_offline_only
        if is_offline_only():
            return ArchitectureRouteDecision(
                intent=intent,
                confidence=confidence,
                complexity=complexity,
                estimated_tokens=est_tokens,
                selected_provider="llamacpp",
                selected_model="Qwen3-1.7B-Q4_K_M",
                selected_architecture="local_cpu_gguf",
                escalation_tier=1,
                fallback_chain=[],
                rationale="OFFLINE_ONLY active: routed to local CPU llama.cpp (Qwen3-1.7B-Q4_K_M, 2048 ctx).",
                requires_collaboration=False,
            )

        candidates = provider_manager.list_capabilities()
        scored: List[tuple] = []

        for caps in candidates:
            if est_tokens > caps.context_window - 512:
                continue
            if cfg.require_tools and not caps.supports_tools:
                continue
            if cfg.max_latency_ms and caps.avg_latency_ms > cfg.max_latency_ms:
                continue

            score = self._score_candidate(caps, intent, complexity, est_tokens, confidence, cfg)
            scored.append((score, caps))

        if not scored:
            # Safe default fallback: single local model only
            return ArchitectureRouteDecision(
                intent=intent,
                confidence=confidence,
                complexity=complexity,
                estimated_tokens=est_tokens,
                selected_provider="llamacpp",
                selected_model="Qwen3-1.7B-Q4_K_M",
                selected_architecture="local_cpu_gguf",
                escalation_tier=1,
                fallback_chain=[],
                rationale="Defaulted to single local model (Qwen3-1.7B-Q4_K_M).",
            )

        scored.sort(key=lambda x: x[0], reverse=True)
        best_score, best = scored[0]
        fallbacks = [{"provider": c.provider, "model": c.model} for _, c in scored[1:3]]

        # V3.1: Qwen is default; DeepSeek only on high-complexity reasoning.
        # Do NOT auto-trigger collaboration on ordinary requests.
        tier = 1
        requires_collab = False
        if best.architecture == "reasoning_moe" or (complexity == "high" and cfg.allow_escalation):
            tier = 2

        rationale = (
            f"Selected {best.provider}/{best.model} ({best.architecture}) "
            f"for intent={intent}, complexity={complexity}, conf={confidence:.2f}, "
            f"tokens={est_tokens} (score={best_score:.2f}, tier={tier})."
        )

        return ArchitectureRouteDecision(
            intent=intent,
            confidence=confidence,
            complexity=complexity,
            estimated_tokens=est_tokens,
            selected_provider=best.provider,
            selected_model=best.model,
            selected_architecture=best.architecture,
            escalation_tier=tier,
            fallback_chain=fallbacks,
            rationale=rationale,
            requires_collaboration=requires_collab,
        )

    def _score_candidate(
        self,
        caps: ModelCapabilities,
        intent: str,
        complexity: str,
        est_tokens: int,
        confidence: float,
        cfg: RoutingConstraints,
    ) -> float:
        score = 0.0
        # 1. Domain & capability alignment (V3.1: Qwen default 88% baseline; DeepSeek specialist on high complexity)
        if caps.provider == "qwen":
            score += 2.0  # Measured 88% vs 70% baseline preference
        if intent in caps.strengths:
            score += 2.5
        if intent == "code" and caps.provider == "qwen":
            score += 1.5
        if intent == "math" and complexity == "high" and caps.architecture == "reasoning_moe":
            score += 2.5
        if intent == "long_context" and caps.context_window >= 65536:
            score += 2.0
        if intent == "tool_use" and caps.supports_tools:
            score += 1.5

        # 2. Architecture & complexity alignment
        if complexity == "high" and caps.architecture == "reasoning_moe":
            score += 2.5
        elif complexity in ("low", "medium") and caps.architecture == "standard_transformer":
            score += 1.5

        # 3. Latency & cost efficiency
        score -= (caps.avg_latency_ms / 5000.0)
        score -= (caps.cost_per_1m_in + caps.cost_per_1m_out) * 0.5

        # 4. Provider readiness check
        ok, _ = provider_manager.get_adapter(caps.provider).is_configured()
        if ok:
            score += 1.5

        return score


multi_arch_router = MultiArchitectureRouter()
