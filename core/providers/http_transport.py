#!/usr/bin/env python3
"""
Shared Async HTTP/SSE OpenAI-Compatible Transport (Phase C)
===========================================================
Uses httpx for production async requests, SSE streaming, timeouts, and token accounting.
"""

import os
import json
import time
import httpx
from typing import Any, AsyncGenerator, Dict, List, Optional, Tuple

from core.providers.base import (
    ErrorCategory,
    ModelCapabilities,
    ProviderRequest,
    ProviderResponse,
    StreamChunk,
    TokenUsage,
    classify_http_status,
    estimate_message_tokens,
)


async def post_openai_chat(
    endpoint: str,
    api_key: str,
    provider_name: str,
    architecture: str,
    req: ProviderRequest,
    caps: ModelCapabilities,
    extra_headers: Optional[Dict[str, str]] = None,
    extra_body: Optional[Dict[str, Any]] = None,
) -> ProviderResponse:
    """Execute a non-streaming OpenAI-compatible chat completion request."""
    headers = {
        "Content-Type": "application/json",
    }
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    if extra_headers:
        headers.update(extra_headers)

    payload: Dict[str, Any] = {
        "model": caps.model,
        "messages": req.messages,
        "temperature": req.temperature,
        "max_tokens": req.max_tokens or caps.max_output_tokens,
        "stream": False,
    }
    if req.tools and caps.supports_tools:
        payload["tools"] = req.tools
    if extra_body:
        payload.update(extra_body)

    t0 = time.time()
    try:
        use_trust_env = not ("127.0.0.1" in endpoint or "localhost" in endpoint)
        async with httpx.AsyncClient(timeout=req.timeout, trust_env=use_trust_env) as client:
            resp = await client.post(endpoint, headers=headers, json=payload)
            latency_ms = round((time.time() - t0) * 1000, 2)

            if resp.status_code != 200:
                cat, _ = classify_http_status(resp.status_code, resp.text)
                return ProviderResponse(
                    success=False,
                    content="",
                    provider=provider_name,
                    model=caps.model,
                    architecture=architecture,
                    latency_ms=latency_ms,
                    error_category=cat,
                    error_message=f"HTTP {resp.status_code}: {resp.text[:240]}",
                )

            data = resp.json()
            choices = data.get("choices", [])
            if not choices:
                return ProviderResponse(
                    success=False,
                    content="",
                    provider=provider_name,
                    model=caps.model,
                    architecture=architecture,
                    latency_ms=latency_ms,
                    error_category=ErrorCategory.SERVER_ERROR,
                    error_message="Empty choices array in provider response",
                )

            msg = choices[0].get("message", {})
            content = (msg.get("content") or "").strip()
            reasoning = (msg.get("reasoning_content") or msg.get("reasoning") or "").strip()

            usage_raw = data.get("usage", {})
            p_tok = int(usage_raw.get("prompt_tokens") or estimate_message_tokens(req.messages))
            c_tok = int(usage_raw.get("completion_tokens") or max(1, len(content) // 4))
            t_tok = int(usage_raw.get("total_tokens") or (p_tok + c_tok))
            cost = round((p_tok * caps.cost_per_1m_in + c_tok * caps.cost_per_1m_out) / 1_000_000.0, 6)

            return ProviderResponse(
                success=True,
                content=content,
                provider=provider_name,
                model=caps.model,
                architecture=architecture,
                usage=TokenUsage(p_tok, c_tok, t_tok, cost),
                reasoning_trace=reasoning,
                latency_ms=latency_ms,
                raw_metadata={"finish_reason": choices[0].get("finish_reason", "stop")},
            )
    except httpx.TimeoutException as err:
        return ProviderResponse(
            success=False,
            content="",
            provider=provider_name,
            model=caps.model,
            architecture=architecture,
            latency_ms=round((time.time() - t0) * 1000, 2),
            error_category=ErrorCategory.TIMEOUT,
            error_message=f"Request timed out after {req.timeout}s: {err}",
        )
    except httpx.RequestError as err:
        return ProviderResponse(
            success=False,
            content="",
            provider=provider_name,
            model=caps.model,
            architecture=architecture,
            latency_ms=round((time.time() - t0) * 1000, 2),
            error_category=ErrorCategory.UNAVAILABLE,
            error_message=f"Network error: {err}",
        )


async def stream_openai_chat(
    endpoint: str,
    api_key: str,
    req: ProviderRequest,
    caps: ModelCapabilities,
    extra_headers: Optional[Dict[str, str]] = None,
    extra_body: Optional[Dict[str, Any]] = None,
    allow_localhost_offline: bool = False,
) -> AsyncGenerator[StreamChunk, None]:
    """Stream SSE deltas from an OpenAI-compatible endpoint."""
    from core.offline_guard import is_offline_only
    if is_offline_only() and not allow_localhost_offline:
        yield StreamChunk(delta="", done=True, error="OFFLINE_ONLY mode active: cloud streaming blocked.")
        return

    headers = {
        "Content-Type": "application/json",
    }
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    if extra_headers:
        headers.update(extra_headers)

    payload: Dict[str, Any] = {
        "model": caps.model,
        "messages": req.messages,
        "temperature": req.temperature,
        "max_tokens": req.max_tokens or caps.max_output_tokens,
        "stream": True,
    }
    if extra_body:
        payload.update(extra_body)

    full_text = []
    try:
        use_trust_env = not ("127.0.0.1" in endpoint or "localhost" in endpoint)
        async with httpx.AsyncClient(timeout=req.timeout, trust_env=use_trust_env) as client:
            async with client.stream("POST", endpoint, headers=headers, json=payload) as resp:
                if resp.status_code != 200:
                    body = await resp.aread()
                    yield StreamChunk(delta="", done=True, error=f"HTTP {resp.status_code}: {body.decode('utf-8', errors='ignore')[:200]}")
                    return

                async for line in resp.aiter_lines():
                    if not line or not line.startswith("data:"):
                        continue
                    data_str = line[5:].strip()
                    if data_str == "[DONE]":
                        break
                    try:
                        chunk_json = json.loads(data_str)
                    except json.JSONDecodeError:
                        continue
                    choices = chunk_json.get("choices", [])
                    if not choices:
                        continue
                    delta = choices[0].get("delta", {})
                    content_piece = delta.get("content") or ""
                    reasoning_piece = delta.get("reasoning_content") or delta.get("reasoning") or ""
                    if content_piece or reasoning_piece:
                        full_text.append(content_piece)
                        yield StreamChunk(delta=content_piece, reasoning_delta=reasoning_piece, done=False)

        p_tok = estimate_message_tokens(req.messages)
        c_tok = max(1, len("".join(full_text)) // 4) if full_text else 0
        yield StreamChunk(
            delta="",
            done=True,
            usage=TokenUsage(p_tok, c_tok, p_tok + c_tok, 0.0),
        )
    except Exception as err:
        yield StreamChunk(delta="", done=True, error=str(err))
