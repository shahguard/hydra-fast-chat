"""
Config Manager — Secure key pool ingestion for Synthetic Data Distillation.
Ingests keys from environment variables or .env file.

Key Pool:
  4x Gemini-2.5-Flash        (gemini_flash_1..4)
  2x DeepSeek-Chat            (deepseek_chat_1..2)
  1x Kimi-K2.5                (kimi_k2_5)
  3x Text-Embedding-3-Small   (embedding_1..3)
  1x OpenRouter Master         (openrouter_master)
"""

import json
import os
import pathlib
import sys

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


# ──────────────────────────────────────────────────────────────────────
# KEY POOL DEFINITION
# ──────────────────────────────────────────────────────────────────────

KEY_POOL_SCHEMA = {
    "gemini_flash": {
        "keys": [f"GEMINI_FLASH_{i}" for i in range(1, 5)],
        "model": "google/gemini-2.5-flash:free",
        "provider": "gemini",
    },
    "local_gguf": {
        "keys": [],
        "model": "Qwen3-1.7B-Q4_K_M",
        "provider": "llamacpp",
    },
}


def init_glm_5_2_config() -> dict:
    """
    Export a clean initialization configuration for zai-org/glm-5.2.
    Includes native reasoning parameters for max reasoning effort.
    """
    model_string = os.environ.get("GLM_MODEL_STRING", "zai-org/glm-5.2")
    return {
        "model": model_string,
        "extra_body": {
            "reasoning_effort": "max"
        }
    }


def _resolve_key(env_names: list) -> str:
    """Try each environment variable name and return the first non-empty value."""
    for name in env_names:
        val = os.environ.get(name, "")
        if val:
            return val
    return ""


def detect_active_session() -> bool:
    """Detect if an active gcloud or Antigravity session is available on the local system."""
    if os.environ.get("ANTIGRAVITY_CSRF_TOKEN") or os.environ.get("ANTIGRAVITY_AGENT"):
        return True
    # Check gcloud ADC file locations
    home = pathlib.Path.home()
    paths = [
        pathlib.Path(os.environ.get("APPDATA", "")) / "gcloud" / "application_default_credentials.json",
        home / ".config" / "gcloud" / "application_default_credentials.json"
    ]
    for p in paths:
        if p.exists():
            return True
    return False


class KeyPool:
    """
    Rotating key pool. Provides the next available key for a given provider.
    Automatically falls back to alternative keys on failure.
    """

    def __init__(self):
        self.pools = {}
        self._indices = {}
        self._load()

    def _load(self):
        """Load all keys from environment into the pool."""
        has_session = detect_active_session()
        for pool_name, config in KEY_POOL_SCHEMA.items():
            keys = []
            for env_name in config["keys"]:
                val = os.environ.get(env_name, "")
                if val:
                    keys.append(val)
            
            model = config["model"]
            provider = config["provider"]

            # If an active Antigravity/gcloud session is detected, tag embedding pool as active
            if pool_name == "embedding" and has_session:
                keys = ["gcloud-antigravity-session-active"]
                model = "vertex-ai/text-embedding-004"
                provider = "google"

            self.pools[pool_name] = {
                "keys": keys,
                "model": model,
                "provider": provider,
            }
            self._indices[pool_name] = 0

    def get_key(self, pool_name: str) -> str:
        """Get the current key from the rotating pool."""
        if pool_name not in self.pools:
            return ""
        keys = self.pools[pool_name]["keys"]
        if not keys:
            return ""
        idx = self._indices[pool_name] % len(keys)
        return keys[idx]

    def rotate(self, pool_name: str):
        """Advance to the next key in the pool (round-robin)."""
        if pool_name in self._indices:
            self._indices[pool_name] += 1

    def get_model(self, pool_name: str) -> str:
        return self.pools.get(pool_name, {}).get("model", "")

    def get_provider(self, pool_name: str) -> str:
        return self.pools.get(pool_name, {}).get("provider", "")

    def available_keys(self, pool_name: str) -> int:
        return len(self.pools.get(pool_name, {}).get("keys", []))

    def has_key(self, pool_name: str) -> bool:
        return self.available_keys(pool_name) > 0

    def summary(self) -> str:
        lines = []
        for name, config in self.pools.items():
            n = len(config["keys"])
            model = config["model"]
            status = "READY" if n > 0 else "MISSING"
            lines.append(f"  {name:<22} {n} key(s)  {model:<35} {status}")
        return "\n".join(lines)


# ──────────────────────────────────────────────────────────────────────
# SINGLETON
# ──────────────────────────────────────────────────────────────────────

key_pool = KeyPool()


# ──────────────────────────────────────────────────────────────────────
# OPENROUTER FALLBACK (for models served via OpenRouter)
# ──────────────────────────────────────────────────────────────────────

def get_openrouter_key() -> str:
    """Get the OpenRouter master key (for OpenRouter-hosted models)."""
    return key_pool.get_key("openrouter_master")


# ──────────────────────────────────────────────────────────────────────
# DISPLAY
# ──────────────────────────────────────────────────────────────────────

COLORS = {
    "GREEN": "\033[92m",
    "YELLOW": "\033[93m",
    "RED": "\033[91m",
    "CYAN": "\033[96m",
    "MAGENTA": "\033[95m",
    "BOLD": "\033[1m",
    "RESET": "\033[0m",
    "GRAY": "\033[90m",
}


def c(color: str, msg: str) -> str:
    return f"{COLORS.get(color.upper(), '')}{msg}{COLORS['RESET']}"


def print_header(title: str):
    line = "=" * 60
    print(f"\n{c('CYAN', line)}")
    print(f"{c('BOLD', '  ' + title)}")
    print(f"{c('CYAN', line)}")


if __name__ == "__main__":
    print_header("KEY POOL STATUS")
    print()
    print(key_pool.summary())
    print()