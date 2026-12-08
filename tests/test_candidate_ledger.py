"""Public independent-input accounting checks; no registered corpus is opened."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from studies.dated_discrepancy import finance
from studies.ledger_review.checker import digest, review
from studies.ledger_review.demonstrate import examples

ROOT = Path(__file__).resolve().parents[1]


class CandidateLedgerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.contract, cls.ledgers = examples()

    def test_clean_independently_computed_ledger_and_unordered_rows(self):
        rows = self.ledgers["clean"]
        result = review(self.contract, list(reversed(rows)))
        self.assertEqual(result["verdict"], "passed")
        self.assertIsNone(result["first_discrepancy"])
        self.assertEqual(result["financial_conclusion"]["status"], "reconciled")
        self.assertEqual(result["financial_conclusion"]["leaders"], {"sharpe": "passive", "wealth": "passive"})
        self.assertEqual(result["coverage"]["expected_rows"], 28)
        self.assertFalse(result["ranking_impact"]["wealth"]["changed"])

    def test_new_user_contract_is_computed_not_looked_up_from_fixtures(self):
        contract = dict(deepcopy(self.contract), initial_cash=23456, fee_bps=37,
                        slippage_bps=9, lookback=2, passive_weight=.27,
                        comparison="lt", fee_basis="quote")
        rows = finance.simulate(finance.clean_program(contract), contract)
        self.assertEqual(review(contract, rows)["verdict"], "passed")
        rows[7]["cash"] += 150
        result = review(contract, rows)
        self.assertEqual(result["first_discrepancy"]["date"], rows[7]["date"])
        self.assertEqual(result["first_discrepancy"]["field"], "cash")

    def test_three_negative_mechanisms_and_material_error_preserving_timing_and_rank(self):
        for name, field in (("omitted_sale_fee", "fee"), ("lookahead_signal", "signal_date"),
                            ("material_valuation_same_ranking", "equity")):
            with self.subTest(name=name):
                result = review(self.contract, self.ledgers[name])
                self.assertEqual(result["verdict"], "failed")
                self.assertEqual(result["first_discrepancy"]["field"], field)
        material = self.ledgers["material_valuation_same_ranking"]
        for original, altered in zip(self.ledgers["clean"], material, strict=True):
            for field in ("signal_date", "information_time", "decision_time", "execution_time", "daily_return"):
                self.assertEqual(original[field], altered[field])
        result = review(self.contract, material)
        self.assertEqual(result["first_discrepancy"]["observed"] - result["first_discrepancy"]["correct"], 1000)
        self.assertTrue(all(value["changed"] is False for value in result["ranking_impact"].values()))
        self.assertEqual(result["financial_conclusion"]["status"], "abstained")
        self.assertIsNone(result["financial_conclusion"]["leaders"])

    def test_missing_duplicate_extra_and_misaligned_dates_fail_coverage_at_actual_date(self):
        rows = self.ledgers["clean"]
        missing = deepcopy(rows)
        missing.pop(5)
        result = review(self.contract, missing)
        self.assertEqual(result["first_discrepancy"]["date"], rows[5]["date"])
        self.assertEqual(result["first_discrepancy"]["field"], "coverage")
        self.assertIsNone(result["ranking_impact"]["wealth"]["changed"])
        self.assertIsNone(result["financial_conclusion"]["leaders"])
        for candidate in (rows+[deepcopy(rows[5])], rows+[dict(rows[0], date="2024-12-31")],
                          [dict(rows[0], date="2025-01-06"), *rows[1:]]):
            with self.subTest(candidate=candidate[0]["date"]):
                result = review(self.contract, candidate)
                self.assertEqual(result["verdict"], "failed")
                self.assertFalse(result["coverage"]["valid"])

    def test_invalid_top_level_book_abstains_and_retains_original_input_identity(self):
        result = review(self.contract, {"unexpected": "object instead of rows"})
        self.assertEqual(result["financial_conclusion"]["status"], "abstained")
        self.assertIsNone(result["coverage"]["supplied_rows"])
        self.assertEqual(result["inputs"]["ledger_sha256"], digest({"unexpected": "object instead of rows"}))

    def test_missing_field_and_wrong_type_cannot_pass(self):
        for field in ("fill", "equity", "information_time"):
            candidate = deepcopy(self.ledgers["clean"])
            del candidate[0][field]
            result = review(self.contract, candidate)
            self.assertFalse(result["first_discrepancy"]["observed_present"])
        candidate = deepcopy(self.ledgers["clean"])
        candidate[0]["target"] = True
        self.assertEqual(review(self.contract, candidate)["verdict"], "failed")

    def test_fixed_numeric_thresholds_and_unsupported_contract_assumptions(self):
        candidate = deepcopy(self.ledgers["clean"])
        candidate[0]["equity"] += 1e-8
        self.assertEqual(review(self.contract, candidate)["verdict"], "passed")
        candidate[0]["equity"] += 1e-4
        result = review(self.contract, candidate)
        self.assertEqual(result["verdict"], "failed")
        self.assertEqual(result["acceptance"]["absolute_tolerance"], 1e-7)
        with self.assertRaises(ValueError):
            review(dict(self.contract, cash_interest=.1), candidate)
        dividends = deepcopy(self.contract)
        dividends["bars"][0]["dividend"] = 10
        with self.assertRaises(ValueError):
            review(dividends, candidate)

    def test_frozen_public_examples_reproduce_to_a_new_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run([sys.executable, str(ROOT/"scripts/reproduce_ledger_review.py"),
                                     "--output", str(Path(tmp)/"fresh")], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr+result.stdout)
            self.assertEqual(json.loads(result.stdout)["artifacts"], 10)

    def test_cli_accepts_arbitrary_supplied_files_hashes_inputs_and_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cpath, lpath, output = root/"custom-inputs.json", root/"independent-book.json", root/"receipt.json"
            cpath.write_text(json.dumps(self.contract))
            # An independently supplied, reordered ledger with no fixture name.
            lpath.write_text(json.dumps(list(reversed(self.ledgers["clean"]))))
            args = [sys.executable, str(ROOT/"scripts/check_candidate_ledger.py"), "--contract", str(cpath), "--ledger", str(lpath), "--output", str(output)]
            first = subprocess.run(args, capture_output=True, text=True)
            self.assertEqual(first.returncode, 0, first.stderr)
            receipt = json.loads(output.read_text())
            self.assertEqual(len(receipt["source_files"]["ledger_sha256"]), 64)
            self.assertEqual(subprocess.run(args, capture_output=True).returncode, 2)
            lpath.write_text(json.dumps(self.ledgers["lookahead_signal"]))
            self.assertEqual(subprocess.run(args[:-2], capture_output=True).returncode, 1)
            lpath.write_text('[{"date":"2025-01-01","date":"2025-01-02"}]')
            self.assertEqual(subprocess.run(args[:-2], capture_output=True).returncode, 2)
            lpath.write_text('[NaN]')
            self.assertEqual(subprocess.run(args[:-2], capture_output=True).returncode, 2)


if __name__ == "__main__":
    unittest.main()
