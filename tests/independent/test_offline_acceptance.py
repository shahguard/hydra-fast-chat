#!/usr/bin/env python3
"""
HYDRA OFFLINE_ONLY Acceptance Test Suite
========================================
Tests HYDRA under strict `OFFLINE_ONLY=true` socket-level network isolation:
  1. Outbound internet connections blocked (`OfflineModeViolationError`)
  2. Cloud providers (`qwen`, `deepseek`) blocked with zero fallback
  3. External browser URLs blocked; localhost URLs permitted
  4. Context7 external doc fetch blocked gracefully
  5. Offline research from locally cached docs works
  6. Planning (`TaskLedger`), Skills (`SkillRegistry`), Math (`SymPy`/`Z3`/`calculator`) work
  7. SQLite project memory persists across instance restarts
  8. Coding sandbox (`execute_python_sandboxed`) runs unit assertions
  9. Claim-level verification & abstention (`IndependentVerificationEngine`) work
 10. Local ASGI server (`platform_api.server:app`) reports `offline_only: true` and serves requests
"""

import asyncio
import os
import pathlib
import socket
import sys
import tempfile
import uuid

import httpx

os.environ["OFFLINE_ONLY"] = "true"

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.offline_guard import install_offline_network_guard, is_offline_only, OfflineModeViolationError
from core.providers import provider_manager
from core.providers.base import ProviderRequest
from core.architecture_router import multi_arch_router
from core.task_ledger import TaskLedger, LedgerTask
from core.skill_registry import skill_registry
from core.math_engine import math_engine
from core.research_engine import research_engine
from core.verification_engine import verification_engine
from core.memory.memory_store import MemoryStore
from core.tools.filesystem_tools import execute_python_sandboxed
from core.integrations.context7_client import context7_client
from core.integrations.playwright_bridge import playwright_bridge, BrowserActionRequest
from platform_api.server import app


def test_network_isolation():
    assert is_offline_only()
    install_offline_network_guard()

    # 1. Outbound sockets must be blocked
    for host, port in [("8.8.8.8", 53), ("openrouter.ai", 443), ("api.openalex.org", 443)]:
        try:
            socket.create_connection((host, port), timeout=1.0)
            assert False, f"Outbound connection to {host}:{port} should have been blocked!"
        except OfflineModeViolationError:
            pass

    # 2. Removed cloud providers must not exist in provider_manager
    for p in ("qwen", "deepseek"):
        try:
            provider_manager.get_adapter(p)
            assert False, f"Removed cloud provider '{p}' should not be registered!"
        except KeyError:
            pass

    # 3. Router forces llamacpp
    d = multi_arch_router.route("Write a Python sorting function")
    assert d.selected_provider == "llamacpp"

    # 4. External browser URL blocked; localhost permitted
    ok_ext, _ = playwright_bridge.validate_action(BrowserActionRequest(action="navigate", url="https://example.com"))
    ok_loc, _ = playwright_bridge.validate_action(BrowserActionRequest(action="navigate", url="http://127.0.0.1:8000/"))
    assert not ok_ext and ok_loc

    # 5. Context7 blocked gracefully
    c7 = asyncio.run(context7_client.fetch_docs("httpx"))
    assert not c7.success and c7.fallback_used
    print("  [PASS] Strict OFFLINE_ONLY network, cloud, browser, and Context7 isolation")


def test_offline_subsystems():
    # Planning & Skills
    ledger = TaskLedger("Offline math & coding check")
    ledger.add_task(LedgerTask("T1", "Solve equation", "SymPy returns [2, 3]"))
    ok, _ = ledger.validate_plan_gate()
    assert ok and ledger.start_task("T1")
    skills = skill_registry.activate_for_request("Solve equation x^2 - 5x + 6 = 0", intent="math")
    assert len(skills) >= 1

    # Math tools
    sym = math_engine.solve_equation("x^2 - 5*x + 6 = 0")
    assert sym.success and set(sym.result) == {"2", "3"}
    ledger.complete_task("T1", evidence=["SymPy=[2,3]"], verified=True)

    # Coding test execution
    ex = execute_python_sandboxed("def sq(n): return n*n\nassert sq(9) == 81", cwd=PROJECT_ROOT, read_only=True)
    assert ex["success"]

    # Offline research from local docs only
    rep = asyncio.run(research_engine.compile_research_report("HYDRA architecture", workspace_root=PROJECT_ROOT, include_online=True))
    assert rep["sources_count"] >= 1
    assert all(s["source_type"] == "technical_doc" for s in rep["sources"])

    # Project memory persistence across restarts
    mem_dir = PROJECT_ROOT / "data" / "_tmp_offline_mem"
    mem_dir.mkdir(parents=True, exist_ok=True)
    db_file = mem_dir / "mem.db"
    try:
        m1 = MemoryStore(db_path=db_file)
        m1.set_project_memory("p1", "mode", "offline_first", verified=True)
        m2 = MemoryStore(db_path=db_file)
        assert m2.get_project_memories("p1", verified_only=True)[0]["mem_value"] == "offline_first"
    finally:
        import shutil
        shutil.rmtree(mem_dir, ignore_errors=True)

    # Claim-level verification & abstention
    v = verification_engine.verify_response("Claim without evidence.", require_evidence=True)
    assert v.abstained

    # Local ASGI server offline check
    async def check_asgi():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1:8000") as client:
            rh = await client.get("/health")
            assert rh.status_code == 200 and rh.json()["offline_only"] is True
            em = f"off_{uuid.uuid4().hex[:6]}@hydra.local"
            tok = (await client.post("/api/auth/register", json={"email": em, "password": "OfflinePassword!1"})).json()["access_token"]
            rc = await client.post("/v1/chat/completions", headers={"Authorization": f"Bearer {tok}"}, json={
                "model": "hydra-auto",
                "messages": [{"role": "user", "content": "Calculate 25 * 40"}],
            })
            assert rc.status_code == 200 and "1000" in rc.json()["choices"][0]["message"]["content"]
    asyncio.run(check_asgi())
    print("  [PASS] Offline planning, skills, math, coding, local research, persistent memory, verification, and ASGI server")


if __name__ == "__main__":
    print("\n============================================================")
    print("  HYDRA OFFLINE_ONLY ACCEPTANCE TEST SUITE")
    print("============================================================")
    test_network_isolation()
    test_offline_subsystems()
    print("\n  [+] ALL OFFLINE ACCEPTANCE TESTS PASSED\n")
