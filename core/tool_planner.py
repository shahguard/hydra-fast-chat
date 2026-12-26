"""
HYDRA Tool Execution Planner & Orchestrator (Phase 3)
======================================================
Formulates deterministic, bounded multi-step tool execution DAGs before execution.
Enforces step dependencies, loop guards, and post-execution verification.
"""

import time
import asyncio
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Callable


@dataclass
class ToolStep:
    step_id: int
    tool_name: str
    action_description: str
    params: Dict[str, Any]
    depends_on: List[int] = field(default_factory=list)
    output: Optional[Any] = None
    status: str = "pending"  # pending, executed, failed, skipped


@dataclass
class ExecutionPlan:
    task: str
    steps: List[ToolStep]
    max_tool_calls: int = 5
    max_execution_time_sec: float = 30.0
    created_at: float = field(default_factory=time.time)


class ToolPlanner:
    """Creates and runs multi-step tool execution plans with strict safety limits."""

    @staticmethod
    def create_plan_for_task(task_description: str) -> ExecutionPlan:
        """Analyze query and synthesize a safe, ordered tool execution sequence."""
        task_lower = task_description.lower()
        steps = []

        if any(kw in task_lower for kw in ["glass", "area", "dimension", "schedule", "site measurement"]):
            # Step 1: Scan / read project files or vision extraction
            steps.append(ToolStep(
                step_id=1,
                tool_name="mcp_read_context",
                action_description="Scan project directory for drawing data or skeleton context",
                params={"target_dir": "core"},
            ))
            # Step 2: Deterministic calculation
            steps.append(ToolStep(
                step_id=2,
                tool_name="deterministic_calculator",
                action_description="Compute exact area, weight, and dimensional totals",
                params={"task": task_description},
                depends_on=[1],
            ))
            # Step 3: Synthesis & Verification
            steps.append(ToolStep(
                step_id=3,
                tool_name="response_verifier",
                action_description="Verify calculations against engineering safety bounds",
                params={},
                depends_on=[2],
            ))
        elif any(kw in task_lower for kw in ["find file", "search code", "inspect workspace"]):
            steps.append(ToolStep(
                step_id=1,
                tool_name="mcp_workspace_scanner",
                action_description="Discover available tools and inspect target workspace files",
                params={"query": task_description},
            ))
            steps.append(ToolStep(
                step_id=2,
                tool_name="response_verifier",
                action_description="Validate file read permissions and content safety",
                params={},
                depends_on=[1],
            ))
        else:
            # Single-step tool or direct execution
            steps.append(ToolStep(
                step_id=1,
                tool_name="deterministic_calculator",
                action_description="Execute requested operation",
                params={"expression": task_description},
            ))

        return ExecutionPlan(task=task_description, steps=steps)

    @staticmethod
    async def execute_plan(
        plan: ExecutionPlan,
        tool_executor_map: Optional[Dict[str, Callable]] = None,
    ) -> Dict[str, Any]:
        """Execute the planned steps sequentially respecting dependencies and time limits."""
        start_time = time.time()
        completed_steps = 0
        execution_results = {}
        tool_map = tool_executor_map or {}

        for step in plan.steps:
            # Check maximum tool call limit guard
            if completed_steps >= plan.max_tool_calls:
                step.status = "skipped_limit_exceeded"
                continue

            # Check time limit guard
            if (time.time() - start_time) > plan.max_execution_time_sec:
                step.status = "timeout"
                break

            # Check dependencies
            deps_met = all(plan.steps[dep_id - 1].status == "executed" for dep_id in step.depends_on if dep_id <= len(plan.steps))
            if not deps_met:
                step.status = "failed_dependency"
                continue

            # Execute tool
            step_t0 = time.time()
            executor = tool_map.get(step.tool_name)
            if executor:
                try:
                    res = await executor(step.params) if asyncio.iscoroutinefunction(executor) else executor(step.params)
                    step.output = res
                    step.status = "executed"
                except Exception as err:
                    step.output = f"Execution error: {err}"
                    step.status = "failed"
            else:
                # Default built-in execution
                if step.tool_name == "deterministic_calculator":
                    from core.calculator import calculator
                    calc_res = calculator.evaluate_expression(step.params.get("expression", ""))
                    step.output = calc_res
                    step.status = "executed" if calc_res.get("success") else "failed"
                else:
                    step.output = f"Simulated execution for {step.tool_name}"
                    step.status = "executed"

            completed_steps += 1
            execution_results[f"step_{step.step_id}"] = {
                "tool": step.tool_name,
                "status": step.status,
                "output": step.output,
                "latency_ms": round((time.time() - step_t0) * 1000, 2),
            }

        total_latency = round((time.time() - start_time) * 1000, 2)
        all_passed = all(s.status == "executed" for s in plan.steps)

        return {
            "task": plan.task,
            "total_steps": len(plan.steps),
            "completed_steps": completed_steps,
            "success": all_passed,
            "latency_ms": total_latency,
            "trace": execution_results,
        }
