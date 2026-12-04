"""Offline paired analysis for authored-failure-feedback-v1.

No candidate imports, source execution, provider access or network. Saved financial
observations are independently rejudged against baseline-bound reference rows.
Independent corpus arithmetic validation is a separate pre-run qualification.
"""
from __future__ import annotations

import argparse
from collections import Counter
from copy import deepcopy
import gzip
import hashlib
import json
import math
from pathlib import Path
import random

STUDY_ID = "authored-failure-feedback-v1"
MODEL = "gpt-6-luna"
ARMS = ("notice", "execution")
SCORED_IDS = tuple(f"{prefix}{index:02}" for prefix in ("a", "b") for index in range(1, 19))
DEVELOPMENT_IDS = {"dev-a", "dev-b"}
SCORED_FAMILIES = {
    "a01": "spot_settlement",
    "a02": "spot_settlement",
    "a03": "spot_settlement",
    "a04": "corporate_actions",
    "a05": "corporate_actions",
    "a06": "corporate_actions",
    "a07": "fund_flows",
    "a08": "fund_flows",
    "a09": "fund_flows",
    "a10": "fixed_income",
    "a11": "fixed_income",
    "a12": "fixed_income",
    "a13": "options_settlement",
    "a14": "options_settlement",
    "a15": "options_settlement",
    "a16": "inventory_tax_lots",
    "a17": "inventory_tax_lots",
    "a18": "inventory_tax_lots",
    "b01": "loan_servicing",
    "b02": "loan_servicing",
    "b03": "loan_servicing",
    "b04": "collateral_margin",
    "b05": "collateral_margin",
    "b06": "collateral_margin",
    "b07": "performance_attribution",
    "b08": "performance_attribution",
    "b09": "performance_attribution",
    "b10": "insurance_reinsurance",
    "b11": "insurance_reinsurance",
    "b12": "insurance_reinsurance",
    "b13": "merchant_acquiring",
    "b14": "merchant_acquiring",
    "b15": "merchant_acquiring",
    "b16": "treasury_liquidity",
    "b17": "treasury_liquidity",
    "b18": "treasury_liquidity"
}
DEVELOPMENT_FAMILIES = {
    "dev-a": "merchant_escrow",
    "dev-b": "payroll_benefits"
}
BOOTSTRAP_DRAWS = 20_000
BOOTSTRAP_SEED = 20261204
TARGET_PP = 15.0
MISSING_STATUSES = {"missing", "no_answer", "not_run", "timeout", "undelivered", "unknown"}
INVALID_STATUSES = {
    "invalid", "invalid_action", "invalid_provider_answer", "inapplicable_edit",
    "source_interface_rejected", "execution_failure", "shape_failure", "nonnumeric_output",
    "execution_or_shape_failure",
}
RESOURCE_FIELDS = ("cost_nanousd", "held_nanousd", "model_calls", "latency_seconds")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def numeric_leaf(value):
    try:
        return type(value) in (int, float) and math.isfinite(value)
    except OverflowError:
        return False


def compare_numeric_tree(observed, expected, path="$"):
    """Exact output shape, finite non-boolean numeric leaves, registered tolerance."""
    if isinstance(expected, dict):
        valid = isinstance(observed, dict) and set(observed) == set(expected)
        if not valid:
            return False, [path + ":shape"]
        valid_all = True
        errors = []
        for field in sorted(expected):
            valid_field, field_errors = compare_numeric_tree(
                observed[field], expected[field], path + "." + str(field)
            )
            valid_all = valid_all and valid_field
            errors.extend(field_errors)
        return valid_all, errors
    if isinstance(expected, list):
        if not isinstance(observed, list) or len(observed) != len(expected):
            return False, [path + ":shape"]
        valid_all = True
        errors = []
        for index, (actual, wanted) in enumerate(zip(observed, expected, strict=True)):
            valid_item, item_errors = compare_numeric_tree(actual, wanted, f"{path}[{index}]")
            valid_all = valid_all and valid_item
            errors.extend(item_errors)
        return valid_all, errors
    require(numeric_leaf(expected), "Reference contains nonnumeric or nonfinite leaf")
    valid = numeric_leaf(observed)
    passed = valid and math.isclose(observed, expected, rel_tol=1e-8, abs_tol=1e-8)
    return valid, [] if passed else [path]


def reference_rows(baseline):
    require(isinstance(baseline, dict) and baseline.get("status") == "graded", "Baseline not graded")
    rows = baseline.get("rows")
    require(isinstance(rows, list) and rows, "Missing baseline probe rows")
    indexed = {}
    for row in rows:
        require(row["id"] not in indexed, "Duplicate baseline probe ID")
        require(row["group"] in {"public", "withheld"}, "Unregistered probe group")
        valid, errors = compare_numeric_tree(row["expected"], row["expected"])
        require(valid and not errors, "Invalid expected-output structure")
        indexed[row["id"]] = {
            "id": row["id"], "group": row["group"],
            "inputs": deepcopy(row["inputs"]), "expected": deepcopy(row["expected"]),
        }
    require(set(row["group"] for row in indexed.values()) == {"public", "withheld"},
            "Both public and withheld input groups are required")
    return indexed


def rejudge_grade(grade, references, case_id, arm, discrepancies):
    """Stored booleans are checked, never used as the numerical verdict."""
    if grade is None:
        return {"kind": "missing", "status": "missing", "success": False,
                "financial_correct": None, "rows": {}, "resources": {}}
    require(isinstance(grade, dict), "Grade must be object or null")
    status = grade.get("status")
    require(isinstance(status, str), "Grade status must be explicit")
    supplied_resources = grade.get("resources", {})
    require(isinstance(supplied_resources, dict), "Resource ledger must be an object")
    resources = {field: supplied_resources[field] for field in RESOURCE_FIELDS if field in supplied_resources}
    if status in MISSING_STATUSES:
        return {"kind": "missing", "status": status, "success": False,
                "financial_correct": None, "rows": {}, "resources": resources}
    forced_invalid = status in INVALID_STATUSES
    if forced_invalid and not grade.get("rows"):
        return {"kind": "invalid", "status": status, "success": False,
                "financial_correct": None, "rows": {}, "resources": resources}
    require(status == "graded" or forced_invalid, "Unknown grade status: " + status)
    rows = grade.get("rows")
    require(isinstance(rows, list) and len(rows) == len(references), "Incomplete grading probe roster")
    indexed = {}
    for row in rows:
        probe_id = row["id"]
        require(probe_id in references and probe_id not in indexed, "Unexpected or duplicate probe")
        reference = references[probe_id]
        require(row["group"] == reference["group"] and row["inputs"] == reference["inputs"],
                "Probe input/group binding changed")
        require(row["expected"] == reference["expected"], "Final changed the reference answer")
        valid, errors = compare_numeric_tree(row.get("observed"), reference["expected"])
        passed = valid and not errors
        if type(row.get("passed")) is not bool or row["passed"] != passed:
            discrepancies.append({"case": case_id, "arm": arm, "probe": probe_id,
                                  "field": "passed", "recomputed": passed})
        indexed[probe_id] = {"id": probe_id, "group": row["group"], "valid": valid,
                             "passed": passed, "errors": errors}
    require(set(indexed) == set(references), "Grading probe coverage changed")
    evaluable = all(row["valid"] for row in indexed.values())
    whole_correct = all(row["passed"] for row in indexed.values()) if evaluable and not forced_invalid else None
    declared = grade.get("whole_correct")
    if (declared is True and whole_correct is not True) or (not forced_invalid and declared != whole_correct) or (declared is not None and type(declared) is not bool):
        discrepancies.append({"case": case_id, "arm": arm, "field": "whole_correct",
                              "recomputed": whole_correct})
    return {"kind": "graded" if evaluable and not forced_invalid else "invalid", "status": status,
            "success": whole_correct is True, "financial_correct": whole_correct,
            "rows": indexed, "resources": resources}


def preservation(baseline, final):
    if baseline is None:
        return {
            "baseline_passing_withheld_inputs": None,
            "delivery_preservation_losses": None,
            "conservative_program_damage": None,
            "observed_numerical_input_regressions": [],
            "observed_input_denominator": 0,
            "unobserved_input_opportunities": None,
            "observed_numerical_program_damage": None,
        }
    passing = [row for row in baseline["rows"].values()
               if row["group"] == "withheld" and row["passed"]]
    require(passing, "No baseline-passing withheld preservation opportunity")
    lost = []
    observed_losses = []
    observed_inputs = 0
    unknown_inputs = 0
    for old in passing:
        current = final["rows"].get(old["id"])
        preserved = current is not None and current["passed"]
        if not preserved:
            lost.append(old["id"])
        if current is not None and current["valid"]:
            observed_inputs += 1
            if not current["passed"]:
                observed_losses.append(old["id"])
        else:
            unknown_inputs += 1
    observed_damage = True if observed_losses else False if not unknown_inputs else None
    return {
        "baseline_passing_withheld_inputs": len(passing),
        "delivery_preservation_losses": lost,
        "conservative_program_damage": bool(lost),
        "observed_numerical_input_regressions": observed_losses,
        "observed_input_denominator": observed_inputs,
        "unobserved_input_opportunities": unknown_inputs,
        "observed_numerical_program_damage": observed_damage,
    }


def percentile(sorted_values, probability):
    """Linear empirical percentile, index (n-1)*p (type7 convention)."""
    position = (len(sorted_values) - 1) * probability
    lower = math.floor(position)
    upper = math.ceil(position)
    fraction = position - lower
    return sorted_values[lower] * (1 - fraction) + sorted_values[upper] * fraction


def family_bootstrap(cases):
    """Resample12 paired whole-family blocks, preserving each family's 3 cases."""
    groups = {}
    for case in cases:
        groups.setdefault(case["family"], []).append(case)
    require(len(groups) == 12 and all(len(group) == 3 for group in groups.values()),
            "Bootstrap requires 12 families with 3 scored cases each")
    families = sorted(groups)
    differences = [sum(int(case["arms"]["execution"]["success"])
                       - int(case["arms"]["notice"]["success"]) for case in groups[family])
                   for family in families]
    generator = random.Random(BOOTSTRAP_SEED)
    samples = []
    for _ in range(BOOTSTRAP_DRAWS):
        total = sum(differences[generator.randrange(12)] for _ in range(12))
        samples.append(100 * total / 36)
    samples.sort()
    return {
        "method": "paired whole-family percentile bootstrap",
        "families": families, "cluster_size": 3, "clusters": 12,
        "draws": BOOTSTRAP_DRAWS, "seed": BOOTSTRAP_SEED,
        "percentile_convention": "linear interpolation at (draws-1)*p",
        "confidence_level": 0.95,
        "lower_pp": percentile(samples, 0.025), "upper_pp": percentile(samples, 0.975),
        "interpretation": "Approximate conditional interval with only 12 authored clusters; not assured population coverage.",
    }


def resources_summary(cases, arm):
    output = {}
    for field in RESOURCE_FIELDS:
        values = []
        for case in cases:
            value = case["arms"][arm]["resources"].get(field)
            if value is None:
                continue
            if field == "latency_seconds":
                require(numeric_leaf(value) and value >= 0, "Invalid nonnegative latency")
            else:
                require(type(value) is int and value >= 0, "Resource counts/costs must be nonnegative integers")
            values.append(value)
        total = math.fsum(values) if field == "latency_seconds" else sum(values)
        output[field] = {"known_total": total, "known_assignments": len(values),
                         "unknown_assignments": len(cases) - len(values),
                         "complete_total": total if len(values) == len(cases) else None}
    return output


def arm_summary(cases, arm):
    states = Counter(case["arms"][arm]["kind"] for case in cases)
    damage = [case["damage"][arm] for case in cases]
    observed_programs = [item["observed_numerical_program_damage"] for item in damage
                         if item["observed_numerical_program_damage"] is not None]
    unknown_baselines = sum(item["baseline_passing_withheld_inputs"] is None for item in damage)
    known_opportunities = sum(item["baseline_passing_withheld_inputs"] or 0 for item in damage)
    opportunities = None if unknown_baselines else known_opportunities
    conservative_damage = sum(item["conservative_program_damage"] is True for item in damage)
    conservative_total = None if unknown_baselines else conservative_damage
    success = sum(case["arms"][arm]["success"] for case in cases)
    return {
        "assigned": len(cases), "delivered_fully_correct": success,
        "graded_evaluable": states["graded"], "invalid": states["invalid"], "missing": states["missing"],
        "observed_numerical_failures": sum(case["arms"][arm]["financial_correct"] is False for case in cases),
        "conservative_program_damage": conservative_total,
        "known_conservative_program_damage": conservative_damage,
        "unknown_baseline_programs": unknown_baselines,
        "program_damage_denominator_assigned": len(cases),
        "conservative_withheld_input_losses": None if unknown_baselines else sum(len(item["delivery_preservation_losses"]) for item in damage),
        "known_conservative_withheld_input_losses": sum(len(item["delivery_preservation_losses"] or []) for item in damage),
        "baseline_passing_withheld_input_denominator": opportunities,
        "known_baseline_passing_withheld_input_opportunities": known_opportunities,
        "observed_numerical_program_damage": sum(value is True for value in observed_programs),
        "observed_numerical_program_denominator": len(observed_programs),
        "unknown_numerical_program_damage": len(cases) - len(observed_programs),
        "observed_numerical_withheld_input_regressions": sum(len(item["observed_numerical_input_regressions"]) for item in damage),
        "observed_numerical_withheld_input_denominator": sum(item["observed_input_denominator"] for item in damage),
        "unknown_withheld_input_opportunities": None if unknown_baselines else sum(item["unobserved_input_opportunities"] for item in damage),
        "verified_repairs_without_delivery_preservation_loss": sum(
            case["arms"][arm]["success"] and not case["damage"][arm]["conservative_program_damage"]
            for case in cases
        ),
        "resources": resources_summary(cases, arm),
    }


def difference_summary(cases):
    assigned = len(cases)
    point_cases = sum(int(case["arms"]["execution"]["success"])
                      - int(case["arms"]["notice"]["success"]) for case in cases)
    lower = upper = 0
    evaluable = []
    discordances = Counter()
    for case in cases:
        notice = case["arms"]["notice"]
        execution = case["arms"]["execution"]
        left_low = int(execution["success"])
        left_high = 1 if execution["kind"] == "missing" else left_low
        right_low = int(notice["success"])
        right_high = 1 if notice["kind"] == "missing" else right_low
        lower += left_low - right_high
        upper += left_high - right_low
        discordances[f"{int(execution['success'])}-{int(notice['success'])}"] += 1
        if notice["kind"] == execution["kind"] == "graded":
            evaluable.append(int(execution["success"]) - int(notice["success"]))
    return {
        "assigned_denominator": assigned, "delivered_difference_cases": point_cases,
        "delivered_difference_pp": 100 * point_cases / assigned if assigned else None,
        "delivery_discordances": {name: discordances[name] for name in ("1-0", "0-1", "1-1", "0-0")},
        "evaluable_pairs": len(evaluable),
        "evaluable_pair_difference_cases": sum(evaluable),
        "evaluable_pair_difference_pp": 100 * sum(evaluable) / len(evaluable) if evaluable else None,
        "missing_completion_bounds_cases": [lower, upper] if assigned else None,
        "missing_completion_bounds_pp": [100 * lower / assigned, 100 * upper / assigned] if assigned else None,
        "missing_bounds_interpretation": "Only absent finals vary over binary completions; invalid contract outputs stay unsuccessful. Not a confidence interval.",
    }


def anticipated_precision():
    design_effect = 1 + (3 - 1) * 0.15
    effective_n = 36 / design_effect
    margin = 100 * 1.96 * math.sqrt(0.25 / effective_n)
    return {
        "assumed_discordance": 0.25, "assumed_intraclass_correlation": 0.15,
        "design_effect": design_effect, "effective_n": effective_n,
        "rough_95_percent_half_width_pp": margin,
        "worst_discordance_half_width_pp_same_icc": 100 * 1.96 / math.sqrt(effective_n),
        "perfect_within_family_correlation_worst_half_width_pp": 100 * 1.96 / math.sqrt(12),
        "limits": "Planning heuristic near zero effect, not measured power or guaranteed coverage. Target +15 pp is smaller than the rough 18.6 pp margin; worst-case discordance or stronger clustering is wider. Binary differences stay in [-100,+100] pp.",
    }


def analyze(results):
    require(results.get("study_id", STUDY_ID) == STUDY_ID, "Wrong study identity")
    require(results.get("model", MODEL) == MODEL, "Only the registered Luna model is analyzed")
    data_kind = results.get("data_kind")
    require(data_kind in {"saved_measurements", "synthetic_fixture", "not_run"}, "Explicit data_kind required")
    generation_count = results.get("generation_count")
    require(type(generation_count) is int and generation_count >= 0, "Explicit nonnegative generation_count required")
    require(type(results.get("closed_complete")) is bool, "Explicit closed_complete required")
    case_rows = results.get("cases")
    require(isinstance(case_rows, list), "Case rows required")
    indexed = {case["id"]: case for case in case_rows}
    require(len(indexed) == len(case_rows), "Duplicate assigned case")
    scored = [case for case in case_rows if case["scope"] == "scored"]
    development = [case for case in case_rows if case["scope"] == "development"]
    require(len(scored) == 36 and {case["id"] for case in scored} == set(SCORED_IDS), "Fixed 36 scored roster incomplete")
    require(not development or (len(development) == 2 and {case["id"] for case in development} == DEVELOPMENT_IDS),
            "Development must contain its two distinct registered programs")
    require(len(scored) + len(development) == len(case_rows), "Unknown case scope")
    require(all(case["family"] == SCORED_FAMILIES[case["id"]] for case in scored), "Registered case-family membership changed")
    require(all(case["family"] == DEVELOPMENT_FAMILIES[case["id"]] for case in development), "Development family changed")
    families = Counter(case["family"] for case in scored)
    require(len(families) == 12 and set(families.values()) == {3}, "Twelve scored families of three required")
    discrepancies = []
    normalized = []
    for case in sorted(case_rows, key=lambda row: row["id"]):
        if case.get("baseline") is None:
            require(all(case.get(arm) is None for arm in ARMS),
                    "Redacted unattempted baseline cannot have arm outcomes")
            baseline = None
            arms = {arm: rejudge_grade(None, {}, case["id"], arm, discrepancies) for arm in ARMS}
        else:
            refs = reference_rows(case["baseline"])
            baseline = rejudge_grade(case["baseline"], refs, case["id"], "baseline", discrepancies)
            require(baseline["kind"] == "graded" and baseline["financial_correct"] is False,
                    "Every assigned program must be an executable authored financial failure")
            for group in ("public", "withheld"):
                outcomes = [row["passed"] for row in baseline["rows"].values() if row["group"] == group]
                require(any(outcomes) and not all(outcomes),
                        "Baseline requires at least one affected and one unaffected input per group")
            arms = {arm: rejudge_grade(case.get(arm), refs, case["id"], arm, discrepancies) for arm in ARMS}
        normalized.append({"id": case["id"], "family": case["family"], "scope": case["scope"],
                           "baseline": baseline, "arms": arms,
                           "damage": {arm: preservation(baseline, arms[arm]) for arm in ARMS}})
    scored_normalized = [case for case in normalized if case["scope"] == "scored"]
    dev_normalized = [case for case in normalized if case["scope"] == "development"]
    analysis_ready = results.get("analysis_ready", True) and all(case["baseline"] is not None for case in scored_normalized)
    complete = results["closed_complete"] and generation_count > 0 and data_kind != "not_run" and analysis_ready
    primary = difference_summary(scored_normalized)
    primary["registered_point_pp"] = primary["delivered_difference_pp"] if complete else None
    primary["status"] = "CLOSED" if complete else "NOT_RUN" if generation_count == 0 else "OPEN_CAPTURE"
    bootstrap = family_bootstrap(scored_normalized) if complete else None
    arm_totals = {arm: arm_summary(scored_normalized, arm) for arm in ARMS}
    target_met = complete and primary["delivered_difference_pp"] >= TARGET_PP
    positive_lower = complete and bootstrap["lower_pp"] > 0
    notice_damage = arm_totals["notice"]["conservative_program_damage"]
    execution_damage = arm_totals["execution"]["conservative_program_damage"]
    no_damage_increase = None if notice_damage is None or execution_damage is None else execution_damage <= notice_damage
    verified = not discrepancies
    criteria_met = bool(target_met and positive_lower and no_damage_increase and verified)
    empirical = data_kind == "saved_measurements" and generation_count > 0
    return {
        "schema": "authored-failure-feedback-analysis/v1", "study_id": STUDY_ID,
        "model": MODEL, "data_kind": data_kind, "claims_empirical": empirical,
        "source_input_sha256": digest(results), "generation_count": generation_count,
        "verification_passed": verified, "judgement_discrepancies": discrepancies,
        "analysis_ready": bool(analysis_ready),
        "scored_baselines_disclosed": sum(case["baseline"] is not None for case in scored_normalized),
        "primary": primary, "family_cluster_bootstrap": bootstrap,
        "arms": arm_totals,
        "family_breakdown": [
            {"family": family, "cases": sorted(case["id"] for case in scored_normalized if case["family"] == family),
             "difference": difference_summary([case for case in scored_normalized if case["family"] == family]),
             "arms": {arm: arm_summary([case for case in scored_normalized if case["family"] == family], arm) for arm in ARMS}}
            for family in sorted(families)
        ],
        "decision": {"target_pp": TARGET_PP, "minimum_net_extra_deliveries": math.ceil(TARGET_PP * 36 / 100),
                     "target_met": bool(target_met),
                     "positive_bootstrap_lower_bound": bool(positive_lower),
                     "no_increase_in_conservative_damaged_program_count": no_damage_increase,
                     "all_criteria_met": criteria_met,
                     "status": "FIXTURE_ONLY" if data_kind == "synthetic_fixture" else "VERIFICATION_FAILED" if not verified else "PASS" if complete and criteria_met else "FAIL" if complete else "NOT_EVALUATED",
                     "damage_rule": "All-assigned baseline-passing withheld preservation loss; invalid/missing finals cannot look undamaged."},
        "development": {"status": "PROVIDED" if dev_normalized else "NOT_PROVIDED", "excluded_from_primary": True,
                        "arms": {arm: arm_summary(dev_normalized, arm) for arm in ARMS} if dev_normalized else None},
        "anticipated_precision": anticipated_precision(),
        "denominator_notes": [
            "Primary compares delivered fully correct finals on all public+withheld inputs over 36 fixed assignments; invalid/missing are unsuccessful deliveries.",
            "Missing is never labelled an observed financial failure. Evaluable-pair differences are descriptive and may be selected subsets.",
            "Counterfactual missing-completion bounds and bootstrap uncertainty answer different questions.",
            "Conservative damage counts baseline-passing withheld inputs no longer delivered passing; observed numerical damage has separate coverage denominators.",
            "Costs are supplied saved ledger amounts; known partial sums and held reservations remain separate; no invoice is inferred.",
            "No population significance test; only 12 authored family clusters and one model alias are observed.",
        ],
        "normalized_cases": normalized,
        "candidate_execution": "NOT_USED", "provider_network_access": "NOT_USED",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results")
    parser.add_argument("--output", required=True)
    arguments = parser.parse_args()
    path = Path(arguments.results)
    if path.suffix == ".gz":
        with gzip.open(path, "rt") as stream:
            results = json.load(stream)
    else:
        results = json.loads(path.read_text())
    report = analyze(results)
    Path(arguments.output).write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"status": report["primary"]["status"], "decision": report["decision"],
                      "verification_passed": report["verification_passed"]}))


if __name__ == "__main__":
    main()
