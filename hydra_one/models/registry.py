"""HYDRA ONE Model Registry (`hydra_one/models/registry.py`)."""

from __future__ import annotations

import pathlib
from dataclasses import dataclass
from typing import Any, Dict, Optional

import yaml

DEFAULT_CONFIG_PATH = pathlib.Path(__file__).resolve().parent.parent / "config.yaml"
PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent


@dataclass
class ModelEntry:
    role: str  # primary | specialist
    name: str
    path: pathlib.Path
    quantization: str = "Q4_K_M"
    context_length: int = 2048
    estimated_ram_gb: float = 1.8
    enabled: bool = True
    required: bool = True

    def exists(self) -> bool:
        return self.path.exists() and self.path.is_file()


class ModelRegistry:
    """Single config-driven registry for HYDRA ONE primary and specialist models."""

    def __init__(self, config_path: Optional[pathlib.Path] = None, project_root: Optional[pathlib.Path] = None) -> None:
        self.config_path = pathlib.Path(config_path or DEFAULT_CONFIG_PATH)
        self.project_root = pathlib.Path(project_root or PROJECT_ROOT)
        self.raw: Dict[str, Any] = yaml.safe_load(self.config_path.read_text(encoding="utf-8")) or {}
        self.runtime: Dict[str, Any] = self.raw.get("runtime", {})
        self.resources: Dict[str, Any] = self.raw.get("resources", {})
        self.models: Dict[str, ModelEntry] = {}
        self._load_models()

    def _resolve(self, p: str) -> pathlib.Path:
        cand = pathlib.Path(p)
        return cand if cand.is_absolute() else (self.project_root / cand)

    def _load_models(self) -> None:
        m_cfg = self.raw.get("models", {})
        for role in ("primary", "specialist"):
            if role not in m_cfg:
                continue
            item = m_cfg[role]
            self.models[role] = ModelEntry(
                role=role,
                name=str(item["name"]),
                path=self._resolve(str(item["path"])),
                quantization=str(item.get("quantization", "Q4_K_M")),
                context_length=int(item.get("context_length", self.resources.get("context_length", 2048))),
                estimated_ram_gb=float(item.get("estimated_ram_gb", 1.8)),
                enabled=bool(item.get("enabled", True)),
                required=bool(item.get("required", role == "primary")),
            )

    def get(self, role: str) -> ModelEntry:
        if role not in self.models:
            raise KeyError(f"Model role '{role}' not configured in {self.config_path}")
        return self.models[role]
