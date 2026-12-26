#!/usr/bin/env python3
"""
HYDRA Multi-Model Provider Base Adapter (Phase C)
=================================================
Defines production-oriented provider abstractions:
- Capability metadata & architecture classification
- Context-window management & message budgeting
- Token accounting
- Error classification & exponential backoff retries
- Synchronous & async streaming interfaces
"""

import os
import json
import time
import asyncio
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, AsyncGenerator, Dict, List, Optional, Tuple


class ErrorCategory:
    NONE = "none"
    AUTH = "authentication_failed"
    RATE_LIMIT = "rate_limited"
    TIMEOUT = "timeout"
    SERVER_ERROR = "server_error"
    CONTEXT_OVERFLOW = "context_overflow"
    INVALID_MODEL = "invalid_model"
    OFFLINE_BLOCKED = "offline_blocked"
    UNAVAILABLE = "unavailable"


@dataclass
class ModelCapabilities:
    provider: str
    model: str
    architecture: str  # standard_transformer | reasoning_moe | looped_transformer
    context_window: int = 32768
    max_output_tokens: int = 4096
    supports_streaming: bool = True
    supports_tools: bool = True
    supports_vision: bool = False
    supports_reasoning_trace: bool = False
    cost_per_1m_in: float = 0.0
    cost_per_1m_out: float = 0.0
    avg_latency_ms: int = 1500
    strengths: List[str] = field(default_factory=list)
    extra: Dict[str, Any] = field(default_factory=dict)


@dataclass
class TokenUsage:
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    estimated_cost_usd: float = 0.0


@dataclass
class ProviderRequest:
    messages: List[Dict[str, str]]
    model: Optional[str] = None
    temperature: float = 0.2
    max_tokens: Optional[int] = None
    timeout: float = 30.0
    stream: bool = False
    tools: Optional[List[Dict[str, Any]]] = None
    extra_params: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ProviderResponse:
    success: bool
    content: str
    provider: str
    model: str
    architecture: str
    usage: TokenUsage = field(default_factory=TokenUsage)
    reasoning_trace: str = ""
    latency_ms: float = 0.0
    error_category: str = ErrorCategory.NONE
    error_message: str = ""
    raw_metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class StreamChunk:
    delta: str
    done: bool = False
    reasoning_delta: str = ""
    usage: Optional[TokenUsage] = None
    error: str = ""


def classify_http_status(status_code: int, body: str = "") -> Tuple[str, bool]:
    """Classify HTTP status into ErrorCategory and retryability."""
    b = (body or "").lower()
    if status_code in (401, 403) or "api key" in b or "unauthorized" in b:
        return ErrorCategory.AUTH, False
    if status_code == 429 or "rate limit" in b or "quota" in b:
        return ErrorCategory.RATE_LIMIT, True
    if status_code == 404 or "model not found" in b:
        return ErrorCategory.INVALID_MODEL, False
    if status_code == 400 and ("context" in b or "token" in b or "length" in b):
        return ErrorCategory.CONTEXT_OVERFLOW, False
    if status_code >= 500 or status_code == 408:
        return ErrorCategory.SERVER_ERROR, True
    return ErrorCategory.UNAVAILABLE, False


def estimate_message_tokens(messages: List[Dict[str, str]]) -> int:
    total_chars = sum(len(str(m.get("content", ""))) + len(str(m.get("role", ""))) for m in messages)
    return max(1, total_chars // 4)


def fit_messages_to_context(
    messages: List[Dict[str, str]],
    context_window: int,
    max_output_tokens: int,
) -> List[Dict[str, str]]:
    """
    Context-window manager: preserves system prompt and latest user turn,
    trimming oldest middle turns or truncating oversized content if needed.
    """
    budget = max(512, context_window - max_output_tokens - 128)
    if estimate_message_tokens(messages) <= budget:
        return messages

    system_msgs = [m for m in messages if m.get("role") == "system"]
    other_msgs = [m for m in messages if m.get("role") != "system"]

    kept: List[Dict[str, str]] = []
    # Always keep the newest message, truncated if necessary
    for msg in reversed(other_msgs):
        candidate = system_msgs + list(reversed(kept)) + [msg]
        if estimate_message_tokens(candidate) <= budget:
            kept.append(msg)
        elif not kept:
            # Truncate the single latest message to fit budget
            max_chars = max(256, (budget - estimate_message_tokens(system_msgs)) * 4)
            truncated = dict(msg)
            content = str(msg.get("content", ""))
            truncated["content"] = content[:max_chars] + "\n...[context truncated to fit model window]"
            kept.append(truncated)
            break
        else:
            break

    return system_msgs + list(reversed(kept))


class BaseProviderAdapter(ABC):
    """Abstract production provider adapter with retry, timeout, and token accounting."""

    def __init__(self, provider_name: str, config: Dict[str, Any]):
        self.provider_name = provider_name
        self.config = config
        self.architecture = config.get("architecture", "standard_transformer")
        self.default_model = config.get("default_model", "")
        self.models_cfg: Dict[str, Dict[str, Any]] = config.get("models", {})

    def get_capabilities(self, model: Optional[str] = None) -> ModelCapabilities:
        m = model or self.default_model
        m_cfg = self.models_cfg.get(m, {})
        return ModelCapabilities(
            provider=self.provider_name,
            model=m,
            architecture=self.architecture,
            context_window=int(m_cfg.get("context_window", 32768)),
            max_output_tokens=int(m_cfg.get("max_output_tokens", 4096)),
            supports_streaming=bool(m_cfg.get("supports_streaming", True)),
            supports_tools=bool(m_cfg.get("supports_tools", True)),
            supports_vision=bool(m_cfg.get("supports_vision", False)),
            supports_reasoning_trace=bool(m_cfg.get("supports_reasoning_trace", False)),
            cost_per_1m_in=float(m_cfg.get("cost_per_1m_in", 0.0)),
            cost_per_1m_out=float(m_cfg.get("cost_per_1m_out", 0.0)),
            avg_latency_ms=int(m_cfg.get("avg_latency_ms", 1500)),
            strengths=list(m_cfg.get("strengths", [])),
            extra={k: v for k, v in m_cfg.items() if k not in {
                "context_window", "max_output_tokens", "supports_streaming",
                "supports_tools", "supports_vision", "supports_reasoning_trace",
                "cost_per_1m_in", "cost_per_1m_out", "avg_latency_ms", "strengths",
            }},
        )

    def _compute_cost(self, caps: ModelCapabilities, prompt_tokens: int, completion_tokens: int) -> float:
        return round(
            (prompt_tokens * caps.cost_per_1m_in + completion_tokens * caps.cost_per_1m_out) / 1_000_000.0,
            6,
        )

    @abstractmethod
    def is_configured(self) -> Tuple[bool, str]:
        """Return (is_ready, diagnostic_reason)."""
        pass

    @abstractmethod
    async def _invoke_once(self, req: ProviderRequest, caps: ModelCapabilities) -> ProviderResponse:
        pass

    async def generate(self, req: ProviderRequest, max_retries: int = 2) -> ProviderResponse:
        from core.offline_guard import is_offline_only
        if is_offline_only():
            return ProviderResponse(
                success=False,
                content="",
                provider=self.provider_name,
                model=req.model or self.default_model,
                architecture=self.architecture,
                error_category=ErrorCategory.OFFLINE_BLOCKED,
                error_message="OFFLINE_ONLY mode active: cloud inference blocked.",
            )

        caps = self.get_capabilities(req.model)
        safe_messages = fit_messages_to_context(
            req.messages,
            caps.context_window,
            req.max_tokens or caps.max_output_tokens,
        )
        bounded_req = ProviderRequest(
            messages=safe_messages,
            model=caps.model,
            temperature=req.temperature,
            max_tokens=req.max_tokens or caps.max_output_tokens,
            timeout=req.timeout,
            stream=False,
            tools=req.tools,
            extra_params=req.extra_params,
        )

        last_resp: Optional[ProviderResponse] = None
        for attempt in range(max_retries + 1):
            t0 = time.time()
            resp = await self._invoke_once(bounded_req, caps)
            if resp.latency_ms <= 0:
                resp.latency_ms = round((time.time() - t0) * 1000, 2)
            if resp.success:
                return resp
            last_resp = resp
            if resp.error_category not in (ErrorCategory.RATE_LIMIT, ErrorCategory.TIMEOUT, ErrorCategory.SERVER_ERROR):
                break
            if attempt < max_retries:
                await asyncio.sleep(0.5 * (2 ** attempt))

        return last_resp or ProviderResponse(
            success=False,
            content="",
            provider=self.provider_name,
            model=caps.model,
            architecture=self.architecture,
            error_category=ErrorCategory.UNAVAILABLE,
            error_message="Provider invocation failed",
        )

    @abstractmethod
    async def stream(self, req: ProviderRequest) -> AsyncGenerator[StreamChunk, None]:
        """Yield incremental StreamChunk tokens."""
        yield StreamChunk(delta="", done=True)
