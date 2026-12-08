"""Offline paired repair grading against separately reconstructed financial books.

Only the typed data program is interpreted. Provider envelopes, request binding and
billing are checked by the campaign recorder before this module receives answers.
Every assigned case remains in its denominator, including absent submissions.
"""
from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from math import floor, isclose, isfinite
from random import Random

from . import finance

ARMS = ("verdict", "dated")
WINNERS = {"active", "passive", "tie", "undefined"}
ACTIONS = {"replace", "unchanged", "abstain"}
BOOTSTRAP_DRAWS = 20_000
BOOTSTRAP_SEED = 20261209


def _claims(answer, expected):
    supplied = answer.get("conclusions") if isinstance(answer, Mapping) else None
    valid = (isinstance(supplied, dict) and set(supplied) == {"sharpe", "wealth"}
             and all(isinstance(value, str) and value in WINNERS for value in supplied.values()))
    if not valid:
        return {"valid": False, "sharpe_correct": None, "wealth_correct": None,
                "joint_correct": None, "observed": supplied, "expected": expected}
    sharpe = supplied["sharpe"] == expected["sharpe"]
    wealth = supplied["wealth"] == expected["wealth"]
    return {"valid": True, "sharpe_correct": sharpe, "wealth_correct": wealth,
            "joint_correct": sharpe and wealth, "observed": supplied, "expected": expected}


def _evaluate(program, paths, references):
    """Reconstruct the candidate on every public and withheld path."""
    checks = []
    for index, (path, reference) in enumerate(zip(paths, references, strict=True)):
        candidate = finance.simulate(program, path)
        first = finance.discrepancy(candidate, reference)
        if first is None:
            measured = finance.metrics(candidate)
            expected = finance.independent_metrics(reference)
            for arm, fields in expected.items():
                for field, value in fields.items():
                    actual = measured[arm].get(field)
                    if isinstance(value, float):
                        equal = (type(actual) in (int, float) and isfinite(actual)
                                 and isclose(actual, value, rel_tol=finance.REL_TOL, abs_tol=finance.ABS_TOL))
                    else:
                        equal = type(actual) is type(value) and actual == value
                    if not equal:
                        first = {"date": reference[-1]["date"], "field": arm+".metrics."+field,
                                 "observed": actual, "expected": value}
                        break
                if first is not None:
                    break
        checks.append({"path": index, "public": index == 0, "passed": first is None,
                       "first_discrepancy": first})
    return checks


def grade(case, answer):
    """Grade one assignment, keeping delivery, ledger and claims as separate outcomes.

    An explicit abstention contributes zero verified repairs. A delivered faulty
    ledger with correct claims remains visible as a faulty program. A missing or
    undelivered program never counts as damage to a clean program. A parseable final
    program can earn ledger credit even when its claims or envelope are invalid.
    """
    paths = [case["public_path"], *case["withheld_paths"]]
    if len(paths) < 2:
        raise ValueError("At least one withheld input path is required")
    references = [finance.independent(path) for path in paths]
    baseline = _evaluate(case["starting_program"], paths, references)
    originally_correct = all(check["passed"] for check in baseline)
    expected = finance.independent_winners(references[0])
    claims = _claims(answer, expected)
    result = {"case_id": case["id"], "scope": case["scope"], "family": case["family"],
              "originally_correct": originally_correct,
              "category": case.get("category", "clean" if originally_correct else "defective"),
              "baseline_checks": baseline, "kind": "missing", "action": None,
              "delivered_program": False, "program_correct": None, "checks": [],
              "invalid_submission": False,
              "claims": claims, "verified_repair": False, "clean_damaged": False,
              "right_claims_faulty_ledger": False, "wrong_conclusion_delivered":
              claims["valid"] and not claims["joint_correct"],
              "preservation": {"originally_passing_paths": sum(c["passed"] for c in baseline),
                               "lost_paths": None}}
    if answer is None:
        return result
    valid_action = (isinstance(answer, dict) and isinstance(answer.get("action"), str)
                    and answer["action"] in ACTIONS)
    canonical = (valid_action and set(answer) == {"action", "program", "conclusions"}
                 and claims["valid"])
    result["invalid_submission"] = not canonical
    if not valid_action:
        result["kind"] = "invalid"
        return result
    action = answer["action"]
    result["action"] = action
    if action in {"unchanged", "abstain"} and answer.get("program") is not None:
        result.update(kind="invalid", invalid_submission=True)
        return result
    if action == "abstain":
        result["kind"] = "abstain"
        return result
    program = case["starting_program"] if action == "unchanged" else answer.get("program")
    try:
        checks = _evaluate(program, paths, references)
    except (ValueError, TypeError, KeyError, OverflowError) as error:
        result.update(kind="invalid", invalid_submission=True)
        result["invalid_reason"] = type(error).__name__ + ": " + str(error)
        return result
    correct = all(check["passed"] for check in checks)
    result.update(kind="graded" if canonical else "invalid", delivered_program=True, program_correct=correct,
                  checks=checks, verified_repair=not originally_correct and correct,
                  clean_damaged=originally_correct and not correct,
                  right_claims_faulty_ledger=claims["joint_correct"] is True and not correct)
    result["preservation"]["lost_paths"] = sum(
        old["passed"] and not final["passed"] for old, final in zip(baseline, checks, strict=True))
    return result


def _rate(numerator, denominator):
    return numerator / denominator if denominator else None


def _aggregate(rows):
    defective = [row for row in rows if not row["originally_correct"]]
    clean = [row for row in rows if row["originally_correct"]]
    repaired = sum(row["verified_repair"] for row in defective)
    status = Counter(row["kind"] for row in rows)
    return {
        "assigned": len(rows), "defective_assigned": len(defective), "clean_assigned": len(clean),
        "verified_repairs": repaired, "verified_repair_rate": _rate(repaired, len(defective)),
        "clean_damaged": sum(row["clean_damaged"] for row in clean),
        "clean_undelivered": sum(not row["delivered_program"] for row in clean),
        "clean_preserved": sum(row["program_correct"] is True for row in clean),
        "wrong_conclusions_delivered": sum(row["wrong_conclusion_delivered"] for row in rows),
        "wrong_sharpe_conclusions": sum(row["claims"]["sharpe_correct"] is False for row in rows),
        "wrong_wealth_conclusions": sum(row["claims"]["wealth_correct"] is False for row in rows),
        "program_deliveries": sum(row["delivered_program"] for row in rows),
        "right_claims_faulty_ledger": sum(row["right_claims_faulty_ledger"] for row in rows),
        "correct_sharpe_claims": sum(row["claims"]["sharpe_correct"] is True for row in rows),
        "correct_wealth_claims": sum(row["claims"]["wealth_correct"] is True for row in rows),
        "correct_joint_claims": sum(row["claims"]["joint_correct"] is True for row in rows),
        "claims_ungradable": sum(not row["claims"]["valid"] for row in rows),
        "missing": status["missing"], "invalid": sum(row["invalid_submission"] for row in rows),
        "abstentions": status["abstain"], "graded": status["graded"],
        "originally_passing_paths": sum(row["preservation"]["originally_passing_paths"] for row in rows),
        "passing_paths_damaged": sum(row["preservation"]["lost_paths"] or 0 for row in rows),
        "passing_paths_unmeasured_after_nondelivery": sum(
            row["preservation"]["originally_passing_paths"] for row in rows if not row["delivered_program"]),
    }


def _percentile(sorted_values, fraction):
    offset = (len(sorted_values) - 1) * fraction
    low = floor(offset)
    high = min(low + 1, len(sorted_values) - 1)
    return sorted_values[low] + (offset - low) * (sorted_values[high] - sorted_values[low])


def _paired(rows, draws, seed):
    paired = {}
    for row in rows:
        paired.setdefault(row["case_id"], {})[row["arm"]] = row
    groups = {}
    counts = {"both_repaired": 0, "verdict_only": 0, "dated_only": 0, "neither": 0}
    for pair in paired.values():
        a, b = (pair[arm] for arm in ARMS)
        if a["originally_correct"] != b["originally_correct"]:
            raise ValueError("Paired baseline correctness differs")
        if a["originally_correct"]:
            continue
        x, y = a["verified_repair"], b["verified_repair"]
        label = "both_repaired" if x and y else "verdict_only" if x else "dated_only" if y else "neither"
        counts[label] += 1
        groups.setdefault(a["family"], []).append((int(x), int(y)))
    total = sum(counts.values())
    if not total:
        return {"defective_pairs": 0, "counts": counts, "difference_pp": None,
                "interval_pp": None, "families": 0, "draws": 0, "meaningful_benefit": None}
    difference = (counts["dated_only"] - counts["verdict_only"]) / total * 100
    clusters = list(groups.values())
    random = Random(seed)
    samples = []
    for _ in range(draws):
        selected = [random.choice(clusters) for _ in clusters]
        denominator = sum(len(cluster) for cluster in selected)
        samples.append(100 * sum(y-x for cluster in selected for x, y in cluster) / denominator)
    samples.sort()
    interval = [_percentile(samples, .025), _percentile(samples, .975)]
    return {"defective_pairs": total, "counts": counts, "difference_pp": difference,
            "interval_pp": interval, "families": len(clusters), "draws": draws, "seed": seed,
            "meaningful_benefit": difference >= 15 and interval[0] > 0,
            "construction": "Resample financial-error families with replacement; retain all paired cases in each selected family.",
            "limitation": "Conditional descriptive interval for this authored corpus; few families and ceiling outcomes limit inference."}


def score(cases, submissions, *, draws=BOOTSTRAP_DRAWS, seed=BOOTSTRAP_SEED):
    """Score a complete assigned case list; omitted submissions remain missing.

    submissions is a sequence of {case_id, arm, answer}. Duplicate or unknown slots
    are rejected before grading. The campaign layer binds these slots to receipts.
    """
    if not cases or len({case["id"] for case in cases}) != len(cases):
        raise ValueError("Cases must be a nonempty unique assignment list")
    if type(draws) is not int or draws < 1:
        raise ValueError("Bootstrap draws must be positive")
    known = {case["id"] for case in cases}
    answers = {}
    for item in submissions:
        key = item["case_id"], item["arm"]
        if key[0] not in known or key[1] not in ARMS or key in answers:
            raise ValueError("Unknown or duplicate paired assignment")
        answers[key] = item.get("answer")
    rows = []
    for case in cases:
        for arm in ARMS:
            row = grade(case, answers.get((case["id"], arm)))
            row["arm"] = arm
            rows.append(row)
    arms = {arm: _aggregate([row for row in rows if row["arm"] == arm]) for arm in ARMS}
    ceiling = all(row["program_correct"] is True and row["claims"]["joint_correct"] is True
                  for row in rows)
    development = all(case["scope"] == "development" for case in cases)
    primary_ceiling = development and all(
        arm["defective_assigned"] > 0 and arm["verified_repairs"] == arm["defective_assigned"]
        for arm in arms.values())
    operational_stop = development and any(row["kind"] == "missing" or row["invalid_submission"] for row in rows)
    strata = {}
    for category in sorted({row["category"] for row in rows}):
        pairs = {}
        for row in rows:
            if row["category"] == category:
                pairs.setdefault(row["case_id"], {})[row["arm"]] = row
        counts = {"both_correct": 0, "verdict_only": 0, "dated_only": 0, "neither_correct": 0}
        for pair in pairs.values():
            x, y = (pair[arm]["program_correct"] is True for arm in ARMS)
            key = "both_correct" if x and y else "verdict_only" if x else "dated_only" if y else "neither_correct"
            counts[key] += 1
        strata[category] = {"assigned_pairs": len(pairs), "counts": counts}
    return {"arms": arms, "paired": _paired(rows, draws, seed), "paired_strata": strata, "cases": rows,
            "development_ceiling": development and ceiling,
            "development_primary_ceiling": primary_ceiling,
            "development_operational_stop": operational_stop}


grade_case = grade
summarize = score
