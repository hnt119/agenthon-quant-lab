"""Public developer fixtures for the independent pilot-reference qualification.

These small examples are authored for tests. They contain no steward case,
private reference, evaluation key, random seed or model response.
"""
from copy import deepcopy
from fractions import Fraction
import importlib.util
import json
from hashlib import sha256
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("feedback_reference_audit", ROOT / "scripts/verify_feedback_references.py")
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)

EXAMPLES = {
    "bps_fee": ({"cash":"1000", "notional":"100", "fee_bps":"50"}, {"fee":"0.5", "cash":"899.5"}),
    "sale_sign": ({"cash":"10", "held":"4", "qty":"2", "quote":"100", "fee":"1"},
                  {"cash":"209", "holdings":"2"}),
    "buy_slip": ({"cash":"1000", "qty":"2", "quote":"100", "slip":"1", "fee":"2"},
                 {"fill":"101", "cash":"796"}),
    "sell_slip": ({"cash":"10", "qty":"2", "quote":"100", "slip":"1", "fee":"2"},
                  {"fill":"99", "cash":"206"}),
    "minimum_fee": ({"cash":"1000", "notional":"100", "rate":"0.001", "min_fee":"2"},
                    {"fee":"2", "cash":"898"}),
    "tier_fee": ({"cash":"1000", "notional":"200", "threshold":"100", "rate_low":"0.01", "rate_high":"0.005"},
                 {"fee":"1.5", "cash":"798.5"}),
    "split_basis": ({"shares":"2", "total_basis":"100", "new":"2", "old":"1"},
                    {"shares":"4", "unit_basis":"25"}),
    "dividend_preex": ({"held_before":"10", "ex_trade_qty":"-4", "per_share":"0.5"},
                       {"receivable":"5", "holdings":"6"}),
    "reserved_cash": ({"cash":"100", "reserve":"40", "expense":"10"},
                      {"spendable":"50", "cash_after_expense":"90"}),
    "fx_quote": ({"cash_usd":"1000", "eur_qty":"100", "usd_per_eur":"1.25", "fee_usd":"2"},
                 {"cost_usd":"127", "cash_usd":"873"}),
}


DECLARATIONS = {
    "bps_fee": ("bps", "percent", {"fee":"50", "cash":"850"}),
    "sale_sign": ("credit", "debit", {"cash":"-191", "holdings":"2"}),
    "buy_slip": ("adverse", "favorable", {"fill":"99", "cash":"800"}),
    "sell_slip": ("adverse", "favorable", {"fill":"101", "cash":"210"}),
    "minimum_fee": ("maximum", "minimum", {"fee":"0.1", "cash":"899.9"}),
    "tier_fee": ("marginal", "all_upper", {"fee":"1", "cash":"799"}),
    "split_basis": ("new_per_old", "old_per_new", {"shares":"1", "unit_basis":"100"}),
    "dividend_preex": ("before", "after", {"receivable":"3", "holdings":"6"}),
    "reserved_cash": ("exclude_reserve", "spend_reserve", {"spendable":"90", "cash_after_expense":"90"}),
    "fx_quote": ("multiply", "divide", {"cost_usd":"82", "cash_usd":"918"}),
}


def toy_interpreter(program, inputs):
    """Hand-written table of developer examples, independent of the audit code."""
    expected_inputs, expected = EXAMPLES[program["operation"]]
    correct, damaged, altered_output = DECLARATIONS[program["operation"]]
    assert inputs == expected_inputs and program["rule"] in (correct, damaged)
    return (expected if program["rule"] == correct else altered_output).copy()


def toy_view(case):
    return {"inputs":case["inputs"], "program":case["program"]}


def toy_roster():
    cases, references = [], {}
    for family, (inputs, expected) in EXAMPLES.items():
        for correct in (True, False):
            key = "developer-" + family + "-" + str(correct)
            classification = "clean" if correct else "defective"
            cases.append(dict(id=key, family=family, inputs=inputs.copy(), classification=classification,
                              program={"operation":family, "rule":DECLARATIONS[family][0 if correct else 1]}))
            references[key] = dict(id=key, expected_output=expected.copy(),
                                   expected_program={"operation":family, "rule":DECLARATIONS[family][0]},
                                   classification=classification, root_cause="clean" if correct else family)
    return cases, references


class FeedbackReferenceAuditTests(TestCase):
    def test_all_ten_contracts_have_independent_hand_checked_outputs(self):
        for operation, (inputs, expected) in EXAMPLES.items():
            with self.subTest(operation=operation):
                self.assertEqual(audit.reference(operation, inputs), expected)
        for operation, (good, bad, bad_output) in DECLARATIONS.items():
            self.assertEqual(audit.declared_output({"operation":operation,"rule":good},EXAMPLES[operation][0]),
                             EXAMPLES[operation][1])
            self.assertEqual(audit.declared_output({"operation":operation,"rule":bad},EXAMPLES[operation][0]),
                             bad_output)
        # Check both commission branches and a reverse split.
        self.assertEqual(audit.reference("minimum_fee", dict(cash="1000",notional="100",rate="0.05",min_fee="2")),
                         dict(fee="5",cash="895"))
        self.assertEqual(audit.reference("tier_fee", dict(cash="1000",notional="50",threshold="100",rate_low="0.01",rate_high="0.005")),
                         dict(fee="0.5",cash="949.5"))
        self.assertEqual(audit.reference("split_basis", dict(shares="4",total_basis="100",new="1",old="2")),
                         dict(shares="2",unit_basis="50"))

    def test_matched_counts_and_hidden_field_perturbations(self):
        cases, references = toy_roster()
        before = deepcopy((cases, references))
        receipt = audit.audit_cases(cases, references, execute=toy_interpreter, model_view=toy_view)
        self.assertEqual((receipt["cases"],receipt["families"],receipt["initial_correct"],receipt["initial_defective"]),
                         (20,10,10,10))
        self.assertEqual(receipt["hidden_field_perturbations"],20)
        self.assertEqual(receipt["human_adjudication"],"not_performed")
        self.assertEqual((cases,references),before)
        self.assertNotIn("developer-",str(receipt))
        self.assertNotIn("expected_output",str(receipt))

    def test_corrupt_references_status_and_expected_program_are_rejected(self):
        for field, value, code in (("expected_output", {"wrong":"1"}, "reference_differs"),
                                   ("classification", "defective", "label_differs"),
                                   ("root_cause", "unknown", "root_label_differs"),
                                   ("expected_program", {"operation":"bps_fee", "rule":"percent"}, "expected_program_differs")):
            cases, references = toy_roster()
            references[cases[0]["id"]][field] = value
            with self.subTest(field=field), self.assertRaisesRegex(ValueError,code):
                audit.audit_cases(cases,references,execute=toy_interpreter,model_view=toy_view)

    def test_private_metadata_in_a_model_view_is_detected(self):
        cases, references = toy_roster()
        for field in ("id","family","classification","expected_output","expected_program","generation_seed"):
            def leaky(row):
                return {**toy_view(row), "leak":row.get(field)}
            with self.subTest(field=field), self.assertRaisesRegex(ValueError,"hidden_fields_influence_model_view"):
                audit.audit_cases(cases,references,execute=toy_interpreter,model_view=leaky)

    def test_duplicate_ids_and_unmatched_controls_fail(self):
        cases, references = toy_roster()
        cases[1]["id"] = cases[0]["id"]
        with self.assertRaisesRegex(ValueError,"roster_keys"):
            audit.audit_cases(cases,references,execute=toy_interpreter,model_view=toy_view)
        cases, references = toy_roster()
        cases[1]["program"]["rule"] = DECLARATIONS["bps_fee"][0]
        references[cases[1]["id"]]["classification"] = cases[1]["classification"] = "clean"
        references[cases[1]["id"]]["root_cause"] = "clean"
        with self.assertRaisesRegex(ValueError,"unmatched_controls"):
            audit.audit_cases(cases,references,execute=toy_interpreter,model_view=toy_view)

    def test_decimal_boundaries_and_financial_units(self):
        self.assertEqual(audit.finite_text(Fraction(-1,8)),"-0.125")
        self.assertEqual(audit.finite_text(Fraction(1,10000)),"0.0001")
        self.assertEqual(audit.finite_text(Fraction(0)),"0")
        for value in ("NaN","Infinity","1e9",0.5,True,"00"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                audit.amount(value)
        with self.assertRaisesRegex(ValueError,"nonterminating_reference"):
            audit.finite_text(Fraction(1,3))
        self.assertFalse(audit.same_result({"cash":"1.00"},{"cash":"1"}))
        with self.assertRaisesRegex(ValueError,"negative_input"):
            audit.reference("reserved_cash",dict(cash="100",reserve="-5",expense="10"))
        with self.assertRaisesRegex(ValueError,"input_fields"):
            audit.reference("bps_fee",dict(cash="1",notional="1",fee_bps="1",ambiguous="1"))

    def test_private_file_commitments_and_runtime_no_read_boundary(self):
        cases, references = toy_roster()
        with TemporaryDirectory() as td:
            root = Path(td).resolve()
            private = root / "private"
            private.mkdir(mode=0o700)
            salt = "0123456789abcdef"*4  # Public developer fixture, unrelated to steward entropy.
            packet = dict(schema_version=1, commitment_salt=salt, cases=cases)
            refs = dict(schema_version=1, references=list(references.values()))
            for name, value in (("cases.json",packet),("references.json",refs)):
                path = private/name
                path.write_bytes(audit.canonical(value))
                path.chmod(0o600)
            commits = dict(cases_sha256=sha256((private/"cases.json").read_bytes()).hexdigest(),
                           references_sha256=sha256((private/"references.json").read_bytes()).hexdigest(),
                           case_commitments=[dict(id=c["id"],sha256=sha256(bytes.fromhex(salt)+audit.canonical(c)).hexdigest())
                                             for c in cases])
            manifest = root / "manifest.json"
            gateway = ROOT/"experiments/feedback-pilot-v1/gateway.py"
            manifest_data = dict(study_id="public-developer-fixture",private_commitments=commits,
                                 contracts_sha256=sha256(gateway.read_bytes()).hexdigest())
            manifest.write_bytes(audit.canonical(manifest_data))
            receipt = audit.audit_files(private,manifest,gateway)
            self.assertEqual(receipt["status"],"passed")
            self.assertEqual(receipt["human_adjudication"],"not_performed")
            (private/"cases.json").write_bytes(audit.canonical({**packet,"commitment_salt":"f"*64}))
            with self.assertRaisesRegex(ValueError,"file_commitment"):
                audit.audit_files(private,manifest,gateway)
            (private/"cases.json").write_bytes(audit.canonical(packet))
            commits["case_commitments"][0]["sha256"] = "f"*64
            manifest.write_bytes(audit.canonical(manifest_data))
            with self.assertRaisesRegex(ValueError,"case_commitment"):
                audit.audit_files(private,manifest,gateway)
            (private/"references.json").chmod(0o644)
            with self.assertRaisesRegex(ValueError,"private_file_permissions"):
                audit.audit_files(private,manifest,gateway)
            duplicate = root/"duplicate.json"
            duplicate.write_text('{"schema_version":1,"schema_version":2}')
            with self.assertRaisesRegex(ValueError,"duplicate_json_field"):
                audit.read_json(duplicate)
