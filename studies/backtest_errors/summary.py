"""Compare conditional rankings and retain the two kinds of first divergence."""
from __future__ import annotations

from math import isclose, isfinite


def gap(active, passive):
    if active is None or passive is None or not all(map(isfinite, (active, passive))):
        return None
    return active - passive


def ranking(delta, epsilon):
    if delta is None or not isfinite(delta):
        return "undefined"
    if abs(delta) <= epsilon:
        return "tie"
    return "momentum" if delta > 0 else "passive"


def rank_change(clean_rank, candidate_rank):
    if "undefined" in (clean_rank, candidate_rank):
        return "undefined"
    if clean_rank == candidate_rank:
        return "unchanged"
    if "tie" in (clean_rank, candidate_rank):
        return "to_or_from_tie"
    return "reversal"


# First *economic* difference excludes bookkeeping labels and signal timestamps.
# Even with future information, a target and the resulting trade can agree.
ECONOMIC_FIELDS = ("before_cash", "before_shares", "target_for_open", "trade_quantity",
                   "fill_price", "fee", "slippage_cost", "cash", "shares", "equity")
EVENT_FIELDS = ("date", "signal_session", "feature_cutoff", "decision_time", "execution_proxy_time",
                "execution_time", "carried_cash", "carried_shares", "before_cash", "before_shares",
                "quote", "close", "target_for_open", "trade_quantity", "fill_price", "fee",
                "slippage_cost", "cash", "shares", "exposure", "equity")


def changed(a, b, field, tolerances):
    if a is None or b is None or field == "target_for_open":
        return a != b
    return not isclose(a, b, rel_tol=tolerances["relative"], abs_tol=tolerances["absolute"])


def first_economic_change(control, candidate, tolerances):
    for clean, observed in zip(control, candidate, strict=True):
        if clean["date"] != observed["date"]:
            raise ValueError("The paired books have different dates")
        fields = [k for k in ECONOMIC_FIELDS if changed(clean[k], observed[k], k, tolerances)]
        if fields:
            return {"date": clean["date"], "different_fields": fields,
                    "correct": snapshot(clean), "candidate": snapshot(observed)}
    return None


def snapshot(row):
    return {k: row[k] for k in EVENT_FIELDS}


def case_row(case, portfolios, rules, clean_ranks):
    active, passive = (portfolios[a]["pooled"] for a in ("momentum20", "passive_mix"))
    delta_s = gap(active["sharpe"], passive["sharpe"])
    delta_w = gap(active["ending_equity"], passive["ending_equity"])
    rs = ranking(delta_s, rules["sharpe_rank_epsilon"])
    rw = ranking(delta_w, rules["wealth_rank_epsilon_usd"])
    result = dict(case_id=case, delta_sharpe=delta_s, sharpe_rank=rs,
                  sharpe_rank_change=rank_change(clean_ranks[0], rs) if clean_ranks else "reference",
                  delta_wealth_usd=delta_w, wealth_rank=rw,
                  wealth_rank_change=rank_change(clean_ranks[1], rw) if clean_ranks else "reference")
    for label, metrics in (("momentum", active), ("passive", passive)):
        for field in ("sharpe", "ending_equity", "max_drawdown", "mean_close_exposure",
                      "trade_events", "turnover", "fees", "slippage_cost"):
            result[f"{label}_{field}"] = metrics[field]
    return result
