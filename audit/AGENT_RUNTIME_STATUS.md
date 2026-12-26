# HYDRA V3 Agent Runtime Status (`v3.0.0-rc2`)

**Truthfulness Disclosure:** External upstream agent runtimes (`OpenHands` and `Goose`) are **NOT installed** on this Windows host (`shutil.which("openhands") == None`, `shutil.which("goose") == None`, Docker not installed). Their integrations are **adapter wrappers** that delegate to HYDRA's native fallbacks and must **not** be represented as upstream OpenHands/Goose execution.

| Agent | Category | Upstream Binary / Service | Actual Execution Mode | Verified Behavior | Permission Enforcement |
| :--- | :--- | :---: | :--- | :--- | :--- |
| **OpenCode** | Local CLI Wrapper (`opencode.py`) | Installed locally | `native_cli` | Inspects `opencode.py` routing & status (`PASS`) | Read-only config inspection |
| **MCP** | Stdio JSON-RPC 2.0 Client (`core/mcp_runtime.py`) | Local `mcp.json` | `native_cli` | Workspace path allowlisting; blocks `..`, `AppData`, `.env` (`PASS`) | `McpSecurityPolicy` enforced |
| **OpenHands** | Adapter (`core/agents/openhands_adapter.py`) | **Not Installed** | `hydra_fallback` (`HydraAutonomousAgent`) | Runs deterministic/tool DAG locally (`Calculate 12 * 12` -> `144`, `PASS`) | Blocks `read_only=False` or `approved_by_human=True` for `role="user"` (`403`) |
| **Goose** | Adapter (`core/agents/goose_adapter.py`) | **Not Installed** | `hydra_fallback` (`ToolPlanner`) | Runs bounded local `ToolPlanner` steps | Same `admin`/`developer` + human-approval gate enforced |

### Real Workspace File Editing
* Verified real file creation (`11` bytes) and readback (`HYDRA_RC_OK`) inside workspace-permitted path via `write_workspace_file` / `read_workspace_file` when `read_only=False`.
