"""
HYDRA Fallback Engine & Resilient Invocation Matrix (Phase 5 & 6)
==================================================================
Implements intelligent cascading failovers across configured model providers
(OpenRouter, Google, Ollama, NVIDIA) with exponential backoff and error classification.

Failure Classification:
- RECOVERABLE: Timeout, 429 Rate Limit, 500/502/503/504 Server Error, Network Dropped.
- UNRECOVERABLE: 401/403 Authentication Error, 400 Malformed Payload, Missing Config.
"""

import os
import sys
import json
import time
import asyncio
import urllib.request
import urllib.error
from typing import Dict, Any, List, Optional, Tuple, Callable
from core.model_registry import ModelSpec, IntentConfig, registry


class ProviderStatus:
    AVAILABLE = "available"
    UNAVAILABLE = "unavailable"
    TIMEOUT = "timeout"
    RATE_LIMITED = "rate_limited"
    AUTH_FAILED = "authentication_failed"
    INVALID_MODEL = "invalid_model"
    PROVIDER_ERROR = "provider_error"


class FallbackResult:
    def __init__(
        self,
        success: bool,
        content: str,
        provider: str,
        model: str,
        fallback_count: int = 0,
        latency_ms: float = 0.0,
        status: str = ProviderStatus.AVAILABLE,
        error_message: str = "",
    ):
        self.success = success
        self.content = content
        self.provider = provider
        self.model = model
        self.fallback_count = fallback_count
        self.latency_ms = latency_ms
        self.status = status
        self.error_message = error_message

    def to_dict(self) -> Dict[str, Any]:
        return {
            "success": self.success,
            "content": self.content,
            "provider": self.provider,
            "model": self.model,
            "fallback_count": self.fallback_count,
            "latency_ms": self.latency_ms,
            "status": self.status,
            "error_message": self.error_message,
        }


def _classify_http_error(status_code: int, error_body: str) -> Tuple[str, bool]:
    """Classify HTTP error into status and whether it is recoverable for retry."""
    err_lower = error_body.lower()
    if status_code in (401, 403) or "auth" in err_lower or "api key" in err_lower:
        return ProviderStatus.AUTH_FAILED, False
    elif status_code == 429 or "rate" in err_lower or "quota" in err_lower:
        return ProviderStatus.RATE_LIMITED, True
    elif status_code == 404 or "not found" in err_lower or "invalid model" in err_lower:
        return ProviderStatus.INVALID_MODEL, False
    elif status_code >= 500:
        return ProviderStatus.PROVIDER_ERROR, True
    elif status_code == 400:
        return ProviderStatus.PROVIDER_ERROR, False
    return ProviderStatus.PROVIDER_ERROR, True


async def invoke_openrouter(spec: ModelSpec, messages: List[Dict[str, str]], timeout: float = 30.0) -> Tuple[bool, str, str]:
    """Execute chat completion via OpenRouter with classified status."""
    if os.environ.get("HYDRA_MODE", "").lower() == "offline":
        return False, "Offline mode active: remote network calls blocked", ProviderStatus.UNAVAILABLE

    key = os.environ.get("OPENROUTER_API_KEY", "")
    if not key or key.startswith("sk-or-v1-YOUR_"):
        return False, "", ProviderStatus.AUTH_FAILED

    payload = json.dumps({
        "model": spec.model,
        "messages": messages,
        "temperature": spec.temperature,
        "max_tokens": spec.max_tokens,
    }).encode("utf-8")

    req = urllib.request.Request(
        "https://openrouter.ai/api/v1/chat/completions",
        data=payload,
        method="POST",
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "User-Agent": "HYDRA-Core/2.0",
        },
    )

    def _sync_call():
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            choices = data.get("choices", [])
            if choices and choices[0].get("message", {}).get("content"):
                return True, choices[0]["message"]["content"].strip(), ProviderStatus.AVAILABLE
            return False, "", ProviderStatus.PROVIDER_ERROR

    try:
        return await asyncio.get_event_loop().run_in_executor(None, _sync_call)
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")[:250]
        status, _ = _classify_http_error(e.code, body)
        return False, f"HTTP {e.code}: {body}", status
    except (urllib.error.URLError, TimeoutError) as e:
        return False, f"Network timeout: {e}", ProviderStatus.TIMEOUT
    except Exception as e:
        return False, str(e), ProviderStatus.PROVIDER_ERROR


async def invoke_google_gemini(spec: ModelSpec, messages: List[Dict[str, str]], timeout: float = 30.0) -> Tuple[bool, str, str]:
    """Execute chat completion via Google Gemini."""
    if os.environ.get("HYDRA_MODE", "").lower() == "offline":
        return False, "Offline mode active: remote network calls blocked", ProviderStatus.UNAVAILABLE

    key = os.environ.get("GEMINI_API_KEY", "") or os.environ.get("ANTIGRAVITY_API_KEY", "")
    if not key or key.startswith("your_"):
        return False, "", ProviderStatus.AUTH_FAILED

    # Convert messages
    combined_prompt = "\n\n".join([f"{m['role'].upper()}: {m['content']}" for m in messages])
    endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{spec.model}:generateContent"
    payload = json.dumps({
        "contents": [{"parts": [{"text": combined_prompt}]}],
        "generationConfig": {
            "temperature": spec.temperature,
            "maxOutputTokens": spec.max_tokens,
        },
    }).encode("utf-8")

    req = urllib.request.Request(
        f"{endpoint}?key={key}",
        data=payload,
        method="POST",
        headers={"Content-Type": "application/json"},
    )

    def _sync_call():
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            candidates = data.get("candidates", [])
            if candidates:
                parts = candidates[0].get("content", {}).get("parts", [])
                if parts:
                    return True, parts[0].get("text", "").strip(), ProviderStatus.AVAILABLE
            return False, "", ProviderStatus.PROVIDER_ERROR

    try:
        return await asyncio.get_event_loop().run_in_executor(None, _sync_call)
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")[:250]
        status, _ = _classify_http_error(e.code, body)
        return False, f"HTTP {e.code}: {body}", status
    except (urllib.error.URLError, TimeoutError) as e:
        return False, f"Network timeout: {e}", ProviderStatus.TIMEOUT
    except Exception as e:
        return False, str(e), ProviderStatus.PROVIDER_ERROR


async def invoke_ollama(spec: ModelSpec, messages: List[Dict[str, str]], timeout: float = 15.0) -> Tuple[bool, str, str]:
    """Execute chat completion via local Ollama."""
    base_url = spec.endpoint or "http://localhost:11434"
    url = f"{base_url}/api/chat"
    payload = json.dumps({
        "model": spec.model,
        "messages": messages,
        "stream": False,
        "options": {"temperature": spec.temperature},
    }).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=payload,
        method="POST",
        headers={"Content-Type": "application/json"},
    )

    def _sync_call():
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            content = data.get("message", {}).get("content", "")
            if content:
                return True, content.strip(), ProviderStatus.AVAILABLE
            return False, "", ProviderStatus.PROVIDER_ERROR

    try:
        return await asyncio.get_event_loop().run_in_executor(None, _sync_call)
    except Exception as e:
        return False, str(e), ProviderStatus.UNAVAILABLE


async def invoke_llamacpp(spec: ModelSpec, messages: List[Dict[str, str]]) -> Tuple[bool, str, str]:
    """Execute chat completion via local llama.cpp adapter (llama-server or in-process GGUF)."""
    try:
        from core.providers import provider_manager
        from core.providers.base import ProviderRequest

        adapter = provider_manager.get_adapter("llamacpp")
        ok, reason = adapter.is_configured()
        if not ok:
            return False, reason, ProviderStatus.UNAVAILABLE
        resp = await adapter.generate(
            ProviderRequest(
                messages=messages,
                model=spec.model,
                temperature=spec.temperature,
                max_tokens=spec.max_tokens,
            )
        )
        if resp.success and resp.content.strip():
            return True, resp.content.strip(), ProviderStatus.AVAILABLE
        return False, resp.error or "Empty response from llamacpp", ProviderStatus.PROVIDER_ERROR
    except Exception as e:
        return False, str(e), ProviderStatus.UNAVAILABLE


async def execute_resilient_cascade(
    intent: str,
    messages: List[Dict[str, str]],
    custom_verifier: Optional[Callable[[str], Tuple[bool, str]]] = None,
) -> FallbackResult:
    """
    Execute invocation cascade with primary model and fallbacks.
    Performs response verification and exponential backoff retry.
    """
    cfg = registry.get_intent_config(intent)
    candidates = [cfg.primary] + cfg.fallback
    start_time = time.time()

    for idx, spec in enumerate(candidates):
        provider = spec.provider.lower()
        model_name = spec.model

        # Attempt invocation (up to 2 tries with exponential backoff on recoverable error)
        max_attempts = 2
        for attempt in range(1, max_attempts + 1):
            t0 = time.time()
            if provider == "openrouter":
                success, text, status = await invoke_openrouter(spec, messages)
            elif provider == "google":
                success, text, status = await invoke_google_gemini(spec, messages)
            elif provider == "ollama":
                success, text, status = await invoke_ollama(spec, messages)
            elif provider == "llamacpp":
                success, text, status = await invoke_llamacpp(spec, messages)
            else:
                success, text, status = False, f"Unsupported provider: {provider}", ProviderStatus.UNAVAILABLE

            duration_ms = round((time.time() - t0) * 1000, 2)

            if success and text:
                # If a custom verifier is provided, check response quality
                if custom_verifier:
                    v_ok, v_err = custom_verifier(text)
                    if not v_ok:
                        # Verification failed; treat as failure and proceed to next fallback
                        break
                
                total_latency = round((time.time() - start_time) * 1000, 2)
                return FallbackResult(
                    success=True,
                    content=text,
                    provider=provider,
                    model=model_name,
                    fallback_count=idx,
                    latency_ms=total_latency,
                    status=ProviderStatus.AVAILABLE,
                )

            # Check if recoverable
            if status in (ProviderStatus.RATE_LIMITED, ProviderStatus.TIMEOUT) and attempt < max_attempts:
                backoff = 0.5 * (2 ** (attempt - 1))
                await asyncio.sleep(backoff)
                continue
            else:
                break

    total_latency = round((time.time() - start_time) * 1000, 2)
    return FallbackResult(
        success=False,
        content="[HYDRA Error] All configured provider fallbacks were unavailable or failed verification.",
        provider=cfg.primary.provider,
        model=cfg.primary.model,
        fallback_count=len(candidates),
        latency_ms=total_latency,
        status=ProviderStatus.UNAVAILABLE,
        error_message="All fallbacks exhausted",
    )
