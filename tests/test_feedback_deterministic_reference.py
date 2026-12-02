"""Public developer fixtures for the separate deterministic correction reference."""
from copy import deepcopy
import importlib.util
from hashlib import sha256
import json
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


reference = load("deterministic_reference", ROOT / "scripts/evaluate_feedback_reference.py")
fixtures = load("reference_public_fixtures", ROOT / "tests/test_feedback_reference_audit.py")
gateway = load("deterministic_test_gateway", ROOT / "experiments/feedback-pilot-v1/gateway.py")


class DeterministicCorrectionReferenceTests(TestCase):
    def test_preserve_pass_and_switch_on_any_failed_check(self):
        original = {"operation": "buy_slip", "rule": "favorable"}
        before = deepcopy(original)
        checks = [dict(name="cash", status="pass"), dict(name="fill", status="pass")]
        self.assertEqual(reference.correct(original, ("adverse", "favorable"), checks), original)
        checks[1]["status"] = "fail"
        self.assertEqual(reference.correct(original, ("adverse", "favorable"), checks),
                         dict(operation="buy_slip", rule="adverse"))
        self.assertEqual(original, before)
        # Selection depends only on verdicts and the sole alternative, not tuple ordering.
        self.assertEqual(reference.correct(original, ("favorable", "adverse"), checks)["rule"], "adverse")

    def test_incomplete_masked_duplicated_and_unknown_feedback_is_rejected(self):
        program = dict(operation="bps_fee", rule="bps")
        for observation in ([], [dict(name="cash", status="mask")],
                            [dict(name="cash", status="pass"), dict(name="cash", status="fail")],
                            [dict(name="cash", status="unknown")],
                            [dict(name="cash", status="pass", answer="bps")]):
            with self.subTest(observation=observation), self.assertRaises(ValueError):
                reference.correct(program, ("bps", "percent"), observation)
        for rules in (("bps",), ("bps", "percent", "third"), ("bps", "bps")):
            with self.subTest(rules=rules), self.assertRaises(ValueError):
                reference.correct(program, rules, [dict(name="cash", status="pass")])

    def test_twenty_public_examples_repair_ten_and_preserve_ten(self):
        cases, refs = fixtures.toy_roster()
        before = deepcopy((cases, refs))
        result = reference.evaluate(cases, refs, gateway)
        self.assertEqual(result, dict(cases=20, initially_correct=10, initially_defective=10,
                                     unchanged_programs=10, changed_programs=10,
                                     correct_final_programs=20, exact_repairs=10,
                                     clean_programs_preserved=10, new_regressions=0,
                                     numerical_checks_verified=40, correct_final_outputs=20,
                                     reference_rule_matches=20, reference_rule_mismatches=0,
                                     numerically_correct_with_rule_mismatch=0))
        self.assertEqual((cases, refs), before)
        self.assertNotIn("developer-", str(result))
        self.assertNotIn("expected_output", str(result))

    def test_falsely_passing_or_failing_feedback_is_independently_rejected(self):
        cases, refs = fixtures.toy_roster()
        actual_feedback = gateway.feedback
        for status in ("pass", "fail"):
            def wrong_feedback(case):
                return [{**row, "status": status} for row in actual_feedback(case)]
            with self.subTest(status=status), patch.object(gateway, "feedback", wrong_feedback):
                with self.assertRaisesRegex(ValueError, "numerical_feedback_differs"):
                    reference.evaluate(cases, refs, gateway)

    def test_invalid_original_reference_and_corrupt_final_arithmetic_are_rejected(self):
        cases, refs = fixtures.toy_roster()
        refs[cases[0]["id"]]["expected_output"]["cash"] = "1"
        with self.assertRaisesRegex(ValueError, "reference_differs"):
            reference.evaluate(cases, refs, gateway)
        cases, refs = fixtures.toy_roster()
        # The initial audit uses the uncorrupted interpreter. Corrupt only a result
        # after the separate starting-state audit has completed.
        original_audit = reference.audit.audit_cases
        real_execute = gateway.execute
        def audit_then_damage(*args, **kwargs):
            result = original_audit(*args, **kwargs)
            def damaged(program, inputs):
                values = real_execute(program, inputs)
                return {**values, next(iter(values)): "1"}
            gateway.execute = damaged
            return result
        with patch.object(reference.audit, "audit_cases", audit_then_damage), \
                patch.object(gateway, "execute", real_execute):
            # feedback also uses execute, so supply the undamaged check separately.
            original_feedback = gateway.feedback
            def key(case):
                return (case["program"]["operation"], case["program"]["rule"],
                        tuple(sorted(case["inputs"].items())))
            observations = {key(case): original_feedback(case) for case in cases}
            with patch.object(gateway, "feedback", lambda case: observations[key(case)]):
                with self.assertRaisesRegex(ValueError, "final_declaration_arithmetic"):
                    reference.evaluate(cases, refs, gateway)

    def test_rule_mismatch_and_numerical_ambiguity_remain_visible(self):
        case = dict(id="public-ambiguous", program=dict(operation="bps_fee", rule="percent"),
                    inputs=dict(cash="1000", notional="100", fee_bps="0"))
        refs = {case["id"]: dict(expected_program=dict(operation="bps_fee", rule="bps"))}
        result = reference.score_cases([case], refs, gateway)
        self.assertEqual(result["correct_final_outputs"], 1)
        self.assertEqual(result["correct_final_programs"], 0)
        self.assertEqual(result["reference_rule_mismatches"], 1)
        self.assertEqual(result["numerically_correct_with_rule_mismatch"], 1)
        # Also retain an incorrect selection as a measured outcome.
        case["inputs"]["fee_bps"] = "50"
        with patch.object(reference, "correct", lambda program, rules, checks: program):
            result = reference.score_cases([case], refs, gateway)
        self.assertEqual(result["correct_final_outputs"], 0)
        self.assertEqual(result["exact_repairs"], 0)
        self.assertEqual(result["reference_rule_mismatches"], 1)

    def test_changes_after_qualification_are_rejected_before_scoring(self):
        cases, refs = fixtures.toy_roster()
        with TemporaryDirectory() as td:
            root = Path(td)
            private = root / "private"
            private.mkdir(mode=0o700)
            salt = "0123456789abcdef" * 4
            packet = dict(schema_version=1, commitment_salt=salt, cases=cases)
            expected = dict(schema_version=1, references=list(refs.values()))
            files = {private / "cases.json": reference.audit.canonical(packet),
                     private / "references.json": reference.audit.canonical(expected),
                     root / "gateway.py": (ROOT / "experiments/feedback-pilot-v1/gateway.py").read_bytes()}
            manifest_path = root / "manifest.json"
            gateway_path = root / "gateway.py"
            manifest = dict(study_id="public-developer-fixture",
                            contracts_sha256=sha256(files[gateway_path]).hexdigest(),
                            private_commitments=dict(
                                cases_sha256=sha256(files[private / "cases.json"]).hexdigest(),
                                references_sha256=sha256(files[private / "references.json"]).hexdigest(),
                                case_commitments=[dict(id=case["id"], sha256=sha256(
                                    bytes.fromhex(salt) + reference.audit.canonical(case)).hexdigest())
                                                  for case in cases]))
            files[manifest_path] = reference.audit.canonical(manifest)
            for path, content in files.items():
                path.write_bytes(content)
                path.chmod(0o600)
            real_audit = reference.audit.audit_files
            with patch.object(reference.audit, "audit_cases", wraps=reference.audit.audit_cases) as calls:
                result = reference.evaluate_files(private, manifest_path, gateway_path)
                self.assertEqual(result["counts"]["correct_final_programs"], 20)
                self.assertEqual(calls.call_count, 1)
            for changed in files:
                def qualify_then_change(*args):
                    receipt = real_audit(*args)
                    changed.write_bytes(files[changed] + b" ")
                    return receipt
                with self.subTest(file=changed.name), \
                        patch.object(reference.audit, "audit_files", qualify_then_change), \
                        patch.object(reference, "score_cases", side_effect=AssertionError("must not score")):
                    with self.assertRaisesRegex(ValueError, "snapshot_commitment_changed"):
                        reference.evaluate_files(private, manifest_path, gateway_path)
                changed.write_bytes(files[changed])
