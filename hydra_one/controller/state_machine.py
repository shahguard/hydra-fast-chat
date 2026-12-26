"""HYDRA ONE Model Switching State Machine (`hydra_one/controller/state_machine.py`)."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any, Dict, Optional

from hydra_one.controller.handoff import SpecialistRequest, SpecialistResponse, validate_specialist_response
from hydra_one.controller.task_manager import TaskManager
from hydra_one.models.loader import LlamaServerProcessManager, ModelLoadError
from hydra_one.models.recovery import recover_to_primary
from hydra_one.models.registry import ModelEntry
from hydra_one.models.resource_policy import ResourcePolicy, get_system_memory
from hydra_one.models.specialist_runtime import SpecialistModelNotFoundError, SpecialistRuntime


class ModelSwitchStateMachine:
    """Sequential / resource-guarded primary <-> specialist switching state machine."""

    def __init__(
        self,
        *,
        loader: LlamaServerProcessManager,
        policy: ResourcePolicy,
        task_manager: TaskManager,
        primary_entry: ModelEntry,
        specialist_entry: ModelEntry,
    ) -> None:
        self.loader = loader
        self.policy = policy
        self.task_manager = task_manager
        self.primary_entry = primary_entry
        self.specialist_entry = specialist_entry

    def switch_to_specialist_and_run(
        self,
        *,
        task_id: str,
        objective: str,
        plan_text: str,
        spec_req: SpecialistRequest,
        specialist_runtime: SpecialistRuntime,
        restore_primary: bool = True,
    ) -> Dict[str, Any]:
        metrics: Dict[str, Any] = {}

        # 1. Persist task state before unloading primary
        self.task_manager.save_state(
            task_id=task_id,
            objective=objective,
            state="PERSISTED_BEFORE_SWITCH",
            active_model=self.primary_entry.name,
            plan_text=plan_text,
        )

        # 2. Check residency policy & memory availability
        mem = get_system_memory()
        dual_ok = self.policy.may_load_specialist(
            mem["avail_gb"], self.primary_entry.estimated_ram_gb, self.specialist_entry.estimated_ram_gb
        )
        metrics["residency_mode"] = "DUAL_RESIDENT" if dual_ok else "SEQUENTIAL_SWITCH"
        metrics["mem_before_unload"] = mem

        # 3. Unload primary if sequential
        if not dual_ok:
            unload_primary = self.loader.unload()
            metrics["primary_unload"] = unload_primary
            if not unload_primary["exited"]:
                raise ModelLoadError("Primary model process failed to exit cleanly during sequential switch.")

        mem_after_unload = get_system_memory()
        metrics["mem_after_unload"] = mem_after_unload
        budget = self.policy.check_single_model_budget(self.specialist_entry.estimated_ram_gb)
        metrics["specialist_budget"] = asdict(budget)

        # 4. Run specialist (mock if explicitly injected in tests, otherwise load real specialist GGUF)
        try:
            if specialist_runtime.mock_handler is None:
                specialist_runtime.check_available()
                if not budget.allowed and budget.memory_pressure:
                    raise ModelLoadError(f"Memory pressure blocks specialist load: {budget.reason}")
                spec_state = self.loader.load(self.specialist_entry)
                metrics["specialist_load"] = asdict(spec_state)

            resp, exec_meta = specialist_runtime.execute_packet(spec_req)
            validate_specialist_response(spec_req, resp)
            metrics["specialist_exec"] = exec_meta

            self.task_manager.save_state(
                task_id=task_id,
                objective=objective,
                state="SPECIALIST_COMPLETED",
                active_model=self.specialist_entry.name,
                plan_text=plan_text,
                specialist_result=asdict(resp),
                metrics=metrics,
            )
        except (SpecialistModelNotFoundError, ModelLoadError, Exception) as exc:
            # 5. Model-load or missing-specialist recovery: restore primary cleanly
            rec = recover_to_primary(self.loader, self.primary_entry, str(exc))
            metrics["recovery"] = rec
            self.task_manager.save_state(
                task_id=task_id,
                objective=objective,
                state="RECOVERED_TO_PRIMARY",
                active_model=self.primary_entry.name,
                plan_text=plan_text,
                metrics=metrics,
            )
            return {
                "success": False,
                "error": str(exc),
                "recovered_to_primary": bool(rec.get("recovered")),
                "metrics": metrics,
            }

        # 6. Unload specialist & restore primary if needed
        if specialist_runtime.mock_handler is None:
            metrics["specialist_unload"] = self.loader.unload()

        if restore_primary:
            restored = self.loader.load(self.primary_entry)
            metrics["primary_restored"] = asdict(restored)
            self.task_manager.save_state(
                task_id=task_id,
                objective=objective,
                state="PRIMARY_RESTORED",
                active_model=self.primary_entry.name,
                plan_text=plan_text,
                specialist_result=asdict(resp),
                metrics=metrics,
            )

        return {
            "success": True,
            "specialist_response": resp,
            "metrics": metrics,
        }
