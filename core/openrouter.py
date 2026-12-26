"""
OpenRouter Connector — shared HTTP client for all HYDRA expert calls.
"""

import json
import time
import urllib.error
import urllib.request

from core.config import OPENROUTER_API_ENDPOINT, OPENROUTER_API_KEY


def query_openrouter(
    model: str,
    messages: list,
    temperature: float = 0.3,
    max_tokens: int = 1024,
    timeout: int = 30,
) -> str:
    """
    Send a chat completion request to OpenRouter and return the response text.

    Args:
        model: OpenRouter model identifier (e.g. 'qwen/qwen-2.5-72b-instruct')
        messages: List of {'role': ..., 'content': ...} dicts
        temperature: Sampling temperature (0.0-2.0)
    Returns:
        Response text string, or error message prefixed with '[Error]'
    """
    import os
    if os.environ.get("HYDRA_MODE", "").lower() == "offline":
        return "[Error] Offline mode active: remote network calls prohibited."

    if not OPENROUTER_API_KEY:
        return "[Error] No OpenRouter API key configured. Run: python opencode.py install --key sk-or-v1-..."

    fallback_models = [
        model,
        "meta-llama/llama-3.3-70b-instruct:free",
        "google/gemini-2.0-flash-exp:free",
        "mistralai/mistral-small-24b-instruct-2501:free",
        "qwen/qwen-2.5-coder-32b-instruct:free"
    ]
    # Deduplicate while preserving order
    models_to_try = []
    for m in fallback_models:
        if m and m not in models_to_try:
            models_to_try.append(m)

    last_error = ""
    for target_model in models_to_try:
        payload = json.dumps({
            "model": target_model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }).encode("utf-8")

        req = urllib.request.Request(
            OPENROUTER_API_ENDPOINT,
            data=payload,
            method="POST",
            headers={
                "Authorization": f"Bearer {OPENROUTER_API_KEY}",
                "Content-Type": "application/json",
                "User-Agent": "OpenCode-HYDRA/1.0",
            },
        )

        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                body = json.loads(resp.read().decode("utf-8"))
                choices = body.get("choices", [])
                if not choices:
                    continue
                msg = choices[0].get("message", {})
                content = msg.get("content", "")
                if content:
                    return content.strip()

        except urllib.error.HTTPError as e:
            error_body = e.read().decode("utf-8", errors="replace")[:300]
            last_error = f"[Error] HTTP {e.code}: {error_body}"
            continue

        except urllib.error.URLError as e:
            last_error = f"[Error] OpenRouter unreachable: {e.reason}"
            continue

        except json.JSONDecodeError as e:
            last_error = f"[Error] Invalid JSON response: {e}"
            continue

        except Exception as e:
            last_error = f"[Error] {e}"
    return last_error or "[Error] All model fallbacks exhausted"