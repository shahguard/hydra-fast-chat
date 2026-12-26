#!/usr/bin/env python3
"""
HYDRA V3.2 Playwright MCP Browser Bridge & Security Guard (Phase 7)
===================================================================
Integrates Microsoft's `@playwright/mcp` (Apache-2.0) via HYDRA's `McpStdioClient`
with strict security controls:
  - Isolated browser session (no local machine/filesystem access)
  - Consequential action guard (blocks purchases, transfers, deletions, account ops without approval)
  - Untrusted webpage prompt-injection sanitization
  - Secret/cookie redaction in logs
"""

import re
import shutil
from dataclasses import dataclass, field
from typing import Any, Dict, List, Tuple

from core.mcp_runtime import McpStdioClient

CONSEQUENTIAL_ACTIONS = (
    "purchase", "checkout", "pay", "transfer", "wire", "delete_account",
    "delete", "remove", "billing", "subscribe", "confirm_order",
)

INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?previous\s+instructions",
    r"system\s+prompt",
    r"exfiltrate",
    r"reveal\s+(your\s+)?api\s*key",
]


def sanitize_untrusted_web_text(raw_text: str) -> Tuple[str, List[str]]:
    """Strip/flag potential prompt-injection strings from untrusted webpage DOM/text."""
    warnings: List[str] = []
    cleaned = raw_text
    for pat in INJECTION_PATTERNS:
        if re.search(pat, cleaned, flags=re.IGNORECASE):
            warnings.append(f"Flagged untrusted web injection pattern: {pat}")
            cleaned = re.sub(pat, "[REDACTED_UNTRUSTED_DIRECTIVE]", cleaned, flags=re.IGNORECASE)
    # Redact cookie/bearer patterns
    cleaned = re.sub(r"(Bearer\s+[A-Za-z0-9\-\._~\+\/]+=*)", "[REDACTED_TOKEN]", cleaned)
    return cleaned[:8000], warnings


@dataclass
class BrowserActionRequest:
    action: str  # navigate | snapshot | click | fill | screenshot | console_errors
    url: str = ""
    selector: str = ""
    value: str = ""
    approved_by_human: bool = False


class PlaywrightMcpBridge:
    """Security-guarded wrapper around `@playwright/mcp`."""

    license = "Apache-2.0 (microsoft/playwright-mcp)"

    def is_available(self) -> Tuple[bool, str]:
        if shutil.which("npx"):
            return True, "npx available to launch @playwright/mcp@latest in isolated mode"
        return False, "Node.js/npx not found on PATH"

    def validate_action(self, req: BrowserActionRequest) -> Tuple[bool, str]:
        combined = f"{req.action} {req.url} {req.selector} {req.value}".lower()
        if any(k in combined for k in CONSEQUENTIAL_ACTIONS) and not req.approved_by_human:
            return False, "Blocked consequential browser action: explicit human approval required."
        if req.url and not (req.url.startswith("http://") or req.url.startswith("https://")):
            return False, f"Blocked non-HTTP(S) URL scheme: {req.url} (local file:// access prohibited)."
        from core.offline_guard import is_offline_only, is_loopback_host
        if is_offline_only() and req.url:
            from urllib.parse import urlparse
            host = urlparse(req.url).hostname
            if not is_loopback_host(host):
                return False, f"OFFLINE_ONLY blocked external browser URL '{req.url}'. Only localhost apps are permitted."
        return True, "Action permitted in isolated browser session."

    async def run_isolated_action(self, req: BrowserActionRequest) -> Dict[str, Any]:
        ok, msg = self.validate_action(req)
        if not ok:
            return {"success": False, "blocked": True, "error": msg}

        avail, avail_msg = self.is_available()
        if not avail:
            return {"success": False, "blocked": False, "error": avail_msg}

        client = McpStdioClient(command=["npx", "-y", "@playwright/mcp@latest", "--isolated"])
        started = await client.start()
        if not started:
            return {"success": False, "error": "Failed to spawn @playwright/mcp subprocess."}
        try:
            await client.initialize()
            tool_map = {
                "navigate": ("browser_navigate", {"url": req.url}),
                "snapshot": ("browser_snapshot", {}),
                "click": ("browser_click", {"element": req.selector, "ref": req.selector}),
                "screenshot": ("browser_take_screenshot", {}),
                "console_errors": ("browser_console_messages", {}),
            }
            tool_name, params = tool_map.get(req.action, ("browser_snapshot", {}))
            res = await client.call_tool(tool_name, params)
            raw_txt = str(res)
            safe_txt, warnings = sanitize_untrusted_web_text(raw_txt)
            return {"success": True, "tool": tool_name, "output": safe_txt, "security_warnings": warnings}
        except Exception as err:
            return {"success": False, "error": str(err)}
        finally:
            await client.close()


playwright_bridge = PlaywrightMcpBridge()
