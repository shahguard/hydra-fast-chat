#!/usr/bin/env python3
"""HYDRA V3.2 External Optional Integrations (Context7, Playwright MCP)."""

from core.integrations.context7_client import Context7Client, context7_client
from core.integrations.playwright_bridge import PlaywrightMcpBridge, BrowserActionRequest, playwright_bridge

__all__ = [
    "Context7Client",
    "context7_client",
    "PlaywrightMcpBridge",
    "BrowserActionRequest",
    "playwright_bridge",
]
