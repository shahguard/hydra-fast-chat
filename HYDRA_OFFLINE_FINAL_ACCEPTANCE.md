# HYDRA Offline-First Final Acceptance Report

**Branch:** `v3.2-offline-first`  
**Date:** 2026-12-02  
**Model:** `models/Qwen3-1.7B-Q4_K_M.gguf` (SHA-256 verified) on `bin/llama-server.exe` (`b12923`)

## 1. Acceptance Checklist
| Requirement | Status | Evidence |
| :--- | :---: | :--- |
| **Local model downloads & SHA-256 verified** | `PASS` | `1,107,409,472` bytes, SHA-256 `b139949c...fa181897` matched |
| **Local `llama-server` starts & communicates** | `PASS` | `127.0.0.1:8080`, `2,874.0 ms` load, `384.1 ms` TTFT, `58` SSE chunks |
| **10 live local model tests** | `PASS` | `10 / 10` passed (`evaluation/live_local_validation.json`) |
| **Real system RAM & CPU benchmark** | `PASS` | `5,219.4 -> 7,153.3 MB` system RAM (`88%`), `77.33` prompt / `8.45` gen tok/s |
| **Zero cloud fallback in `OFFLINE_ONLY`** | `PASS` | `test_offline_acceptance.py` passed with `OfflineModeViolationError` on outbound sockets |
| **Physical internet-disconnect reboot test** | `MANUAL_STEP` | Not physically unplugged by the agent (would sever the agent session); run the script below after disabling Wi-Fi/Ethernet |

## 2. Final Disconnected Verification Command (Run with Wi-Fi/Ethernet Off)
```powershell
$env:OFFLINE_ONLY="true"
.\.venv\Scripts\python.exe evaluation\live_local_model_validation.py
```
