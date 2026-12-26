"""HYDRA ONE Primary Runtime (Qwen)."""

from __future__ import annotations

from typing import Any, Dict

from hydra_one.models.loader import LlamaServerProcessManager
from hydra_one.models.registry import ModelEntry


class PrimaryRuntime:
    """Manages primary model (Qwen) inference through the shared loader."""

    def __init__(self, entry: ModelEntry, loader: LlamaServerProcessManager) -> None:
        self.entry = entry
        self.loader = loader

    def run(self, prompt: str, *, system: str = "", max_tokens: int = 160, temperature: float = 0.2) -> Dict[str, Any]:
        return self.loader.infer(prompt, system=system, max_tokens=max_tokens, temperature=temperature)
