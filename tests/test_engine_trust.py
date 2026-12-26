#!/usr/bin/env python3
"""Tests for server-side feedback trust gate, salted+hashed PIN, and rate-limiting."""

from __future__ import annotations

import asyncio
import json
import pathlib
import sys
import tempfile
import unittest

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from platform_api import engine_router
from platform_api.server import app


async def _call_asgi(method: str, path: str, payload: dict) -> tuple[int, dict]:
    raw = json.dumps(payload).encode("utf-8")
    sent = []
    body_sent = False

    async def receive():
        nonlocal body_sent
        if not body_sent:
            body_sent = True
            return {"type": "http.request", "body": raw, "more_body": False}
        return {"type": "http.disconnect"}

    async def send(msg):
        sent.append(msg)

    scope = {
        "type": "http",
        "method": method,
        "path": path,
        "query_string": b"",
        "headers": [(b"content-type", b"application/json")],
        "client": ("127.0.0.1", 12345),
    }
    await app(scope, receive, send)
    status = next(m["status"] for m in sent if m["type"] == "http.response.start")
    body = b"".join(m.get("body", b"") for m in sent if m["type"] == "http.response.body")
    return status, json.loads(body.decode("utf-8"))


class TestEngineTrustGate(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.tmp_path = pathlib.Path(self.tmp.name)
        self.orig_pin_file = engine_router.TEACHER_PIN_FILE
        self.orig_mem_db = engine_router.ENGINE_MEMORY_DB
        engine_router.TEACHER_PIN_FILE = self.tmp_path / ".teacher_pin.json"
        engine_router.ENGINE_MEMORY_DB = self.tmp_path / "engine_memory.db"
        engine_router._PIN_FAIL_LOG.clear()

    def tearDown(self) -> None:
        engine_router.TEACHER_PIN_FILE = self.orig_pin_file
        engine_router.ENGINE_MEMORY_DB = self.orig_mem_db
        engine_router._PIN_FAIL_LOG.clear()
        self.tmp.cleanup()

    def test_client_claiming_teacher_thumbs_without_role_rejected_403(self) -> None:
        # Even if client body explicitly claims signal_source="teacher_thumbs", /api/engine/feedback rejects with 403
        code, body = asyncio.run(
            _call_asgi(
                "POST",
                "/api/engine/feedback",
                {"task_type": "equation", "strategy": "tool:equation", "correct": True, "signal_source": "teacher_thumbs"},
            )
        )
        self.assertEqual(code, 403)
        self.assertIn("rejected", body.get("error", "").lower())

    def test_salted_hashed_pin_and_rate_limit(self) -> None:
        engine_router.set_teacher_pin("9876", pin_file=engine_router.TEACHER_PIN_FILE)
        stored = engine_router.TEACHER_PIN_FILE.read_text(encoding="utf-8")
        self.assertNotIn("9876", stored)  # Plaintext PIN must never be stored

        # Wrong PIN -> 403, and after 5 failures -> 429 rate-limit
        for i in range(5):
            code, _ = asyncio.run(
                _call_asgi(
                    "POST",
                    "/api/engine/teacher-feedback",
                    {"task_type": "equation", "strategy": "tool:equation", "correct": True, "teacher_pin": "0000"},
                )
            )
            self.assertEqual(code, 403)

        code_429, _ = asyncio.run(
            _call_asgi(
                "POST",
                "/api/engine/teacher-feedback",
                {"task_type": "equation", "strategy": "tool:equation", "correct": True, "teacher_pin": "9876"},
            )
        )
        self.assertEqual(code_429, 429)

        # Reset rate limit window & verify valid PIN succeeds with server-assigned signal_source="teacher_thumbs"
        engine_router._PIN_FAIL_LOG.clear()
        code_ok, ok_body = asyncio.run(
            _call_asgi(
                "POST",
                "/api/engine/teacher-feedback",
                {"task_type": "equation", "strategy": "tool:equation", "correct": True, "teacher_pin": "9876"},
            )
        )
        self.assertEqual(code_ok, 200)
        self.assertEqual(ok_body["signal_source"], "teacher_thumbs")


if __name__ == "__main__":
    unittest.main(verbosity=2)
