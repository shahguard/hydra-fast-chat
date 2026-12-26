"""HYDRA APEX Autonomous Improvement Controller (Section 6.1 & Section 14).

Coordinates the full resumable improvement workflow:
  INITIALIZE -> LOAD GOAL -> LOAD BENCHMARK -> RUN BASELINE ->
  ANALYZE PERFORMANCE -> IDENTIFY WEAKNESSES -> GENERATE CANDIDATES ->
  RUN EXPERIMENTS -> CALCULATE REWARDS -> ANALYZE FAILURES ->
  RESEARCH SOLUTIONS -> UPDATE STRATEGIES -> VALIDATE IMPROVEMENTS ->
  SAVE BEST VERSION -> PERFORMANCE REPORT
"""

from __future__ import annotations

import json
import pathlib
import time
from typing import Any, Callable, Dict, List, Optional

from goal.benchmark_registry import BenchmarkRegistry
from goal.goal_manager import GoalManager
from improvement.candidate_generator import CandidateGenerator, CandidateSpec
from improvement.candidate_selector import CandidateSelector, EvaluatedCandidate
from improvement.experiment_runner import ExperimentRunner
from improvement.failure_analyzer import FailureAnalyzer
from improvement.reward_engine import RewardComponents, RewardEngine, calculate_group_advantages
from improvement.strategy_optimizer import StrategyOptimizer
from learning.importance_evaluator import choose_next_research_question
from learning.session_manager import SessionConfig, SessionManager, get_host_ram_status
from memory.apex_db import ApexDatabase
from research.research_agent import ResearchAgent
from sources.source_registry import SourceRegistry

DEFAULT_REPORTS_DIR = pathlib.Path(__file__).resolve().parent.parent / "reports"


class ImprovementController:
    """Resumable autonomous research, experimentation, and learning controller."""

    def __init__(
        self,
        db: Optional[ApexDatabase] = None,
        *,
        reports_dir: Optional[pathlib.Path] = None,
    ) -> None:
        self.db = db or ApexDatabase()
        self.reports_dir = pathlib.Path(reports_dir or DEFAULT_REPORTS_DIR)
        self.reports_dir.mkdir(parents=True, exist_ok=True)
        self.goal_manager = GoalManager(self.db)
        self.benchmark_registry = BenchmarkRegistry(self.db)
        self.source_registry = SourceRegistry(self.db)
        self.research_agent = ResearchAgent(self.db)
        self.candidate_generator = CandidateGenerator(self.db)
        self.experiment_runner = ExperimentRunner(self.db)
        self.reward_engine = RewardEngine(self.db)
        self.failure_analyzer = FailureAnalyzer(self.db)
        self.strategy_optimizer = StrategyOptimizer(self.db)
        self.session_manager = SessionManager(self.db)

    def run_session(
        self,
        *,
        goal_id: str,
        benchmark_id: str,
        benchmark_version: str,
        baseline_evaluator: Callable[[List[Dict[str, Any]]], Dict[str, Any]],
        candidate_proposals: List[Dict[str, Any]],
        candidate_evaluator: Callable[[CandidateSpec, List[Dict[str, Any]]], Dict[str, Any]],
        reward_weights: Dict[str, float],
        session_config: Optional[SessionConfig] = None,
        session_id: Optional[str] = None,
        run_hidden_eval: bool = False,
    ) -> Dict[str, Any]:
        goal = self.goal_manager.get_goal(goal_id)
        if goal is None:
            raise ValueError(f"Goal {goal_id} not found")
        bm = self.benchmark_registry.get(benchmark_id, benchmark_version)
        if bm is None:
            raise ValueError(f"Benchmark {benchmark_id} v{benchmark_version} not found")

        sess = (
            self.session_manager.get_session(session_id)
            if session_id and self.session_manager.get_session(session_id)
            else self.session_manager.create_session(
                goal_id=goal_id,
                benchmark_id=benchmark_id,
                benchmark_version=benchmark_version,
                config=session_config,
                session_id=session_id,
            )
        )
        sid = sess["session_id"]

        # 1. Baseline (immutable — reuse if already recorded)
        existing_base = self.benchmark_registry.get_baseline(benchmark_id, benchmark_version, split="development")
        if existing_base is None:
            base_res = self.benchmark_registry.evaluate_split(
                benchmark_id, benchmark_version, "development", baseline_evaluator, is_baseline=True
            )
            baseline_score = float(base_res["metrics"].get("accuracy", base_res["reward"]))
            baseline_weaknesses = base_res["metrics"].get("weaknesses", [])
        else:
            baseline_score = float(existing_base["metrics"].get("accuracy", existing_base["reward"]))
            baseline_weaknesses = existing_base["metrics"].get("weaknesses", [])

        self.session_manager.save_checkpoint(sid, {"baseline_score": baseline_score})

        evaluated: List[EvaluatedCandidate] = []
        experiments_completed = int(sess["checkpoint"].get("experiments_completed", 0))
        experiments_failed = int(sess["checkpoint"].get("experiments_failed", 0))
        peak_ram_mb = float(get_host_ram_status().get("used_mb", 0.0))

        # 2. Autonomous research question selection
        sources = self.source_registry.list_sources(status="APPROVED")
        next_q = choose_next_research_question(
            goal=goal,
            benchmark_results={"accuracy": baseline_score, "weaknesses": baseline_weaknesses},
            knowledge_gaps=[w.get("reason", "") for w in baseline_weaknesses if isinstance(w, dict)],
            available_sources=sources,
        )
        if next_q:
            self.session_manager.save_checkpoint(sid, {"active_research_question": next_q.question})
            self.research_agent.investigate(goal, next_q.question)

        # 3. Generate & evaluate candidates
        group_rewards: List[float] = []
        for idx, prop in enumerate(candidate_proposals):
            should_stop, reason = self.session_manager.check_stop_condition(sid)
            if should_stop:
                self.session_manager.save_checkpoint(sid, {"stop_reason": reason}, status="STOPPED")
                break

            try:
                cand = self.candidate_generator.register_candidate(
                    goal_id=goal_id,
                    approach=prop["approach"],
                    hypothesis=prop["hypothesis"],
                    changes=prop["changes"],
                    expected_benefit=prop.get("expected_benefit", "Improve target metric"),
                    parent_candidate_id=prop.get("parent_candidate_id"),
                    experiment_plan=prop.get("experiment_plan", {}),
                )
            except Exception:
                continue

            # Isolated experiment execution if script provided, plus independent split evaluation
            exp_script = prop.get("experiment_script") or "import json\nprint(json.dumps({'ok': True, 'memory_peak_mb': 12.0}))\n"
            exp_res = self.experiment_runner.run_python_experiment(
                cand.candidate_id,
                exp_script,
                config=prop["changes"],
                timeout_seconds=float(prop.get("timeout_seconds", 30.0)),
            )
            experiments_completed += 1
            peak_ram_mb = max(peak_ram_mb, float(get_host_ram_status().get("used_mb", 0.0)), exp_res.memory_peak_mb)

            if exp_res.status != "SUCCEEDED":
                experiments_failed += 1
                self.failure_analyzer.classify(
                    status=exp_res.status,
                    stderr=exp_res.stderr,
                    stdout=exp_res.stdout,
                    exit_code=exp_res.exit_code,
                    experiment_run_id=exp_res.experiment_run_id,
                )
                self.strategy_optimizer.record_outcome(
                    strategy=cand.approach,
                    task_type=bm.task_type,
                    success=False,
                    reward=0.0,
                    runtime_seconds=exp_res.runtime_seconds,
                    limitation=f"Experiment {exp_res.status}",
                )
                self.session_manager.save_checkpoint(
                    sid,
                    {"experiments_completed": experiments_completed, "experiments_failed": experiments_failed, "iteration": idx + 1},
                )
                continue

            # Independent benchmark evaluation on development split
            dev_res = self.benchmark_registry.evaluate_split(
                benchmark_id,
                benchmark_version,
                "development",
                lambda cases, c=cand: candidate_evaluator(c, cases),
                candidate_id=cand.candidate_id,
            )
            dev_acc = float(dev_res["metrics"].get("accuracy", 0.0))
            val_acc = dev_acc
            if bm.validation_cases:
                val_res = self.benchmark_registry.evaluate_split(
                    benchmark_id,
                    benchmark_version,
                    "validation",
                    lambda cases, c=cand: candidate_evaluator(c, cases),
                    candidate_id=cand.candidate_id,
                )
                val_acc = float(val_res["metrics"].get("accuracy", dev_acc))

            comps = RewardComponents(
                accuracy=max(0.0, min(1.0, dev_acc)),
                quality=max(0.0, min(1.0, float(dev_res["metrics"].get("quality", dev_acc)))),
                evidence=max(0.0, min(1.0, float(dev_res["metrics"].get("evidence", 1.0)))),
                generalization=max(0.0, min(1.0, val_acc)),
                cost_penalty=max(0.0, min(1.0, float(dev_res["metrics"].get("cost_penalty", 0.05)))),
                violation_penalty=max(0.0, min(1.0, float(dev_res["metrics"].get("violation_penalty", 0.0)))),
            )
            rwd = self.reward_engine.evaluate_and_record(
                experiment_run_id=exp_res.experiment_run_id,
                components=comps,
                weights=reward_weights,
                critical_violation=bool(dev_res["metrics"].get("critical_violation", False)),
            )
            group_rewards.append(rwd["reward"])

            self.strategy_optimizer.record_outcome(
                strategy=cand.approach,
                task_type=bm.task_type,
                success=val_acc >= baseline_score,
                reward=rwd["reward"],
                runtime_seconds=exp_res.runtime_seconds,
            )
            evaluated.append(
                EvaluatedCandidate(
                    candidate_id=cand.candidate_id,
                    reward=rwd["reward"],
                    accuracy=val_acc,
                    memory_mb=exp_res.memory_peak_mb,
                    runtime_seconds=exp_res.runtime_seconds,
                    constraints_ok=not rwd["disqualified"],
                    disqualified=rwd["disqualified"],
                )
            )
            best_now = CandidateSelector.select_best(evaluated)
            self.session_manager.save_checkpoint(
                sid,
                {
                    "experiments_completed": experiments_completed,
                    "experiments_failed": experiments_failed,
                    "iteration": idx + 1,
                    "best_candidate_id": best_now.candidate_id if best_now else None,
                    "best_score": best_now.accuracy if best_now else baseline_score,
                },
            )

        advantages = calculate_group_advantages(group_rewards) if group_rewards else []
        best = CandidateSelector.select_best(evaluated)
        best_score = best.accuracy if best else baseline_score

        hidden_completed = False
        hidden_score: Optional[float] = None
        if run_hidden_eval and best and bm.hidden_cases:
            best_spec = next(c for c in self.candidate_generator.list_candidates(goal_id) if c.candidate_id == best.candidate_id)
            hid_res = self.benchmark_registry.evaluate_split(
                benchmark_id,
                benchmark_version,
                "hidden",
                lambda cases, c=best_spec: candidate_evaluator(c, cases),
                candidate_id=best.candidate_id,
            )
            hidden_completed = True
            hidden_score = float(hid_res["metrics"].get("accuracy", 0.0))

        self.session_manager.save_checkpoint(sid, {}, status="COMPLETED")
        final_sess = self.session_manager.get_session(sid) or sess
        runtime_sec = round(time.time() - final_sess["started_at"], 2)

        report = {
            "session_id": sid,
            "goal_id": goal_id,
            "benchmark_id": benchmark_id,
            "benchmark_version": benchmark_version,
            "baseline_score": round(baseline_score, 4),
            "best_score": round(best_score, 4),
            "improvement": round(best_score - baseline_score, 4),
            "experiments_completed": experiments_completed,
            "experiments_failed": experiments_failed,
            "research_sources_used": len(sources),
            "best_candidate": best.candidate_id if best else None,
            "validation_passed": bool(best and best.accuracy >= baseline_score),
            "hidden_evaluation_completed": hidden_completed,
            "hidden_score": round(hidden_score, 4) if hidden_score is not None else None,
            "model_weights_updated": False,
            "group_advantages": [round(a, 4) for a in advantages],
            "resource_usage": {
                "peak_ram_gb": round(peak_ram_mb / 1024.0, 2),
                "runtime_seconds": runtime_sec,
            },
            "known_limitations": [
                "Model-weight GRPO/LoRA training is not invoked in APEX v1.0; improvement is via cognitive & experimental strategy selection."
            ],
            "next_research_questions": [next_q.question] if next_q else [],
        }

        json_path = self.reports_dir / f"session_{sid}.json"
        md_path = self.reports_dir / f"session_{sid}.md"
        json_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        md_path.write_text(self._render_markdown_report(report), encoding="utf-8")
        report["report_json_path"] = str(json_path)
        report["report_md_path"] = str(md_path)
        return report

    @staticmethod
    def _render_markdown_report(rep: Dict[str, Any]) -> str:
        return (
            f"# HYDRA APEX Session Report — {rep['session_id']}\n\n"
            f"- **Goal:** `{rep['goal_id']}`\n"
            f"- **Benchmark:** `{rep['benchmark_id']}` v`{rep['benchmark_version']}`\n"
            f"- **Baseline Score (Dev):** {rep['baseline_score']}\n"
            f"- **Best Score (Validation):** {rep['best_score']} (Improvement: {rep['improvement']:+.4f})\n"
            f"- **Best Candidate:** `{rep['best_candidate']}`\n"
            f"- **Validation Passed:** {rep['validation_passed']}\n"
            f"- **Hidden Evaluation Completed:** {rep['hidden_evaluation_completed']} (Score: {rep['hidden_score']})\n"
            f"- **Model Weights Updated:** {rep['model_weights_updated']}\n"
            f"- **Experiments:** {rep['experiments_completed']} completed, {rep['experiments_failed']} failed\n"
            f"- **Peak Host RAM (GB):** {rep['resource_usage']['peak_ram_gb']}\n"
            f"- **Runtime (s):** {rep['resource_usage']['runtime_seconds']}\n"
        )
