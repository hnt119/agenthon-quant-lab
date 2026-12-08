"""Scoring tests use hand-checked paths and deliberately distinct delivery errors."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from studies.dated_discrepancy import finance, scoring


def case(identifier="case-a", clean=False, family="fees", scope="development"):
    bars = [dict(date=f"2031-01-{i+1:02d}", open=value, close=value+2)
            for i, value in enumerate((100, 110, 90, 120, 80, 130, 95, 140))]
    path = dict(initial_cash=10000, fee_bps=30, slippage_bps=10,
                lookback=2, passive_weight=.5, rebalance_dates=["2031-01-04", "2031-01-07"],
                evaluation_start="2031-01-04", bars=bars)
    program = finance.clean_program(path)
    if not clean:
        program["fee_sides"] = "buy"
    held = deepcopy(path)
    held["bars"][5]["open"] = 103
    return dict(id=identifier, scope=scope, family=family, starting_program=program,
                public_path=path, withheld_paths=[held])


def answer(record, action="replace", correct=True):
    program = finance.clean_program(record["public_path"]) if correct else record["starting_program"]
    conclusions = finance.independent_winners(finance.independent(record["public_path"]))
    return dict(action=action, program=program if action == "replace" else None,
                conclusions=conclusions)


class DatedScoringTests(TestCase):
    def test_repair_requires_hidden_ledger_and_claims_are_independent(self):
        item = case()
        response = answer(item)
        result = scoring.grade(item, response)
        self.assertTrue(result["verified_repair"])
        self.assertTrue(result["claims"]["joint_correct"])
        response["conclusions"]["sharpe"] = ("active" if response["conclusions"]["sharpe"] != "active" else "passive")
        result = scoring.grade(item, response)
        self.assertTrue(result["verified_repair"])
        self.assertTrue(result["wrong_conclusion_delivered"])
        faulty = scoring.grade(item, answer(item, correct=False))
        self.assertTrue(faulty["right_claims_faulty_ledger"])
        self.assertFalse(faulty["verified_repair"])

    def test_program_credit_survives_missing_claim_and_extra_envelope(self):
        item = case()
        response = answer(item)
        del response["conclusions"]
        response["unrequested"] = "ignored for admissible program grading"
        result = scoring.grade(item, response)
        self.assertTrue(result["verified_repair"])
        self.assertTrue(result["invalid_submission"])
        self.assertEqual(result["kind"], "invalid")
        self.assertIsNone(result["claims"]["joint_correct"])
        report = scoring.score([item], [dict(case_id=item["id"], arm="dated", answer=response)], draws=10)
        self.assertEqual(report["arms"]["dated"]["verified_repairs"], 1)
        self.assertEqual(report["arms"]["dated"]["claims_ungradable"], 1)
        self.assertEqual(report["arms"]["dated"]["invalid"], 1)

    def test_derived_metrics_are_checked_independently(self):
        item = case()
        original_metrics = finance.metrics
        def corrupt(rows):
            result = original_metrics(rows)
            result["active"]["sharpe"] += 1
            return result
        with patch.object(finance, "metrics", side_effect=corrupt):
            result = scoring.grade(item, answer(item))
        self.assertFalse(result["verified_repair"])
        self.assertIn("metrics.sharpe", result["checks"][0]["first_discrepancy"]["field"])

    def test_correct_public_path_cannot_excuse_hidden_damage(self):
        item = case(clean=True)
        # Fees vanish on the public path, hiding this candidate's defect.
        item["public_path"]["fee_bps"] = 0
        response = answer(item)
        response["program"]["fee_sides"] = "buy"
        result = scoring.grade(item, response)
        self.assertTrue(result["checks"][0]["passed"])
        self.assertFalse(result["checks"][1]["passed"])
        self.assertTrue(result["clean_damaged"])

    def test_unchanged_clean_and_defect_have_distinct_outcomes(self):
        good, bad = case(clean=True), case()
        accepted = scoring.grade(good, answer(good, "unchanged"))
        rejected = scoring.grade(bad, answer(bad, "unchanged"))
        self.assertTrue(accepted["program_correct"])
        self.assertFalse(accepted["clean_damaged"])
        self.assertFalse(rejected["program_correct"])
        self.assertFalse(rejected["verified_repair"])

    def test_abstain_missing_invalid_and_damage_denominators(self):
        bad, clean = case(), case("clean", clean=True)
        submissions = [dict(case_id=bad["id"], arm="verdict", answer=answer(bad, "abstain")),
                       dict(case_id=bad["id"], arm="dated", answer={"bad": 1}),
                       dict(case_id=clean["id"], arm="dated", answer=answer(clean, "unchanged"))]
        result = scoring.score([bad, clean], submissions, draws=20)
        self.assertEqual(result["arms"]["verdict"]["defective_assigned"], 1)
        self.assertEqual(result["arms"]["verdict"]["abstentions"], 1)
        self.assertEqual(result["arms"]["verdict"]["clean_undelivered"], 1)
        self.assertEqual(result["arms"]["verdict"]["clean_damaged"], 0)
        self.assertEqual(result["arms"]["dated"]["invalid"], 1)
        self.assertEqual(result["paired"]["counts"]["neither"], 1)
        self.assertTrue(result["development_operational_stop"])
        malformed = answer(bad)
        malformed["action"] = []
        self.assertEqual(scoring.grade(bad, malformed)["kind"], "invalid")

    def test_duplicates_unknown_assignments_and_empty_denominator(self):
        item = case()
        slot = dict(case_id=item["id"], arm="verdict", answer=answer(item))
        with self.assertRaises(ValueError):
            scoring.score([item], [slot, slot], draws=2)
        with self.assertRaises(ValueError):
            scoring.score([item], [dict(slot, arm="unregistered")], draws=2)
        clean = case(clean=True)
        result = scoring.score([clean], [], draws=2)
        self.assertIsNone(result["paired"]["difference_pp"])
        self.assertIsNone(result["paired"]["interval_pp"])
        self.assertIsNone(result["arms"]["verdict"]["verified_repair_rate"])

    def test_primary_ceiling_stops_even_with_wrong_claim(self):
        records = [case(), case("clean", clean=True)]
        submissions = [dict(case_id=item["id"], arm=arm, answer=answer(item))
                       for item in records for arm in scoring.ARMS]
        full = scoring.score(records, submissions, draws=20)
        self.assertTrue(full["development_ceiling"])
        submissions[0]["answer"]["conclusions"]["sharpe"] = "undefined"
        partial = scoring.score(records, submissions, draws=20)
        self.assertFalse(partial["development_ceiling"])
        self.assertTrue(partial["development_primary_ceiling"])

    def test_clustered_bootstrap_retains_paired_family_cases(self):
        rows = []
        # Two equally sized families with opposite effects. Drawing whole
        # families can yield only -100, 0, +100, never split an individual pair.
        for family, difference in (("one", 1), ("two", -1)):
            for index in range(3):
                for arm in scoring.ARMS:
                    repaired = (arm == "dated") == (difference == 1)
                    rows.append(dict(case_id=f"{family}-{index}", arm=arm, family=family,
                                     originally_correct=False, verified_repair=repaired))
        result = scoring._paired(rows, 1000, 20261209)
        self.assertEqual(result["difference_pp"], 0)
        self.assertEqual(result["interval_pp"], [-100, 100])
        self.assertEqual(result["counts"]["dated_only"], 3)
        self.assertEqual(result["counts"]["verdict_only"], 3)
        self.assertEqual(result, scoring._paired(rows, 1000, 20261209))
