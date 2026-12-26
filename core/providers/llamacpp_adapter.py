#!/usr/bin/env python3
"""
HYDRA Local llama.cpp Provider Adapter (Offline-First CPU Inference)
====================================================================
Designed for Intel Core i5 (6th Gen) / 8 GB DDR4 RAM / CPU-only:
  - Target Model: Qwen3-1.7B Instruct GGUF Q4_K_M
  - Initial Context Window: 2048 tokens
  - Single loaded model, sequential execution
  - Mode A: Local `llama-server` HTTP OpenAI-compatible endpoint (http://127.0.0.1:8080/v1/chat/completions)
  - Mode B: In-process `llama-cpp-python` (`LLAMACPP_MODEL_PATH`, n_ctx=2048, n_gpu_layers=0, n_threads=4)
  - Strictly localhost/local-only; never contacts cloud APIs or triggers auto-downloads.
"""

import os
import pathlib
import time
from typing import Any, AsyncGenerator, Dict, Optional, Tuple

import httpx

from core.offline_guard import is_loopback_host
from core.providers.base import (
    BaseProviderAdapter,
    ErrorCategory,
    ModelCapabilities,
    ProviderRequest,
    ProviderResponse,
    StreamChunk,
    TokenUsage,
    fit_messages_to_context,
)
from core.providers.http_transport import post_openai_chat, stream_openai_chat


class LlamaCppLocalAdapter(BaseProviderAdapter):
    """CPU-only local llama.cpp adapter (llama-server HTTP or llama-cpp-python)."""

    def __init__(self, config: Dict[str, Any]):
        super().__init__("llamacpp", config)
        self._inproc_llm = None
        self._load_time_ms: Optional[float] = None

    def _resolve_server_url(self) -> str:
        local = self.config.get("local", {})
        url = os.environ.get("LLAMACPP_SERVER_URL", local.get("server_endpoint", "http://127.0.0.1:8080/v1/chat/completions"))
        return url

    def _resolve_model_path(self) -> str:
        local = self.config.get("local", {})
        return os.environ.get("LLAMACPP_MODEL_PATH", local.get("default_model_path", "models/Qwen3-1.7B-Q4_K_M.gguf"))

    def is_configured(self) -> Tuple[bool, str]:
        # Check in-process GGUF + llama_cpp first
        mpath = pathlib.Path(self._resolve_model_path())
        if mpath.exists() and mpath.is_file():
            try:
                __import__("llama_cpp")
                return True, f"In-process llama-cpp-python ready ({mpath.name})"
            except ImportError:
                pass

        # Check localhost llama-server health (bypass system HTTP_PROXY for loopback)
        url = self._resolve_server_url()
        health_url = url.split("/v1/")[0].rstrip("/") + "/health"
        try:
            r = httpx.get(health_url, timeout=1.0, trust_env=False)
            if r.status_code == 200:
                return True, f"Local llama-server running at {url}"
        except Exception:
            pass

        return False, f"Local llama-server not running at {url} and GGUF missing at {mpath}"

    def _validate_loopback(self, url: str) -> bool:
        from urllib.parse import urlparse
        parsed = urlparse(url)
        return is_loopback_host(parsed.hostname)

    async def generate(self, req: ProviderRequest, max_retries: int = 1) -> ProviderResponse:
        """Override generate so OFFLINE_ONLY permits localhost/in-process llama.cpp."""
        caps = self.get_capabilities(req.model)
        safe_messages = fit_messages_to_context(
            req.messages,
            caps.context_window,
            req.max_tokens or caps.max_output_tokens,
        )
        bounded = ProviderRequest(
            messages=safe_messages,
            model=caps.model,
            temperature=req.temperature,
            max_tokens=req.max_tokens or caps.max_output_tokens,
            timeout=req.timeout,
            stream=False,
            extra_params=req.extra_params,
        )
        return await self._invoke_once(bounded, caps)

    async def _invoke_once(self, req: ProviderRequest, caps: ModelCapabilities) -> ProviderResponse:
        # 1. Try in-process llama-cpp-python if model file exists
        mpath = pathlib.Path(self._resolve_model_path())
        if mpath.exists() and mpath.is_file():
            try:
                from llama_cpp import Llama  # type: ignore
                if self._inproc_llm is None:
                    t_load = time.time()
                    n_threads = int(os.environ.get("LLAMACPP_THREADS", "4"))
                    self._inproc_llm = Llama(
                        model_path=str(mpath),
                        n_ctx=caps.context_window,
                        n_gpu_layers=0,
                        n_threads=n_threads,
                        use_mmap=True,
                        verbose=False,
                    )
                    self._load_time_ms = round((time.time() - t_load) * 1000, 2)

                t0 = time.time()
                out = self._inproc_llm.create_chat_completion(
                    messages=req.messages,
                    temperature=req.temperature,
                    max_tokens=req.max_tokens or caps.max_output_tokens,
                )
                lat = round((time.time() - t0) * 1000, 2)
                content = out["choices"][0]["message"]["content"].strip()
                u = out.get("usage", {})
                p_tok = int(u.get("prompt_tokens", 0))
                c_tok = int(u.get("completion_tokens", 0))
                tps = round((c_tok / (lat / 1000.0)), 2) if lat > 0 and c_tok > 0 else 0.0
                return ProviderResponse(
                    success=True,
                    content=content,
                    provider=self.provider_name,
                    model=caps.model,
                    architecture=self.architecture,
                    usage=TokenUsage(p_tok, c_tok, p_tok + c_tok, 0.0),
                    latency_ms=lat,
                    raw_metadata={"mode": "in_process", "load_time_ms": self._load_time_ms, "tokens_per_sec": tps},
                )
            except ImportError:
                pass
            except Exception as err:
                return ProviderResponse(
                    success=False,
                    content="",
                    provider=self.provider_name,
                    model=caps.model,
                    architecture=self.architecture,
                    error_category=ErrorCategory.UNAVAILABLE,
                    error_message=f"llama-cpp-python error: {err}",
                )

        # 2. Try localhost llama-server HTTP endpoint
        url = self._resolve_server_url()
        if not self._validate_loopback(url):
            return ProviderResponse(
                success=False,
                content="",
                provider=self.provider_name,
                model=caps.model,
                architecture=self.architecture,
                error_category=ErrorCategory.OFFLINE_BLOCKED,
                error_message=f"Blocked non-loopback LLAMACPP_SERVER_URL: {url}",
            )

        resp = await post_openai_chat(url, "local-llamacpp", self.provider_name, self.architecture, req, caps)
        if resp.success and resp.latency_ms > 0 and resp.usage.completion_tokens > 0:
            resp.raw_metadata["tokens_per_sec"] = round(resp.usage.completion_tokens / (resp.latency_ms / 1000.0), 2)
        return resp

    async def stream(self, req: ProviderRequest) -> AsyncGenerator[StreamChunk, None]:
        caps = self.get_capabilities(req.model)
        safe_msgs = fit_messages_to_context(req.messages, caps.context_window, req.max_tokens or caps.max_output_tokens)
        bounded = ProviderRequest(messages=safe_msgs, model=caps.model, temperature=req.temperature, max_tokens=req.max_tokens, timeout=req.timeout, stream=True)
        url = self._resolve_server_url()
        if not self._validate_loopback(url):
            yield StreamChunk(delta="", done=True, error=f"Blocked non-loopback URL: {url}")
            return
        async for chunk in stream_openai_chat(url, "local-llamacpp", bounded, caps, allow_localhost_offline=True):
            yield chunk
