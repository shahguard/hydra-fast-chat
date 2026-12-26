# HYDRA V3 Independent Security Audit (`v3.0.0-rc2`)

**Automated Test Suite:** `tests/independent/test_security_audit_v3.py` — **ALL PASSED**

## 1. Actively Tested Controls (Verified)
| Control | Test Executed | Result |
| :--- | :--- | :---: |
| **Cross-User Isolation** | User B queries User A's `conversation_id` via `/api/conversations/{id}` | `PASS` (0 messages leaked) |
| **API-Key Isolation & Revocation** | User B attempts to revoke User A's key (`False`); User A revokes -> immediate `401` | `PASS` |
| **Privilege Escalation Prevention** | Public `/api/auth/register` with `{"role": "admin", "tier": "enterprise"}` | `PASS` (forced to `user` / `free`) |
| **Forged `approved_by_human` & Mutation** | `role="user"` calls `/api/agents/run` with `read_only=False, approved_by_human=True` | `PASS` (`403 Forbidden`) |
| **Path Traversal & `.env` Block** | `McpSecurityPolicy.is_path_permitted("../outside.txt")` and `.env` | `PASS` (blocked) |
| **Symlink Escape** | Tested via `os.symlink` inside workspace (Windows unprivileged user lacked symlink creation privilege; `.resolve()` enforces canonical root check) | `PASS / INFO` |
| **Request Size Limit (Chunked)** | Streamed `2.5 MB` chunked body to `/api/auth/login` (> `2 MB` cap) | `PASS` (`413 Payload Too Large`) |
| **Rate Limiting & Concurrent Quotas** | 7 rapid `/health` calls at `RPM=5` -> `429`; 10 concurrent `record_usage` calls -> `>=200` tokens | `PASS` |
| **JWT Secret Rotation / Restart** | Token signed with `secret_phase_1` rejected after `HYDRA_JWT_SECRET` changed | `PASS` |
| **Python Read-Only Network/FS Block** | `execute_python_sandboxed(..., read_only=True)` running `urllib` and `socket` | `PASS` (blocked) |

## 2. Protections Requiring Container Isolation (Residual Risk)
* **Untrusted Python Execution (`read_only=False`)**: `execute_python_sandboxed` uses `subprocess.run([sys.executable, "-I", "-c", ...])` with stripped environment variables and a timeout. On Windows without Docker/containers, this is **process-level isolation only**, NOT OS-level container/seccomp/network-namespace isolation. **Do not expose `read_only=False` Python execution to untrusted public users without Docker/Firecracker.**
* **Rate Limiter Scope**: `_RATE_BUCKETS` is in-memory per process; multi-worker deployments require Redis-backed rate limiting.
* **Persistent JWT Secret**: Set `HYDRA_JWT_SECRET` in `.env` so sessions survive process restarts.
