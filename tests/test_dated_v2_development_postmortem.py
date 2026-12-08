"""Public arithmetic replay and independently authored grading checks, no custody."""

from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from analyses import dated_v2_development as audit
from studies.dated_discrepancy import finance
from studies.dated_discrepancy.rehearsal import demonstration

REPORT = (
    Path(__file__).resolve().parents[1] / "reports/dated-discrepancy-v2-development"
)


class PostmortemTests(unittest.TestCase):
    def test_arm_swap_and_unverified_reporting_input_are_rejected(self):
        evidence = audit.load(REPORT / "evidence.json")
        evidence["rows"][0]["arm"] = "dated"
        with self.assertRaisesRegex(ValueError, "Arm binding"):
            audit.public_replay(evidence)
        reporting = audit.load(REPORT / "completed-reporting-input.json")
        reporting["rows"][0]["paths_passed"][2] = False
        with self.assertRaisesRegex(ValueError, "Four verified paths"):
            audit.check_reporting_input(reporting)

    def test_public_receipt_reproduces_every_field(self):
        self.assertEqual(
            audit.public_replay(audit.load(REPORT / "evidence.json")),
            audit.load(REPORT / "receipt.json"),
        )

    def test_numerical_reporting_input_reproduces_exact_check(self):
        actual = audit.check_reporting_input(
            audit.load(REPORT / "completed-reporting-input.json")
        )
        self.assertEqual(actual, audit.load(REPORT / "mechanical-reporting-check.json"))
        self.assertEqual(
            (
                actual["submitted_joint_correct"],
                actual["mechanical_joint_correct"],
                actual["claim_errors_avoided"],
            ),
            (1, 2, 1),
        )
        source = audit.load(REPORT / "completed-reporting-input.json")
        self.assertEqual(
            source["source_sha256"],
            audit.load(REPORT / "evidence.json")["source_sha256"],
        )
        for row in source["rows"]:
            self.assertEqual(row["paths_passed"], [True] * 4)
            self.assertEqual(
                sum(row["cost_categories"][k] * v for k, v in audit.RATES.items()),
                row["settled_nanousd"],
            )

    def test_independent_raw_cache_accounting(self):
        body = {
            "usage": dict(
                input_tokens=100,
                output_tokens=40,
                total_tokens=140,
                input_tokens_details={
                    "cached_tokens": 10,
                    "cache_write_tokens": 50,
                    "cache_write_tokens_details": {
                        "ttl_30m_tokens": 20,
                        "ttl_12h_tokens": 30,
                    },
                },
            )
        }
        values, charge = audit.raw_usage(body)
        self.assertEqual(values["ordinary_input_tokens"], 40)
        self.assertEqual(charge, 40 * 100 + 10 * 10 + 20 * 125 + 30 * 250 + 40 * 500)
        body["usage"]["input_tokens_details"]["cache_write_tokens"] += 1
        with self.assertRaises(ValueError):
            audit.raw_usage(body)

    def test_all_twelve_slots_and_no_causal_claim(self):
        result = audit.public_replay(audit.load(REPORT / "evidence.json"))
        self.assertEqual(
            (
                result["assigned_slots"],
                result["generations"],
                result["confirmed_unsent"],
                result["unrun"],
            ),
            (12, 2, 1, 9),
        )
        self.assertIsNone(result["paired_causal_estimate"])
        self.assertIsNone(result["interval"])
        self.assertEqual(result["cumulative_exposure_nanousd"], 1847929475)
        self.assertEqual(result["cumulative_held_nanousd"], 20669950)
        for arm in audit.ARMS:
            self.assertEqual(result["full_assigned_model_arms"][arm]["repairs"], 1)
            self.assertEqual(
                result["full_assigned_model_arms"][arm]["defective_assigned"], 5
            )
            self.assertEqual(
                result["observed_deliveries_model_arms"][arm]["delivered"], 1
            )
            for baseline in result["no_call_baselines"].values():
                self.assertEqual(baseline["matched_observed"][arm]["assigned"], 1)
                self.assertEqual(baseline["full_assigned"][arm]["assigned"], 6)
                self.assertEqual(baseline["full_assigned"][arm]["repairs"], 0)

    def test_cost_denominator_and_historical_tampering_rejected(self):
        for edit in ("cost", "slots", "baseline", "historical", "rates"):
            data = deepcopy(audit.load(REPORT / "evidence.json"))
            if edit == "cost":
                data["rows"][0]["usage"]["output_tokens"] += 1
            if edit == "slots":
                data["rows"].pop()
            if edit == "baseline":
                data["no_call_baseline_rows"]["always_passive"].pop()
            if edit == "historical":
                data["historical"]["held_nanousd"] += 1
            if edit == "rates":
                data["rates_nanousd_per_token"]["output_tokens"] += 1
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                audit.public_replay(data)

    def test_separate_claims_and_ledger_credit_on_public_fixtures(self):
        case = demonstration()[
            1
        ]  # Synthetic published slippage defect; not a private case.
        case["withheld_paths"] = [deepcopy(case["withheld_paths"][0]) for _ in range(3)]
        truth = finance.independent_winners(finance.independent(case["public_path"]))
        correct = dict(
            action="replace",
            program=finance.clean_program(case["public_path"]),
            conclusions=truth,
        )
        row = audit.outcome(case, correct)
        self.assertTrue(row["repair"])
        self.assertTrue(row["joint_correct"])
        self.assertEqual(row["final_paths_passed"], [True, True, True, True])

    def test_real_contract_requires_four_paths(self):
        case = demonstration()[1]
        with self.assertRaisesRegex(ValueError, "one public plus three"):
            audit.outcome(case, None)

    def test_sanitized_evidence_has_no_raw_prompts_paths_answers_or_project(self):
        text = (REPORT / "evidence.json").read_text()
        for secret in (
            '"bars"',
            '"public_path"',
            '"withheld_paths"',
            '"request"',
            '"response"',
            '"answer"',
            '"program"',
            '"project_id"',
            '"seed"',
            '"family"',
        ):
            self.assertNotIn(secret, text)


if __name__ == "__main__":
    unittest.main()
