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

from studies.dated_discrepancy import finance
from . import provider

FAMILIES = (
    ("signal_comparison", "comparison", ("lt", "ge")),
    ("transaction_charge", "fee_sides", ("buy", "sell")),
    ("slippage_direction", "slippage", ("favorable", "none")),
    ("initial_return", "return_origin", ("first_close",)),
    ("valuation", "mark", ("open", "fill")),
    ("passive_rebalancing", "passive_schedule", ("daily", "initial_only")),
)
MAX_ATTEMPTS_PER_SLOT = 1800
SCHEMA_VERSION = 2
OLD_REGISTER = Path(__file__).resolve().parents[1] / "dated_discrepancy/registration.json"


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


def make_path(seed, label, lookback, passive_weight, *, variant=0, evaluation_days=48):
    """Generate a bounded, explicitly synthetic path with gaps and year carry.

    Bars are contiguous daily observations. Prices are quote/closing proxies with
    a known UTC information cutoff. Multiple regimes exercise entries, exits,
    unchanged positions and explicit comparator rebalances.
    """
    rng = _random(seed, label)
    warmup = max(lookback + 3, 42)
    total = warmup + evaluation_days
    first = date(2022, 11, 15) - timedelta(days=warmup)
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
            "rebalance_dates": days[::rng.choice((7, 11, 17))], "evaluation_start": str(evaluation),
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


def allocation(seed, scope):
    """Private balanced role and parameter permutation independent of family.

    Public constants must not decode family/category or desired correct winners.
    The secret draw is committed by the frozen bundle, never exposed in prompts.
    """
    count = 24 if scope == "scored" else 6
    rng = _random(seed, "allocation-" + scope)
    lookbacks = list(range(37, 61)) if scope == "scored" else list(range(26, 32))
    rng.shuffle(lookbacks)
    leaders = ["active"] * (count//2) + ["passive"] * (count//2)
    rng.shuffle(leaders)
    comparisons = ["gt", "lt", "ge"] * (count//3)
    bases = ["fill", "quote"] * (count//2)
    rng.shuffle(comparisons)
    rng.shuffle(bases)
    plans = []
    for i in range(count):
        plans.append(dict(lookback=lookbacks[i], weight=round(rng.uniform(.20, .80), 5),
                          desired=leaders[i], comparison=comparisons[i], fee_basis=bases[i],
                          evaluation_days=rng.choice((28, 32, 36)), disagreement=False))
    # Each scope has both directions of Sharpe-versus-wealth disagreement.
    for leader in ("active", "passive"):
        rng.choice([p for p in plans if p["desired"] == leader])["disagreement"] = True
    return plans


def _slot(seed, scope, family_index, slot, category, attempts, plan):
    family, field, alternatives = FAMILIES[family_index]
    ordinal = family_index * 4 + slot
    lookback, weight = plan["lookback"], plan["weight"]
    case_id = ("E" if scope == "scored" else "D") + identity([seed, scope, ordinal])[:12]
    offset = sum(a["case_id"] == case_id for a in attempts)
    for attempt in range(offset, MAX_ATTEMPTS_PER_SLOT):
        label = f"{case_id}-public-attempt-{attempt:03d}"
        days = plan["evaluation_days"]
        path = make_path(seed, label, lookback, weight, variant=attempt % 3, evaluation_days=days)
        # Contract variation changes legitimate rule choices, not merely random prices.
        path.update(comparison=plan["comparison"],
                    fee_basis=plan["fee_basis"],
                    fee_sides="both")
        starting = _program(path)
        if category != "clean":
            starting[field] = ([v for v in alternatives if v != starting[field]] or ["gt"])[attempt % len([v for v in alternatives if v != starting[field]] or ["gt"])]
        actual_category, truth, observed, discrepancy = _classify(starting, path)
        record = {"case_id": case_id, "attempt": attempt, "family": family,
                  "requested": category, "category": actual_category,
                  "starting_program": starting, "public_path": path,
                  "correct_public_conclusion": truth, "starting_public_conclusion": observed,
                  "first_discrepancy": discrepancy,
                  "accepted": actual_category == category}
        record["sequence"] = len(attempts)
        attempts.append(record)
        if (actual_category != category or truth["sharpe"] not in {"active", "passive"} or
                truth["wealth"] not in {"active", "passive"} or
                (plan["desired"] is not None and truth["sharpe"] != plan["desired"]) or
                (plan["disagreement"] and truth["wealth"] == truth["sharpe"])):
            record["accepted"] = False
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
        from .registry import packets
        # A local byte bound is checked without a provider request. Exact provider
        # input counts remain the recorder's pre-dispatch gate.
        requests = [provider.request(text) for text in packets(case).values()]
        if any(len(provider.canonical(r)) > min(provider.MAX_REQUEST_BYTES, 21000) for r in requests):
            record["accepted"] = False
            record["reason"] = "local_request_byte_bound"
            continue
        return case
    raise ValueError(f"Bounded selection exhausted for {case_id} ({family}, {category})")


def collect(seed, attempts=None):
    """Create all cases before conditions; return every attempted starting book."""
    if not isinstance(seed, str) or len(seed) < 16:
        raise ValueError("A private seed of at least 16 characters is required")
    attempts = [] if attempts is None else attempts
    cases = []
    plans = {scope: allocation(seed, scope) for scope in ("development", "scored")}
    for rows in plans.values():
        for plan in rows:
            plan.update(desired=None, disagreement=False)
    categories = ("reversing_defect", "reversing_defect", "preserving_defect", "clean")
    for family_index in range(len(FAMILIES)):
        for slot, category in enumerate(categories):
            cases.append(_slot(seed, "scored", family_index, slot, category, attempts, plans["scored"][family_index*4+slot]))
    for family_index in range(len(FAMILIES)):
        category = ("reversing_defect", "reversing_defect", "preserving_defect",
                    "preserving_defect", "preserving_defect", "clean")[family_index]
        cases.append(_slot(seed, "development", family_index, 0, category, attempts, plans["development"][family_index]))
    # Balance at collection level. Beneficial omissions can produce only one
    # direction of reversal, so do not impose infeasible roles on each family.
    # Repairable/clean slots are resampled without consulting any model output.
    for scope in ("development", "scored"):
        indices = [i for i, c in enumerate(cases) if c["scope"] == scope]
        rng = _random(seed, "rebalance-" + scope)
        target = len(indices)//2
        def replace_at(index, desired, disagreement=False):
            old = cases[index]
            family_index = [f[0] for f in FAMILIES].index(old["family"])
            position = (index if scope == "scored" else family_index)
            slot = position % 4 if scope == "scored" else 0
            plan = dict(plans[scope][position], desired=desired, disagreement=disagreement)
            try:
                replacement = _slot(seed, scope, family_index, slot, old["category"], attempts, plan)
            except ValueError:
                return False
            for record in attempts:
                if record["case_id"] == old["id"] and record["accepted"] and record["public_path"] == old["public_path"]:
                    record.update(accepted=False, reason="predeclared_collection_role_balance")
            cases[index] = replacement
            return True
        for _ in range(len(indices)):
            active = sum(cases[i]["correct_public_conclusion"]["sharpe"] == "active" for i in indices)
            if active == target:
                break
            desired = "active" if active < target else "passive"
            choices = [i for i in indices if cases[i]["correct_public_conclusion"]["sharpe"] != desired]
            rng.shuffle(choices)
            # Flexible slots first; reversing slots remain eligible if required.
            choices.sort(key=lambda i: cases[i]["category"] == "reversing_defect")
            if not any(replace_at(i, desired) for i in choices):
                raise ValueError("Bounded collection role balancing exhausted")
        for leader in ("active", "passive"):
            if any(cases[i]["correct_public_conclusion"] == {"sharpe": leader, "wealth": "passive" if leader == "active" else "active"} for i in indices):
                continue
            choices = [i for i in indices if cases[i]["correct_public_conclusion"]["sharpe"] == leader]
            rng.shuffle(choices)
            choices.sort(key=lambda i: cases[i]["category"] == "reversing_defect")
            if not any(replace_at(i, leader, True) for i in choices):
                raise ValueError("Bounded joint disagreement selection exhausted")
    validate_collection(cases)
    return {"schema_version": SCHEMA_VERSION, "synthetic": True, "cases": cases,
            "attempts": attempts}


def validate_collection(cases):
    """Check independent witnesses, fresh commitments and winner-role coverage."""
    old = json.loads(OLD_REGISTER.read_bytes())["corpus"]["cases"]
    forbidden_programs = {c["starting_program_sha256"] for c in old}
    forbidden_paths = {h for c in old for h in [c["public_path_sha256"], *c["withheld_path_sha256"]]}
    programs = [identity(c["starting_program"]) for c in cases]
    paths = [identity(p) for c in cases for p in [c["public_path"], *c["withheld_paths"]]]
    if len(set(programs)) != len(programs) or set(programs) & forbidden_programs:
        raise ValueError("Duplicate or previously committed starting program")
    if len(set(paths)) != len(paths) or set(paths) & forbidden_paths:
        raise ValueError("Duplicate or previously committed market path")
    for case in cases:
        probes = [case["public_path"], *case["withheld_paths"]]
        if len(probes) != 4 or any(_contract(p) != case["contract"] for p in probes):
            raise ValueError("Expected one public and three held paths under one contract")
        category, truth, observed, issue = _classify(case["starting_program"], probes[0])
        if (category != case["category"] or truth != case["correct_public_conclusion"] or
                observed != case["starting_public_conclusion"] or issue != case["first_discrepancy"]):
            raise ValueError("Independent case classification mismatch")
        held_failures = [finance.discrepancy(finance.simulate(case["starting_program"], p), finance.independent(p)) is not None for p in probes[1:]]
        if held_failures != case["withheld_baseline_failures"] or (category != "clean" and not any(held_failures)):
            raise ValueError("Held baseline mismatch")
        for probe in probes:
            if finance.discrepancy(finance.simulate(_program(probe), probe), finance.independent(probe)):
                raise ValueError("Independent clean witness failed")
    for scope in ("development", "scored"):
        subset = [c for c in cases if c["scope"] == scope]
        expected = ({"reversing_defect": 2, "preserving_defect": 3, "clean": 1} if scope == "development"
                    else {"reversing_defect": 12, "preserving_defect": 6, "clean": 6})
        if dict(Counter(c["category"] for c in subset)) != expected:
            raise ValueError("Incorrect collection categories")
        for family_index, family in enumerate(FAMILIES):
            group = [c for c in subset if c["family"] == family[0]]
            expected_family = ({"reversing_defect": 2, "preserving_defect": 1, "clean": 1} if scope == "scored" else
                               {("reversing_defect", "reversing_defect", "preserving_defect", "preserving_defect", "preserving_defect", "clean")[family_index]: 1})
            if dict(Counter(c["category"] for c in group)) != expected_family:
                raise ValueError("Family-by-category allocation mismatch")
        for metric in ("sharpe", "wealth"):
            if {c["correct_public_conclusion"][metric] for c in subset} != {"active", "passive"}:
                raise ValueError("Missing winner role parity")
        if sum(c["correct_public_conclusion"]["sharpe"] == "active" for c in subset) != len(subset)//2:
            raise ValueError("Correct Sharpe roles must be balanced")
        for leader in ("active", "passive"):
            if not any(c["correct_public_conclusion"]["sharpe"] == leader and c["correct_public_conclusion"]["wealth"] != leader for c in subset):
                raise ValueError("Missing bidirectional joint conclusion disagreement")
    return True


def projection(bundle):
    """Only commitments and predeclared aggregate counts; no per-case labels."""
    cases = bundle["cases"]
    return dict(schema_version=SCHEMA_VERSION, synthetic=True,
                selection=dict(attempt_limit_per_slot=MAX_ATTEMPTS_PER_SLOT,
                               rule="Predeclared starting validity and leader balance; zero model observations"),
                counts={scope: dict(Counter(c["category"] for c in cases if c["scope"] == scope))
                        for scope in ("development", "scored")},
                families=[f[0] for f in FAMILIES],
                cases=[dict(id=c["id"], scope=c["scope"], case_sha256=identity(c),
                            starting_program_sha256=identity(c["starting_program"]),
                            public_path_sha256=identity(c["public_path"]),
                            withheld_path_sha256=[identity(p) for p in c["withheld_paths"]]) for c in sorted(cases, key=lambda c: c["id"])],
                attempts_sha256=identity(bundle["attempts"]))


def build(private_dir, seed=None):
    """Parent-operated generation only; split files enforce stage-selective reads."""
    destination = Path(private_dir).expanduser().resolve()
    repo = Path(__file__).resolve().parents[2]
    if destination == repo or repo in destination.parents:
        raise ValueError("Private corpus must be outside the checkout")
    if destination.exists():
        raise FileExistsError("Use a fresh private collection directory")
    destination.mkdir(parents=True, mode=0o700)
    os.chmod(destination, 0o700)
    private_seed = seed or secrets.token_hex(32)
    _write(destination / "seed.json", {"seed": private_seed})
    attempts = []
    try:
        bundle = collect(private_seed, attempts)
    except Exception:
        _write(destination / "attempts.json", attempts)
        _write(destination / "failed.json", {"status": "collection_failed"})
        raise
    for scope in ("development", "scored"):
        folder = destination / scope
        folder.mkdir(mode=0o700)
        _write(folder / "corpus.json", {"schema_version": SCHEMA_VERSION,
                                      "cases": [c for c in bundle["cases"] if c["scope"] == scope]})
        _write(folder / "attempts.json", [a for a in attempts if a["case_id"].startswith("D" if scope == "development" else "E")])
    manifest = projection(bundle)
    _write(destination / "manifest.json", manifest)
    return manifest
