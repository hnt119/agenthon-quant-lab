"""Public mocked/synthetic exports exercise the aggregate-only reproduction path."""
from copy import deepcopy
import importlib.util
from pathlib import Path
import unittest

from test_comparison_scoring import fixture, score

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("public_feedback_checker", ROOT / "scripts/check_feedback_exhibit.py")
checker = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(checker)


def synthetic_export(mode="live"):
    cases, refs, records, manifest = fixture(mode)
    return score.analyze(cases,refs,records,manifest,mode=mode), manifest


class ComparisonExhibitTests(unittest.TestCase):
    def test_public_aggregates_reproduce_known_family_effects_and_costs(self):
        report, manifest = synthetic_export()
        result = checker.verify(report,manifest)
        self.assertEqual(result["status"],"passed")
        self.assertEqual(result["models"]["gpt-6-luna"],dict(difference_pp=100,conditional_family_interval_pp=[100,100]))
        self.assertEqual(result["models"]["gpt-6.2-sol"],dict(difference_pp=0,conditional_family_interval_pp=[0,0]))
        self.assertEqual(result["secondary_difference_pp"],-100)
        self.assertEqual(result["secondary_interval_pp"],[-100,-100])
        self.assertEqual(result["settled_nanousd"],120*(100+500+2000+10000))
        self.assertEqual((result["verification_model_calls"],result["verification_paid_usd"]),(0,0))
        self.assertIn("private-input scorer", result["private_verification_scope"])

    def test_mocked_export_retains_zero_actual_spend_and_inference(self):
        report, manifest = synthetic_export("scripted_mock")
        result = checker.verify(report,manifest)
        self.assertEqual(result["settled_nanousd"],0)
        self.assertEqual(result["unused_authorization_nanousd"],20_000_000_000)

    def test_table_family_interval_cost_and_total_corruption_are_rejected(self):
        original, manifest = synthetic_export()
        changes = [
            lambda r:r["comparison_table"][0].update(successful_repairs=1),
            lambda r:r["models"]["gpt-6-luna"]["family_results"][0].update(defect_repair_difference_pp=0),
            lambda r:r["models"]["gpt-6-luna"]["primary"].update(conditional_family_interval_pp=[0,100]),
            lambda r:r["models"]["gpt-6-luna"]["conditions"]["masked"].update(known_input_tokens=500),
            lambda r:r["models"]["gpt-6-luna"]["conditions"]["masked"]["rates"]["exact_repair_on_defects"].update(denominator=10),
            lambda r:r["secondary_model_comparison"].update(difference_pp=0),
            lambda r:r.update(unused_authorization_usd=20),
            lambda r:r.update(actual_model_calls=239),
            lambda r:r["comparison_table"][0].update(mean_known_generation_latency_seconds=1),
        ]
        for index, change in enumerate(changes):
            report = deepcopy(original)
            change(report)
            with self.subTest(mutation=index), self.assertRaises(ValueError):
                checker.verify(report,manifest)

    def test_invalid_and_missing_counts_are_distinct_and_held_cost_reconciles(self):
        cases,refs,records,manifest = fixture("live")
        defect = next(c["id"] for c in cases if c["classification"] == "defective")
        unknown = next(r for r in records if r["case_id"] == defect and r["condition"] == "verifier" and r["model"] == "gpt-6-luna")
        unknown.update(status="unknown",decision=None,usage=None,settled_nanousd=None,latency_seconds=None,billing_tier=None)
        invalid = next(r for r in records if r["model"] == "gpt-6.2-sol")
        invalid.update(status="invalid_response",decision=None)
        report = score.analyze(cases,refs,records,manifest,mode="live")
        result = checker.verify(report,manifest)
        self.assertGreater(result["held_nanousd"],0)
        self.assertEqual(sum(r["invalid_outcomes"] for r in report["comparison_table"]),1)
        self.assertEqual(sum(r["missing_outcomes"] for r in report["comparison_table"]),1)
        report["comparison_table"][0]["missing_outcomes"] = 1
        with self.assertRaises(ValueError):
            checker.verify(report,manifest)

    def test_nonfinite_effects_duplicate_families_and_wrong_manifest_are_rejected(self):
        original, manifest = synthetic_export()
        for bad in (float("nan"),float("inf")):
            report = deepcopy(original)
            report["models"]["gpt-6-luna"]["family_results"][0]["defect_repair_difference_pp"] = bad
            with self.assertRaises(ValueError):checker.verify(report,manifest)
        report = deepcopy(original)
        report["models"]["gpt-6-luna"]["family_results"][1]["family"] = report["models"]["gpt-6-luna"]["family_results"][0]["family"]
        with self.assertRaises(ValueError):checker.verify(report,manifest)
        wrong = deepcopy(manifest)
        wrong["analysis"]["seed"] = 1
        with self.assertRaises(ValueError):checker.verify(original,wrong)
