# HYDRA Local Model & Offline Security Report

## 1. Offline Network Guard (`core/offline_guard.py`) — Honest Assessment
* **What It Protects**: Intercepts Python `socket.create_connection` and `socket.socket.connect`, raising `OfflineModeViolationError` for any non-loopback destination when `OFFLINE_ONLY=true`.
* **What It Does NOT Protect (Not an OS Boundary)**:
  * Native C extensions, raw WinSock/ctypes calls, or spawned child processes (`llama-server.exe`, `npx @playwright/mcp`) **do not** inherit Python's `socket` monkeypatch.
* **OS-Level Control (Windows Defender Firewall)**:
  * Verified `netsh advfirewall show currentprofile state` is `ON`.
  * For a true OS-level outbound block during offline operation, run an elevated Administrator PowerShell rule blocking `python.exe` and `llama-server.exe` outbound except `127.0.0.1`:
    ```powershell
    New-NetFirewallRule -DisplayName "HYDRA_OFFLINE_BLOCK_PYTHON" -Direction Outbound -Program "D:\code 1\Project bot\VS code Bot opencode\.venv\Scripts\python.exe" -RemoteAddress Any -Action Block
    New-NetFirewallRule -DisplayName "HYDRA_OFFLINE_ALLOW_LOOPBACK" -Direction Outbound -Program "D:\code 1\Project bot\VS code Bot opencode\.venv\Scripts\python.exe" -RemoteAddress 127.0.0.1 -Action Allow
    ```

## 2. Python Execution Sandbox (`core/tools/filesystem_tools.py`) — Honest Assessment
* **What It Protects**: Runs `python -I` (isolated mode, stripped `env`, `10s` timeout) and blocks common `read_only=True` strings (`subprocess`, `socket`, `urllib`, `open(`, `eval(`, `exec(`).
* **Limitation**: Static substring filtering is **not** a complete security sandbox (e.g., `pathlib.Path(...).read_text()` or obfuscated imports can bypass naive string checks). Never expose `execute_python_sandboxed` to untrusted public users without Docker/container isolation.
