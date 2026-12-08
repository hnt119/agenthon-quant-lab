"""Freeze fresh authored financial cases before any model assignments.

Selection uses only starting-book numerical validity and its primary winner, never
model responses or proposed repairs. Private seeds, held paths and labels remain
outside the checkout. This samples authored repair problems, not agent error rates.
"""
from __future__ import annotations

import argparse
from collections import Counter
from copy import deepcopy
from datetime import date, timedelta
import hashlib
import json
import math
import os
from pathlib import Path
import random
import secrets

from . import finance

FAMILIES = (
    ("signal_comparison", "comparison", ("lt", "ge")),
    ("transaction_charge", "fee_sides", ("buy", "sell")),
    ("slippage_direction", "slippage", ("favorable", "none")),
    ("initial_return", "return_origin", ("first_close",)),
    ("valuation", "mark", ("open", "fill")),
    ("passive_rebalancing", "passive_schedule", ("daily", "initial_only")),
)
MAX_ATTEMPTS_PER_SLOT = 600
SCHEMA_VERSION = 1


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def identity(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def _random(seed, label):
    material = hashlib.sha256((seed + ":" + label).encode()).digest()
    return random.Random(int.from_bytes(material, "big"))


def _write(path, value):
    # Exclusive creation protects a previously frozen bundle.
    with path.open("x") as stream:
        os.chmod(path, 0o600)
        stream.write(json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n")


def make_path(seed, label, lookback, passive_weight, *, variant=0, evaluation_days=96):
    """Generate a bounded, explicitly synthetic path with gaps and year carry.

    Bars are contiguous daily observations. Prices are quote/closing proxies with
    a known UTC information cutoff. Multiple regimes exercise entries, exits,
    unchanged positions and explicit comparator rebalances.
    """
    rng = _random(seed, label)
    warmup = max(lookback + 3, 42)
    total = warmup + evaluation_days
    first = date(2019, 11, 1) - timedelta(days=warmup)
    evaluation = first + timedelta(days=warmup)
    close = rng.uniform(70, 170)
    bars = []
    trend = rng.uniform(-0.007, 0.007)
    scale = rng.uniform(0.012, 0.060)
    for index in range(total):
        if index % 13 == 0:
            trend = rng.uniform(-0.011, 0.011)
        opening = close * math.exp(rng.gauss(0, scale * 0.45))
        shock = rng.gauss(trend, scale)
        if variant == 1 and index == warmup:
            shock += rng.choice((-1, 1)) * 0.14
        if variant == 2 and index % 17 == 0:
            shock += rng.choice((-1, 1)) * 0.11
        close = opening * math.exp(shock)
        bars.append({"date": str(first + timedelta(days=index)),
                     "open": round(opening, 8), "close": round(close, 8)})
    days = [row["date"] for row in bars[warmup:]]
    return {"synthetic": True, "initial_cash": 10000,
            "fee_bps": rng.choice((15, 25, 40, 75, 100)),
            "slippage_bps": rng.choice((4, 8, 15, 25)),
            "lookback": lookback, "passive_weight": passive_weight,
            "rebalance_dates": days[::21], "evaluation_start": str(evaluation),
            "bars": bars}


def _program(path):
    return finance.clean_program(path)


def _classify(program, path):
    expected = finance.independent(path)
    actual = finance.simulate(program, path)
    truth = finance.independent_winners(expected)
    observed = finance.winners(actual)
    invalid = finance.discrepancy(actual, expected)
    valid_ranks = {"active", "passive"}
    a, b = truth["sharpe"], observed["sharpe"]
    if not invalid:
        category = "clean"
    elif a in valid_ranks and b in valid_ranks:
        category = "reversing_defect" if a != b else "preserving_defect"
    else:
        category = "undefined_or_tied"
    return category, truth, observed, invalid


def _contract(path):
    return {key: deepcopy(value) for key, value in path.items() if key not in ("id", "bars")}


def _slot(seed, scope, family_index, slot, category, attempts):
    family, field, alternatives = FAMILIES[family_index]
    ordinal = family_index * 4 + slot
    lookback = (2 + ordinal) if scope == "scored" else (32 + family_index)
    weight = round(0.25 + ((ordinal * 7 + family_index) % 11) * 0.04, 2)
    case_id = ("E" if scope == "scored" else "D") + f"{ordinal + 1:02d}"
    for attempt in range(MAX_ATTEMPTS_PER_SLOT):
        label = f"{case_id}-public-attempt-{attempt:03d}"
        days = 32 if family == "initial_return" else 96
        path = make_path(seed, label, lookback, weight, variant=attempt % 3, evaluation_days=days)
        starting = _program(path)
        if category != "clean":
            starting[field] = alternatives[attempt % len(alternatives)]
        actual_category, truth, observed, discrepancy = _classify(starting, path)
        record = {"case_id": case_id, "attempt": attempt, "family": family,
                  "requested": category, "category": actual_category,
                  "starting_program": starting, "public_path": path,
                  "correct_public_conclusion": truth, "starting_public_conclusion": observed,
                  "first_discrepancy": discrepancy,
                  "accepted": actual_category == category}
        attempts.append(record)
        if actual_category != category:
            continue
        held = [make_path(seed, f"{case_id}-candidate-{attempt}-withheld-{i}", lookback, weight, variant=i, evaluation_days=days)
                for i in range(3)]
        for probe in held:
            probe.update(_contract(path))
        # A withheld equality boundary distinguishes strict momentum from >=.
        first_eval = next(i for i, bar in enumerate(held[0]["bars"])
                          if bar["date"] == held[0]["evaluation_start"])
        edge = first_eval + 14
        held[0]["bars"][edge]["close"] = held[0]["bars"][edge-lookback]["close"]
        held_failures = [finance.discrepancy(finance.simulate(starting, probe), finance.independent(probe)) is not None
                         for probe in held]
        if category != "clean" and not any(held_failures):
            record["accepted"] = False
            record["reason"] = "No withheld numerical failure"
            record["withheld_paths"] = held
            continue
        case = {"id": case_id, "scope": scope, "family": family,
                "starting_program": starting, "contract": _contract(path),
                "public_path": path, "withheld_paths": held,
                "category": category, "correct_public_conclusion": truth,
                "starting_public_conclusion": observed, "first_discrepancy": discrepancy,
                "withheld_baseline_failures": held_failures}
        # Correct witness uses each path's declared legitimate strategy constants.
        for probe in [path] + held:
            if finance.discrepancy(finance.simulate(_program(probe), probe), finance.independent(probe)):
                raise ValueError("Independent clean witness failed: " + case_id)
        return case
    raise ValueError(f"Bounded selection exhausted for {case_id} ({family}, {category})")


def collect(seed, attempts=None):
    """Create all cases before conditions; return every attempted starting book."""
    if not isinstance(seed, str) or len(seed) < 16:
        raise ValueError("A private seed of at least 16 characters is required")
    attempts = [] if attempts is None else attempts
    cases = []
    categories = ("reversing_defect", "reversing_defect", "preserving_defect", "clean")
    for family_index in range(len(FAMILIES)):
        for slot, category in enumerate(categories):
            cases.append(_slot(seed, "scored", family_index, slot, category, attempts))
    for family_index in range(len(FAMILIES)):
        category = ("reversing_defect", "reversing_defect", "preserving_defect",
                    "preserving_defect", "preserving_defect", "clean")[family_index]
        cases.append(_slot(seed, "development", family_index, 0, category, attempts))
    if len({identity(c["starting_program"]) for c in cases}) != len(cases):
        raise ValueError("Duplicate starting program across development or scored cases")
    path_hashes = [identity(path) for c in cases for path in [c["public_path"]] + c["withheld_paths"]]
    if len(path_hashes) != len(set(path_hashes)):
        raise ValueError("Repeated market path")
    if {c["correct_public_conclusion"]["sharpe"] for c in cases if c["scope"] == "scored"} != {"active", "passive"}:
        raise ValueError("The scored collection must include different correct Sharpe winners")
    return {"schema_version": SCHEMA_VERSION, "synthetic": True, "cases": cases,
            "attempts": attempts}


def projection(bundle):
    """A public commitment deliberately omitting case labels and hidden inputs."""
    cases = bundle["cases"]
    return {"schema_version": SCHEMA_VERSION, "synthetic": True,
            "selection": {"attempt_limit_per_slot": MAX_ATTEMPTS_PER_SLOT,
                          "attempted": len(bundle["attempts"]), "accepted": len(cases),
                          "rule": "Starting public-path clean-contract validity and primary Sharpe rank; before paired assignment or model observations"},
            "counts": {scope: dict(Counter(c["category"] for c in cases if c["scope"] == scope))
                       for scope in ("development", "scored")},
            "families": [family[0] for family in FAMILIES],
            "cases": [{"id": c["id"], "scope": c["scope"],
                       "case_sha256": identity(c), "starting_program_sha256": identity(c["starting_program"]),
                       "public_path_sha256": identity(c["public_path"]),
                       "withheld_path_sha256": [identity(p) for p in c["withheld_paths"]]}
                      for c in cases],
            "attempts_sha256": identity(bundle["attempts"])}


def build(private_dir, seed=None):
    """Write a fresh private bundle outside Git and return its public commitment."""
    destination = Path(private_dir).expanduser().resolve()
    if destination.exists():
        raise FileExistsError("Use a fresh private collection directory")
    repo = Path(__file__).resolve().parents[2]
    if destination == repo or repo in destination.parents:
        raise ValueError("Private corpus must be outside the checkout")
    private_seed = seed or secrets.token_hex(32)
    destination.mkdir(parents=True, mode=0o700)
    os.chmod(destination, 0o700)
    _write(destination / "seed.json", {"seed": private_seed})
    attempts = []
    try:
        bundle = collect(private_seed, attempts)
    except Exception as exc:
        _write(destination / "attempts.json", attempts)
        _write(destination / "failed.json", {"status": "collection_failed", "reason": str(exc),
                                            "attempted": len(attempts)})
        raise
    _write(destination / "corpus.json", {k: v for k, v in bundle.items() if k != "attempts"})
    _write(destination / "attempts.json", bundle["attempts"])
    manifest = projection(bundle)
    _write(destination / "manifest.json", manifest)
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private-dir", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(build(args.private_dir), indent=2, sort_keys=True))
