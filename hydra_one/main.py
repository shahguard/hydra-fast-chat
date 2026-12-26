"""HYDRA ONE v1.1 CLI Entrypoint."""

from __future__ import annotations

import argparse
import json

from hydra_one.controller.intelligence import HydraOneController


def main() -> None:
    ap = argparse.ArgumentParser(description="HYDRA ONE v1.1 Hybrid Model Controller")
    ap.add_argument("prompt", help="Task or question")
    ap.add_argument("--specialist", action="store_true", help="Escalate to configured specialist")
    ap.add_argument("--port", type=int, default=18080, help="Local llama-server port")
    args = ap.parse_args()

    ctrl = HydraOneController(port=args.port)
    try:
        res = ctrl.run_task(args.prompt, force_specialist=args.specialist)
        print(json.dumps(res, indent=2, default=str))
    finally:
        ctrl.shutdown()


if __name__ == "__main__":
    main()
