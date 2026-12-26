#!/usr/bin/env python3
"""
HYDRA Commercial Platform ASGI Server (Phase I & LibreChat-Compatible API)
==========================================================================
Pure ASGI server (runnable with `uvicorn platform_api.server:app`) exposing:
  - LibreChat / OpenAI-compatible `/v1/models` & `/v1/chat/completions` (SSE streaming)
  - Multi-user auth (`/api/auth/register`, `/api/auth/login`, `/api/auth/me`)
  - API key management (`/api/keys`)
  - Conversation & memory endpoints (`/api/conversations`)
  - Agent ecosystem execution (`/api/agents`, `/api/agents/run`)
  - Real document extraction (`/api/files/extract`)
  - Admin RBAC dashboard metrics (`/api/admin/metrics`)
  - Serves the HYDRA Web UI (`frontend/index.html`) at `/`
"""

import asyncio
import json
import os
import pathlib
import time
import uuid
from typing import Any, Dict, List, Optional, Tuple

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from core.architecture_router import multi_arch_router, RoutingConstraints
from core.collaboration import collaborator
from core.providers import provider_manager
from core.providers.base import ProviderRequest
from core.memory import memory_store
from core.agents import agent_ecosystem
from core.agents.base import AgentExecutionRequest
from core.tools.document_extractor import parse_dimensional_items
from core.offline_guard import is_offline_only, install_offline_network_guard
from platform_api.auth import auth_store

if is_offline_only():
    install_offline_network_guard()

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent
FRONTEND_DIR = PROJECT_ROOT / "frontend"
MAX_REQUEST_BODY_BYTES = 2 * 1024 * 1024  # 2 MB limit
RATE_LIMIT_RPM = int(os.environ.get("HYDRA_RATE_LIMIT_RPM", "120"))
CORS_ORIGIN = os.environ.get("HYDRA_CORS_ORIGIN", "http://127.0.0.1:8000")
_RATE_BUCKETS: Dict[str, List[float]] = {}


def _check_rate_limit(client_key: str) -> bool:
    now = time.time()
    window = _RATE_BUCKETS.setdefault(client_key, [])
    window[:] = [ts for ts in window if now - ts < 60.0]
    if len(window) >= RATE_LIMIT_RPM:
        return False
    window.append(now)
    return True


async def _read_body(receive) -> bytes:
    chunks = []
    total = 0
    while True:
        message = await receive()
        chunk = message.get("body", b"")
        total += len(chunk)
        if total > MAX_REQUEST_BODY_BYTES:
            raise ValueError("PayloadTooLarge")
        chunks.append(chunk)
        if not message.get("more_body", False):
            break
    return b"".join(chunks)


async def _read_json(receive) -> Dict[str, Any]:
    raw = await _read_body(receive)
    return json.loads(raw or b"{}")


async def _send_json(send, status: int, data: Any):
    body = json.dumps(data, ensure_ascii=False).encode("utf-8")
    await send({
        "type": "http.response.start",
        "status": status,
        "headers": [
            [b"content-type", b"application/json; charset=utf-8"],
            [b"access-control-allow-origin", CORS_ORIGIN.encode("utf-8")],
            [b"access-control-allow-headers", b"authorization, content-type"],
            [b"access-control-allow-methods", b"GET, POST, OPTIONS"],
        ],
    })
    await send({"type": "http.response.body", "body": body})


async def _send_html(send, html_bytes: bytes, status: int = 200):
    await send({
        "type": "http.response.start",
        "status": status,
        "headers": [[b"content-type", b"text/html; charset=utf-8"]],
    })
    await send({"type": "http.response.body", "body": html_bytes})


def _authenticate_request(headers: Dict[bytes, bytes]) -> Optional[Dict[str, Any]]:
    auth_hdr = headers.get(b"authorization", b"").decode("utf-8", errors="ignore")
    if not auth_hdr.lower().startswith("bearer "):
        return None
    token = auth_hdr[7:].strip()
    if token.startswith("hydra-sk-"):
        return auth_store.verify_api_key(token)
    return auth_store.verify_token(token)


async def app(scope, receive, send):
    try:
        await _dispatch_request(scope, receive, send)
    except ValueError as err:
        if str(err) == "PayloadTooLarge":
            await _send_json(send, 413, {"error": "Request body exceeds 2 MB limit"})
            return
        raise


async def _dispatch_request(scope, receive, send):
    if scope["type"] != "http":
        return

    method = scope["method"].upper()
    path = scope["path"]
    headers = {k.lower(): v for k, v in scope.get("headers", [])}

    if method == "OPTIONS":
        await _send_json(send, 200, {"ok": True})
        return

    client_ip = (scope.get("client") or ("127.0.0.1", 0))[0]
    if not _check_rate_limit(client_ip):
        await _send_json(send, 429, {"error": "Rate limit exceeded. Try again shortly."})
        return

    # Optional HTTPS enforcement for hosted/pilot deployments
    if os.environ.get("HYDRA_REQUIRE_HTTPS", "").lower() == "true" and path != "/health":
        proto = headers.get(b"x-forwarded-proto", b"").decode("utf-8", errors="ignore").lower()
        if scope.get("scheme", "http") != "https" and proto != "https":
            await _send_json(send, 426, {"error": "HTTPS is required for hosted HYDRA deployment."})
            return

    # ── Serve Frontend UI & Personal Testing Lab ────────────────────────
    if method == "GET" and path in ("/", "/index.html"):
        idx = FRONTEND_DIR / "index.html"
        if idx.exists():
            await _send_html(send, idx.read_bytes())
        else:
            await _send_html(send, b"<h1>HYDRA Platform API Running</h1><p>Frontend not built.</p>")
        return

    if method == "GET" and path == "/lab":
        lab_html = FRONTEND_DIR / "lab.html"
        if lab_html.exists():
            await _send_html(send, lab_html.read_bytes())
        else:
            await _send_html(send, b"<h1>HYDRA Lab UI missing</h1>", status=404)
        return

    # ── HYDRA Thinking Engine v1.1 API ──────────────────────────────────
    if path.startswith("/api/engine/"):
        from platform_api.engine_router import (
            RateLimitError,
            UploadValidationError,
            ask_engine,
            book_job_manager,
            record_engine_feedback,
        )
        if method == "POST" and path == "/api/engine/ask":
            body = await _read_json(receive)
            res = ask_engine(body.get("question", ""))
            await _send_json(send, 200, res)
            return
        if method == "POST" and path == "/api/engine/books/add":
            body = await _read_json(receive)
            try:
                content = str(body.get("content", "")).encode("utf-8")
                res = book_job_manager.start_job(
                    meta=body.get("meta", {}),
                    filename=str(body.get("filename", "")),
                    content_bytes=content,
                    teacher_pin=str(body.get("teacher_pin", "")),
                    client_key=client_ip,
                )
                await _send_json(send, 202, res)
            except RateLimitError as exc:
                await _send_json(send, 429, {"error": str(exc)})
            except PermissionError as exc:
                await _send_json(send, 403, {"error": str(exc)})
            except (UploadValidationError, ValueError) as exc:
                await _send_json(send, 400, {"error": str(exc)})
            return
        if method == "GET" and path == "/api/engine/books/status":
            from urllib.parse import parse_qs
            jid = parse_qs(query_string).get("job_id", [""])[0]
            job = book_job_manager.get_job(jid)
            if not job:
                await _send_json(send, 404, {"error": "Job not found"})
            else:
                await _send_json(send, 200, job)
            return
        if method == "POST" and path == "/api/engine/books/cancel":
            body = await _read_json(receive)
            try:
                res = book_job_manager.cancel_job(
                    str(body.get("job_id", "")),
                    teacher_pin=str(body.get("teacher_pin", "")),
                    client_key=client_ip,
                )
                await _send_json(send, 200, res)
            except RateLimitError as exc:
                await _send_json(send, 429, {"error": str(exc)})
            except PermissionError as exc:
                await _send_json(send, 403, {"error": str(exc)})
            except KeyError as exc:
                await _send_json(send, 404, {"error": str(exc)})
            return
        if method == "POST" and path in ("/api/engine/feedback", "/api/engine/teacher-feedback"):
            body = await _read_json(receive)
            # Server sets auth_role solely from endpoint + verified PIN, NEVER from body['signal_source']
            auth_role = "teacher" if path == "/api/engine/teacher-feedback" else "unauthenticated_client"
            try:
                res = record_engine_feedback(
                    task_type=body.get("task_type", ""),
                    strategy=body.get("strategy", ""),
                    correct=bool(body.get("correct", False)),
                    seconds=float(body.get("seconds", 0.0)),
                    auth_role=auth_role,
                    teacher_pin=str(body.get("teacher_pin", "")),
                    client_key=client_ip,
                    question=str(body.get("question", "")),
                    wrong_answer=str(body.get("wrong_answer", "")),
                    correct_answer=str(body.get("correct_answer", "")),
                    solution=str(body.get("solution", "")),
                )
                await _send_json(send, 200, res)
            except RateLimitError as exc:
                await _send_json(send, 429, {"error": str(exc)})
            except PermissionError as exc:
                await _send_json(send, 403, {"error": str(exc)})
            except ValueError as exc:
                await _send_json(send, 400, {"error": str(exc)})
            return

    if method == "GET" and path == "/apex":
        apex_html = FRONTEND_DIR / "apex.html"
        if apex_html.exists():
            await _send_html(send, apex_html.read_bytes())
        else:
            await _send_html(send, b"<h1>HYDRA APEX UI missing</h1>", status=404)
        return

    if path.startswith("/api/apex/"):
        from platform_api.apex_router import handle_apex_api
        body = await _read_json_body(receive) if method == "POST" else {}
        if method == "GET" and "name=" in query_string:
            from urllib.parse import parse_qs
            qs = parse_qs(query_string)
            if qs.get("name"):
                body["name"] = qs["name"][0]
        code, payload = handle_apex_api(method, path, body)
        await _send_json(send, code, payload)
        return

    # ── Personal Live Testing Lab API (Localhost Trusted Session) ───────
    if path.startswith("/api/lab/"):
        from platform_api.lab_router import (
            get_system_ram_info,
            execute_lab_chat,
            execute_lab_chat_stream,
            lab_history,
            run_lab_benchmark,
            LAB_BENCHMARK_TESTS,
        )
        if method == "GET" and path == "/api/lab/status":
            ok_llama, msg_llama = provider_manager.get_adapter("llamacpp").is_configured()
            await _send_json(send, 200, {
                "offline_only": is_offline_only(),
                "provider": "llamacpp",
                "model": "Qwen3-1.7B-Q4_K_M",
                "llamacpp_ready": ok_llama,
                "llamacpp_status": msg_llama,
                "system_ram": get_system_ram_info(),
            })
            return
        if method == "POST" and path == "/api/lab/chat/stream":
            body = await _read_json(receive)
            await send({
                "type": "http.response.start",
                "status": 200,
                "headers": [
                    (b"content-type", b"text/event-stream; charset=utf-8"),
                    (b"cache-control", b"no-cache"),
                    (b"connection", b"keep-alive"),
                    (b"x-accel-buffering", b"no"),
                ],
            })
            async for evt in execute_lab_chat_stream(
                prompt=body.get("prompt", ""),
                mode=body.get("mode", "AUTO"),
                conversation_id=body.get("conversation_id", "lab_default"),
                show_thinking=bool(body.get("show_thinking", True)),
            ):
                line = f"data: {json.dumps(evt)}\n\n".encode("utf-8")
                await send({"type": "http.response.body", "body": line, "more_body": True})
            await send({"type": "http.response.body", "body": b"", "more_body": False})
            return
        if method == "POST" and path == "/api/lab/chat":
            body = await _read_json(receive)
            res = await execute_lab_chat(
                prompt=body.get("prompt", ""),
                mode=body.get("mode", "AUTO"),
                conversation_id=body.get("conversation_id", "lab_default"),
            )
            await _send_json(send, 200 if res.get("success") else 503, res)
            return
        if path == "/api/lab/history":
            if method == "GET":
                await _send_json(send, 200, {"history": lab_history.list_recent(30)})
                return
            if method == "DELETE":
                lab_history.clear()
                await _send_json(send, 200, {"cleared": True})
                return
        if method == "GET" and path == "/api/lab/benchmarks":
            await _send_json(send, 200, {"tests": [{"id": t["id"], "name": t["name"], "mode": t["mode"], "prompt": t["prompt"]} for t in LAB_BENCHMARK_TESTS]})
            return
        if method == "POST" and path == "/api/lab/benchmark":
            body = await _read_json(receive)
            res = await run_lab_benchmark(test_id=body.get("test_id"))
            await _send_json(send, 200, res)
            return

    # ── Health ──────────────────────────────────────────────────────────
    if method == "GET" and path == "/health":
        await _send_json(send, 200, {
            "status": "ok",
            "offline_only": is_offline_only(),
            "providers": provider_manager.status_report(),
            "agents": agent_ecosystem.status_report(),
        })
        return

    # ── Auth Endpoints ──────────────────────────────────────────────────
    if method == "POST" and path == "/api/auth/register":
        try:
            body = json.loads((await _read_body(receive)) or b"{}")
        except ValueError:
            await _send_json(send, 413, {"error": "Request body exceeds 2 MB limit"})
            return
        try:
            # Public registration always forces role='user' and tier='free' to prevent privilege escalation
            user = auth_store.register_user(
                email=body["email"],
                password=body["password"],
                role="user",
                tier="free",
            )
            token = auth_store.issue_token(user)
            await _send_json(send, 201, {"user": user, "access_token": token})
        except Exception as err:
            await _send_json(send, 400, {"error": str(err)})
        return

    if method == "POST" and path == "/api/auth/login":
        try:
            body = await _read_json(receive)
        except ValueError:
            await _send_json(send, 413, {"error": "Request body exceeds 2 MB limit"})
            return
        user = auth_store.authenticate_user(body.get("email", ""), body.get("password", ""))
        if not user:
            await _send_json(send, 401, {"error": "Invalid credentials"})
            return
        token = auth_store.issue_token(user)
        await _send_json(send, 200, {"user": user, "access_token": token})
        return

    if method == "GET" and path == "/api/auth/me":
        user = _authenticate_request(headers)
        if not user:
            await _send_json(send, 401, {"error": "Unauthorized"})
            return
        ok, used, quota = auth_store.check_quota(user["user_id"])
        await _send_json(send, 200, {"user": user, "quota": {"ok": ok, "used_today": used, "daily_limit": quota}})
        return

    # ── API Keys ────────────────────────────────────────────────────────
    if path == "/api/keys":
        user = _authenticate_request(headers)
        if not user:
            await _send_json(send, 401, {"error": "Unauthorized"})
            return
        if method == "GET":
            await _send_json(send, 200, {"keys": auth_store.list_api_keys(user["user_id"])})
            return
        if method == "POST":
            body = json.loads((await _read_body(receive)) or b"{}")
            created = auth_store.create_api_key(user["user_id"], label=body.get("label", "default"))
            await _send_json(send, 201, created)
            return

    if method == "POST" and path == "/api/keys/revoke":
        user = _authenticate_request(headers)
        if not user:
            await _send_json(send, 401, {"error": "Unauthorized"})
            return
        body = json.loads((await _read_body(receive)) or b"{}")
        revoked = auth_store.revoke_api_key(user["user_id"], body.get("key_id", ""))
        await _send_json(send, 200 if revoked else 404, {"revoked": revoked})
        return

    # ── Usage & Cost Reporting ──────────────────────────────────────────
    if method == "GET" and path == "/api/usage":
        user = _authenticate_request(headers)
        if not user:
            await _send_json(send, 401, {"error": "Unauthorized"})
            return
        await _send_json(send, 200, auth_store.get_user_usage_summary(user["user_id"]))
        return

    # ── OpenAI / LibreChat-Compatible Models List ───────────────────────
    if method == "GET" and path == "/v1/models":
        caps = provider_manager.list_capabilities()
        models_data = [
            {"id": "hydra-auto", "object": "model", "owned_by": "hydra-router"},
        ] + [
            {
                "id": f"{c.provider}/{c.model}",
                "object": "model",
                "owned_by": c.provider,
                "architecture": c.architecture,
                "context_window": c.context_window,
            }
            for c in caps
        ]
        await _send_json(send, 200, {"object": "list", "data": models_data})
        return

    # ── OpenAI / LibreChat-Compatible Chat Completions (SSE & JSON) ─────
    if method == "POST" and path == "/v1/chat/completions":
        user = _authenticate_request(headers)
        if not user:
            await _send_json(send, 401, {"error": "Unauthorized"})
            return

        quota_ok, used, quota = auth_store.check_quota(user["user_id"])
        if not quota_ok:
            await _send_json(send, 429, {"error": f"Daily token quota exceeded ({used}/{quota})"})
            return

        body = json.loads((await _read_body(receive)) or b"{}")
        messages: List[Dict[str, str]] = body.get("messages", [])
        requested_model = body.get("model", "hydra-auto")
        stream = bool(body.get("stream", False))
        conv_id = body.get("conversation_id", f"conv_{uuid.uuid4().hex[:10]}")
        raw_project_id = body.get("project_id", "default")
        scoped_project_id = f"{user['user_id']}:{raw_project_id}"
        collaborate_flag = bool(body.get("collaborate", False))

        last_user = next((m.get("content", "") for m in reversed(messages) if m.get("role") == "user"), "")
        memory_store.append_message(user["user_id"], conv_id, "user", last_user, project_id=scoped_project_id, model=requested_model)

        decision = multi_arch_router.route(last_user, RoutingConstraints())

        # Determine target provider/model
        target_provider = decision.selected_provider
        target_model = decision.selected_model
        if "/" in requested_model and not requested_model.startswith("hydra"):
            p_prefix, m_rest = requested_model.split("/", 1)
            if p_prefix in provider_manager.adapters:
                target_provider = p_prefix
                target_model = m_rest

        # Handle deterministic Tier 0 or Multi-Model Collaboration
        explicit_model = ("/" in requested_model and not requested_model.startswith("hydra"))
        should_collab = collaborate_flag or (not explicit_model and not stream and decision.requires_collaboration)
        if should_collab:
            collab = await collaborator.collaborate(last_user, intent=decision.intent)
            content = collab.final_answer
            resp_id = f"chatcmpl-{uuid.uuid4().hex[:12]}"
            memory_store.append_message(user["user_id"], conv_id, "assistant", content, project_id=scoped_project_id, model="hydra-collab")
            auth_store.record_usage(user["user_id"], "hydra-collab", target_model, max(1, len(last_user) // 4), max(1, len(content) // 4))
            await _send_json(send, 200, {
                "id": resp_id,
                "object": "chat.completion",
                "created": int(time.time()),
                "model": "hydra-collab",
                "choices": [{"index": 0, "message": {"role": "assistant", "content": content}, "finish_reason": "stop"}],
                "hydra_meta": {"routing": decision.to_dict(), "collaboration": collab.to_dict()},
            })
            return

        if target_provider == "local_python":
            from core.calculator import calculator
            import re
            m_expr = re.search(r"[\d\.\s\+\-\*\/\(\)\^\×\÷]{3,}", last_user)
            calc_out = calculator.evaluate_expression(m_expr.group(0) if m_expr else last_user)
            content = f"Result: {calc_out.get('result')} (Authoritative Deterministic Calculation)" if calc_out.get("success") else str(calc_out.get("error"))
            memory_store.append_message(user["user_id"], conv_id, "assistant", content, project_id=scoped_project_id, model="core.calculator")
            await _send_json(send, 200, {
                "id": f"chatcmpl-{uuid.uuid4().hex[:12]}",
                "object": "chat.completion",
                "created": int(time.time()),
                "model": "core.calculator",
                "choices": [{"index": 0, "message": {"role": "assistant", "content": content}, "finish_reason": "stop"}],
                "hydra_meta": {"routing": decision.to_dict()},
            })
            return

        adapter = provider_manager.get_adapter(target_provider)
        mem_ctx = memory_store.get_compressed_context(user["user_id"], scoped_project_id, max_chars=1200)
        enriched_msgs = ([{"role": "system", "content": f"Context:\n{mem_ctx}"}] + messages) if mem_ctx else messages
        req_obj = ProviderRequest(messages=enriched_msgs, model=target_model, temperature=float(body.get("temperature", 0.2)), stream=stream)

        if stream:
            await send({
                "type": "http.response.start",
                "status": 200,
                "headers": [
                    [b"content-type", b"text/event-stream; charset=utf-8"],
                    [b"cache-control", b"no-cache"],
                    [b"access-control-allow-origin", CORS_ORIGIN.encode("utf-8")],
                ],
            })
            collected = []
            async for chunk in adapter.stream(req_obj):
                if chunk.error:
                    err_evt = {"error": chunk.error}
                    await send({"type": "http.response.body", "body": f"data: {json.dumps(err_evt)}\n\n".encode("utf-8"), "more_body": True})
                    break
                if chunk.delta:
                    collected.append(chunk.delta)
                    sse_payload = {
                        "id": f"chatcmpl-{conv_id}",
                        "object": "chat.completion.chunk",
                        "created": int(time.time()),
                        "model": f"{target_provider}/{target_model}",
                        "choices": [{"index": 0, "delta": {"content": chunk.delta}, "finish_reason": None}],
                    }
                    await send({"type": "http.response.body", "body": f"data: {json.dumps(sse_payload)}\n\n".encode("utf-8"), "more_body": True})
            await send({"type": "http.response.body", "body": b"data: [DONE]\n\n", "more_body": False})
            full_ans = "".join(collected)
            if full_ans:
                memory_store.append_message(user["user_id"], conv_id, "assistant", full_ans, project_id=scoped_project_id, model=target_model)
                auth_store.record_usage(user["user_id"], target_provider, target_model, max(1, len(last_user) // 4), max(1, len(full_ans) // 4))
            return

        fallback_used = False
        resp = await adapter.generate(req_obj)
        if not resp.success and not is_offline_only():
            # Two-provider automatic fallback (qwen <-> deepseek) in online mode only
            alt_provider = "deepseek" if target_provider == "qwen" else "qwen"
            alt_adapter = provider_manager.get_adapter(alt_provider)
            alt_req = ProviderRequest(messages=enriched_msgs, model=alt_adapter.default_model, temperature=req_obj.temperature, stream=False)
            resp = await alt_adapter.generate(alt_req)
            fallback_used = True
        if not resp.success:
            await _send_json(send, 502, {"error": resp.error_message, "category": resp.error_category, "routing": decision.to_dict()})
            return

        memory_store.append_message(user["user_id"], conv_id, "assistant", resp.content, project_id=scoped_project_id, model=resp.model)
        auth_store.record_usage(user["user_id"], resp.provider, resp.model, resp.usage.prompt_tokens, resp.usage.completion_tokens, resp.usage.estimated_cost_usd)
        await _send_json(send, 200, {
            "id": f"chatcmpl-{uuid.uuid4().hex[:12]}",
            "object": "chat.completion",
            "created": int(time.time()),
            "model": f"{resp.provider}/{resp.model}",
            "choices": [{"index": 0, "message": {"role": "assistant", "content": resp.content}, "finish_reason": "stop"}],
            "usage": {
                "prompt_tokens": resp.usage.prompt_tokens,
                "completion_tokens": resp.usage.completion_tokens,
                "total_tokens": resp.usage.total_tokens,
            },
            "hydra_meta": {"routing": decision.to_dict(), "reasoning_trace": resp.reasoning_trace, "fallback_used": fallback_used},
        })
        return

    # ── Project Memory (Strictly Isolated per user_id:project_id) ───────
    if path.startswith("/api/projects/") and path.endswith("/memory"):
        user = _authenticate_request(headers)
        if not user:
            await _send_json(send, 401, {"error": "Unauthorized"})
            return
        raw_pid = path.split("/")[3] if len(path.split("/")) >= 5 else "default"
        scoped_pid = f"{user['user_id']}:{raw_pid}"
        if method == "GET":
            await _send_json(send, 200, {"project_id": raw_pid, "memories": memory_store.get_project_memories(scoped_pid)})
            return
        if method == "POST":
            body = json.loads((await _read_body(receive)) or b"{}")
            memory_store.set_project_memory(
                scoped_pid,
                key=body["key"],
                value=body["value"],
                provenance=body.get("provenance", "user_verified"),
                verified=bool(body.get("verified", True)),
            )
            await _send_json(send, 201, {"saved": True, "project_id": raw_pid, "key": body["key"]})
            return

    # ── Conversations ───────────────────────────────────────────────────
    if path.startswith("/api/conversations"):
        user = _authenticate_request(headers)
        if not user:
            await _send_json(send, 401, {"error": "Unauthorized"})
            return
        if path == "/api/conversations" and method == "GET":
            await _send_json(send, 200, {"conversations": memory_store.list_conversations(user["user_id"])})
            return
        conv_id = path.split("/")[-1]
        await _send_json(send, 200, {"messages": memory_store.get_conversation(user["user_id"], conv_id)})
        return

    # ── Agent Ecosystem ─────────────────────────────────────────────────
    if method == "GET" and path == "/api/agents":
        await _send_json(send, 200, {"agents": agent_ecosystem.status_report()})
        return

    if method == "POST" and path == "/api/agents/run":
        user = _authenticate_request(headers)
        if not user:
            await _send_json(send, 401, {"error": "Unauthorized"})
            return
        body = json.loads((await _read_body(receive)) or b"{}")
        req_read_only = bool(body.get("read_only", True))
        req_approved = bool(body.get("approved_by_human", False))
        if (not req_read_only or req_approved) and user["role"] not in ("admin", "developer"):
            await _send_json(send, 403, {"error": "Forbidden: developer or admin role required for mutating/approved agent runs"})
            return
        res = await agent_ecosystem.run(
            body.get("agent", "openhands"),
            AgentExecutionRequest(
                task=body.get("task", ""),
                workspace_root=PROJECT_ROOT,
                read_only=req_read_only,
                approved_by_human=req_approved,
            ),
        )
        await _send_json(send, 200 if res.success else 403, res.to_dict())
        return

    # ── File Upload / Extraction ────────────────────────────────────────
    if method == "POST" and path == "/api/files/extract":
        user = _authenticate_request(headers)
        if not user:
            await _send_json(send, 401, {"error": "Unauthorized"})
            return
        body = json.loads((await _read_body(receive)) or b"{}")
        text_content = body.get("content", "")
        items = parse_dimensional_items(text_content)
        await _send_json(send, 200, {"extracted_items": items, "count": len(items)})
        return

    # ── Admin Dashboard Metrics (RBAC Enforced) ─────────────────────────
    if method == "GET" and path == "/api/admin/metrics":
        user = _authenticate_request(headers)
        if not user:
            await _send_json(send, 401, {"error": "Unauthorized"})
            return
        if user["role"] != "admin":
            await _send_json(send, 403, {"error": "Forbidden: admin role required"})
            return
        await _send_json(send, 200, {
            "summary": auth_store.admin_summary(),
            "providers": provider_manager.status_report(),
            "agents": agent_ecosystem.status_report(),
        })
        return

    await _send_json(send, 404, {"error": f"Not found: {method} {path}"})
