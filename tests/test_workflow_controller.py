"""Unit fixtures for typed controller behavior, separate from a frozen roster."""
from copy import deepcopy
import unittest

from workflow_lab.controller import execute, step, diagnose


class ControllerTests(unittest.TestCase):
    def setUp(self):
        self.buy = dict(cash="700", holdings="1", qty="2", quote="43", slip="0.3", fee="1.7", mark="45")
        self.good = dict(execution="adverse", charge="once")

    def test_exact_purchase_trace_and_no_input_mutation(self):
        snapshot = deepcopy(self.buy)
        result = execute(self.buy, self.good)
        self.assertEqual([row["value"] for row in result["trace"]], ["43.3", "613.4", "611.7", "3", "746.7"])
        self.assertEqual(result["output"], dict(cash="611.7", holdings="3", equity="746.7"))
        self.assertEqual(self.buy, snapshot)

    def test_sale_and_cost_cash_conservation(self):
        sale = {**self.buy, "qty": "-0.5"}
        result = execute(sale, self.good)
        self.assertEqual(result["output"], dict(cash="719.65", holdings="0.5", equity="742.15"))
        self.assertEqual(diagnose(sale, result, "intermediate")["diagnosis"], "clean")

    def test_masked_one_edit_and_public_fee_feedback(self):
        bad = dict(execution="adverse", charge="omit")
        masked = step(self.buy, bad, "masked")
        informed = step(self.buy, bad, "verifier")
        self.assertEqual(masked["program"], bad)
        self.assertFalse(masked["actions"][0]["changed"])
        self.assertEqual(informed["program"], self.good)
        self.assertEqual(informed["feedback"]["residual"], "1.7")
        self.assertEqual(len(informed["actions"]), 1)
        self.assertEqual(bad["charge"], "omit")

    def test_missing_slippage_and_double_fee(self):
        for bad in [dict(execution="mid", charge="once"), dict(execution="adverse", charge="twice")]:
            self.assertEqual(step(self.buy, bad, "verifier")["program"], self.good)
        self.assertEqual(step(self.buy, self.good, "verifier")["actions"], [])

    def test_equal_sized_residual_exposes_failure_and_diagnostic_ambiguity(self):
        ambiguous = {**self.buy, "fee": "0.6"}
        omitted_fee = dict(execution="adverse", charge="omit")
        mid = dict(execution="mid", charge="once")
        a, b = execute(ambiguous, omitted_fee), execute(ambiguous, mid)
        self.assertEqual(a["output"], b["output"])
        self.assertEqual(diagnose(ambiguous, a, "final")["diagnosis"], "ambiguous")
        self.assertEqual(diagnose(ambiguous, b, "final")["diagnosis"], "ambiguous")
        self.assertEqual(diagnose(ambiguous, a, "intermediate")["diagnosis"], "cash")
        self.assertEqual(diagnose(ambiguous, b, "intermediate")["diagnosis"], "fill")
        repair = step(ambiguous, omitted_fee, "verifier")
        self.assertEqual(repair["program"], omitted_fee)
        self.assertFalse(repair["actions"][0]["changed"])

    def test_final_diagnosis_cannot_use_trace_values(self):
        defective = execute(self.buy, dict(execution="mid", charge="once"))
        only_output = {"output": defective["output"]}
        expected = diagnose(self.buy, only_output, "final")
        defective["trace"] = "this condition receives no intermediate data"
        self.assertEqual(diagnose(self.buy, defective, "final"), expected)
        with self.assertRaises(ValueError):
            diagnose(self.buy, only_output, "intermediate")

    def test_zero_friction_alias_has_correct_behavior(self):
        zero = {**self.buy, "fee": "0", "slip": "0"}
        alias = dict(execution="mid", charge="omit")
        self.assertEqual(execute(zero, alias), execute(zero, self.good))
        self.assertEqual(step(zero, alias, "verifier")["actions"], [])

    def test_invalid_numbers_contracts_and_source_code_rejected(self):
        for value in ["NaN", "Infinity", "1e2", "0.000000001", "True", 1, "__import__('os')"]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                execute({**self.buy, "quote": value}, self.good)
        for changed in [{"qty": "0"}, {"qty": "-2"}, {"cash": "1"}, {"slip": "43"}, {"mark": "0"}]:
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                execute({**self.buy, **changed}, self.good)
        for bad in [{}, {**self.good, "python": "print(1)"}, {"execution": "shell", "charge": "once"}]:
            with self.assertRaises(ValueError):
                execute(self.buy, bad)

    def test_bad_observation_shape_and_inconsistent_trace_rejected(self):
        original = execute(self.buy, self.good)
        for mutate in [lambda x: x["trace"].pop(), lambda x: x["output"].update(cash="1"),
                       lambda x: x["trace"][0].update(value="NaN")]:
            observed = deepcopy(original)
            mutate(observed)
            with self.assertRaises(ValueError):
                diagnose(self.buy, observed, "intermediate")


if __name__ == "__main__":
    unittest.main()
