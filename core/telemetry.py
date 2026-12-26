"""
HYDRA Telemetry & Audit Logger (Phase 8)
=========================================
Records structured execution events with strict secret scrubbing and privacy controls.
"""

import os
import sys
import json
import time
import uuid
import pathlib
from datetime import datetime
from typing import Dict, Any, Optional

TELEMETRY_DIR = pathlib.Path(__file__).resolve().parent.parent / "data"
TELEMETRY_FILE = TELEMETRY_DIR / "telemetry.jsonl"


def _scrub_secrets(text: str) -> str:
    """Mask any accidentally leaked API keys or tokens in telemetry payloads."""
    import re
    # Match sk-..., AQ..., nvapi-...
    text = re.sub(r"sk-[a-zA-Z0-9_\-]{20,}", "[REDACTED_SECRET]", text)
    text = re.sub(r"AQ\.[a-zA-Z0-9_\-]{20,}", "[REDACTED_SECRET]", text)
    text = re.sub(r"nvapi-[a-zA-Z0-9_\-]{20,}", "[REDACTED_SECRET]", text)
    return text


class TelemetryLogger:
    """Asynchronous/Buffered structured telemetry logger."""

    def __init__(self, enabled: bool = True):
        self.enabled = enabled and os.environ.get("HYDRA_TELEMETRY", "true").lower() != "false"
        if self.enabled:
            TELEMETRY_DIR.mkdir(parents=True, exist_ok=True)

    def log_event(
        self,
        intent: str,
        provider: str,
        model: str,
        latency_ms: float,
        tokens_in: int,
        tokens_out: int,
        status: str,
        fallback_used: bool = False,
        verification: str = "passed",
        cost: Any = 0.0,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Record a single execution event."""
        if not self.enabled:
            return {}

        event = {
            "request_id": str(uuid.uuid4()),
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "intent": intent,
            "provider": provider,
            "model": model,
            "latency_ms": round(latency_ms, 2),
            "tokens_in": tokens_in,
            "tokens_out": tokens_out,
            "fallback_used": fallback_used,
            "verification": verification,
            "status": status,
            "cost_usd": cost,
        }
        if metadata:
            event["metadata"] = metadata

        try:
            line = _scrub_secrets(json.dumps(event)) + "\n"
            with open(TELEMETRY_FILE, "a", encoding="utf-8") as f:
                f.write(line)
        except Exception:
            pass

        return event

    def get_recent_events(self, limit: int = 20) -> list:
        """Fetch latest telemetry records for inspection."""
        if not TELEMETRY_FILE.exists():
            return []
        try:
            lines = TELEMETRY_FILE.read_text(encoding="utf-8").strip().splitlines()
            return [json.loads(l) for l in lines[-limit:] if l.strip()]
        except Exception:
            return []


# Global singleton logger
telemetry = TelemetryLogger()
