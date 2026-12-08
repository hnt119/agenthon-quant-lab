"""Compare a supplied daily ledger with independent Decimal contract accounting."""
from datetime import date
from hashlib import sha256
import json
import math
from pathlib import Path

from studies.dated_discrepancy import finance

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = "ledger-review-v1"


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(value):
    return sha256(canonical(value)).hexdigest()


def implementation():
    paths = ("studies/ledger_review/checker.py", "studies/dated_discrepancy/finance.py",
             "src/agenthon_quant/trading.py")
    return {p: sha256((ROOT/p).read_bytes()).hexdigest() for p in paths}


def review(contract, ledger):
    """Check every supplied account/date/field, without executing candidate code.

    A contract uses the public dated-finance input schema. Financial semantics
    remain the original independent Decimal reconstruction. Row order is ignored;
    duplicate, missing, extra or misaligned observations fail coverage. Thresholds
    are fixed and visible; they cannot be relaxed via a candidate or CLI option.
    """
    if not isinstance(contract, dict):
        raise ValueError("Contract must be a JSON object")
    required = {"initial_cash", "fee_bps", "slippage_bps", "lookback", "passive_weight",
                "rebalance_dates", "evaluation_start", "bars"}
    optional = {"synthetic", "id", "comparison", "fee_basis", "fee_sides"}
    if not required <= set(contract) or set(contract) - required - optional:
        raise ValueError("Contract requires the documented fields and no unsupported accounting assumptions")
    if not isinstance(contract["bars"], list) or any(not isinstance(row, dict) or set(row) != {"date", "open", "close"} for row in contract["bars"]):
        raise ValueError("Each contract bar requires exactly date, open and close; unsupported price-side assumptions are rejected")
    # Validate stated inputs and accounting assumptions before examining answers.
    try:
        reference = finance.independent(contract)
    except ArithmeticError as error:
        raise ValueError("Contract arithmetic is outside finite supported bounds") from error
    if any(type(value) in (int, float) and not math.isfinite(value) for row in reference for value in row.values()):
        raise ValueError("Contract arithmetic is outside finite supported bounds")
    expected = {(r["date"], r["arm"]): r for r in reference}
    source_ledger = ledger
    issues, lookup = [], {}
    malformed = False
    def issue(day, arm, field, observed, correct, *, present=True):
        issues.append(dict(date=day, account=arm, field=field, observed=observed,
                           correct=correct, observed_present=present))
    if not isinstance(ledger, list):
        issue(reference[0]["date"], "active", "coverage", type(ledger).__name__, "array of daily rows")
        ledger = []
        malformed = True
    for row in ledger:
        if not isinstance(row, dict):
            issue(reference[0]["date"], "active", "coverage", type(row).__name__, "object row")
            malformed = True
            continue
        day, arm = row.get("date"), row.get("arm")
        try:
            valid_day = isinstance(day, str) and date.fromisoformat(day).isoformat() == day
        except ValueError:
            valid_day = False
        if not valid_day or arm not in finance.ARMS:
            issue(reference[0]["date"], "active", "coverage", {"date": day, "arm": arm}, "valid ISO date and active/passive account")
            malformed = True
            continue
        key = day, arm
        if key in lookup:
            issue(day, arm, "coverage", "duplicate daily row", "exactly one daily row")
            malformed = True
            continue
        lookup[key] = row
        if key not in expected:
            issue(day, arm, "coverage", "unexpected daily row", "no row outside the declared evaluation calendar")
            malformed = True
    for key, desired in expected.items():
        day, arm = key
        candidate = lookup.get(key)
        if candidate is None:
            issue(day, arm, "coverage", None, "exactly one daily row", present=False)
            malformed = True
            continue
        extras = sorted(set(candidate) - set(desired))
        if extras:
            issue(day, arm, "schema", extras, "only the documented ledger fields")
            malformed = True
        for field, value in desired.items():
            observed = candidate.get(field)
            if type(value) in (int, float):
                equal = (type(observed) in (int, float) and math.isfinite(observed) and
                         math.isclose(observed, value, rel_tol=finance.REL_TOL, abs_tol=finance.ABS_TOL))
            else:
                equal = field in candidate and type(observed) is type(value) and observed == value
            if not equal:
                safe = observed if not isinstance(observed, float) or math.isfinite(observed) else str(observed)
                issue(day, arm, field, safe, value, present=field in candidate)
    field_order = {key: i for i, key in enumerate(reference[0])}
    correct_winners = finance.independent_winners(reference)
    correct_metrics = finance.independent_metrics(reference)
    observed_metrics = observed_winners = None
    # This is the ranking implied by submitted daily returns/endpoints. Its
    # availability never turns an invalid accounting ledger into a passing one.
    if not malformed:
        try:
            ordered = sorted(ledger, key=lambda r: (r["date"], r["arm"]))
            observed_metrics = finance.metrics(ordered)
            observed_winners = finance.winners(ordered)
            for metric in ("sharpe", "wealth"):
                if observed_winners[metric] != correct_winners[metric]:
                    issue(max(r["date"] for r in reference), "active", "metrics."+metric+"_leader",
                          observed_winners[metric], correct_winners[metric])
            for arm in finance.ARMS:
                for field, correct in correct_metrics[arm].items():
                    observed = observed_metrics[arm][field]
                    if type(correct) in (int, float):
                        equal = type(observed) in (int, float) and math.isfinite(observed) and math.isclose(observed, correct, rel_tol=finance.REL_TOL, abs_tol=finance.ABS_TOL)
                    else:
                        equal = type(observed) is type(correct) and observed == correct
                    if not equal:
                        issue(max(r["date"] for r in reference), arm, "metrics."+field, observed, correct)
        except (ValueError, TypeError, KeyError, ArithmeticError):
            observed_metrics = observed_winners = None
            issue(max(r["date"] for r in reference), "active", "metrics", "not computable", "finite independently reconciled summaries")
    issues.sort(key=lambda i: (i["date"], finance.ARMS.index(i["account"]),
                              len(field_order) if i["field"].startswith("metrics") else field_order.get(i["field"], -1)))
    return dict(schema=SCHEMA, verdict="failed" if issues else "passed",
                first_discrepancy=issues[0] if issues else None, mismatching_fields=len(issues),
                coverage=dict(expected_rows=len(reference), supplied_rows=len(source_ledger) if isinstance(source_ledger, list) else None,
                              aligned_rows=sum(key in expected for key in lookup), valid=not malformed),
                financial_conclusion=dict(status="abstained" if issues else "reconciled",
                    leaders=None if issues else observed_winners,
                    basis="Mechanically derived from submitted metrics only after complete independent row and summary reconciliation",
                    reason="Incorrect, missing, invalid or unreconciled ledger; withhold investment ranking" if issues else None),
                ranking_impact_kind="diagnostic_only_not_a_publishable_conclusion",
                ranking_impact={metric: dict(correct=correct_winners[metric],
                    observed=observed_winners[metric] if observed_winners else None,
                    correct_values={arm: correct_metrics[arm][metric] for arm in finance.ARMS},
                    observed_values={arm: observed_metrics[arm][metric] for arm in finance.ARMS} if observed_metrics else None,
                    changed=observed_winners[metric] != correct_winners[metric] if observed_winners else None)
                    for metric in ("sharpe", "wealth")},
                acceptance=dict(absolute_tolerance=finance.ABS_TOL, relative_tolerance=finance.REL_TOL,
                                numeric_rule="abs(observed-correct) <= max(abs_tol, rel_tol*max(abs(observed),abs(correct)))",
                                nonnumeric_rule="exact value and type; every required field present"),
                scope=dict(kind="offline supplied-input accounting verification", accounts=list(finance.ARMS),
                           first_date=min(r["date"] for r in reference), last_date=max(r["date"] for r in reference),
                           contract=finance.contract_text(contract),
                           limits="Checks only supplied prices, calendar and declared contract. Does not establish data authenticity, executable-code correctness on other inputs, or future profitability.",
                           ranking="Observed leaders are implied by submitted daily returns and terminal equity, even when those fields fail accounting checks."),
                inputs=dict(contract_sha256=digest(contract), ledger_sha256=digest(source_ledger)),
                implementation=implementation())
