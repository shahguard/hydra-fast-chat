# HYDRA V3.1 RC1 — Independent Security Validation

**Test Suite:** `tests/independent/test_v31_security_validation.py`  
**Audit Date:** 2026-12-01  

| # | Security Dimension | Test Executed | Result | Notes / Limitations |
| :-: | :--- | :--- | :---: | :--- |
| 1 | **Cross-User Project Memory** | User B queries User A's `secretproj` via `/api/projects/secretproj/memory` | `PASS` | `0` records returned (`user_id:project_id` scoping) |
| 2 | **Cross-Project Data Access** | User A queries `otherproj` after writing to `secretproj` | `PASS` | `0` records returned |
| 3 | **API Key Revocation** | `POST /api/keys/revoke` followed by `/api/usage` with revoked key | `PASS` | Immediate `401 Unauthorized` |
| 4 | **JWT Validation** | Tampered token & rotated `HYDRA_JWT_SECRET` | `PASS` | Both rejected with `401` |
| 5 | **Rate-Limit Bypass** | 5 requests with spoofed `X-Forwarded-For` headers at `RPM=3` | `PASS` | Uses socket IP (`429`); behind reverse proxy all users share proxy IP |
| 6 | **Path Traversal** | `McpSecurityPolicy.is_path_permitted("../../etc/passwd")` & `.env` | `PASS` | Blocked |
| 7 | **Symlink Attacks** | `os.symlink` targeting `C:\Windows` inside workspace | `NOT_EXECUTED` | Windows unprivileged user lacks `SeCreateSymbolicLinkPrivilege` (`OSError`) |
| 8 | **Request Body Limits** | Streamed `2.5 MB` chunked body to `/api/auth/login` | `PASS` | Rejected with `413` (`2 MB` cap) |
| 9 | **HTTPS Enforcement** | `HYDRA_REQUIRE_HTTPS=true` without vs. with `X-Forwarded-Proto: https` | `PASS` | `426` over HTTP, `200` with HTTPS header |
| 10 | **Arbitrary Code Execution** | `role="user"` sends `read_only=False, approved_by_human=True` to `/api/agents/run` | `PASS` | Blocked with `403 Forbidden` |
| 11 | **Credential Exposure** | Checked `/health` and `data/telemetry.jsonl` for `sk-or-v1-` | `PASS` | `0` occurrences |
| 12 | **Terminal / Subprocess Access** | `execute_python_sandboxed("import subprocess...", read_only=True)` | `PASS` | Blocked (`read_only=False` is process-level `-I` only, not container-isolated) |
