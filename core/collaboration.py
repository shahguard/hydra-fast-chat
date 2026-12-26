#!/usr/bin/env python3
"""
HYDRA Multi-Model Collaboration Engine (Phase E)
================================================
Implements bounded, non-circular multi-architecture collaboration:
  1. Independent solution generation (parallel across selected architectures)
  2. Cross-model review (single bounded pass, no circular debates)
  3. Disagreement detection & evidence comparison
  4. Deterministic verification (`ResponseVerifier`)
  5. Final synthesis
"""

import asyncio
import re
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

from core.providers import provider_manager
from core.providers.base import ProviderRequest, ProviderResponse
from core.verifier import ResponseVerifier


@dataclass
class CandidateSolution:
    provider: str
    model: str
    architecture: str
    content: str
    reasoning_trace: str = ""
    verified: bool = False
    verification_note: str = ""
    latency_ms: float = 0.0
    tokens: int = 0


@dataclass
class CollaborationResult:
    success: bool
    final_answer: str
    candidates: List[CandidateSolution] = field(default_factory=list)
    reviews: List[Dict[str, Any]] = field(default_factory=list)
    disagreement_detected: bool = False
    disagreement_summary: str = ""
    winning_provider: str = ""
    evidence_score: Dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "success": self.success,
            "final_answer": self.final_answer,
            "disagreement_detected": self.disagreement_detected,
            "disagreement_summary": self.disagreement_summary,
            "winning_provider": self.winning_provider,
            "evidence_score": self.evidence_score,
            "candidates": [
                {
                    "provider": c.provider,
                    "model": c.model,
                    "architecture": c.architecture,
                    "verified": c.verified,
                    "verification_note": c.verification_note,
                    "latency_ms": c.latency_ms,
                    "tokens": c.tokens,
                }
                for c in self.candidates
            ],
            "reviews": self.reviews,
        }


def _extract_numbers(text: str) -> List[str]:
    return re.findall(r"-?\d+(?:\.\d+)?", text or "")


def detect_disagreement(candidates: List[CandidateSolution]) -> tuple[bool, str]:
    """Compare verified/non-empty solutions for numeric or structural divergence."""
    valid = [c for c in candidates if c.content.strip()]
    if len(valid) < 2:
        return False, "Single valid candidate; no multi-model disagreement."

    # Compare extracted final numbers if math/numeric output
    num_sets = [set(_extract_numbers(c.content)[-5:]) for c in valid]
    if all(num_sets) and num_sets[0] != num_sets[1]:
        return True, f"Numeric divergence detected between {valid[0].provider} {sorted(num_sets[0])} and {valid[1].provider} {sorted(num_sets[1])}."

    # Compare length/token overlap as lightweight structural divergence
    toks_a = set(re.findall(r"\w+", valid[0].content.lower()))
    toks_b = set(re.findall(r"\w+", valid[1].content.lower()))
    if toks_a and toks_b:
        jaccard = len(toks_a & toks_b) / len(toks_a | toks_b)
        if jaccard < 0.25:
            return True, f"Low semantic overlap (Jaccard={jaccard:.2f}) between {valid[0].provider} and {valid[1].provider}."

    return False, "Models are in structural agreement."


class MultiModelCollaborator:
    """Bounded orchestrator for multi-architecture generation, review, and synthesis."""

    async def collaborate(
        self,
        prompt: str,
        intent: str = "general",
        providers: Optional[List[str]] = None,
        invoke_override: Optional[Callable[[str, List[Dict[str, str]]], ProviderResponse]] = None,
    ) -> CollaborationResult:
        # V3.1+ Two-provider scope: Qwen + DeepSeek when registered, otherwise available adapters
        if invoke_override is not None:
            target_providers = providers or ["qwen", "deepseek"]
            active_providers = list(target_providers)
        else:
            if providers is not None:
                target_providers = providers
            else:
                defaults = [p for p in ("qwen", "deepseek") if p in provider_manager.adapters]
                target_providers = defaults or list(provider_manager.adapters.keys())
            active_providers = []
            for p in target_providers:
                if p not in provider_manager.adapters:
                    continue
                ok, _ = provider_manager.get_adapter(p).is_configured()
                if ok:
                    active_providers.append(p)

        if not active_providers:
            return CollaborationResult(
                success=False,
                final_answer="No live providers configured for multi-model collaboration.",
            )

        # 1. Independent Solution Generation (Parallel)
        messages = [
            {"role": "system", "content": f"You are a specialist for domain '{intent}'. Provide a concise, verifiable solution."},
            {"role": "user", "content": prompt},
        ]

        async def _run_one(p_name: str) -> Optional[CandidateSolution]:
            if invoke_override is not None:
                resp = invoke_override(p_name, messages)
                if asyncio.iscoroutine(resp):
                    resp = await resp
            else:
                adapter = provider_manager.get_adapter(p_name)
                resp = await adapter.generate(ProviderRequest(messages=messages))

            if not resp.success or not resp.content.strip():
                return None

            v = ResponseVerifier.verify_by_intent(intent, resp.content)
            return CandidateSolution(
                provider=resp.provider,
                model=resp.model,
                architecture=resp.architecture,
                content=resp.content,
                reasoning_trace=resp.reasoning_trace,
                verified=v.is_valid,
                verification_note=v.error_message or "passed",
                latency_ms=resp.latency_ms,
                tokens=resp.usage.total_tokens,
            )

        raw_results = await asyncio.gather(*[_run_one(p) for p in active_providers])
        candidates = [c for c in raw_results if c is not None]

        if not candidates:
            return CollaborationResult(
                success=False,
                final_answer="All selected providers failed to produce a valid candidate.",
            )

        # 2. Disagreement Detection & Evidence Scoring
        disagreed, dis_summary = detect_disagreement(candidates)
        evidence_score: Dict[str, float] = {}
        for c in candidates:
            score = 1.0 if c.verified else 0.2
            if c.architecture == "reasoning_moe":
                score += 0.3
            if c.reasoning_trace:
                score += 0.2
            evidence_score[c.provider] = round(score, 2)

        # Sort by evidence score descending
        ranked = sorted(candidates, key=lambda c: evidence_score.get(c.provider, 0.0), reverse=True)
        winner = ranked[0]

        # 3. Single Bounded Cross-Model Review (no circular debate)
        reviews: List[Dict[str, Any]] = []
        if len(ranked) >= 2:
            reviewer = ranked[1]
            review_prompt = (
                f"Review this candidate answer for correctness, edge cases, and verification:\n\n"
                f"Question: {prompt}\n\nCandidate ({winner.provider}):\n{winner.content[:2000]}\n\n"
                f"Respond with concise critique and 'APPROVED' if accurate."
            )
            rev_msgs = [{"role": "user", "content": review_prompt}]
            if invoke_override is not None:
                rev_resp = invoke_override(reviewer.provider, rev_msgs)
                if asyncio.iscoroutine(rev_resp):
                    rev_resp = await rev_resp
            else:
                rev_resp = await provider_manager.get_adapter(reviewer.provider).generate(ProviderRequest(messages=rev_msgs))

            if rev_resp.success:
                reviews.append({
                    "reviewer": reviewer.provider,
                    "target": winner.provider,
                    "approved": "approved" in rev_resp.content.lower(),
                    "notes": rev_resp.content[:500],
                })

        # 4. Final Synthesis
        final_text = winner.content
        if disagreed and reviews and not reviews[0]["approved"]:
            final_text = (
                f"{winner.content}\n\n"
                f"[Cross-Model Review Note ({reviews[0]['reviewer']})]: {reviews[0]['notes']}"
            )

        return CollaborationResult(
            success=True,
            final_answer=final_text,
            candidates=candidates,
            reviews=reviews,
            disagreement_detected=disagreed,
            disagreement_summary=dis_summary,
            winning_provider=winner.provider,
            evidence_score=evidence_score,
        )


collaborator = MultiModelCollaborator()
