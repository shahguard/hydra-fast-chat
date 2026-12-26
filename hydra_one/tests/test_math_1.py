"""MATH-1 Acceptance & Negative Tests for HYDRA ONE Mathematics Knowledge Architecture."""

from __future__ import annotations

import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

from hydra_one.mathematics.benchmarks.design import (
    SEED_BENCHMARK_ITEMS,
    get_subject_coverage_matrix,
    score_exact_rational_set,
)
from hydra_one.mathematics.library import MathKnowledgeLibrary
from hydra_one.mathematics.schema import (
    KnowledgeEntry,
    SchemaValidationError,
    VerificationEvidence,
    VerificationGateError,
    WorkedExample,
    verify_completing_the_square_exact,
    verify_quadratic_roots_exact,
    verify_rational_equality,
)
from hydra_one.mathematics.subject_map import SUBJECT_MAP, SubjectSpec, validate_subject_map


class TestMath1SchemaAndVerificationGate(unittest.TestCase):
    def _sample_candidate(self) -> KnowledgeEntry:
        return KnowledgeEntry(
            id="math.test.sample",
            level="school",
            class_range="Class 10",
            subject="algebra",
            topic="Quadratic Equations",
            knowledge_type="formula",
            title="Sample Quadratic",
            statement="ax^2 + bx + c = 0",
            assumptions=["a != 0"],
            conditions_of_validity=["a, b, c in R"],
            verification_rule="Substitute roots back into equation.",
            source="HYDRA Original (Authored)",
            license="CC-BY-4.0 (HYDRA-Original)",
            verification_status="CANDIDATE",
        )

    def test_valid_candidate_passes_validation(self) -> None:
        entry = self._sample_candidate()
        entry.validate()
        self.assertEqual(entry.verification_status, "CANDIDATE")

    def test_missing_source_or_license_rejected(self) -> None:
        entry = self._sample_candidate()
        entry.source = ""
        with self.assertRaises(SchemaValidationError):
            entry.validate()

        entry2 = self._sample_candidate()
        entry2.license = ""
        with self.assertRaises(SchemaValidationError):
            entry2.validate()

    def test_invalid_level_rejected(self) -> None:
        entry = self._sample_candidate()
        entry.level = "elementary_unknown"
        with self.assertRaises(SchemaValidationError):
            entry.validate()

    def test_invalid_assumptions_type_rejected(self) -> None:
        entry = self._sample_candidate()
        entry.assumptions = "a != 0"  # type: ignore[assignment]
        with self.assertRaises(SchemaValidationError):
            entry.validate()

    def test_missing_verification_evidence_blocks_verified_status(self) -> None:
        entry = self._sample_candidate()
        entry.verification_status = "VERIFIED"
        entry.verification_evidence = None
        with self.assertRaises(VerificationGateError):
            entry.validate()

    def test_failed_evidence_blocks_promotion_to_verified(self) -> None:
        entry = self._sample_candidate()
        bad_ev = verify_quadratic_roots_exact(
            Fraction(2),
            Fraction(-7),
            Fraction(3),
            [Fraction(1, 2), Fraction(99)],
        )
        self.assertFalse(bad_ev.passed)
        with self.assertRaises(VerificationGateError):
            entry.promote_to_verified(bad_ev)
        self.assertEqual(entry.verification_status, "CANDIDATE")

    def test_forged_evidence_without_verifier_seal_rejected(self) -> None:
        entry = self._sample_candidate()
        forged = VerificationEvidence(
            check_method="exact_quadratic_substitution",
            passed=True,
            details="Manually fabricated passed=True without running verifier.",
            _verifier_seal="deadbeef" * 8,
        )
        with self.assertRaises(VerificationGateError):
            entry.promote_to_verified(forged)
        self.assertEqual(entry.verification_status, "CANDIDATE")

    def test_completing_the_square_and_factorization_exact(self) -> None:
        ev_cts = verify_completing_the_square_exact(Fraction(2), Fraction(-7), Fraction(3))
        self.assertTrue(ev_cts.passed)
        self.assertIn("25/16", ev_cts.details)
        ev_fac = verify_rational_equality("(2*x - 1)*(x - 3)", "2*x**2 - 7*x + 3")
        self.assertTrue(ev_fac.passed)

    def test_quadratic_2x2_7x_3_exact_rational_verification_and_promotion(self) -> None:
        # 2x^2 - 7x + 3 = 0 -> x = 1/2, 3
        ev = verify_quadratic_roots_exact(
            Fraction(2),
            Fraction(-7),
            Fraction(3),
            [Fraction(1, 2), Fraction(3)],
        )
        self.assertTrue(ev.passed)
        self.assertTrue(ev.exact_arithmetic)

        entry = self._sample_candidate()
        entry.promote_to_verified(ev)
        self.assertEqual(entry.verification_status, "VERIFIED")
        self.assertIsNotNone(entry.verification_evidence)

    def test_incorrect_quadratic_roots_rejected(self) -> None:
        ev = verify_quadratic_roots_exact(
            Fraction(2),
            Fraction(-7),
            Fraction(3),
            [Fraction(1, 2), Fraction(2)],  # wrong second root
        )
        self.assertFalse(ev.passed)

    def test_degenerate_quadratic_a_zero_rejected(self) -> None:
        ev = verify_quadratic_roots_exact(
            Fraction(0),
            Fraction(-7),
            Fraction(3),
            [Fraction(3, 7)],
        )
        self.assertFalse(ev.passed)
        self.assertIn("cannot be 0", ev.details)

    def test_worked_example_cannot_be_verified_without_evidence(self) -> None:
        ex = WorkedExample(
            id="math.example.bad",
            level="school",
            class_range="Class 10",
            subject="algebra",
            topic="Quadratic Equations",
            problem="Solve 2x^2 - 7x + 3 = 0",
            methods=[{"name": "Formula", "steps": ["Compute roots"]}],
            expected_answer="x = 1/2, 3",
            source="HYDRA Original (Authored)",
            license="CC-BY-4.0 (HYDRA-Original)",
            verification_status="VERIFIED",
            verification_evidence=None,
        )
        with self.assertRaises(VerificationGateError):
            ex.validate()

    def test_rational_equality_verifier(self) -> None:
        ev_ok = verify_rational_equality("(1 + 2/10)*(1 - 2/10) - 1", "-4/100")
        self.assertTrue(ev_ok.passed)
        ev_bad = verify_rational_equality("(1 + 2/10)*(1 - 2/10) - 1", "0")
        self.assertFalse(ev_bad.passed)


class TestMath1SubjectMapAndLibrary(unittest.TestCase):
    def test_four_level_subject_map_and_benchmarks(self) -> None:
        matrix = get_subject_coverage_matrix()
        self.assertEqual(
            set(matrix.keys()),
            {"foundations", "school", "university", "advanced"},
        )
        for level, info in matrix.items():
            self.assertGreater(info["count"], 0, f"Level {level} should have subjects")

        self.assertIn("algebra", SUBJECT_MAP)
        self.assertIn("number_theory", SUBJECT_MAP)
        self.assertIn("optimization", SUBJECT_MAP)
        self.assertIn("mathematical_logic", SUBJECT_MAP)

        for item in SEED_BENCHMARK_ITEMS:
            item.validate()

        score = score_exact_rational_set(
            [Fraction(3), Fraction(1, 2)],
            [Fraction(1, 2), Fraction(3)],
        )
        self.assertTrue(score["passed"])

    def test_markdown_source_of_truth_and_rebuildable_fts5_index(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test_hydra_math.db"
            lib = MathKnowledgeLibrary(db_path=db_path)

            counts = lib.rebuild_index()
            self.assertGreaterEqual(counts["knowledge_entries"], 3)
            self.assertGreaterEqual(counts["worked_examples"], 1)
            self.assertTrue(db_path.exists())

            # Search for quadratic equations in school level
            hits = lib.search("quadratic discriminant", level="school", subject="algebra")
            self.assertGreaterEqual(len(hits), 1)
            ids = {h["item_id"] for h in hits}
            self.assertIn("math.school.algebra.quadratic_equations", ids)
            self.assertIn("math.example.school.quadratic_2x2_7x_3", ids)

            # Delete SQLite DB and rebuild cleanly from Markdown
            db_path.unlink()
            self.assertFalse(db_path.exists())
            rebuilt_counts = lib.rebuild_index()
            self.assertEqual(rebuilt_counts, counts)
            hits_after = lib.search("power rule derivative", level="school", subject="calculus")
            self.assertEqual(hits_after[0]["item_id"], "math.school.calculus.power_rule")

    def test_fts5_rebuild_removes_deleted_and_updates_modified_entries(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            kdir = root / "knowledge"
            kdir.mkdir(parents=True)
            f1 = kdir / "entry1.md"
            f2 = kdir / "entry2.md"

            template = """---
id: {id}
level: foundations
class_range: "Class 5"
subject: arithmetic
topic: "{topic}"
knowledge_type: concept
title: "{title}"
assumptions: ["x in R"]
conditions_of_validity: ["Always"]
verification_rule: "Exact check"
source: "HYDRA Original (Authored)"
license: "CC-BY-4.0 (HYDRA-Original)"
verification_status: CANDIDATE
---
{body}
"""
            f1.write_text(template.format(id="math.tmp.one", topic="Alpha", title="Alpha Concept", body="alphaunique"), encoding="utf-8")
            f2.write_text(template.format(id="math.tmp.two", topic="Beta", title="Beta Concept", body="betaunique"), encoding="utf-8")

            lib = MathKnowledgeLibrary(root_dir=root, db_path=root / "tmp.db")
            self.assertEqual(lib.rebuild_index()["knowledge_entries"], 2)
            self.assertEqual(len(lib.search("betaunique")), 1)

            # Delete entry2 and modify entry1
            f2.unlink()
            f1.write_text(template.format(id="math.tmp.one", topic="Alpha", title="Gamma Updated", body="gammaunique"), encoding="utf-8")

            self.assertEqual(lib.rebuild_index()["knowledge_entries"], 1)
            self.assertEqual(lib.search("betaunique"), [])
            self.assertEqual(lib.search("alphaunique"), [])
            hits = lib.search("gammaunique")
            self.assertEqual(len(hits), 1)
            self.assertEqual(hits[0]["title"], "Gamma Updated")

    def test_yaml_malformed_duplicate_ids_and_tampered_verified_markdown_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            kdir = root / "knowledge"
            kdir.mkdir(parents=True)

            # 1. Malformed YAML syntax
            bad_yaml = kdir / "bad.md"
            bad_yaml.write_text("---\nid: [unclosed\n---\nBody", encoding="utf-8")
            lib = MathKnowledgeLibrary(root_dir=root, db_path=root / "bad.db")
            with self.assertRaises(SchemaValidationError):
                lib.rebuild_index()
            bad_yaml.unlink()

            # 2. Duplicate ID across files
            valid_md = """---
id: math.dup.id
level: foundations
class_range: "Class 5"
subject: arithmetic
topic: "Dup"
knowledge_type: concept
title: "Dup"
assumptions: []
conditions_of_validity: []
verification_rule: "Check"
source: "HYDRA Original (Authored)"
license: "CC-BY-4.0 (HYDRA-Original)"
verification_status: CANDIDATE
---
Body
"""
            (kdir / "a.md").write_text(valid_md, encoding="utf-8")
            (kdir / "b.md").write_text(valid_md, encoding="utf-8")
            with self.assertRaises(SchemaValidationError):
                lib.rebuild_index()
            (kdir / "b.md").unlink()
            (kdir / "a.md").unlink()

            # 3. Tampered worked example claiming VERIFIED + passed: true with wrong roots
            exdir = root / "worked_examples"
            exdir.mkdir(parents=True)
            (exdir / "tampered.md").write_text(
                """---
id: math.tampered.quad
level: school
class_range: "Class 10"
subject: algebra
topic: "Quadratic Equations"
problem: "Solve 2x^2 - 7x + 3 = 0"
methods:
  - name: "Formula"
    steps: ["Claim wrong root"]
expected_answer: "x = 1/2, 4"
verification_params:
  a: "2"
  b: "-7"
  c: "3"
  roots: ["1/2", "4"]
source: "HYDRA Original (Authored)"
license: "CC-BY-4.0 (HYDRA-Original)"
verification_status: VERIFIED
verification_evidence:
  check_method: "verify_quadratic_roots_exact"
  passed: true
  details: "Spoofed passed=true in YAML"
---
Tampered
""",
                encoding="utf-8",
            )
            with self.assertRaises(VerificationGateError):
                lib.rebuild_index()

    def test_subject_map_dag_validation(self) -> None:
        validate_subject_map(SUBJECT_MAP)

        missing_map = {
            "a": SubjectSpec("a", "foundations", "Class 1", "A", ["t"], ["nonexistent"]),
        }
        with self.assertRaises(ValueError):
            validate_subject_map(missing_map)

        cycle_map = {
            "a": SubjectSpec("a", "foundations", "Class 1", "A", ["t"], ["b"]),
            "b": SubjectSpec("b", "foundations", "Class 1", "B", ["t"], ["a"]),
        }
        with self.assertRaises(ValueError):
            validate_subject_map(cycle_map)


if __name__ == "__main__":
    unittest.main()
