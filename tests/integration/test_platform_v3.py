#!/usr/bin/env python3
"""
HYDRA Multi-Architecture Platform Integration Suite (Phase K)
=============================================================
Validates Phases C through I:
  - Provider adapters & context-window management (Phase C)
  - Multi-architecture intelligence router (Phase D)
  - Multi-model collaboration & disagreement detection (Phase E)
  - Agent ecosystem & human-approval gates (Phase F)
  - User/project isolated memory & repo indexing (Phase G)
  - Real document extraction (.txt/.json/.csv/.docx) & code sandbox (Phase H)
  - Commercial auth, RBAC, quotas, API keys & ASGI endpoints (Phase I & B)
"""

import asyncio
import json
import os
import pathlib
import sys
import tempfile
import zipfile

import httpx

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.providers import provider_manager
from core.providers.base import fit_messages_to_context, ProviderResponse, TokenUsage
from core.architecture_router import multi_arch_router, RoutingConstraints
from core.collaboration import collaborator
from core.agents import agent_ecosystem
from core.agents.base import AgentExecutionRequest
from core.memory.memory_store import MemoryStore
from core.tools.document_extractor import extract_text_from_file, parse_dimensional_items
from core.tools.filesystem_tools import execute_python_sandboxed
from platform_api.auth import PlatformAuthStore
from platform_api.server import app


def test_providers_and_context_window():
    caps = provider_manager.list_capabilities()
    providers = {c.provider for c in caps}
    assert providers == {"llamacpp"}, f"Expected only llamacpp in {providers}"

    msgs = [
        {"role": "system", "content": "System prompt."},
        {"role": "user", "content": "A" * 10000},
        {"role": "user", "content": "Latest question"},
    ]
    trimmed = fit_messages_to_context(msgs, context_window=2048, max_output_tokens=512)
    assert any(m["role"] == "system" for m in trimmed)
    assert any("Latest question" in m["content"] for m in trimmed)
    print("  [PASS] Phase C: Providers & context-window management")


def test_multi_arch_router():
    d_math = multi_arch_router.route("Calculate 125 * 48")
    assert d_math.escalation_tier == 0 and d_math.selected_provider == "local_python"

    d_code = multi_arch_router.route("Write a Python async FastAPI service with JWT auth")
    assert d_code.selected_provider == "llamacpp"
    assert d_code.selected_architecture == "local_cpu_gguf"

    d_reason = multi_arch_router.route("Prove whether the distributed consensus algorithm terminates and optimize trade-offs")
    assert d_reason.escalation_tier >= 2
    print("  [PASS] Phase D: Multi-architecture router & escalation")


def test_collaboration_engine():
    def mock_invoke(provider: str, messages):
        if provider == "qwen":
            return ProviderResponse(True, "The total area is 12.5 sq.m. APPROVED.", "qwen", "qwen-2.5", "standard_transformer", TokenUsage(10, 10, 20))
        return ProviderResponse(True, "The total area is 99.0 sq.m.", "deepseek", "deepseek-r1", "reasoning_moe", TokenUsage(10, 12, 22), reasoning_trace="Checked math.")

    res = asyncio.run(collaborator.collaborate("Calculate area", intent="general", providers=["qwen", "deepseek"], invoke_override=mock_invoke))
    assert res.success
    assert res.disagreement_detected is True
    assert len(res.reviews) == 1
    print("  [PASS] Phase E: Multi-model collaboration & disagreement detection")


def test_agent_ecosystem_gates():
    rep = agent_ecosystem.status_report()
    assert {"openhands", "goose", "opencode", "mcp"}.issubset(rep.keys())

    blocked = asyncio.run(agent_ecosystem.run("openhands", AgentExecutionRequest(
        task="Delete all temporary files in repo",
        workspace_root=PROJECT_ROOT,
        read_only=False,
        approved_by_human=False,
    )))
    assert blocked.success is False and blocked.requires_approval is True
    print("  [PASS] Phase F: Agent ecosystem & human-approval gate")


def test_memory_isolation():
    with tempfile.TemporaryDirectory() as tmp:
        mem = MemoryStore(db_path=pathlib.Path(tmp) / "mem.db")
        mem.set_user_memory("user_a", "theme", "dark")
        mem.set_user_memory("user_b", "theme", "light")
        mem.set_project_memory("proj_1", "stack", "HYDRA", verified=True)

        assert mem.get_user_memories("user_a")[0]["mem_value"] == "dark"
        assert mem.get_user_memories("user_b")[0]["mem_value"] == "light"
        assert len(mem.get_project_memories("proj_1", verified_only=True)) == 1
        mem.append_message("user_a", "c1", "user", "Hello HYDRA", project_id="proj_1")
        assert len(mem.get_conversation("user_a", "c1")) == 1
        assert len(mem.get_conversation("user_b", "c1")) == 0
    print("  [PASS] Phase G: User & project memory isolation")


def test_real_tools_and_extraction():
    with tempfile.TemporaryDirectory() as tmp:
        tdir = pathlib.Path(tmp)
        docx_path = tdir / "spec.docx"
        with zipfile.ZipFile(docx_path, "w") as zf:
            zf.writestr("word/document.xml", '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>2400 x 1200 mm | qty: 2 | 10mm Clear</w:t></w:r></w:p></w:body></w:document>')
        doc_res = extract_text_from_file(docx_path)
        items = parse_dimensional_items(doc_res["text"])
        assert len(items) == 1 and items[0]["width_mm"] == 2400.0 and items[0]["quantity"] == 2

        safe_exec = execute_python_sandboxed("print(6 * 7)", cwd=tdir, read_only=True)
        assert safe_exec["success"] and safe_exec["stdout"].strip() == "42"

        blocked_exec = execute_python_sandboxed("import os; os.remove('x')", cwd=tdir, read_only=True)
        assert not blocked_exec["success"]
    print("  [PASS] Phase H: Real DOCX extraction & sandboxed Python execution")


def test_platform_auth_and_asgi():
    async def _run():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            r_health = await client.get("/health")
            assert r_health.status_code == 200

            r_ui = await client.get("/")
            assert r_ui.status_code == 200 and "HYDRA" in r_ui.text

            email = f"test_{os.getpid()}@hydra.local"
            r_reg = await client.post("/api/auth/register", json={"email": email, "password": "StrongPassword!1", "role": "user"})
            assert r_reg.status_code == 201
            tok = r_reg.json()["access_token"]
            hdrs = {"Authorization": f"Bearer {tok}"}

            # RBAC: non-admin blocked from /api/admin/metrics
            r_adm = await client.get("/api/admin/metrics", headers=hdrs)
            assert r_adm.status_code == 403

            # OpenAI / LibreChat-compatible models & deterministic chat
            r_models = await client.get("/v1/models")
            assert r_models.status_code == 200 and any(m["id"] == "hydra-auto" for m in r_models.json()["data"])

            r_chat = await client.post("/v1/chat/completions", headers=hdrs, json={
                "model": "hydra-auto",
                "messages": [{"role": "user", "content": "Calculate 15 * 20"}],
            })
            assert r_chat.status_code == 200
            assert "300" in r_chat.json()["choices"][0]["message"]["content"]

            # V3.1: Project memory isolation, usage/cost API, key revocation, HTTPS guard
            r_pm_set = await client.post("/api/projects/alpha/memory", headers=hdrs, json={"key": "glass", "value": "12mm"})
            assert r_pm_set.status_code == 201
            r_pm_get = await client.get("/api/projects/alpha/memory", headers=hdrs)
            assert r_pm_get.status_code == 200 and len(r_pm_get.json()["memories"]) == 1

            r_usage = await client.get("/api/usage", headers=hdrs)
            assert r_usage.status_code == 200 and "total_cost_usd" in r_usage.json()

            r_k = await client.post("/api/keys", headers=hdrs, json={"label": "rev-test"})
            assert r_k.status_code == 201
            r_rev = await client.post("/api/keys/revoke", headers=hdrs, json={"key_id": r_k.json()["key_id"]})
            assert r_rev.status_code == 200 and r_rev.json()["revoked"] is True

            os.environ["HYDRA_REQUIRE_HTTPS"] = "true"
            try:
                r_https = await client.get("/api/usage", headers=hdrs)
                assert r_https.status_code == 426
            finally:
                os.environ.pop("HYDRA_REQUIRE_HTTPS", None)

    asyncio.run(_run())
    print("  [PASS] Phase I & B: Auth, RBAC, ASGI server, LibreChat /v1 API & Web UI")


if __name__ == "__main__":
    print("\n============================================================")
    print("  HYDRA PHASE K: MULTI-ARCHITECTURE PLATFORM INTEGRATION TESTS")
    print("============================================================")
    test_providers_and_context_window()
    test_multi_arch_router()
    test_collaboration_engine()
    test_agent_ecosystem_gates()
    test_memory_isolation()
    test_real_tools_and_extraction()
    test_platform_auth_and_asgi()
    print("\n  [+] ALL 7 INTEGRATION SUITES PASSED\n")
