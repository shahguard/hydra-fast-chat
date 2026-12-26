"""HYDRA ONE Intelligence Controller (`hydra_one/controller/intelligence.py`).

One planner, one task state, one memory, one execution authority.
"""

from __future__ import annotations

import pathlib
import uuid
from dataclasses import asdict
from typing import Any, Callable, Dict, Optional

from hydra_one.controller.handoff import SpecialistRequest, SpecialistResponse
from hydra_one.controller.state_machine import ModelSwitchStateMachine
from hydra_one.controller.task_manager import TaskManager
from hydra_one.models.loader import LlamaServerProcessManager
from hydra_one.models.primary_runtime import PrimaryRuntime
from hydra_one.models.registry import ModelRegistry
from hydra_one.models.resource_policy import ResourcePolicy
from hydra_one.models.router import decide_escalation
from hydra_one.models.specialist_runtime import SpecialistRuntime


class HydraOneController:
    """Single intelligence controller orchestrating primary Qwen + configurable specialist."""

    def __init__(
        self,
        *,
        config_path: Optional[pathlib.Path] = None,
        tasks_db: Optional[pathlib.Path] = None,
        port: Optional[int] = None,
        mock_specialist: Optional[Callable[[SpecialistRequest], SpecialistResponse]] = None,
    ) -> None:
        self.registry = ModelRegistry(config_path=config_path)
        rt = self.registry.runtime
        res = self.registry.resources
        self.loader = LlamaServerProcessManager(
            server_binary=self.registry.project_root / rt.get("server_binary", "bin/llama-server.exe"),
            host=str(rt.get("host", "127.0.0.1")),
            port=int(port or rt.get("port", 18080)),
            threads=int(rt.get("threads", 4)),
            gpu_layers=int(rt.get("gpu_layers", 0)),
            max_concurrent_models=int(rt.get("max_concurrent_models", 1)),
        )
        self.policy = ResourcePolicy(
            dual_residency_enabled=bool(res.get("allow_dual_residency", False)),
            reserve_ram_gb=float(res.get("reserve_ram_gb", 1.0)),
        )
        self.task_manager = TaskManager(db_path=tasks_db)
        self.primary_entry = self.registry.get("primary")
        self.specialist_entry = self.registry.get("specialist")
        self.primary = PrimaryRuntime(self.primary_entry, self.loader)
        self.specialist = SpecialistRuntime(self.specialist_entry, self.loader, mock_handler=mock_specialist)
        self.state_machine = ModelSwitchStateMachine(
            loader=self.loader,
            policy=self.policy,
            task_manager=self.task_manager,
            primary_entry=self.primary_entry,
            specialist_entry=self.specialist_entry,
        )

    def run_task(self, objective: str, *, force_specialist: bool = False, restore_primary: bool = True) -> Dict[str, Any]:
        task_id = f"H1TASK-{uuid.uuid4().hex[:8].upper()}"
        decision = decide_escalation(objective, force_specialist=force_specialist)
        metrics: Dict[str, Any] = {"escalation": asdict(decision)}

        # Ensure primary is loaded
        if not self.loader.is_resident():
            p_state = self.loader.load(self.primary_entry)
            metrics["primary_initial_load"] = asdict(p_state)

        # Primary plans / handles initial step
        plan_res = self.primary.run(
            f"Concisely outline 1-2 steps to solve: {objective}",
            system="You are HYDRA ONE primary controller (Qwen). Be concise.",
            max_tokens=96,
            temperature=0.1,
        )
        metrics["primary_inference"] = {
            "latency_ms": plan_res["latency_ms"],
            "ram_mb": plan_res["ram_mb"],
            "tokens": plan_res["completion_tokens"],
        }
        plan_text = plan_res["content"]

        if decision.route != "primary_then_specialist":
            self.task_manager.save_state(
                task_id=task_id,
                objective=objective,
                state="COMPLETED_PRIMARY_ONLY",
                active_model=self.primary_entry.name,
                plan_text=plan_text,
                final_result=plan_text,
                metrics=metrics,
            )
            return {"success": True, "task_id": task_id, "route": decision.route, "answer": plan_text, "metrics": metrics}

        # Build bounded SpecialistRequest packet
        spec_req = SpecialistRequest(
            task_id=task_id,
            objective=objective,
            task_type=decision.task_type,
            relevant_context=plan_text,
            constraints=["offline_only", "no_direct_tool_execution"],
            expected_output="Verified analysis and suggested checks",
            verification_requirements=["sympy_or_test_check"],
            primary_model=self.primary_entry.name,
        )
        sw = self.state_machine.switch_to_specialist_and_run(
            task_id=task_id,
            objective=objective,
            plan_text=plan_text,
            spec_req=spec_req,
            specialist_runtime=self.specialist,
            restore_primary=restore_primary,
        )
        metrics["switch"] = sw["metrics"]
        if not sw["success"]:
            return {
                "success": False,
                "task_id": task_id,
                "route": decision.route,
                "error": sw["error"],
                "recovered_to_primary": sw["recovered_to_primary"],
                "metrics": metrics,
            }

        s_resp: SpecialistResponse = sw["specialist_response"]
        # Primary integrates specialist result (if primary is resident)
        integrated = s_resp.result
        if self.loader.is_resident():
            fin = self.primary.run(
                f"Summarize this specialist result in 1-2 sentences for '{objective}': {s_resp.result}",
                system="You are HYDRA ONE primary controller.",
                max_tokens=96,
                temperature=0.1,
            )
            integrated = fin["content"]
            metrics["primary_integration"] = {"latency_ms": fin["latency_ms"], "ram_mb": fin["ram_mb"]}

        self.task_manager.save_state(
            task_id=task_id,
            objective=objective,
            state="COMPLETED_HYBRID",
            active_model=self.primary_entry.name,
            plan_text=plan_text,
            specialist_result=asdict(s_resp),
            final_result=integrated,
            metrics=metrics,
        )
        return {
            "success": True,
            "task_id": task_id,
            "route": decision.route,
            "answer": integrated,
            "specialist_is_mock": bool(sw["metrics"].get("specialist_exec", {}).get("is_mock", False)),
            "metrics": metrics,
        }

    def shutdown(self) -> Dict[str, Any]:
        return self.loader.unload()
