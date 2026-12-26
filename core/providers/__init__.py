#!/usr/bin/env python3
"""
HYDRA Multi-Architecture Provider Manager (Phase C)
===================================================
Loads config/providers.yaml and exposes Qwen, DeepSeek, and Inkling 2 Mini adapters.
"""

import pathlib
import yaml
from typing import Dict, List, Optional, Any

from core.providers.base import (
    BaseProviderAdapter,
    ModelCapabilities,
    ProviderRequest,
    ProviderResponse,
)
from core.providers.llamacpp_adapter import LlamaCppLocalAdapter

PROVIDERS_CONFIG_PATH = pathlib.Path(__file__).resolve().parent.parent.parent / "config" / "providers.yaml"


class ProviderManager:
    def __init__(self, config_path: Optional[pathlib.Path] = None):
        self.config_path = config_path or PROVIDERS_CONFIG_PATH
        self.adapters: Dict[str, BaseProviderAdapter] = {}
        self._load()

    def _load(self):
        data: Dict[str, Any] = {}
        if self.config_path.exists():
            data = yaml.safe_load(self.config_path.read_text(encoding="utf-8")) or {}
        providers_cfg = data.get("providers", {})

        self.adapters["llamacpp"] = LlamaCppLocalAdapter(providers_cfg.get("llamacpp", {"architecture": "local_cpu_gguf"}))

    def get_adapter(self, provider: str) -> BaseProviderAdapter:
        key = provider.lower()
        if key not in self.adapters:
            raise KeyError(f"Unknown provider '{provider}'. Available: {list(self.adapters.keys())}")
        return self.adapters[key]

    def list_capabilities(self) -> List[ModelCapabilities]:
        caps: List[ModelCapabilities] = []
        for adapter in self.adapters.values():
            if adapter.models_cfg:
                for model_name in adapter.models_cfg:
                    caps.append(adapter.get_capabilities(model_name))
            else:
                caps.append(adapter.get_capabilities())
        return caps

    def status_report(self) -> Dict[str, Dict[str, Any]]:
        report: Dict[str, Dict[str, Any]] = {}
        for name, adapter in self.adapters.items():
            ok, reason = adapter.is_configured()
            report[name] = {
                "architecture": adapter.architecture,
                "default_model": adapter.default_model,
                "configured": ok,
                "status": reason,
            }
        return report


provider_manager = ProviderManager()
