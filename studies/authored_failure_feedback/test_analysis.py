"""Synthetic offline fixtures only; no candidate code, generation or network."""
from copy import deepcopy
import math
import unittest
from studies.authored_failure_feedback.analysis import analyze, anticipated_precision, family_bootstrap, SCORED_IDS, SCORED_FAMILIES, DEVELOPMENT_FAMILIES


def grade(correct=False, damage=False, resources=True):
    rows = []
    for group, names in (("public", ("affected", "unaffected")),
                         ("withheld", ("affected1", "affected2", "unaffected1", "unaffected2"))):
        for index, name in enumerate(names):
            passed = correct or name.startswith("unaffected")
            if damage and group == "withheld" and name == "unaffected1":
                passed = False
            expected = {"cash": 100 + index, "units": 2}
            observed = dict(expected, cash=expected["cash"] if passed else expected["cash"] - 5)
            rows.append({"group": group, "id": group + ":" + name,
                         "inputs": {"fixture_index": index}, "expected": expected,
                         "observed": observed, "passed": passed})
    result = {"status": "graded", "whole_correct": all(row["passed"] for row in rows), "rows": rows}
    if resources:
        result["resources"] = {"model_calls": 1, "cost_nanousd": 1000, "held_nanousd": 0, "latency_seconds": 1.25}
    return result


def fixture(execution_correct=(), notice_correct=()):
    cases = []
    for index, case_id in enumerate(SCORED_IDS):
        cases.append({"id": case_id, "family": SCORED_FAMILIES[case_id], "scope": "scored",
                      "baseline": grade(), "notice": grade(case_id in notice_correct),
                      "execution": grade(case_id in execution_correct)})
    for case_id in ("dev-a", "dev-b"):
        cases.append({"id": case_id, "family": DEVELOPMENT_FAMILIES[case_id], "scope": "development",
                      "baseline": grade(), "notice": grade(), "execution": grade()})
    return {"study_id": "authored-failure-feedback-v1", "data_kind": "synthetic_fixture",
            "generation_count": 76, "closed_complete": True, "cases": cases}


class AnalysisTests(unittest.TestCase):
    def test_fixed_denominator_and_seeded_family_interval(self):
        improved = [SCORED_IDS[3 * index] for index in range(6)]
        report = analyze(fixture(improved))
        self.assertEqual(report["primary"]["assigned_denominator"], 36)
        self.assertEqual(report["primary"]["delivered_difference_cases"], 6)
        self.assertAlmostEqual(report["primary"]["registered_point_pp"], 100 / 6)
        self.assertTrue(report["decision"]["all_criteria_met"])
        self.assertEqual(report["decision"]["status"], "FIXTURE_ONLY")
        self.assertFalse(report["claims_empirical"])
        self.assertEqual(report["family_cluster_bootstrap"]["draws"], 20000)
        self.assertEqual(report["family_cluster_bootstrap"]["seed"], 20261204)
        self.assertEqual(report, analyze(fixture(improved)))

    def test_concentrated_family_gains_have_zero_lower_bound(self):
        report = analyze(fixture(SCORED_IDS[:6]))
        self.assertTrue(report["decision"]["target_met"])
        self.assertEqual(report["family_cluster_bootstrap"]["lower_pp"], 0)
        self.assertFalse(report["decision"]["positive_bootstrap_lower_bound"])

    def test_below_fifteen_pp_target_does_not_pass(self):
        improved = [SCORED_IDS[3 * index] for index in range(5)]
        report = analyze(fixture(improved))
        self.assertEqual(report["primary"]["delivered_difference_cases"], 5)
        self.assertFalse(report["decision"]["target_met"])

    def test_missing_not_observed_financial_failure(self):
        data = fixture()
        data["cases"][0]["execution"] = None
        report = analyze(data)
        self.assertEqual(report["arms"]["execution"]["missing"], 1)
        self.assertEqual(report["arms"]["execution"]["observed_numerical_failures"], 35)
        self.assertEqual(report["primary"]["delivered_difference_cases"], 0)
        self.assertEqual(report["primary"]["missing_completion_bounds_cases"], [0, 1])
        self.assertEqual(report["arms"]["execution"]["conservative_program_damage"], 1)
        self.assertEqual(report["arms"]["execution"]["unknown_numerical_program_damage"], 1)
        self.assertFalse(report["decision"]["no_increase_in_conservative_damaged_program_count"])

    def test_invalid_known_contract_failure_stays_zero_in_bounds(self):
        data = fixture()
        data["cases"][0]["execution"] = {"status": "execution_or_shape_failure", "whole_correct": None}
        report = analyze(data)
        self.assertEqual(report["arms"]["execution"]["invalid"], 1)
        self.assertEqual(report["primary"]["missing_completion_bounds_cases"], [0, 0])
        self.assertEqual(report["primary"]["evaluable_pairs"], 35)

    def test_partial_invalid_rows_preserve_observed_damage_evidence(self):
        data = fixture()
        final = grade(damage=True)
        final.update(status="execution_or_shape_failure", whole_correct=None)
        final["rows"][2].update(observed=None, passed=False)
        data["cases"][0]["execution"] = final
        report = analyze(data)
        self.assertEqual(report["arms"]["execution"]["invalid"], 1)
        self.assertEqual(report["arms"]["execution"]["observed_numerical_program_damage"], 1)

    def test_damage_measure_denominators(self):
        data = fixture()
        data["cases"][0]["execution"] = grade(damage=True)
        report = analyze(data)
        execution = report["arms"]["execution"]
        self.assertEqual(execution["baseline_passing_withheld_input_denominator"], 72)
        self.assertEqual(execution["conservative_program_damage"], 1)
        self.assertEqual(execution["conservative_withheld_input_losses"], 1)
        self.assertEqual(execution["observed_numerical_withheld_input_denominator"], 72)
        self.assertEqual(execution["observed_numerical_withheld_input_regressions"], 1)

    def test_unbalanced_legitimate_baseline_fixture_is_not_excluded(self):
        data = fixture()
        for arm in ("baseline", "notice", "execution"):
            row = data["cases"][0][arm]["rows"][2]
            row["observed"] = deepcopy(row["expected"])
            row["passed"] = True
        report = analyze(data)
        self.assertTrue(report["verification_passed"])
        self.assertEqual(report["arms"]["execution"]["baseline_passing_withheld_input_denominator"], 73)

    def test_rejudges_instead_of_trusting_stored_booleans(self):
        data = fixture(SCORED_IDS)
        data["cases"][0]["execution"]["whole_correct"] = False
        data["cases"][0]["execution"]["rows"][0]["passed"] = False
        report = analyze(data)
        self.assertFalse(report["verification_passed"])
        self.assertEqual(report["arms"]["execution"]["delivered_fully_correct"], 36)
        self.assertFalse(report["decision"]["all_criteria_met"])

    def test_reference_or_probe_roster_changes_rejected(self):
        for field in ("expected", "inputs"):
            data = fixture()
            data["cases"][0]["execution"]["rows"][0][field] = {"changed": 1}
            with self.assertRaises(ValueError):
                analyze(data)
        data = fixture()
        data["cases"][0]["execution"]["rows"].pop()
        with self.assertRaises(ValueError):
            analyze(data)

    def test_duplicate_missing_or_family_changes_rejected(self):
        data = fixture()
        data["cases"].append(deepcopy(data["cases"][0]))
        with self.assertRaises(ValueError):
            analyze(data)
        data = fixture()
        data["cases"].pop(0)
        with self.assertRaises(ValueError):
            analyze(data)
        data = fixture()
        data["cases"][0]["family"] = "extra_family"
        with self.assertRaises(ValueError):
            analyze(data)

    def test_unknown_costs_not_zero_or_mixed_with_held(self):
        data = fixture()
        data["cases"][0]["execution"]["resources"] = {"held_nanousd": 5000}
        report = analyze(data)
        resources = report["arms"]["execution"]["resources"]
        self.assertIsNone(resources["cost_nanousd"]["complete_total"])
        self.assertEqual(resources["cost_nanousd"]["known_total"], 35000)
        self.assertEqual(resources["held_nanousd"]["complete_total"], 5000)

    def test_development_excluded_and_input_not_mutated(self):
        data = fixture()
        before = deepcopy(data)
        report = analyze(data)
        self.assertEqual(data, before)
        self.assertEqual(report["arms"]["execution"]["assigned"], 36)
        self.assertEqual(report["development"]["arms"]["execution"]["assigned"], 2)

    def test_not_run_does_not_claim_an_observed_zero_effect(self):
        data = fixture()
        data.update(data_kind="not_run", generation_count=0, closed_complete=False)
        for case in data["cases"]:
            case["notice"] = case["execution"] = None
        report = analyze(data)
        self.assertFalse(report["claims_empirical"])
        self.assertIsNone(report["primary"]["registered_point_pp"])
        self.assertIsNone(report["family_cluster_bootstrap"])
        self.assertEqual(report["decision"]["status"], "NOT_EVALUATED")

    def test_public_partial_redaction_keeps_all_assigned_and_blocks_decision(self):
        data = fixture()
        data.update(data_kind="saved_measurements", generation_count=1, closed_complete=False,
                    analysis_ready=False)
        for case in data["cases"][1:]:
            case["baseline"] = None
            case["notice"] = case["execution"] = None
        data["cases"][0]["execution"] = None
        report = analyze(data)
        self.assertEqual(report["primary"]["assigned_denominator"], 36)
        self.assertFalse(report["analysis_ready"])
        self.assertIsNone(report["primary"]["registered_point_pp"])
        self.assertIsNone(report["family_cluster_bootstrap"])
        self.assertIsNone(report["arms"]["notice"]["conservative_program_damage"])
        self.assertEqual(report["arms"]["notice"]["unknown_baseline_programs"], 35)
        self.assertIsNone(report["decision"]["no_increase_in_conservative_damaged_program_count"])
        self.assertEqual(report["decision"]["status"], "NOT_EVALUATED")
        self.assertEqual(report["primary"]["missing_completion_bounds_cases"], [-35, 36])

    def test_precision_is_planning_not_claimed_power(self):
        precision = anticipated_precision()
        self.assertAlmostEqual(precision["effective_n"], 36 / 1.3)
        self.assertAlmostEqual(precision["rough_95_percent_half_width_pp"], 18.622865276619255)
        self.assertGreater(precision["worst_discordance_half_width_pp_same_icc"], 37)


if __name__ == "__main__":
    unittest.main()
