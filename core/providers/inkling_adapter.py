#!/usr/bin/env python3
"""
Inkling 2 Mini Provider Adapter (Looped Transformer Architecture) — Phase C
===========================================================================
Supports OpenAI-compatible hosted/Colab endpoints (INKLING_API_BASE + INKLING_API_KEY)
as well as local OpenAI-compatible/Ollama inference servers.
Includes looped-transformer recurrence metadata (`loop_steps`).
"""

import os
from typing import Any, AsyncGenerator, Dict, Optional, Tuple

from core.providers.base import (
    BaseProviderAdapter,
    ErrorCategory,
    ModelCapabilities,
    ProviderRequest,
    ProviderResponse,
    StreamChunk,
    fit_messages_to_context,
)
from core.providers.http_transport import post_openai_chat, stream_openai_chat


class InklingProviderAdapter(BaseProviderAdapter):
    def __init__(self, config: Dict[str, Any]):
        super().__init__("inkling", config)

    def _resolve_endpoint_and_key(self, use_local: bool = False) -> Tuple[str, str]:
        hosted = self.config.get("hosted", {})
        local = self.config.get("local", {})

        if use_local:
            base = local.get("ollama_endpoint", "http://localhost:11434/api/chat").replace("/api/chat", "/v1/chat/completions")
            return base, "local-inkling"

        endpoint = os.environ.get(hosted.get("endpoint_env", "INKLING_API_BASE"), "")
        if endpoint and not endpoint.endswith("/chat/completions"):
            endpoint = endpoint.rstrip("/") + "/v1/chat/completions"
        api_key = os.environ.get(hosted.get("api_key_env", "INKLING_API_KEY"), "")
        return endpoint, api_key

    def is_configured(self) -> Tuple[bool, str]:
        endpoint, _ = self._resolve_endpoint_and_key()
        if endpoint:
            return True, f"Inkling endpoint configured ({endpoint})"
        return False, "INKLING_API_BASE unset (set INKLING_API_BASE to hosted/Colab OpenAI-compatible URL)"

    async def _invoke_once(self, req: ProviderRequest, caps: ModelCapabilities) -> ProviderResponse:
        use_local = bool(req.extra_params.get("use_local", False))
        endpoint, key = self._resolve_endpoint_and_key(use_local=use_local)
        if not endpoint:
            return ProviderResponse(
                success=False,
                content="",
                provider=self.provider_name,
                model=caps.model,
                architecture=self.architecture,
                error_category=ErrorCategory.UNAVAILABLE,
                error_message="INKLING_API_BASE is not configured for Inkling 2 Mini",
            )

        loop_steps = int(req.extra_params.get("loop_steps", caps.extra.get("default_loop_steps", 4)))
        resp = await post_openai_chat(endpoint, key, self.provider_name, self.architecture, req, caps)
        resp.raw_metadata["loop_steps"] = loop_steps
        return resp

    async def stream(self, req: ProviderRequest) -> AsyncGenerator[StreamChunk, None]:
        caps = self.get_capabilities(req.model)
        safe_msgs = fit_messages_to_context(req.messages, caps.context_window, req.max_tokens or caps.max_output_tokens)
        bounded = ProviderRequest(messages=safe_msgs, model=caps.model, temperature=req.temperature, max_tokens=req.max_tokens, timeout=req.timeout, stream=True)
        endpoint, key = self._resolve_endpoint_and_key(use_local=bool(req.extra_params.get("use_local", False)))
        if not endpoint:
            yield StreamChunk(delta="", done=True, error="INKLING_API_BASE is not configured")
            return
        async for chunk in stream_openai_chat(endpoint, key, bounded, caps):
            yield chunk
