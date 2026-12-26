# HYDRA Security Architecture & Policy

## 1. Threat Model & Principles

HYDRA executes autonomous engineering workflows and interfaces with external AI model providers, Model Context Protocol (MCP) servers, and local file systems. To prevent data leaks, unauthorized access, and malicious tool invocations, HYDRA enforces the following controls:

---

## 2. Security Controls

### 2.1 MCP Path Sandboxing (`McpSecurityPolicy`)
- All MCP file operations are strictly restricted to approved workspace root directories (`allowed_roots`).
- Root drive path traversals (`C:\`, `D:\`) and operating system core directories (`System32`, `/etc/shadow`) are blocked at runtime.
- Access to sensitive files is unconditionally denied:
  - Environment variables & secrets: `.env`, `.env.local`
  - SSH private keys: `.ssh`, `id_rsa`, `id_ed25519`
  - Browser credentials & profiles: `cookies.sqlite`, `Login Data`, `AppData`

### 2.2 Telemetry Secret Redaction (`_scrub_secrets`)
- Telemetry events logged to `data/telemetry.jsonl` are automatically scrubbed with regex masking.
- Patterns matching OpenRouter (`sk-or-v1-...`), Google AI Studio (`AQ....`), and NVIDIA NIM (`nvapi-...`) are stripped and replaced with `[REDACTED_SECRET]`.
- Raw prompt secret values are never logged to stdout or persistent disk storage.

### 2.3 Subprocess & Shell Isolation
- Stdio MCP client processes execute through direct argument vectors (`asyncio.create_subprocess_exec`) without passing arbitrary shell strings to `cmd.exe` or `powershell.exe` without explicit sanitization.
- Process lifecycles are monitored with termination timeouts to prevent zombie processes.

### 2.4 Response Verification Guard
- LLM outputs for code tasks must pass an `ast.parse` syntax check before inclusion in state or execution.
- Malformed payloads, server error responses (500/502/503), and empty responses trigger the multi-provider fallback cascade rather than degrading downstream nodes.
