"""Source-engine books and isolated authored faults for the frozen error study.

This module deliberately does not import the separate measurement verifier.
The existing cost replay remains unmodified and is run on each candidate.
"""
from __future__ import annotations

from datetime import date, timedelta
import math
import re

from agenthon_financial.cost_books import CostBooks, _summaries, decision
from agenthon_financial.cost_verify import verify_cost_books
from agenthon_financial.reproduce import compare
from agenthon_financial.study import ROOT, books as source_books, require, timestamp
from agenthon_quant.records import digest, strict_json
from agenthon_quant.trading import opening_fill

ARMS = ("momentum20", "passive_mix")
CASES = ("clean", "future_close", "sale_fee_omitted", "cash_restart")
DECISION_FIELDS = ("arm", "date", "signal_session", "feature_cutoff", "decision_time",
                   "target_for_open", "execution_proxy_time", "execution_time")
PROTOCOL_PATH = ROOT / "studies/backtest_errors/protocol.json"


def load_inputs():
    """Hash-admit the study inputs and invoke the original admission pipeline."""
    protocol = strict_json(PROTOCOL_PATH.read_bytes())
    identities = {}
    for name, expected in protocol["inputs_sha256"].items():
        actual = digest((ROOT / name).read_bytes())
        require(actual == expected, f"Frozen backtest-error input differs: {name}")
        identities[name] = actual
    admitted = CostBooks()  # admitted_reference, read_verified and original checks
    grid = strict_json((ROOT / "reports/btc-cost-break-even-v1/grid.json").read_bytes())
    saved = [row for row in grid if row["lambda"] == protocol["cost"]["lambda"]]
    require(len(saved) == 1, "Expected exactly one frozen 0.40 grid row")
    return dict(protocol=protocol, spec=admitted.spec, rows=admitted.rows,
                features=admitted.features, weights=admitted.weights,
                frozen_grid_row=saved[0], input_sha256=identities,
                archived_base_decisions=[row for row in admitted._base_decisions if row[0] in ARMS])


def _experiment(inputs):
    spec = inputs["spec"]
    multiplier = inputs["protocol"]["cost"]["lambda"]
    delay, fee, slip = spec["scenarios"]["base"]
    require(delay == 5, "Study requires the frozen five-minute proxy")
    return {**spec, "arms": list(ARMS),
            "scenarios": {"cost_path": (delay, fee * multiplier, slip * multiplier)}}


def _opening_balances(entries, initial):
    balances = {}
    result = []
    for row in entries:
        cash, shares = balances.get(row["arm"], (initial, 0.0))
        result.append({**row, "before_cash": cash, "before_shares": shares,
                       "carried_cash": cash, "carried_shares": shares})
        balances[row["arm"]] = row["cash"], row["shares"]
    return result


def build(inputs, case_id="clean"):
    """Return complete daily books, preserving both source arms in every case.

    before_* are the balances actually supplied to the fill; carried_* are the
    preceding close balances, exposing a cash-restart's implicit conversion.
    """
    if case_id not in CASES:
        raise ValueError(f"Unknown authored case: {case_id}")
    spec = _experiment(inputs)
    rows, features, weights = (inputs[k] for k in ("rows", "features", "weights"))
    clean = _opening_balances(list(source_books(rows, features, weights, spec)),
                              spec["initial_cash"])
    if case_id == "clean":
        return clean
    first = next(i for i, row in enumerate(rows)
                 if row["date"] == f"{spec['evaluation_years'][0]}-01-01")
    _, fee_bps, slip_bps = spec["scenarios"]["cost_path"]
    cash = previous = peak = spec["initial_cash"]
    shares = 0.0
    authored = []
    clean_momentum = [row for row in clean if row["arm"] == "momentum20"]
    for index, template in zip(range(first, len(rows)), clean_momentum, strict=True):
        market = rows[index]
        day = market["date"]
        carried_cash, carried_shares = cash, shares
        if (case_id == "cash_restart" and day.endswith("-01-01")
                and int(day[:4]) > spec["evaluation_years"][0]):
            cash, shares = previous, 0.0
        before_cash, before_shares = cash, shares
        signal_index = index if case_id == "future_close" else index - 1
        target = features[signal_index]["targets"]["momentum20"]
        fee_rate = fee_bps / 10000
        if case_id == "sale_fee_omitted" and target == 0 and shares > 0:
            fee_rate = 0.0
        quote = market["price_5"]
        pretrade = cash + shares * quote
        cash, shares, quantity, fill, charge, drag = opening_fill(
            cash, shares, target, quote, fee_rate, slip_bps / 10000)
        equity = cash + shares * market["close"]
        peak = max(peak, equity)
        signal_day = rows[signal_index]["date"]
        cutoff_day = str(date.fromisoformat(signal_day) + timedelta(days=1))
        authored.append({**template, "signal_session": signal_day,
                         "feature_cutoff": (timestamp(cutoff_day, 0) if case_id == "future_close"
                                            else template["feature_cutoff"]),
                         "target_for_open": target, "before_cash": before_cash,
                         "before_shares": before_shares, "carried_cash": carried_cash,
                         "carried_shares": carried_shares, "cash": cash, "shares": shares,
                         "trade_quantity": quantity, "fill_price": fill, "fee": charge,
                         "slippage_cost": drag, "quoted_notional": abs(quantity) * quote,
                         "turnover": abs(quantity) * quote / pretrade,
                         "exposure": shares * market["close"] / equity, "equity": equity,
                         "pnl": equity - previous, "daily_return": equity / previous - 1,
                         "drawdown": 1 - equity / peak,
                         "execution_time": template["execution_proxy_time"] if quantity else None})
        previous = equity
    return authored + [row for row in clean if row["arm"] == "passive_mix"]


def _finite(value):
    if isinstance(value, dict):
        return all(_finite(v) for v in value.values())
    if isinstance(value, (list, tuple)):
        return all(_finite(v) for v in value)
    return not isinstance(value, float) or math.isfinite(value)



def _existing_decision_check(inputs, entries):
    """Apply CostBooks.evaluate's exact archived decision-signature comparison.

    Record its first difference without skipping the separately reported replay.
    """
    if "archived_base_decisions" not in inputs:
        return dict(status="not_applicable", reason="No admitted archived decision signatures supplied")
    expected = inputs["archived_base_decisions"]
    actual = [decision(row) for row in entries]
    for original, candidate in zip(expected, actual):
        if original != candidate:
            index = next(i for i, (a, b) in enumerate(zip(original, candidate, strict=True)) if a != b)
            return dict(status="failed", first_failure_date=candidate[1], arm=candidate[0],
                        field=DECISION_FIELDS[index], expected=original[index], actual=candidate[index],
                        detail="Decisions or timing differ from the original base ledger")
    if len(actual) != len(expected):
        tail = actual[len(expected):] or expected[len(actual):]
        return dict(status="failed", first_failure_date=tail[0][1], arm=tail[0][0],
                    field="row_count", expected=len(expected), actual=len(actual),
                    detail="Decisions or timing differ from the original base ledger")
    return dict(status="passed", decision_rows_matched=len(actual))


def evaluate(inputs, case_id="clean"):
    """Build, summarize and capture the actual existing financial replay result.

    Completion and finite summaries do not imply semantic acceptance. A replay
    rejection is returned as a concrete error rather than aborting all cases.
    """
    spec = _experiment(inputs)
    entries = build(inputs, case_id)
    decisions = _existing_decision_check(inputs, entries)
    portfolios = _summaries(entries, spec["initial_cash"])
    require(_finite(entries) and _finite(portfolios), "Nonfinite book or summary")
    undefined = [f"{arm}/{period}/sharpe" for arm, periods in portfolios.items()
                 for period, values in periods.items() if values["sharpe"] is None]
    try:
        checks = verify_cost_books(inputs["rows"], inputs["features"], inputs["weights"],
                                   spec, entries, portfolios,
                                   inputs["protocol"]["cost"]["lambda"])
    except ValueError as exc:
        message = str(exc)
        match = re.search(r"\b\d{4}-\d{2}-\d{2}\b", message)
        checks = dict(status="failed", error=message, detail=message,
                      first_failure_date=match.group() if match else None)
    frozen = None
    if case_id == "clean":
        expected = {arm: inputs["frozen_grid_row"]["portfolios"][arm] for arm in ARMS}
        require(compare(expected, portfolios), "Clean pooled/annual fields differ from frozen 0.40 grid")
        frozen = dict(status="passed", arms=list(ARMS),
                      period_summaries=sum(len(p) for p in portfolios.values()),
                      scope="all pooled and annual fields", comparison="original compare")
    invalid_information = next((row for row in entries
                                if row["feature_cutoff"] > row["decision_time"]), None)
    return dict(case=case_id, entries=entries, portfolios=portfolios,
                completion=dict(status="completed", finite_values=True,
                                undefined_metrics=undefined),
                existing_decision_check=decisions, existing_verification=checks, frozen_comparison=frozen,
                first_invalid_information=invalid_information)
