"""Recalculate the public comparison's aggregate arithmetic without private inputs.

This check needs only Python's standard library, public.json and its frozen
manifest. It verifies aggregates and family-level uncertainty; private financial
answers and provider receipts require the separate independent scorer.
"""
import argparse
from decimal import Decimal
from hashlib import sha256
import json
from math import isclose, isfinite
from pathlib import Path
import random

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MANIFEST = ROOT / "experiments/feedback-comparison-v2/manifest.json"
MODELS = ("gpt-6-luna", "gpt-6.2-sol")
CONDITIONS = ("masked", "verifier")
FAMILIES = frozenset(("bps_fee", "sale_sign", "buy_slip", "sell_slip", "minimum_fee",
                      "tier_fee", "split_basis", "dividend_preex", "reserved_cash", "fx_quote"))
TOLERANCE_PP = 1e-8


def require(ok, code):
    if not ok:
        raise ValueError("public_exhibit/" + code)


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate_json_field")
        result[key] = value
    return result


def read(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= 2_000_000,
            "input_file")
    raw = path.read_bytes()
    return json.loads(raw, object_pairs_hook=unique), sha256(raw).hexdigest()


def integer(value, low=0, high=None):
    require(type(value) is int and low <= value and (high is None or value <= high), "integer")
    return value


def numeric(value):
    require(type(value) in (int, float) and isfinite(value), "finite_number")
    return value


def near(observed, expected, code):
    require(isclose(numeric(observed), numeric(expected), rel_tol=0, abs_tol=TOLERANCE_PP), code)


def interval(observed, expected, code):
    require(isinstance(observed, list) and len(observed) == 2, code)
    for one, two in zip(observed, expected):
        near(one, two, code)


def usd_matches(value, nanousd, code):
    require(Decimal(str(value)) * 1_000_000_000 == nanousd, code)


def percentile(values, proportion):
    ordered = sorted(values)
    position = (len(ordered) - 1) * proportion
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    return ordered[lower] + (position - lower) * (ordered[upper] - ordered[lower])


def bootstrap(effects, settings):
    rng = random.Random(settings["seed"])
    draws = [sum(effects[rng.randrange(10)] for _ in range(10))/10
             for _ in range(settings["draws"])]
    return [percentile(draws, .025), percentile(draws, .975)]


def arm_counts(arm):
    require((arm["assigned"], arm["initial_defects"], arm["initial_controls"]) == (60,30,30),
            "arm_denominators")
    for name in ("repair", "clean_correct", "regression", "missing", "final_correct", "complete"):
        integer(arm[name], high=30 if name in ("repair", "clean_correct", "regression") else 60)
    require(arm["final_correct"] == arm["repair"] + arm["clean_correct"], "final_correct_sum")
    require(arm["clean_correct"] + arm["regression"] <= 30, "control_outcomes")
    statuses = arm["status_counts"]
    require(isinstance(statuses,dict) and set(statuses) <=
            {"complete", "invalid_response", "unknown", "not_run"}, "outcome_statuses")
    require(sum(integer(n, high=60) for n in statuses.values()) == 60, "status_total")
    require(arm["complete"] == statuses.get("complete",0) and
            arm["missing"] == statuses.get("unknown",0) + statuses.get("not_run",0), "missing_outcomes")
    rates = arm["rates"]
    for key, numerator, denominator in (
        ("final_correct", arm["final_correct"], 60),
        ("exact_repair_on_defects", arm["repair"], 30),
        ("damage_on_clean", arm["regression"], 30),
        ("clean_verified_correct", arm["clean_correct"], 30),
    ):
        require(rates[key] == dict(numerator=numerator,denominator=denominator), "rate_denominator")


def verify(report, manifest):
    require(report["study_id"] == manifest["study_id"] == "financial-feedback-comparison-v2",
            "study_identity")
    require(report["mode"] in ("live", "scripted_mock"), "evidence_mode")
    require(tuple(row["id"] for row in manifest["models"]) == MODELS and
            set(report["models"]) == set(MODELS), "model_inventory")
    require(manifest["repetitions"] == 3 and manifest["conditions"] == list(CONDITIONS) and
            manifest["families"] == 10 and manifest["private_case_count"] == 20,
            "registered_design")
    settings = manifest["analysis"]
    require((settings["seed"], settings["draws"], settings["resampled_clusters"], settings["rng"])
            == (602001,10000,10,"Python standard library random.Random"), "bootstrap_settings")
    require(report["assignments"] == dict(models=2,cases_per_model=20,defective_cases_per_model=10,
            correct_cases_per_model=10,repetitions=3,condition_defective_assignments=30,
            condition_correct_control_assignments=30,generation_slots=240), "assignment_denominators")
    deterministic = report["deterministic_reference"]
    require(all(deterministic[name] == value for name,value in dict(exact_repairs=10,defective_cases=10,
            correct_preserved=10,correct_cases=10,repetitions=1,model_calls=0).items()),
            "separate_deterministic_reference")
    table = report["comparison_table"]
    require(len(table) == 4 and [(r["model"],r["condition"]) for r in table] ==
            [(m,c) for m in MODELS for c in CONDITIONS], "four_table_rows")
    table_by_key = {(r["model"],r["condition"]):r for r in table}
    totals = dict(settled=0, held=0, calls=0, counts=0)
    family_effects, reconstructed = {}, {}
    for model in MODELS:
        result = report["models"][model]
        require(result["mode"] == report["mode"] and result["assigned_slots"] == 120 and
                (result["assigned_cases"],result["families"],result["repetitions"]) == (20,10,3),
                "model_denominators")
        require(set(result["conditions"]) == set(CONDITIONS), "condition_inventory")
        prices = next(row["prices"] for row in manifest["models"] if row["id"] == model)
        for condition in CONDITIONS:
            arm = result["conditions"][condition]
            arm_counts(arm)
            row = table_by_key[(model,condition)]
            for table_key, expected in dict(defective_assignments=30,correct_control_assignments=30,
                    successful_repairs=arm["repair"],correct_controls_preserved=arm["clean_correct"],
                    new_errors=arm["regression"],invalid_outcomes=arm["status_counts"].get("invalid_response",0),
                    missing_outcomes=arm["missing"],model_calls=arm["model_calls"],count_requests=arm["count_requests"],
                    unknown_latency_slots=arm["unknown_latency_slots"]).items():
                require(row[table_key] == expected, "table_arm_mismatch")
            tokens = {k:integer(arm[k]) for k in
                      ("known_input_tokens","known_output_tokens","known_cached_input_tokens")}
            require(tokens["known_cached_input_tokens"] <= tokens["known_input_tokens"], "cached_tokens")
            cost = ((tokens["known_input_tokens"]-tokens["known_cached_input_tokens"]) *
                    integer(prices["ordinary_input_nanousd_per_token"]) +
                    tokens["known_cached_input_tokens"]*integer(prices["cached_input_nanousd_per_token"]) +
                    tokens["known_output_tokens"]*integer(prices["output_nanousd_per_token"]))
            require(integer(arm["settled_list_nanousd"]) == cost, "arm_token_cost")
            held = integer(arm["held_nanousd"])
            usd_matches(row["known_list_cost_usd"],cost,"table_cost")
            usd_matches(row["unresolved_exposure_usd"],held,"table_held")
            near(row["known_generation_latency_seconds"],arm["known_latency_seconds"],"table_latency")
            observations = integer(row["latency_observations"],high=60)
            require(integer(arm["model_calls"],high=60) >= integer(arm["unknown_latency_slots"],high=60),
                    "known_latency_count")
            expected_observations = arm["model_calls"]-arm["unknown_latency_slots"]
            require(observations == expected_observations, "latency_observations")
            if observations:
                near(row["mean_known_generation_latency_seconds"],arm["known_latency_seconds"]/observations,
                     "latency_mean")
                numeric(row["median_known_generation_latency_seconds"])
            else:
                require(row["mean_known_generation_latency_seconds"] is None and
                        row["median_known_generation_latency_seconds"] is None, "unobserved_latency")
            if held == 0 and cost > 0 and report["mode"] == "live":
                near(arm["verified_correct_per_settled_list_dollar"],arm["final_correct"]*1e9/cost,
                     "correct_per_dollar")
            else:
                require(arm["verified_correct_per_settled_list_dollar"] is None, "uncertain_value_per_dollar")
            if report["mode"] == "scripted_mock":
                require(cost == held == arm["model_calls"] == arm["count_requests"] == 0, "mock_resource_claim")
            totals["settled"] += cost
            totals["held"] += held
            totals["calls"] += integer(arm["model_calls"],high=60)
            totals["counts"] += integer(arm["count_requests"],high=60)
        families = result["family_results"]
        require(len(families) == 10 and [r["family"] for r in families] == sorted(FAMILIES),
                "family_inventory")
        require(all((r["assigned_cases"],r["repetitions"]) == (2,3) for r in families), "family_denominators")
        effects = [numeric(r["defect_repair_difference_pp"]) for r in families]
        require(all(-100 <= n <= 100 for n in effects), "family_effect_range")
        family_effects[model] = effects
        primary = result["primary"]
        effect = sum(effects)/10
        confidence = bootstrap(effects,settings)
        near(primary["difference_pp"],effect,"family_primary_mean")
        interval(primary["conditional_family_interval_pp"],confidence,"primary_interval")
        masked, feedback = (result["conditions"][c] for c in CONDITIONS)
        near(effect,100*(feedback["repair"]-masked["repair"])/30,"arm_primary_difference")
        secondary = result["secondary_paired"]
        near(secondary["whole_task_difference_pp"],100*(feedback["final_correct"]-masked["final_correct"])/60,
             "whole_task_effect")
        near(secondary["whole_task_difference_pp"],sum(numeric(r["whole_task_difference_pp"]) for r in families)/10,
             "whole_task_family_mean")
        near(secondary["clean_damage_difference_pp"],100*(feedback["regression"]-masked["regression"])/30,
             "damage_effect")
        near(secondary["clean_damage_difference_pp"],sum(numeric(r["clean_damage_difference_pp"]) for r in families)/10,
             "damage_family_mean")
        bounds = [sum(numeric(r["missing_outcome_bounds_pp"][i]) for r in families)/10 for i in (0,1)]
        require(all(len(r["missing_outcome_bounds_pp"]) == 2 for r in families), "family_bounds")
        interval(primary["missing_outcome_bounds_pp"],bounds,"missing_bounds")
        require(primary["assigned_pairs"] == 30 and 0 <= integer(primary["complete_pairs"]) <= 30,
                "paired_denominators")
        discordances = primary["discordances"]
        require(set(discordances) <= {"both_correct","masked_only","verifier_only","both_incorrect"}
                and sum(integer(n,high=30) for n in discordances.values()) == 30, "discordances")
        near(100*(discordances.get("verifier_only",0)-discordances.get("masked_only",0))/30,effect,
             "discordant_effect")
        reconstructed[model] = dict(difference_pp=effect,conditional_family_interval_pp=confidence)
    contrast = [two-one for one,two in zip(family_effects[MODELS[0]],family_effects[MODELS[1]])]
    secondary = report["secondary_model_comparison"]
    require([r["family"] for r in secondary["family_results"]] == sorted(FAMILIES), "contrast_family_order")
    for row, expected in zip(secondary["family_results"],contrast):
        near(row["feedback_effect_difference_pp"],expected,"contrast_family_effect")
    near(secondary["difference_pp"],sum(contrast)/10,"model_contrast_mean")
    interval(secondary["conditional_family_interval_pp"],bootstrap(contrast,settings),"model_contrast_interval")
    require(report["actual_model_calls"] == totals["calls"] <= 240 and totals["counts"] <= 240,
            "aggregate_requests")
    cap = integer(manifest["aggregate_authorization_nanousd"])
    require(cap == 20_000_000_000 and totals["settled"]+totals["held"] <= cap, "aggregate_cap")
    usd_matches(report["settled_list_cost_usd"],totals["settled"],"aggregate_settled")
    usd_matches(report["unresolved_exposure_usd"],totals["held"],"aggregate_held")
    usd_matches(report["unused_authorization_usd"],cap-totals["settled"]-totals["held"],"unused_authorization")
    return dict(status="passed",mode=report["mode"],models=reconstructed,
                secondary_difference_pp=sum(contrast)/10,
                secondary_interval_pp=bootstrap(contrast,settings),
                settled_nanousd=totals["settled"],held_nanousd=totals["held"],
                unused_authorization_nanousd=cap-totals["settled"]-totals["held"],
                checked_scope="Public aggregate counts, registered token tariffs, table arithmetic and family-level bootstrap calculations.",
                private_verification_scope="Individual financial answers, selected rules, provider usage authenticity, paired discordance identities, per-request times and latency medians require the private-input scorer and raw captures.",
                percentage_point_tolerance=TOLERANCE_PP,captured_model_calls=totals["calls"],
                verification_model_calls=0,verification_paid_usd=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("public_json",type=Path)
    parser.add_argument("--manifest",type=Path,default=DEFAULT_MANIFEST)
    args = parser.parse_args()
    try:
        report, public_hash = read(args.public_json)
        manifest, manifest_hash = read(args.manifest)
        if "manifest_sha256" in report:
            require(report["manifest_sha256"] == manifest_hash,"manifest_commitment")
        result = verify(report,manifest)
        result.update(public_sha256=public_hash,manifest_sha256=manifest_hash,
                      checker_sha256=sha256(Path(__file__).read_bytes()).hexdigest())
    except (ValueError,KeyError,TypeError,IndexError,OSError,ArithmeticError):
        parser.exit(1,"Public exhibit verification failed\n")
    print(json.dumps(result,indent=2,sort_keys=True))


if __name__ == "__main__":
    main()
