"""
HYDRA Configuration — loads environment variables and OpenRouter keys.
"""

import json
import os
import pathlib
import sys

# Try dotenv for local .env file
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass  # dotenv is optional; keys can come from env vars directly

# ── OpenRouter Settings ──
OPENROUTER_BASE_URL = "https://openrouter.ai/api"
OPENROUTER_API_ENDPOINT = "https://openrouter.ai/api/v1/chat/completions"

# Model identifiers (consolidated to single local GGUF model)
ROUTER_MODEL = "Qwen3-1.7B-Q4_K_M"
EXPERT_MATH_MODEL = "Qwen3-1.7B-Q4_K_M"
EXPERT_CODE_MODEL = "Qwen3-1.7B-Q4_K_M"
EXPERT_LONG_CONTEXT_MODEL = "Qwen3-1.7B-Q4_K_M"

# ── Key Resolution (disabled for single-model local consolidation) ──
def resolve_openrouter_key() -> str:
    """OpenRouter key resolution disabled in single-model local mode."""
    return ""


OPENROUTER_API_KEY = ""


def check_key(require: bool = False) -> bool:
    """Local model mode does not require external API keys."""
    return True


# ── Display helpers ──
COLORS = {
    "GREEN": "\033[92m",
    "YELLOW": "\033[93m",
    "RED": "\033[91m",
    "CYAN": "\033[96m",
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