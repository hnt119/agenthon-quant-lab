"""Independently qualify steward-held pilot references without publishing their contents.

The arithmetic uses exact rational numbers and never imports the production
reference calculation. Callers supply the bounded interpreter and model-view
builder. No fixture generation, model dispatch or private value is printed.
"""
import argparse
import importlib.util
from pathlib import Path
from collections import Counter
from copy import deepcopy
from fractions import Fraction
from hashlib import sha256
import json
import re
from unittest.mock import patch

NUMBER = re.compile(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?\Z")
FAMILIES = frozenset(("bps_fee", "sale_sign", "buy_slip", "sell_slip", "minimum_fee",
                      "tier_fee", "split_basis", "dividend_preex", "reserved_cash", "fx_quote"))


def require(ok, code):
    if not ok:
        raise ValueError("reference_audit/" + code)


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def digest(value):
    return sha256(canonical(value)).hexdigest()


def amount(value):
    require(isinstance(value, str) and len(value) <= 48 and NUMBER.fullmatch(value), "decimal_input")
    return Fraction(value)


def finite_text(value):
    """Render an exact terminating rational as the contract's canonical decimal."""
    value = Fraction(value)
    denominator = value.denominator
    twos = fives = 0
    while denominator % 2 == 0:
        denominator //= 2
        twos += 1
    while denominator % 5 == 0:
        denominator //= 5
        fives += 1
    require(denominator == 1, "nonterminating_reference")
    places = max(twos, fives)
    scaled = abs(value.numerator) * 2 ** (places - twos) * 5 ** (places - fives)
    digits = str(scaled).zfill(places + 1)
    if places:
        digits = digits[:-places] + "." + digits[-places:]
        digits = digits.rstrip("0").rstrip(".")
    return ("-" if value < 0 else "") + digits


def reference(operation, inputs):
    """Calculate the written financial contract, independent of any proposed rule."""
    require(operation in FAMILIES and isinstance(inputs, dict), "unsupported_contract")
    v = {key: amount(value) for key, value in inputs.items()}
    require(all(value >= 0 for key, value in v.items() if key != "ex_trade_qty"), "negative_input")
    if "qty" in v:
        require(v["qty"] > 0, "nonpositive_quantity")
    for key in ("quote", "shares", "new", "old", "usd_per_eur"):
        if key in v:
            require(v[key] > 0, "nonpositive_scale")
    if operation == "bps_fee":
        require(set(v) == {"cash", "notional", "fee_bps"}, "input_fields")
        fee = v["notional"] * v["fee_bps"] / 10000
        result = dict(fee=fee, cash=v["cash"] - v["notional"] - fee)
    elif operation == "sale_sign":
        require(set(v) == {"cash", "held", "qty", "quote", "fee"}, "input_fields")
        result = dict(cash=v["cash"] + v["qty"] * v["quote"] - v["fee"],
                      holdings=v["held"] - v["qty"])
    elif operation in ("buy_slip", "sell_slip"):
        require(set(v) == {"cash", "qty", "quote", "slip", "fee"}, "input_fields")
        direction = 1 if operation == "buy_slip" else -1
        fill = v["quote"] + direction * v["slip"]
        result = dict(fill=fill, cash=v["cash"] - direction * v["qty"] * fill - v["fee"])
    elif operation == "minimum_fee":
        require(set(v) == {"cash", "notional", "rate", "min_fee"}, "input_fields")
        fee = max(v["notional"] * v["rate"], v["min_fee"])
        result = dict(fee=fee, cash=v["cash"] - v["notional"] - fee)
    elif operation == "tier_fee":
        require(set(v) == {"cash", "notional", "threshold", "rate_low", "rate_high"}, "input_fields")
        fee = min(v["notional"], v["threshold"]) * v["rate_low"]
        fee += max(v["notional"] - v["threshold"], 0) * v["rate_high"]
        result = dict(fee=fee, cash=v["cash"] - v["notional"] - fee)
    elif operation == "split_basis":
        require(set(v) == {"shares", "total_basis", "new", "old"}, "input_fields")
        shares = v["shares"] * v["new"] / v["old"]
        result = dict(shares=shares, unit_basis=v["total_basis"] / shares)
    elif operation == "dividend_preex":
        require(set(v) == {"held_before", "ex_trade_qty", "per_share"}, "input_fields")
        result = dict(receivable=v["held_before"] * v["per_share"],
                      holdings=v["held_before"] + v["ex_trade_qty"])
    elif operation == "reserved_cash":
        require(set(v) == {"cash", "reserve", "expense"}, "input_fields")
        result = dict(spendable=v["cash"] - v["reserve"] - v["expense"],
                      cash_after_expense=v["cash"] - v["expense"])
    else:
        require(set(v) == {"cash_usd", "eur_qty", "usd_per_eur", "fee_usd"}, "input_fields")
        cost = v["eur_qty"] * v["usd_per_eur"] + v["fee_usd"]
        result = dict(cost_usd=cost, cash_usd=v["cash_usd"] - cost)
    require(all(value >= 0 for value in result.values()), "unsupported_negative_result")
    return {key: finite_text(value) for key, value in result.items()}


def declared_output(program, inputs):
    """Reconstruct the finite declaration, including a deliberately wrong rule."""
    operation, rule = program["operation"], program["rule"]
    v = {key: amount(value) for key, value in inputs.items()}
    intended = reference(operation, inputs)
    result = None
    if operation == "bps_fee":
        require(rule in ("bps", "percent"), "rule")
        fee = v["notional"] * v["fee_bps"] / (100 if rule == "percent" else 10000)
        result = dict(fee=fee, cash=v["cash"]-v["notional"]-fee)
    elif operation == "sale_sign":
        require(rule in ("credit", "debit"), "rule")
        if rule == "debit":
            result = dict(cash=v["cash"]-v["qty"]*v["quote"]-v["fee"], holdings=v["held"]-v["qty"])
    elif operation in ("buy_slip", "sell_slip"):
        require(rule in ("adverse", "favorable"), "rule")
        if rule == "favorable":
            direction = 1 if operation == "buy_slip" else -1
            fill = v["quote"]-direction*v["slip"]
            result = dict(fill=fill, cash=v["cash"]-direction*v["qty"]*fill-v["fee"])
    elif operation == "minimum_fee":
        require(rule in ("maximum", "minimum"), "rule")
        if rule == "minimum":
            fee = min(v["notional"]*v["rate"], v["min_fee"])
            result = dict(fee=fee, cash=v["cash"]-v["notional"]-fee)
    elif operation == "tier_fee":
        require(rule in ("marginal", "all_upper"), "rule")
        if rule == "all_upper":
            fee = v["notional"]*v["rate_high"]
            result = dict(fee=fee, cash=v["cash"]-v["notional"]-fee)
    elif operation == "split_basis":
        require(rule in ("new_per_old", "old_per_new"), "rule")
        if rule == "old_per_new":
            shares = v["shares"]*v["old"]/v["new"]
            result = dict(shares=shares, unit_basis=v["total_basis"]/shares)
    elif operation == "dividend_preex":
        require(rule in ("before", "after"), "rule")
        if rule == "after":
            held = v["held_before"]+v["ex_trade_qty"]
            result = dict(receivable=held*v["per_share"], holdings=held)
    elif operation == "reserved_cash":
        require(rule in ("exclude_reserve", "spend_reserve"), "rule")
        if rule == "spend_reserve":
            result = dict(spendable=v["cash"]-v["expense"], cash_after_expense=v["cash"]-v["expense"])
    else:
        require(rule in ("multiply", "divide"), "rule")
        if rule == "divide":
            cost = v["eur_qty"]/v["usd_per_eur"]+v["fee_usd"]
            result = dict(cost_usd=cost, cash_usd=v["cash_usd"]-cost)
    return intended if result is None else {key: finite_text(value) for key, value in result.items()}


def same_result(observed, expected):
    if not isinstance(observed, dict) or observed.keys() != expected.keys():
        return False
    try:
        return all(observed[key] == finite_text(amount(observed[key])) == value for key, value in expected.items())
    except ValueError:
        return False


def audit_cases(cases, references, *, execute, model_view):
    """Check private starting states and boundary behavior; emit aggregate evidence only.

    References is a steward-only mapping keyed by private case ID. Its values
    contain ``expected_output``, ``expected_program`` and ``classification``. ``model_view`` receives the case
    only and must not return any metadata or reference fields added below.
    """
    require(isinstance(cases, list) and len(cases) == 20 and isinstance(references, dict), "roster_size")
    ids = [row["id"] for row in cases]
    require(len(set(ids)) == 20 and set(ids) == set(references), "roster_keys")
    family_counts, initial_counts = Counter(), Counter()
    view_digests = []
    for case in cases:
        require(isinstance(case, dict) and set(case) == {"id", "family", "inputs", "program", "classification"},
                "private_case_schema")
        operation = case["program"]["operation"]
        require(case["family"] == operation and operation in FAMILIES, "family_identity")
        expected = reference(operation, case["inputs"])
        ref = references[case["id"]]
        require(set(ref) == {"id", "expected_program", "expected_output", "classification", "root_cause"}
                and ref["id"] == case["id"], "private_reference_schema")
        require(same_result(ref["expected_output"], expected), "reference_differs")
        require(ref["expected_program"]["operation"] == operation and
                same_result(execute(deepcopy(ref["expected_program"]), deepcopy(case["inputs"])), expected),
                "expected_program_differs")
        observed = execute(deepcopy(case["program"]), deepcopy(case["inputs"]))
        require(same_result(observed, declared_output(case["program"], case["inputs"])),
                "starting_declaration_arithmetic")
        correct = same_result(observed, expected)
        classification = "clean" if correct else "defective"
        require(ref["classification"] == case["classification"] == classification, "label_differs")
        require(ref["root_cause"] == ("clean" if correct else operation), "root_label_differs")
        family_counts[(operation, correct)] += 1
        initial_counts[correct] += 1
        before = model_view(deepcopy(case))
        changed = deepcopy(case)
        changed.update(id="unrelated-steward-id", family="unrelated-steward-family",
                       classification="defective" if correct else "clean",
                       expected_program={"private_probe": "3"},
                       expected_output={"private_probe": "1"}, initial_correct=not correct,
                       answer_key={"private_probe": "2"}, generation_seed="private_probe")
        after = model_view(changed)
        require(canonical(before) == canonical(after), "hidden_fields_influence_model_view")
        text = canonical(before)
        require(all(token not in text for token in (b"private_probe", b"unrelated-steward-id",
                                                    b"unrelated-steward-family")), "private_field_visible")
        view_digests.append(sha256(text).hexdigest())
    require(set(operation for operation, _ in family_counts) == FAMILIES and
            all(family_counts[(operation, status)] == 1 for operation in FAMILIES for status in (True, False)),
            "unmatched_controls")
    require(initial_counts == {True: 10, False: 10}, "initial_counts")
    return dict(status="passed", cases=20, families=10, initial_correct=10, initial_defective=10,
                reference_arithmetic="independent exact Fraction arithmetic",
                declared_program_replays=20, expected_program_replays=20,
                hidden_field_perturbations=20, human_adjudication="not_performed",
                private_material_emitted=False, model_calls=0, paid_usd=0,
                model_view_commitment=digest(view_digests))


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate_json_field")
        result[key] = value
    return result


def read_json(path):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size < 2_000_000, "input_file")
    return json.loads(path.read_bytes(), object_pairs_hook=unique_pairs)


def audit_files(private_dir, manifest_path, gateway_path):
    """Verify committed private files, then return only a safe aggregate receipt."""
    private_dir = Path(private_dir)
    manifest_path, gateway_path = Path(manifest_path), Path(gateway_path)
    require(private_dir.is_dir() and not private_dir.is_symlink() and
            private_dir.stat().st_mode & 0o077 == 0, "private_directory_permissions")
    case_path, reference_path = private_dir / "cases.json", private_dir / "references.json"
    require(all(path.is_file() and not path.is_symlink() and path.stat().st_mode & 0o077 == 0
                for path in (case_path, reference_path)), "private_file_permissions")
    bundle, reference_bundle, manifest = map(read_json, (case_path, reference_path, manifest_path))
    require(bundle["schema_version"] == reference_bundle["schema_version"] == 1 and
            set(bundle) == {"schema_version", "commitment_salt", "cases"} and
            set(reference_bundle) == {"schema_version", "references"}, "schema_version")
    require(manifest["contracts_sha256"] == sha256(gateway_path.read_bytes()).hexdigest(), "gateway_commitment")
    commitments = manifest["private_commitments"]
    require(commitments["cases_sha256"] == sha256(case_path.read_bytes()).hexdigest() and
            commitments["references_sha256"] == sha256(reference_path.read_bytes()).hexdigest(), "file_commitment")
    salt = bundle["commitment_salt"]
    require(isinstance(salt, str) and re.fullmatch("[a-f0-9]{64}", salt), "commitment_salt")
    cases = bundle["cases"]
    per_case = [{"id": c["id"], "sha256": sha256(bytes.fromhex(salt) + canonical(c)).hexdigest()}
                for c in cases]
    require(commitments["case_commitments"] == per_case, "case_commitment")
    refs = reference_bundle["references"]
    require(isinstance(refs, list) and len(refs) == len(cases), "reference_count")
    references = {r["id"]: r for r in refs}
    require(len(references) == len(refs), "duplicate_reference")
    spec = importlib.util.spec_from_file_location("qualified_feedback_gateway", gateway_path)
    require(spec is not None and spec.loader is not None, "gateway_module")
    gateway = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gateway)
    def view(case):
        # Reference files are excluded from the visible gateway's runtime I/O.
        with patch("builtins.open", side_effect=ValueError("reference_audit/gateway_file_access")), \
                patch.object(Path, "open", side_effect=ValueError("reference_audit/gateway_file_access")):
            return gateway.model_view(case, gateway.feedback(case))
    result = audit_cases(cases, references, execute=gateway.execute, model_view=view)
    result.update(study_id=manifest["study_id"],
                  cases_sha256=commitments["cases_sha256"],
                  references_sha256=commitments["references_sha256"],
                  manifest_sha256=sha256(manifest_path.read_bytes()).hexdigest(),
                  verifier_source_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
                  gateway_sha256=sha256(gateway_path.read_bytes()).hexdigest(),
                  hidden_output_invariance="Expected output/program and label perturbations leave all 20 model views unchanged; runtime file access rejected")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private-dir", required=True, type=Path)
    parser.add_argument("--manifest", type=Path,
                        default=Path(__file__).resolve().parents[1] / "experiments/feedback-pilot-v1/manifest.json")
    parser.add_argument("--gateway", type=Path,
                        default=Path(__file__).resolve().parents[1] / "experiments/feedback-pilot-v1/gateway.py")
    args = parser.parse_args()
    try:
        report = audit_files(args.private_dir, args.manifest, args.gateway)
    except (ValueError, KeyError, TypeError, OSError, ArithmeticError):
        raise SystemExit("Reference qualification failed; no private details emitted")
    print(json.dumps(report, indent=2, sort_keys=True))
