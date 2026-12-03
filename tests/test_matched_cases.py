"""Public synthetic qualification of the matched settlement case interpreter."""
from collections import defaultdict
from copy import deepcopy
from decimal import Decimal
from hashlib import sha256
import unittest

from workflow_lab import matched_cases as engine

SEED = sha256(b"PUBLIC DEVELOPMENT FIXTURES ONLY; NEVER USE FOR EVALUATION").digest()


class MatchedSettlementTests(unittest.TestCase):
    def setUp(self):
        self.cases = engine.make_packet(SEED)

    def test_eight_matched_side_families_and_disjoint_private_identifiers(self):
        self.assertEqual(len(self.cases), 24)
        self.assertEqual(len({case["id"] for case in self.cases}), 24)
        other = engine.make_packet(sha256(SEED).digest())
        self.assertFalse({c["id"] for c in self.cases} & {c["id"] for c in other})
        grouped = defaultdict(list)
        for case in self.cases:
            grouped[case["family"]].append(case)
        self.assertEqual(len(grouped), 8)
        for family in grouped.values():
            self.assertEqual(sorted(c["classification"] for c in family), ["clean", "defective", "defective"])
            self.assertEqual(len({str(c["inputs"]) for c in family}), 1)
            self.assertEqual(len({str(c["spec"]) for c in family}), 1)
            defective = [c for c in family if c["classification"] == "defective"]
            a, b = [engine.execute_public(c, "KEEP") for c in defective]
            self.assertNotEqual(Decimal(a["residual"]), 0)
            self.assertEqual(a, b)
            first_bad = []
            for case in defective:
                observed = engine.execute_inputs(case, "KEEP", case["inputs"])
                expected = engine.calculate(engine.contract_program(case["spec"]), case["inputs"])
                first_bad.append(next(s for s in engine.STAGES if observed[s] != expected[s]))
            self.assertEqual(set(first_bad), {"fill_price", "fee"})

    def test_public_view_includes_complete_source_and_hides_labels_and_checks(self):
        for case in self.cases:
            view = engine.public_case(case)
            self.assertEqual(view["program"], case["program"])
            self.assertEqual(set(view), {"spec", "inputs", "program", "allowed_edits", "original_output"})
            self.assertEqual(set(view["original_output"]), {"closing_cash", "closing_units", "closing_wealth"})
            modified = deepcopy(case)
            for key in ("id", "family", "classification", "economic_template", "hidden_inputs"):
                modified[key] = "private metadata mutation"
            self.assertEqual(engine.public_case(modified), view)
            view["program"]["fee"] = "modified outside"
            self.assertNotEqual(view["program"], case["program"])

    def test_every_start_has_a_single_edit_reaching_the_full_contract(self):
        for case in self.cases:
            probes = [case["inputs"], *case["hidden_inputs"]]
            valid = []
            for edit in engine.EDITS:
                if all(engine.execute_inputs(case, edit, inp) == engine.calculate(engine.contract_program(case["spec"]), inp)
                       for inp in probes):
                    valid.append(edit)
            self.assertTrue(valid, case["economic_template"])
            if case["classification"] == "clean":
                self.assertIn("KEEP", valid)
            else:
                self.assertNotIn("KEEP", valid)

    def test_replacement_is_original_based_and_keep_restores_original(self):
        case = self.cases[0]
        original = deepcopy(case)
        fee_zero = next(edit for edit, rule in engine.EDIT_RULES.items() if rule == dict(stage="fee", expression="0"))
        mid_price = next(edit for edit, rule in engine.EDIT_RULES.items() if rule == dict(stage="fill_price", expression="quote"))
        changed = engine.program_for_edit(case, fee_zero)
        self.assertEqual(changed["fee"], "0")
        later = engine.program_for_edit(case, mid_price)
        self.assertEqual(later["fee"], case["program"]["fee"])
        self.assertEqual(engine.program_for_edit(case, "KEEP"), case["program"])
        self.assertEqual(case, original)

    def test_four_external_checkpoints_are_distinct_from_internal_scoring(self):
        self.assertEqual(engine.INSPECTION_STAGES,
            ("executed_unit_price", "executed_quantity", "cash_before_fees", "cash_after_fees"))
        for case in self.cases:
            observed = engine.execute_inputs(case, "KEEP", case["inputs"])
            for stage in engine.INSPECTION_STAGES:
                receipt = engine.inspect_case(case, stage)
                self.assertEqual(set(receipt), {"stage", "expression", "value", "inputs"})
                if stage == "executed_unit_price":
                    self.assertEqual(receipt["value"], observed["fill_price"])
                elif stage == "executed_quantity":
                    self.assertEqual(receipt["value"], case["inputs"]["quantity"])
                elif stage == "cash_after_fees":
                    self.assertEqual(receipt["value"], observed["closing_cash"])
                else:
                    sign = 1 if case["inputs"]["side"] == "BUY" else -1
                    expected = Decimal(case["inputs"]["cash"]) - sign*Decimal(observed["notional"])
                    self.assertEqual(Decimal(receipt["value"]), expected)
            for internal in engine.STAGES:
                with self.assertRaises(ValueError):
                    engine.inspect_case(case, internal)
        grouped = defaultdict(list)
        for case in self.cases:
            if case["classification"] == "defective":
                grouped[case["family"]].append(case)
        for pair in grouped.values():
            self.assertNotEqual(*(engine.inspect_case(c, "executed_unit_price")["value"] for c in pair))

    def test_edit_labels_and_order_carry_no_correctness_index(self):
        expected = sorted(engine.EDIT_RULES, key=lambda edit: sha256(
            (engine.EDIT_RULES[edit]["stage"] + "\0" + engine.EDIT_RULES[edit]["expression"]).encode()).digest())
        self.assertEqual(list(engine.EDIT_RULES), expected)
        for edit, rule in engine.EDIT_RULES.items():
            self.assertEqual(edit, rule["stage"] + "_" + sha256(rule["expression"].encode()).hexdigest()[:8])
        self.assertTrue(all(not edit.endswith("_1") for edit in engine.EDITS))
        self.assertEqual(len(set(engine.EDITS)), len(engine.EDITS))

    def test_additional_checks_vary_direction_costs_and_quantity(self):
        for case in self.cases:
            probes = case["hidden_inputs"]
            self.assertEqual({p["side"] for p in probes}, {"BUY", "SELL"})
            self.assertTrue(all(p["fee_bps"] != p["slippage_bps"] for p in probes))
            self.assertTrue(all(p["quantity"] != case["inputs"]["quantity"] for p in probes))
            self.assertEqual(len({p["quote"] for p in probes}), 4)

    def test_rejects_unqualified_inputs_stages_and_executable_edits(self):
        case = self.cases[0]
        for edit in ("fee:exec", {"fee": "0"}, "unknown", ""):
            with self.assertRaises(ValueError):
                engine.execute_public(case, edit)
        for stage in ("all", "source", "__dict__"):
            with self.assertRaises(ValueError):
                engine.inspect_case(case, stage)
        for changes in ({"quantity": "-1"}, {"quote": "NaN"}, {"side": "SHORT"},
                        {"slippage_bps": "9999"}, {"units": "0", "side": "SELL"}):
            with self.assertRaises(ValueError):
                engine.execute_inputs(case, "KEEP", {**case["inputs"], **changes})
        with self.assertRaises(ValueError):
            engine.make_packet(b"short")


if __name__ == "__main__":
    unittest.main()
