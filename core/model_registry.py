"""
HYDRA Model Registry (Phase 4)
================================
Decouples model names and provider configurations from hardcoded Python constants.
Loads configuration from config/models.yaml with dynamic fallback cascades.
"""

import os
import pathlib
import yaml
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any

CONFIG_FILE = pathlib.Path(__file__).resolve().parent.parent / "config" / "models.yaml"


@dataclass
class ModelSpec:
    provider: str
    model: str
    temperature: float = 0.2
    max_tokens: int = 2048
    endpoint: Optional[str] = None
    extra_headers: Dict[str, str] = field(default_factory=dict)


@dataclass
class IntentConfig:
    name: str
    description: str
    primary: ModelSpec
    fallback: List[ModelSpec] = field(default_factory=list)


class ModelRegistry:
    def __init__(self, config_path: Optional[pathlib.Path] = None):
        self.config_path = config_path or CONFIG_FILE
        self.intents: Dict[str, IntentConfig] = {}
        self._load()

    def _load(self):
        if not self.config_path.exists():
            # Fallback default configuration if yaml missing
            self._load_defaults()
            return

        try:
            with open(self.config_path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}

            intents_data = data.get("intents", {})
            for intent_name, cfg in intents_data.items():
                p_data = cfg.get("primary", {})
                primary_spec = ModelSpec(
                    provider=p_data.get("provider", "openrouter"),
                    model=p_data.get("model", "meta-llama/llama-3.3-70b-instruct:free"),
                    temperature=float(p_data.get("temperature", 0.2)),
                    max_tokens=int(p_data.get("max_tokens", 2048)),
                    endpoint=p_data.get("endpoint"),
                )

                fallbacks = []
                for fb in cfg.get("fallback", []):
                    fallbacks.append(ModelSpec(
                        provider=fb.get("provider", "openrouter"),
                        model=fb.get("model", "meta-llama/llama-3.3-70b-instruct:free"),
                        temperature=float(fb.get("temperature", 0.2)),
                        max_tokens=int(fb.get("max_tokens", 2048)),
                        endpoint=fb.get("endpoint"),
                    ))

                self.intents[intent_name] = IntentConfig(
                    name=intent_name,
                    description=cfg.get("description", ""),
                    primary=primary_spec,
                    fallback=fallbacks,
                )
        except Exception as err:
            print(f"  [!] Error parsing {self.config_path}: {err}. Loading defaults.")
            self._load_defaults()

    def _load_defaults(self):
        default_categories = ["math", "code", "long_context", "local", "general", "vision", "tool_use"]
        for cat in default_categories:
            self.intents[cat] = IntentConfig(
                name=cat,
                description=f"Default handler for {cat}",
                primary=ModelSpec(provider="llamacpp", model="Qwen3-1.7B-Q4_K_M"),
                fallback=[],
            )

    def get_intent_config(self, intent: str) -> IntentConfig:
        return self.intents.get(intent, self.intents.get("general", IntentConfig(
            name="general",
            description="Fallback general intent",
            primary=ModelSpec(provider="llamacpp", model="Qwen3-1.7B-Q4_K_M"),
            fallback=[],
        )))

    def list_all_models(self) -> Dict[str, Dict[str, Any]]:
        result = {}
        for name, cfg in self.intents.items():
            result[name] = {
                "description": cfg.description,
                "primary": f"{cfg.primary.provider} -> {cfg.primary.model}",
                "fallbacks": [f"{fb.provider} -> {fb.model}" for fb in cfg.fallback],
            }
        return result


# Global singleton registry
registry = ModelRegistry()
