#!/usr/bin/env python3
"""HYDRA ONE v1.1 — Phase H1 + H2 Acceptance Tests (Real llama-server Lifecycle)."""

from __future__ import annotations

import json
import pathlib
import sys
import tempfile
import unittest

import yaml

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from hydra_one.controller.handoff import SpecialistRequest, SpecialistResponse
from hydra_one.controller.intelligence import HydraOneController
from hydra_one.models.loader import ConcurrentModelViolationError
from hydra_one.models.registry import PROJECT_ROOT as HYDRA_ROOT


class TestHydraOneH1H2(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.tmp_path = pathlib.Path(self.tmp.name)
        self.tasks_db = self.tmp_path / "tasks.db"

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _write_cfg(self, specialist_path: str) -> pathlib.Path:
        cfg = {
            "models": {
                "primary": {
                    "name": "qwen",
                    "path": str(HYDRA_ROOT / "models" / "Qwen3-1.7B-Q4_K_M.gguf"),
                    "quantization": "Q4_K_M",
                    "context_length": 2048,
                    "estimated_ram_gb": 1.8,
                },
                "specialist": {
                    "name": "deepseek",
                    "path": specialist_path,
                    "quantization": "Q4_K_M",
                    "context_length": 2048,
                    "estimated_ram_gb": 1.8,
                    "enabled": True,
                    "required": False,
                },
            },
            "runtime": {
                "engine": "llama-server",
                "server_binary": str(HYDRA_ROOT / "bin" / "llama-server.exe"),
                "host": "127.0.0.1",
                "port": 18080,
                "threads": 4,
                "gpu_layers": 0,
                "residency": "sequential",
                "max_concurrent_models": 1,
                "automatic_downloads": False,
                "missing_specialist_behavior": "mock_in_tests_only",
            },
            "resources": {
                "memory_monitoring": True,
                "reserve_ram_gb": 1.0,
                "allow_dual_residency": False,
                "context_length": 2048,
                "concurrent_inference": False,
            },
        }
        p = self.tmp_path / "config.yaml"
        p.write_text(yaml.safe_dump(cfg), encoding="utf-8")
        return p

    def test_01_sequential_lock_and_missing_specialist_recovery(self) -> None:
        """Checks #1, #2, #3, #4, #8, #10: real Qwen load, sequential lock, missing specialist -> recovery."""
        cfg = self._write_cfg(str(HYDRA_ROOT / "models" / "deepseek-specialist.gguf"))
        ctrl = HydraOneController(config_path=cfg, tasks_db=self.tasks_db, port=18080)
        try:
            # #1: Qwen loads and completes real inference
            res1 = ctrl.run_task("What is 2 + 2?", force_specialist=False)
            self.assertTrue(res1["success"])
            self.assertTrue(ctrl.loader.is_resident())

            # #10: Attempting a second concurrent load in sequential mode raises ConcurrentModelViolationError
            with self.assertRaises(ConcurrentModelViolationError):
                ctrl.loader.load(ctrl.primary_entry)

            # #2, #3, #4, #8: Escalate to missing specialist -> unloads Qwen, checks RAM, fails with SPECIALIST_MODEL_NOT_FOUND, recovers to Qwen
            res2 = ctrl.run_task("Deep proof check", force_specialist=True)
            self.assertFalse(res2["success"])
            self.assertIn("SPECIALIST_MODEL_NOT_FOUND", res2["error"])
            self.assertTrue(res2["recovered_to_primary"])
            self.assertTrue(ctrl.loader.is_resident())
            self.assertEqual(ctrl.loader.active_model.name, "qwen")

            # Verify task state persisted in SQLite
            saved = ctrl.task_manager.get_task(res2["task_id"])
            self.assertEqual(saved["state"], "RECOVERED_TO_PRIMARY")
        finally:
            ctrl.shutdown()

    def test_02_corrupt_specialist_triggers_recovery(self) -> None:
        """Checks #9: model-load failure (corrupt GGUF) triggers recovery back to primary."""
        bad_gguf = self.tmp_path / "corrupt-deepseek.gguf"
        bad_gguf.write_bytes(b"NOT_A_VALID_GGUF_FILE")
        cfg = self._write_cfg(str(bad_gguf))
        ctrl = HydraOneController(config_path=cfg, tasks_db=self.tasks_db, port=18081)
        try:
            res = ctrl.run_task("Complex code review", force_specialist=True)
            self.assertFalse(res["success"])
            self.assertTrue(res["recovered_to_primary"])
            self.assertTrue(ctrl.loader.is_resident())
            self.assertEqual(ctrl.loader.active_model.name, "qwen")
        finally:
            ctrl.shutdown()

    def test_03_mock_specialist_handoff_and_protocol(self) -> None:
        """Checks #6: deterministic mock specialist handoff (explicitly flagged is_mock=True)."""
        cfg = self._write_cfg(str(HYDRA_ROOT / "models" / "deepseek-specialist.gguf"))

        def mock_spec(req: SpecialistRequest) -> SpecialistResponse:
            return SpecialistResponse(
                task_id=req.task_id,
                model="deepseek-mock",
                result="Mock specialist verified derivative is 2*x.",
                assumptions=["Real variable x"],
                uncertainties=[],
                suggested_checks=["finite_difference"],
                status="COMPLETED",
            )

        ctrl = HydraOneController(config_path=cfg, tasks_db=self.tasks_db, port=18082, mock_specialist=mock_spec)
        try:
            res = ctrl.run_task("Differentiate x^2", force_specialist=True, restore_primary=True)
            self.assertTrue(res["success"])
            self.assertTrue(res["specialist_is_mock"])
            saved = ctrl.task_manager.get_task(res["task_id"])
            self.assertEqual(saved["state"], "COMPLETED_HYBRID")
        finally:
            ctrl.shutdown()

    def test_04_real_sequential_load_unload_restore_lifecycle(self) -> None:
        """Checks #1-#7 & #10 with REAL llama-server unload -> specialist load -> infer -> unload -> primary restore."""
        # Configure specialist path to an existing local GGUF stand-in to prove real process switching end-to-end
        cfg = self._write_cfg(str(HYDRA_ROOT / "models" / "Qwen3-1.7B-Q4_K_M.gguf"))
        ctrl = HydraOneController(config_path=cfg, tasks_db=self.tasks_db, port=18083)
        try:
            res = ctrl.run_task("Deep derivation of 3x = 15", force_specialist=True, restore_primary=True)
            self.assertTrue(res["success"], f"Lifecycle failed: {res}")
            self.assertFalse(res["specialist_is_mock"])
            sw = res["metrics"]["switch"]
            self.assertTrue(sw["primary_unload"]["exited"])
            self.assertEqual(sw["residency_mode"], "SEQUENTIAL_SWITCH")
            self.assertGreater(sw["specialist_load"]["load_time_ms"], 0.0)
            self.assertTrue(sw["specialist_unload"]["exited"])
            self.assertEqual(sw["primary_restored"]["name"], "qwen")

            # Save observed real metrics report
            rep_path = HYDRA_ROOT / "reports" / "hydra_one_h1_h2_metrics.json"
            rep_path.parent.mkdir(parents=True, exist_ok=True)
            rep_path.write_text(json.dumps(res["metrics"], indent=2, default=str), encoding="utf-8")
        finally:
            ctrl.shutdown()


if __name__ == "__main__":
    unittest.main(verbosity=2)
