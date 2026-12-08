"""No-call comparators, kept private until their assigned stage is closed.

Both retain the starting ledger. Their claims differ: always passive on each
metric, or repeat the starting book's separately measured conclusions. Each
paired deliverable is graded by the unchanged independent scoring implementation.
"""
from studies.dated_discrepancy import finance, scoring
from . import provider

METHODS = ("always_passive", "repeat_starting_book")


def answer(case, method):
    if method not in METHODS:
        raise ValueError("Unknown baseline")
    conclusions = ({"sharpe": "passive", "wealth": "passive"} if method == "always_passive"
                   else finance.winners(finance.simulate(case["starting_program"], case["public_path"])))
    return dict(action="unchanged", program=None, conclusions=conclusions)


def evaluate(cases, *, scored_closed=False):
    """Return all assigned paired rows, with no filtering of wrong/undefined claims.

    This routine does not open files, call models, or publish. Scored evaluation
    is forbidden before close; development rows remain private campaign evidence.
    """
    if any(c["scope"] == "scored" for c in cases) and scored_closed is not True:
        raise ValueError("Scored baselines are sealed until scored close")
    results = {}
    for method in METHODS:
        rows = []
        for case in cases:
            for arm in provider.ARMS:
                rows.append({**scoring.grade(case, answer(case, method)), "arm": arm,
                             "slot": case["id"]+"."+arm})
        results[method] = dict(rows=rows, aggregate=scoring._aggregate(rows),
                               generated_model_observations=0)
    return results
