"""Independent scorer regression tests. No model or external execution."""
from copy import deepcopy
from decimal import Decimal, localcontext
import unittest

from workflow_lab.grading import grade, reference


BUY = dict(cash="1000", holdings="2", qty="3", quote="100", slip="2", fee="5", mark="110")
SELL = dict(cash="50", holdings="5", qty="-2", quote="100", slip="3", fee="4", mark="90")
CLEAN = dict(execution="adverse", charge="once")


def _text(value):
    if value == 0:
        return "0"
    result = format(value, "f")
    return result.rstrip("0").rstrip(".") if "." in result else result


def interpreter(inputs, program):
    """Test-only data interpreter, with no trusted-scorer imports or answers."""
    with localcontext() as ctx:
        ctx.prec = 120
        value = {key: Decimal(item) for key, item in inputs.items()}
        fill = value["quote"]
        if program["execution"] == "adverse":
            fill += value["slip"] if value["qty"] > 0 else -value["slip"]
        gross = value["cash"] - value["qty"] * fill
        multiplier = {"omit": 0, "once": 1, "twice": 2}[program["charge"]]
        cash = gross - multiplier * value["fee"]
        held = value["holdings"] + value["qty"]
        result = dict(fill=fill, gross_cash=gross, cash=cash, holdings=held,
                      equity=cash + held * value["mark"])
        return dict(trace=[dict(stage=key, value=_text(number)) for key, number in result.items()],
                    output={key: _text(result[key]) for key in ("cash", "holdings", "equity")})


class TrustedGradingTests(unittest.TestCase):
    def test_hand_calculated_buy_and_sale(self):
        buy = interpreter(BUY, CLEAN)
        self.assertEqual(reference(BUY), buy)
        self.assertEqual(reference(SELL), interpreter(SELL, CLEAN))
        self.assertEqual(buy["output"], dict(cash="689", holdings="5", equity="1239"))
        self.assertEqual([row["value"] for row in buy["trace"]], ["102", "694", "689", "5", "1239"])
        self.assertEqual(interpreter(SELL, CLEAN)["output"], dict(cash="240", holdings="3", equity="510"))
        for inputs in (BUY, SELL):
            result = grade(CLEAN, inputs, interpreter)
            self.assertTrue(result["whole"])
            self.assertTrue(result["exact_program"])
            self.assertEqual((result["checks_passed"], result["checks_total"]), (72, 72))
            self.assertIsNone(result["first_material_divergence"])

    def test_wrong_fee_completes_but_fails_financial_checks(self):
        result = grade(dict(execution="adverse", charge="omit"), BUY, interpreter)
        self.assertFalse(result["whole"])
        self.assertFalse(result["visible_output_correct"])
        self.assertEqual(result["first_material_divergence"], "cash")
        checks = {row["name"]: row["passed"] for row in result["fixtures"][0]["checks"]}
        self.assertFalse(checks["invariant.cash_flow"])
        self.assertTrue(checks["invariant.quantity"])
        self.assertTrue(checks["invariant.marked_wealth"])

    def test_wrong_slippage_first_diverges_at_fill_for_buy_and_sale(self):
        for inputs in (BUY, SELL):
            result = grade(dict(execution="mid", charge="once"), inputs, interpreter)
            self.assertFalse(result["whole"])
            self.assertEqual(result["first_material_divergence"], "fill")

    def test_zero_frictions_do_not_make_a_defective_program_generalize(self):
        inputs = {**BUY, "fee": "0", "slip": "0"}
        result = grade(dict(execution="mid", charge="omit"), inputs, interpreter)
        self.assertTrue(result["visible_output_correct"])
        self.assertIsNone(result["first_material_divergence"])
        self.assertFalse(result["transfer_correct"])
        self.assertFalse(result["whole"])
        self.assertFalse(result["exact_program"])
        self.assertTrue(result["fixtures"][-1]["whole"])

    def test_each_declared_defect_is_rejected_with_independent_transfers(self):
        for execution in ("adverse", "mid"):
            for charge in ("once", "omit", "twice"):
                with self.subTest(execution=execution, charge=charge):
                    result = grade(dict(execution=execution, charge=charge), BUY, interpreter)
                    self.assertEqual(result["whole"], execution == "adverse" and charge == "once")

    def test_corrupted_final_output_detected_even_when_trace_is_correct(self):
        def corrupted(inputs, program):
            result = interpreter(inputs, program)
            result["output"]["equity"] = _text(Decimal(result["output"]["equity"]) + 1)
            return result
        result = grade(CLEAN, BUY, corrupted)
        self.assertFalse(result["whole"])
        self.assertFalse(result["visible_output_correct"])
        self.assertIsNone(result["first_material_divergence"])
        checks = {row["name"]: row["passed"] for row in result["fixtures"][0]["checks"]}
        self.assertFalse(checks["invariant.marked_wealth"])

    def test_false_trace_and_colluding_final_value_rejected(self):
        def corrupted(inputs, program):
            result = interpreter(inputs, program)
            result["trace"][0]["value"] = "1"
            return result
        result = grade(CLEAN, BUY, corrupted)
        self.assertFalse(result["whole"])
        self.assertTrue(result["visible_output_correct"])
        self.assertEqual(result["first_material_divergence"], "fill")

    def test_malformed_and_noncanonical_output_retain_full_denominator(self):
        mutations = [lambda result: result.update(output={}),
                     lambda result: result.update(trace=result["trace"][::-1]),
                     lambda result: result["output"].update(cash="NaN"),
                     lambda result: result["output"].update(cash="1e9"),
                     lambda result: result["output"].update(cash="689.0"),
                     lambda result: result["output"].update(holdings=5),
                     lambda result: result.update(extra="ignored")]
        for mutate in mutations:
            def malformed(inputs, program):
                result = interpreter(inputs, program)
                mutate(result)
                return result
            scored = grade(CLEAN, BUY, malformed)
            self.assertEqual(scored["checks_total"], 72)
            self.assertFalse(scored["whole"])
            self.assertEqual(scored["first_material_divergence"], "execution_or_schema")
            self.assertTrue(all(row["error"] == "ValueError" for row in scored["fixtures"]))

    def test_invalid_program_never_reaches_executor(self):
        def forbidden(inputs, program):
            self.fail("Invalid declaration was executed")
        for declaration in ({}, {**CLEAN, "code": "untrusted"}, {"execution": "shell", "charge": "once"}, None):
            result = grade(declaration, BUY, forbidden)
            self.assertFalse(result["whole"])
            self.assertEqual(result["checks_total"], 72)
            self.assertEqual(result["checks_passed"], 0)

    def test_execution_failure_is_scored_and_valid_fixture_errors_are_raised(self):
        def failed(inputs, program):
            raise RuntimeError("bounded interpreter failure")
        result = grade(CLEAN, BUY, failed)
        self.assertEqual(result["checks_total"], 72)
        self.assertEqual(result["checks_passed"], 0)
        self.assertEqual(result["fixtures"][0]["error"], "RuntimeError")
        for altered in ({**BUY, "qty": "0"}, {**BUY, "cash": "0"},
                        {**SELL, "holdings": "1"}, {**BUY, "cash": float("inf")},
                        {**SELL, "slip": "101"}, {**BUY, "quote": "0"}):
            with self.assertRaises(ValueError):
                grade(CLEAN, altered, interpreter)

    def test_decimal_exactness_and_argument_isolation(self):
        source = dict(cash="0.10", holdings="0", qty="0.1", quote="0.2", slip="0.01", fee="0.003", mark="0.3")
        before = deepcopy(source)
        result = grade(CLEAN, source, interpreter)
        self.assertTrue(result["whole"])
        self.assertEqual(interpreter(source, CLEAN)["output"], dict(cash="0.076", holdings="0.1", equity="0.106"))
        self.assertEqual(source, before)
        self.assertTrue(all("expected" not in row for row in result["fixtures"]))


if __name__ == "__main__":
    unittest.main()
