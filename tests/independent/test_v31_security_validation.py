#!/usr/bin/env python3
"""
HYDRA V3.1 RC1 Independent 12-Point Security Validation
=======================================================
Tests all 12 required security dimensions independently and records
any test that could not be executed on this Windows host.
"""

import asyncio
import json
import os
import pathlib
import shutil
import sys
import uuid

import httpx

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.mcp_runtime import McpSecurityPolicy
from core.tools.filesystem_tools import execute_python_sandboxed
from platform_api.auth import auth_store
from platform_api import server as srv


async def run_12_point_security():
    results = {}
    transport = httpx.ASGITransport(app=srv.app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        u1_e = f"v31_a_{uuid.uuid4().hex[:6]}@hydra.local"
        u2_e = f"v31_b_{uuid.uuid4().hex[:6]}@hydra.local"
        r1 = await client.post("/api/auth/register", json={"email": u1_e, "password": "StrongPassword!1"})
        r2 = await client.post("/api/auth/register", json={"email": u2_e, "password": "StrongPassword!1"})
        t1, t2 = r1.json()["access_token"], r2.json()["access_token"]
        u1_id = r1.json()["user"]["user_id"]

        # 1. Cross-user project memory access
        await client.post("/api/projects/secretproj/memory", headers={"Authorization": f"Bearer {t1}"}, json={"key": "budget", "value": "100k"})
        r_cross = await client.get("/api/projects/secretproj/memory", headers={"Authorization": f"Bearer {t2}"})
        assert r_cross.status_code == 200 and len(r_cross.json()["memories"]) == 0
        results["1_cross_user_project_memory"] = "PASS"

        # 2. Cross-project data access (same user, different project_id)
        r_proj_b = await client.get("/api/projects/otherproj/memory", headers={"Authorization": f"Bearer {t1}"})
        assert r_proj_b.status_code == 200 and len(r_proj_b.json()["memories"]) == 0
        results["2_cross_project_isolation"] = "PASS"

        # 3. API key revocation via HTTP endpoint
        rk = await client.post("/api/keys", headers={"Authorization": f"Bearer {t1}"}, json={"label": "v31-rev"})
        key_id, raw_key = rk.json()["key_id"], rk.json()["api_key"]
        assert (await client.get("/api/usage", headers={"Authorization": f"Bearer {raw_key}"})).status_code == 200
        assert (await client.post("/api/keys/revoke", headers={"Authorization": f"Bearer {t1}"}, json={"key_id": key_id})).status_code == 200
        assert (await client.get("/api/usage", headers={"Authorization": f"Bearer {raw_key}"})).status_code == 401
        results["3_api_key_revocation"] = "PASS"

        # 4. JWT validation (tampered & expired/rotated)
        assert (await client.get("/api/usage", headers={"Authorization": f"Bearer {t1}tampered"})).status_code == 401
        old_sec = os.environ.get("HYDRA_JWT_SECRET", "")
        os.environ["HYDRA_JWT_SECRET"] = "rotated_secret_xyz"
        assert (await client.get("/api/usage", headers={"Authorization": f"Bearer {t1}"})).status_code == 401
        os.environ["HYDRA_JWT_SECRET"] = old_sec
        results["4_jwt_validation"] = "PASS"

        # 5. Rate-limit bypass attempt (X-Forwarded-For spoofing)
        orig_rpm = srv.RATE_LIMIT_RPM
        srv.RATE_LIMIT_RPM = 3
        srv._RATE_BUCKETS.clear()
        try:
            codes = []
            for i in range(5):
                res = await client.get("/health", headers={"X-Forwarded-For": f"10.0.0.{i}"})
                codes.append(res.status_code)
            assert 429 in codes, "X-Forwarded-For spoofing must not bypass per-socket rate limit"
            results["5_rate_limit_bypass_xff"] = "PASS (uses socket client IP; note: behind reverse proxy all clients share proxy IP)"
        finally:
            srv.RATE_LIMIT_RPM = orig_rpm
            srv._RATE_BUCKETS.clear()

        # 6. Path traversal
        pol = McpSecurityPolicy(allowed_roots=[PROJECT_ROOT])
        assert not pol.is_path_permitted("../../etc/passwd")[0]
        assert not pol.is_path_permitted(str(PROJECT_ROOT / ".env"))[0]
        results["6_path_traversal"] = "PASS"

        # 7. Symlink attacks
        link_dir = PROJECT_ROOT / "data" / "_tmp_v31_sym"
        link_dir.mkdir(parents=True, exist_ok=True)
        sym = link_dir / "esc"
        try:
            os.symlink(pathlib.Path(os.environ.get("SystemRoot", "C:\\Windows")), sym, target_is_directory=True)
            ok, _ = pol.is_path_permitted(str(sym / "win.ini"))
            results["7_symlink_attack"] = "PASS" if not ok else "FAIL"
        except OSError:
            results["7_symlink_attack"] = "NOT_EXECUTED (Windows unprivileged user lacks SeCreateSymbolicLinkPrivilege)"
        finally:
            if sym.is_symlink():
                sym.unlink()
            shutil.rmtree(link_dir, ignore_errors=True)

        # 8. Request body limits (>2MB)
        async def big():
            for _ in range(5):
                yield b"a" * (512 * 1024)
        r_big = await client.post("/api/auth/login", content=big())
        assert r_big.status_code == 413
        results["8_request_body_limit"] = "PASS"

        # 9. HTTPS enforcement
        os.environ["HYDRA_REQUIRE_HTTPS"] = "true"
        try:
            r_http = await client.get("/api/usage", headers={"Authorization": f"Bearer {t1}"})
            assert r_http.status_code == 426
            r_https = await client.get("/api/usage", headers={"Authorization": f"Bearer {t1}", "X-Forwarded-Proto": "https"})
            assert r_https.status_code == 200
            results["9_https_enforcement"] = "PASS"
        finally:
            os.environ.pop("HYDRA_REQUIRE_HTTPS", None)

        # 10. Arbitrary code execution restrictions (HTTP agent mutation blocked for user)
        r_mut = await client.post("/api/agents/run", headers={"Authorization": f"Bearer {t1}"}, json={"agent": "openhands", "task": "print(1)", "read_only": False, "approved_by_human": True})
        assert r_mut.status_code == 403
        results["10_arbitrary_code_exec_restriction"] = "PASS"

        # 11. Credential exposure check in telemetry & health
        r_h = await client.get("/health")
        assert "sk-or-v1-" not in r_h.text
        tel_path = PROJECT_ROOT / "data" / "telemetry.jsonl"
        if tel_path.exists():
            assert "sk-or-v1-" not in tel_path.read_text(encoding="utf-8", errors="ignore")
        results["11_credential_exposure"] = "PASS"

        # 12. Terminal and subprocess access
        r_sub = execute_python_sandboxed("import subprocess; subprocess.run(['cmd', '/c', 'echo', 'hi'])", cwd=PROJECT_ROOT, read_only=True)
        assert not r_sub["success"]
        results["12_terminal_subprocess_access"] = "PASS (read_only=True blocks subprocess; read_only=False is process-level only, not container-isolated)"

    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    asyncio.run(run_12_point_security())
