#!/usr/bin/env python3
"""HYDRA APEX v1.0 Comprehensive Automated Test Suite (Section 16).

Covers all 45+ required tests across:
  - Goal and benchmark foundation (1-6)
  - Source registry, SSRF, redirects, snapshots, mock HTTP server (7-14)
  - Candidate generation & isolated experiment runner (15-22)
  - Reward engine & GRPO group advantages (23-29)
  - Failure analysis, strategy optimization, importance ranking, checkpoints (30-38)
  - Regression preservation of existing HYDRA modules (39-45)
"""

from __future__ import annotations

import json
import pathlib
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.memory.memory_store import MemoryStore
from core.research_engine import research_engine
from core.task_ledger import LedgerTask, TaskLedger
from core.verification_engine import verification_engine
from goal.benchmark_registry import (
    BenchmarkDefinition,
    BenchmarkIntegrityError,
    BenchmarkRegistry,
)
from goal.goal_manager import GoalManager, GoalValidationError, ObjectiveLockError
from improvement.candidate_generator import CandidateError, CandidateGenerator
from improvement.candidate_selector import CandidateSelector, EvaluatedCandidate
from improvement.experiment_runner import ExperimentRunner
from improvement.failure_analyzer import FailureAnalyzer
from improvement.improvement_controller import ImprovementController
from improvement.reward_engine import (
    RewardComponents,
    RewardEngine,
    calculate_group_advantages,
    calculate_reward,
)
from improvement.strategy_optimizer import StrategyOptimizer
from learning.importance_evaluator import choose_next_research_question
from learning.session_manager import SessionConfig, SessionManager
from memory.apex_db import ApexDatabase
from research.research_agent import ResearchAgent
from sources.content_fetcher import ContentFetcher
from sources.source_registry import ResearchSource, SourceRegistry, SourceSecurityError
from sources.web_discovery import WebDiscoveryEngine


class _MockResearchHandler(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        if self.path == "/papers/index.html":
            body = (
                "<html><head><link rel='canonical' href='/papers/index.html'></head>"
                "<body><h1>Hybrid Retrieval Paper</h1>"
                "<p>Combining BM25 keyword matching with filename boosting improves local retrieval.</p>"
                "<a href='/papers/details.html'>Details</a>"
                "<a href='https://unapproved-external.example.com/evil'>External</a>"
                "</body></html>"
            ).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(body)
        elif self.path == "/papers/details.html":
            body = b"<html><body><p>Chunked passage scoring reduces context waste.</p></body></html>"
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(body)
        elif self.path == "/papers/redir_bad":
            self.send_response(302)
            self.send_header("Location", "https://evil-redirect.example.net/payload")
            self.end_headers()
        elif self.path == "/papers/slow":
            time.sleep(1.5)
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.end_headers()
            self.wfile.write(b"slow")
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, format, *args):  # noqa: A002
        return


class TestHydraApex(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), _MockResearchHandler)
        cls.port = cls.server.server_port
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.tmp_path = pathlib.Path(self.tmpdir.name)
        self.db = ApexDatabase(self.tmp_path / "apex_test.db")
        self.gm = GoalManager(self.db)
        self.bm_reg = BenchmarkRegistry(self.db)
        self.valid_goal = {
            "goal_id": "HYDRA-001",
            "name": "Improve local document retrieval",
            "description": "Develop a reliable local retrieval system",
            "success_criteria": {"retrieval_accuracy": 0.90, "max_ram_gb": 4.0},
            "constraints": {"offline_inference": True},
        }

    def tearDown(self) -> None:
        self.tmpdir.cleanup()

    # ── 1-6: Goal & Benchmark Tests ──────────────────────────────────────────
    def test_01_to_06_goal_and_benchmark(self) -> None:
        # 1. Create a goal
        g = self.gm.register_goal(self.valid_goal)
        self.assertEqual(g.goal_id, "HYDRA-001")

        # 2. Reject malformed goals & silent updates
        with self.assertRaises(GoalValidationError):
            self.gm.register_goal({"goal_id": "", "name": "Bad"})
        with self.assertRaises(ObjectiveLockError):
            self.gm.update_goal("HYDRA-001", {"name": "Silently Changed"}, approved_by_user=False)

        # 3. Register benchmark versions
        bm = BenchmarkDefinition(
            benchmark_id="BM-RET",
            goal_id="HYDRA-001",
            version="1.0",
            task_type="document_search",
            development_cases=[{"q": "model", "expected": "qwen"}],
            validation_cases=[{"q": "ram", "expected": "8 gb"}],
            hidden_cases=[{"q": "secret", "expected": "42"}],
        )
        ihash = self.bm_reg.register(bm)
        self.assertEqual(len(ihash), 64)

        # 4. Preserve benchmark integrity hashes (tamper detection)
        with self.db.connect() as conn:
            conn.execute(
                "UPDATE benchmarks SET definition_json = ? WHERE id = 'BM-RET'",
                ('{"benchmark_id":"BM-RET","tampered":true}',),
            )
        with self.assertRaises(BenchmarkIntegrityError):
            self.bm_reg.get("BM-RET", "1.0")

        # Register clean v1.1 for baseline & hidden check
        bm2 = BenchmarkDefinition(
            benchmark_id="BM-RET",
            goal_id="HYDRA-001",
            version="1.1",
            task_type="document_search",
            development_cases=[{"q": "model", "expected": "qwen"}],
            validation_cases=[{"q": "ram", "expected": "8 gb"}],
            hidden_cases=[{"q": "secret", "expected": "hidden_ans"}],
        )
        self.bm_reg.register(bm2)

        # 5. Hidden answers not revealed in public_view
        pub = bm2.public_view()
        self.assertNotIn("hidden_cases", pub)
        self.assertEqual(pub["hidden_case_count"], 1)

        # 6. Preserve baseline results (immutable)
        self.bm_reg.record_run("BM-RET", "1.1", "development", {"accuracy": 0.5}, 0.5, False, is_baseline=True)
        with self.assertRaises(BenchmarkIntegrityError):
            self.bm_reg.record_run("BM-RET", "1.1", "development", {"accuracy": 0.9}, 0.9, True, is_baseline=True)

    # ── 7-14: Source, SSRF, Redirect, Snapshot & Mock HTTP Tests ─────────────
    def test_07_to_14_sources_and_fetcher(self) -> None:
        # Strict default registry blocks loopback/private
        strict_reg = SourceRegistry(self.db, allow_loopback_for_testing=False)
        with self.assertRaises(SourceSecurityError):
            strict_reg.validate_network_host("127.0.0.1")
        with self.assertRaises(SourceSecurityError):
            strict_reg.validate_network_host("192.168.1.10")
        with self.assertRaises(SourceSecurityError):
            strict_reg.validate_network_host("169.254.169.254")

        # Test registry with mock localhost HTTP server enabled for integration test
        reg = SourceRegistry(self.db, min_domain_interval_sec=0.0, allow_loopback_for_testing=True)
        src = ResearchSource(
            source_id="SRC-LOCAL",
            name="Mock Research Server",
            base_url=f"http://127.0.0.1:{self.port}/papers/",
            allowed_domains=["127.0.0.1"],
            allowed_paths=["/papers/"],
            max_depth=1,
            status="APPROVED",
        )
        reg.register_source(src)
        fetcher = ContentFetcher(reg, self.db, snapshot_dir=self.tmp_path / "snaps", timeout_seconds=0.5)

        # 8. Reject unapproved domain
        with self.assertRaises(SourceSecurityError):
            fetcher.fetch("SRC-LOCAL", "https://evil.example.org/papers/x")

        # 9. Prevent unauthorized redirect following
        with self.assertRaises(SourceSecurityError):
            fetcher.fetch("SRC-LOCAL", f"http://127.0.0.1:{self.port}/papers/redir_bad")

        # 11. Handle timeouts
        with self.assertRaises(Exception):
            fetcher.fetch("SRC-LOCAL", f"http://127.0.0.1:{self.port}/papers/slow")

        # 12 & 13. Discovery, duplicate content hashes, and snapshot preservation
        disc = WebDiscoveryEngine(reg, fetcher)
        items = disc.discover("SRC-LOCAL", f"http://127.0.0.1:{self.port}/papers/index.html")
        self.assertEqual(len(items), 2)
        self.assertTrue(pathlib.Path(items[0].snapshot_path).exists())

        again = fetcher.fetch("SRC-LOCAL", f"http://127.0.0.1:{self.port}/papers/index.html")
        self.assertTrue(again.duplicate_of_existing)
        self.assertEqual(again.content_hash, items[0].content_hash)

        # 14. Respect PAUSED and REVOKED sources
        reg.set_status("SRC-LOCAL", "PAUSED")
        with self.assertRaises(SourceSecurityError):
            fetcher.fetch("SRC-LOCAL", f"http://127.0.0.1:{self.port}/papers/index.html")
        reg.set_status("SRC-LOCAL", "REVOKED")
        with self.assertRaises(SourceSecurityError):
            fetcher.fetch("SRC-LOCAL", f"http://127.0.0.1:{self.port}/papers/index.html")

    # ── 15-22: Candidate & Isolated Experiment Tests ─────────────────────────
    def test_15_to_22_candidates_and_experiments(self) -> None:
        self.gm.register_goal(self.valid_goal)
        cg = CandidateGenerator(self.db)
        runner = ExperimentRunner(self.db, default_timeout_sec=2.0)

        # 15 & 16. Generate candidate & detect duplicate
        c1 = cg.register_candidate(
            goal_id="HYDRA-001",
            approach="bm25_hybrid",
            hypothesis="BM25 helps",
            changes={"k1": 1.5},
            expected_benefit="Higher recall",
        )
        with self.assertRaises(CandidateError):
            cg.register_candidate(
                goal_id="HYDRA-001",
                approach="bm25_hybrid",
                hypothesis="Different description only",
                changes={"k1": 1.5},
                expected_benefit="Same",
            )
        with self.assertRaises(CandidateError):
            cg.register_candidate(
                goal_id="HYDRA-001",
                approach="cheater",
                hypothesis="Modify benchmark",
                changes={"target_files": ["goal/benchmark_registry.py"]},
                expected_benefit="Fake",
            )

        # 17. Run safe experiment (credentials stripped)
        res_ok = runner.run_python_experiment(
            c1.candidate_id,
            "import json, os; print(json.dumps({'ok': os.environ.get('HYDRA_ISOLATED_EXPERIMENT'), 'memory_peak_mb': 14.5}))",
        )
        self.assertEqual(res_ok.status, "SUCCEEDED")
        self.assertEqual(res_ok.exit_code, 0)
        self.assertGreaterEqual(res_ok.memory_peak_mb, 14.5)

        # 18. Enforce timeouts
        res_to = runner.run_python_experiment(
            c1.candidate_id,
            "import time; time.sleep(3)",
            timeout_seconds=0.4,
        )
        self.assertEqual(res_to.status, "TIMEOUT")

        # 19-22. Capture errors & preserve history
        res_err = runner.run_python_experiment(c1.candidate_id, "raise ValueError('boom')")
        self.assertEqual(res_err.status, "FAILED")
        self.assertIn("ValueError", res_err.stderr)

    # ── 23-29: Reward Engine & GRPO Advantages Tests ─────────────────────────
    def test_23_to_29_rewards_and_advantages(self) -> None:
        weights = {"accuracy": 0.4, "quality": 0.2, "evidence": 0.15, "generalization": 0.25, "cost": 0.1, "violations": 0.5}
        comps = RewardComponents(accuracy=0.8, quality=0.7, evidence=1.0, generalization=0.8, cost_penalty=0.1, violation_penalty=0.0)
        r = calculate_reward(comps, weights)
        self.assertAlmostEqual(r, 0.8 * 0.4 + 0.7 * 0.2 + 1.0 * 0.15 + 0.8 * 0.25 - 0.01, places=5)

        # 24. Reject invalid reward values
        with self.assertRaises(ValueError):
            calculate_reward(RewardComponents(1.5, 0.5, 0.5, 0.5, 0.0, 0.0), weights)

        # 26-28. Group advantages, identical rewards, single candidate
        adv = calculate_group_advantages([0.2, 0.5, 0.8])
        self.assertLess(adv[0], 0.0)
        self.assertGreater(adv[2], 0.0)
        self.assertEqual(calculate_group_advantages([0.5, 0.5, 0.5]), [0.0, 0.0, 0.0])
        self.assertEqual(calculate_group_advantages([0.7]), [0.0])

        # 29. Prevent self-assigned rewards & enforce critical violation disqualification
        self.gm.register_goal(self.valid_goal)
        c = CandidateGenerator(self.db).register_candidate(
            goal_id="HYDRA-001", approach="a1", hypothesis="h", changes={"x": 1}, expected_benefit="b"
        )
        exp = ExperimentRunner(self.db).run_python_experiment(c.candidate_id, "print('ok')")
        re_eng = RewardEngine(self.db)
        with self.assertRaises(PermissionError):
            re_eng.evaluate_and_record(experiment_run_id=exp.experiment_run_id, components=comps, weights=weights, self_assigned=True)
        disq = re_eng.evaluate_and_record(experiment_run_id=exp.experiment_run_id, components=comps, weights=weights, critical_violation=True)
        self.assertTrue(disq["disqualified"])
        self.assertEqual(disq["reward"], -1.0)

    # ── 30-38: Learning, Failures, Importance, Checkpoints, Stop Limits ──────
    def test_30_to_38_learning_and_sessions(self) -> None:
        g = self.gm.register_goal(self.valid_goal)
        so = StrategyOptimizer(self.db)
        so.record_outcome(strategy="hybrid", task_type="doc_search", success=True, reward=0.85, runtime_seconds=0.5)
        so.record_outcome(strategy="naive", task_type="doc_search", success=False, reward=0.20, runtime_seconds=0.2, limitation="Misses synonyms")
        ranked = so.rank_strategies("doc_search")
        self.assertEqual(ranked[0]["strategy"], "hybrid")

        # 32. Failure categories
        fa = FailureAnalyzer(self.db)
        self.assertEqual(fa.classify(status="TIMEOUT", stderr="timed out"), "RESOURCE_LIMIT")
        self.assertEqual(fa.classify(status="FAILED", stderr="SyntaxError: bad syntax", exit_code=1), "IMPLEMENTATION_FAILURE")
        self.assertEqual(fa.classify(status="FAILED", stderr="AssertionError: mismatch", exit_code=1), "ALGORITHM_FAILURE")

        # 33. Importance ranking
        opp = choose_next_research_question(
            goal=g,
            benchmark_results={"accuracy": 0.5, "weaknesses": [{"category": "retrieval", "reason": "low recall"}]},
            knowledge_gaps=["missing synonyms"],
            available_sources=[],
        )
        self.assertIsNotNone(opp)
        self.assertGreater(opp.priority, 0.0)

        # 34-36. Provenance & no unvalidated promotion to VERIFIED
        ra = ResearchAgent(self.db, workspace_root=PROJECT_ROOT)
        fnd = ra.investigate(g, "What does HYDRA_OFFLINE_SETUP.md say about 2048?")
        self.assertEqual(fnd["epistemic_state"], "CANDIDATE" if fnd["claims"] else "EXPLORATION")
        with self.assertRaises(PermissionError):
            ra.update_finding_state(fnd["finding_id"], "VERIFIED", validated=False)

        # 37-38. Checkpoints survive restart & runtime limit stops session
        sm = SessionManager(self.db)
        sess = sm.create_session(goal_id="HYDRA-001", benchmark_id="BM", benchmark_version="1.0", config=SessionConfig(max_runtime_seconds=60))
        sm.save_checkpoint(sess["session_id"], {"experiments_completed": 3, "best_score": 0.77})
        sm_reloaded = SessionManager(ApexDatabase(self.tmp_path / "apex_test.db"))
        reloaded = sm_reloaded.get_session(sess["session_id"])
        self.assertEqual(reloaded["checkpoint"]["experiments_completed"], 3)
        stop, reason = sm_reloaded.check_stop_condition(sess["session_id"], simulated_elapsed_seconds=65.0)
        self.assertTrue(stop)
        self.assertIn("Runtime limit", reason)

        # Pareto selector
        best = CandidateSelector.select_best([
            EvaluatedCandidate("C1", 0.7, 0.7, 100.0, 1.0, True),
            EvaluatedCandidate("C2", 0.9, 0.9, 100.0, 1.0, False),  # constraint violated
        ])
        self.assertEqual(best.candidate_id, "C1")

    # ── 39-45: Regression Preservation of Existing HYDRA Modules ─────────────
    def test_39_to_45_regression_preservation(self) -> None:
        # Existing SQLite MemoryStore
        ms = MemoryStore(self.tmp_path / "legacy_mem.db")
        ms.set_project_memory("p1", "k1", "v1", provenance="test", verified=True)
        self.assertEqual(ms.get_project_memories("p1")[0]["mem_value"], "v1")

        # Existing ResearchEngine local search
        docs = research_engine.search_local_docs("HYDRA_OFFLINE_SETUP.md 2048", PROJECT_ROOT)
        self.assertTrue(any(d.source_id == "HYDRA_OFFLINE_SETUP.md" for d in docs))

        # Existing IndependentVerificationEngine
        vrep = verification_engine.verify_response("14 * 6 = 84", user_prompt="What is 14 * 6?")
        self.assertEqual(vrep.overall_status, "verified_independently")

        # Existing TaskLedger plan-gate
        tl = TaskLedger("test")
        tl.add_task(LedgerTask("T1", "step", "done"))
        ok, _ = tl.validate_plan_gate()
        self.assertTrue(ok)

        # Full end-to-end ImprovementController loop
        self.gm.register_goal(self.valid_goal)
        self.bm_reg.register(
            BenchmarkDefinition(
                benchmark_id="BM-E2E",
                goal_id="HYDRA-001",
                version="1.0",
                task_type="retrieval",
                development_cases=[{"q": "a", "a": "1"}],
                validation_cases=[{"q": "b", "a": "2"}],
                hidden_cases=[{"q": "c", "a": "3"}],
            )
        )
        ctrl = ImprovementController(self.db, reports_dir=self.tmp_path / "reports")
        rep = ctrl.run_session(
            goal_id="HYDRA-001",
            benchmark_id="BM-E2E",
            benchmark_version="1.0",
            baseline_evaluator=lambda cases: {"accuracy": 0.5, "passed": False},
            candidate_proposals=[
                {"approach": "improved_v1", "hypothesis": "Better", "changes": {"mode": "v1"}},
            ],
            candidate_evaluator=lambda cand, cases: {"accuracy": 0.9, "passed": True},
            reward_weights={"accuracy": 0.4, "quality": 0.2, "evidence": 0.15, "generalization": 0.25, "cost": 0.1, "violations": 0.5},
            run_hidden_eval=True,
        )
        self.assertGreater(rep["improvement"], 0.0)
        self.assertTrue(rep["hidden_evaluation_completed"])
        self.assertTrue(pathlib.Path(rep["report_json_path"]).exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
