"""HYDRA APEX Model Council & Capability Registry (Section 10).

Provides role-based routing (`PLANNER`, `RESEARCHER`, `EXTRACTOR`,
`CANDIDATE_GENERATOR`, `CRITIC`, `CODE_GENERATOR`, `VERIFIER`, `REFLECTOR`)
over existing `core.providers` and `core.model_registry`.
Explicitly distinguishes single-model prompt switching from independent
multi-model or deterministic verification.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from core.providers import provider_manager
from core.providers.base import ProviderRequest

COUNCIL_ROLES = (
    "PLANNER",
    "RESEARCHER",
    "EXTRACTOR",
    "CANDIDATE_GENERATOR",
    "CRITIC",
    "CODE_GENERATOR",
    "VERIFIER",
    "REFLECTOR",
)


@dataclass
class ModelCapabilityEntry:
    model_id: str
    runtime: str
    context_length: int
    quantization: str
    ram_requirement_gb: float
    capabilities: List[str] = field(default_factory=list)
    available: bool = False


class ModelCouncilRouter:
    """Role-aware local model council with explicit availability & verification honesty."""

    def __init__(self) -> None:
        self.registry: Dict[str, ModelCapabilityEntry] = {
            "Qwen3-1.7B-Q4_K_M": ModelCapabilityEntry(
                model_id="Qwen3-1.7B-Q4_K_M",
                runtime="llamacpp",
                context_length=2048,
                quantization="Q4_K_M",
                ram_requirement_gb=1.8,
                capabilities=list(COUNCIL_ROLES),
                available=self._check_provider("llamacpp"),
            ),
        }

    @staticmethod
    def _check_provider(provider_name: str) -> bool:
        try:
            adapter = provider_manager.get_adapter(provider_name)
            ok, _ = adapter.is_configured()
            return bool(ok)
        except Exception:
            return False

    def list_models(self) -> List[Dict[str, Any]]:
        for entry in self.registry.values():
            entry.available = self._check_provider(entry.runtime)
        return [vars(e) for e in self.registry.values()]

    async def invoke_role(self, role: str, prompt: str, *, max_tokens: int = 300) -> Dict[str, Any]:
        if role not in COUNCIL_ROLES:
            raise ValueError(f"Unknown council role: {role}")
        # Select available local model
        available = [e for e in self.registry.values() if self._check_provider(e.runtime)]
        if not available:
            return {
                "success": False,
                "role": role,
                "model_id": None,
                "independent_verification": False,
                "error": "No local model runtime currently available; deterministic fallback active.",
            }
        chosen = available[0]
        adapter = provider_manager.get_adapter(chosen.runtime)
        sys_msg = f"You are HYDRA APEX {role}. Be concise, factual, and evidence-grounded."
        resp = await adapter.generate(
            ProviderRequest(
                messages=[{"role": "system", "content": sys_msg}, {"role": "user", "content": prompt}],
                max_tokens=max_tokens,
                timeout=60.0,
            )
        )
        return {
            "success": resp.success,
            "role": role,
            "model_id": chosen.model_id,
            "runtime": chosen.runtime,
            "content": resp.content,
            "independent_verification": False,  # Single-model role prompt is never independent proof
            "error": resp.error_message,
        }
