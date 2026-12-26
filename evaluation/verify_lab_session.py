#!/usr/bin/env python3
"""Verify live HYDRA Personal Testing Lab (/lab) & 10-test benchmark."""

import json
import time
import httpx


def main():
    base = "http://127.0.0.1:8000"
    with httpx.Client(timeout=180.0, trust_env=False) as c:
        for _ in range(20):
            try:
                rs = c.get(f"{base}/api/lab/status")
                if rs.status_code == 200 and rs.json().get("llamacpp_ready"):
                    break
            except Exception:
                pass
            time.sleep(0.5)

        r_ui = c.get(f"{base}/lab")
        assert r_ui.status_code == 200 and "HYDRA V3.2 Lab" in r_ui.text

        status = c.get(f"{base}/api/lab/status").json()
        print("LAB STATUS:", json.dumps(status, indent=2))
        assert status["offline_only"] is True and status["llamacpp_ready"] is True

        chat_res = c.post(
            f"{base}/api/lab/chat",
            json={"prompt": "What is 14 * 6? Explain in 1 short sentence.", "mode": "AUTO", "conversation_id": "verify_live"},
        ).json()
        print(
            "LIVE CHAT:",
            {
                "success": chat_res["success"],
                "mode": chat_res["mode"],
                "provider": chat_res["provider"],
                "model": chat_res["model"],
                "badge": chat_res["verification_badge"],
                "duration_ms": chat_res["duration_ms"],
                "tps": chat_res["tokens_per_sec"],
                "resp": chat_res["response"][:160],
            },
        )
        assert chat_res["success"] and chat_res["provider"] == "llamacpp" and chat_res["offline_only"] is True

        bench = c.post(f"{base}/api/lab/benchmark", json={"test_id": None}, timeout=300.0).json()
        print(f"BENCHMARK: {bench['passed']}/{bench['total']} passed")
        for b in bench["results"]:
            print(f"  {b['id']} ({b['name']}): PASS={b['passed']} | {b['verification_badge']} | {b['duration_ms']}ms")

        out = {
            "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "status": status,
            "live_chat_sample": chat_res,
            "benchmark": bench,
        }
        with open("HYDRA_TEST_SESSION_RESULTS.json", "w", encoding="utf-8") as f:
            json.dump(out, f, indent=2)


if __name__ == "__main__":
    main()
