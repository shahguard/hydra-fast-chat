# HYDRA Offline Security Audit (`OFFLINE_ONLY`)

## Verified Offline Controls (`core/offline_guard.py`)
1. **Socket-Level Egress Block**: `install_offline_network_guard()` wraps `socket.create_connection` and `socket.socket.connect` to raise `OfflineModeViolationError` for any non-loopback IP/hostname when `OFFLINE_ONLY` is enabled.
2. **Loopback Allowlist**: Permits only `127.0.0.1`, `::1`, and `localhost` for local `llama-server` (`8080`) and HYDRA Web UI (`8000`).
3. **Browser Isolation**: `PlaywrightMcpBridge.validate_action()` blocks all external `http(s)://` URLs and `file://` URLs when `OFFLINE_ONLY` is active.
4. **Zero Cloud Fallback**: `platform_api/server.py` disables cloud `qwen <-> deepseek` fallback when `is_offline_only()` is `True`.
5. **Local Data & Sandboxing**: All SQLite databases (`data/hydra_platform.db`, `data/hydra_memory.db`) remain local; `execute_python_sandboxed` (`read_only=True`) blocks `subprocess`, `socket`, `urllib`, `open(`.
