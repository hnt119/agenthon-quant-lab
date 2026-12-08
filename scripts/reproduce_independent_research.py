"""Offline reproduction of the research synthesis, from the public source checkout."""

import argparse
import csv
import hashlib
import json
import math
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
SYNTHESIS = REPORTS / "independent-research-v1"
DEVELOPMENT = REPORTS / "dated-discrepancy-v2-development"
REFERENCE = REPORTS / "deterministic-repair-reference-v1"
REVIEW = REPORTS / "ledger-review-v1"
TRANSFER = REPORTS / "transfer-bitstamp-octnov2026-v1"
ADMITTED = ROOT / "experiments/transfer-bitstamp-octnov2026-v1"


def read(path):
    return json.loads(path.read_bytes())


def save(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def project():
    """The article selects these recorded figures; raw model responses stay private."""
    source_files = [
        DEVELOPMENT / "receipt.json",
        DEVELOPMENT / "completed-reporting-input.json",
        DEVELOPMENT / "mechanical-reporting-check.json",
        REFERENCE / "result.json",
        REVIEW / "examples/summary.json",
        TRANSFER / "summary.json",
        REPORTS / "btc-financial-v1/metrics.json",
    ]
    close, deliveries, reporting, reference, books, transfer, previous = map(
        read, source_files
    )
    reference_method = reference["totals"]["contract-reconstruction"]
    base = transfer["scenarios"]["base"]
    fault = transfer["secondary_fault"]
    portfolios = {
        name: {
            field: measured[field]
            for field in (
                "ending_equity",
                "total_return",
                "sharpe",
                "trade_events",
                "mean_close_exposure",
                "fees",
                "slippage_cost",
                "max_drawdown",
            )
        }
        for name, measured in base["portfolios"].items()
    }
    return {
        "schema": "quant-lab-independent-research/1",
        "source_sha256": {
            p.relative_to(ROOT).as_posix(): digest(p) for p in source_files
        },
        "development": {
            "scope": "One completed paired development program. Scored cases remain sealed.",
            "assigned_slots": close["assigned_slots"],
            "generations": close["generations"],
            "unrun": close["unrun"],
            "confirmed_unsent": close["confirmed_unsent"],
            "interval": close["interval"],
            "rows": [
                {
                    k: row[k]
                    for k in (
                        "arm",
                        "claims_as_submitted",
                        "candidate_public_metrics",
                        "paths_passed",
                        "settled_nanousd",
                        "generation_latency_seconds",
                    )
                }
                for row in deliveries["rows"]
            ],
            "mechanically_correct_joint_reports": reporting["mechanical_joint_correct"],
            "submitted_correct_joint_reports": reporting["submitted_joint_correct"],
            "historical_and_current_exposure_nanousd": close[
                "cumulative_exposure_nanousd"
            ],
            "cumulative_held_nanousd": close["cumulative_held_nanousd"],
            "new_settled_nanousd": close["new_settled_nanousd"],
        },
        "deterministic_reference": {
            "scope": "Separate public diagnostic. Eight synthetic paths with three declarations each, plus four safety cases.",
            "contract_reconstruction": reference_method,
            "scoring_ledger_replays": reference["scoring_ledger_replays"],
        },
        "ledger_review": {
            name: {
                "verdict": row["verdict"],
                "conclusion": row["financial_conclusion"]["status"],
                "first_discrepancy": row["first_discrepancy"],
                "diagnostic_ranking_changed": {
                    k: v["changed"] for k, v in row["ranking_impact"].items()
                },
            }
            for name, row in books.items()
        },
        "transfer": {
            "scope": "Retrospective new-to-backtest dates on the same BTC/USD venue; hypothetical minute-candle fills.",
            "license": "CC BY-SA 4.0",
            "license_url": "https://creativecommons.org/licenses/by-sa/4.0/",
            "attribution": "Zielak (mczielinski), Bitcoin Historical Data, Kaggle v706, normalized by ff137; Bitstamp BTC/USD minute data, github.com/ff137/bitstamp-btcusd-minute-data. Adapted to UTC session proxies and portfolio results.",
            "period": transfer["evaluation"],
            "sessions": transfer["observations"],
            "base_fee_bp": 50,
            "base_slippage_bp": 10,
            "base": portfolios,
            "training": transfer["weight2026"],
            "sharpe_difference": base["delta_sharpe"],
            "2020_2024_base_sharpe_difference": previous["sharpe_delta"]["base"][
                "pooled"
            ],
            "conditional_uncertainty": transfer["conditional_uncertainty"],
            "omitted_sale_fee": {
                "worked_fee_bp": 20,
                "worked_slippage_bp": 4,
                "sales": fault["sales"],
                "date": fault["first_changed_sale"]["date"],
                "ranks": fault["ranks"],
                "terminal_overstatement_usd": fault["wealth_overstatement_usd"],
            },
        },
    }


def transfer_equal(a, b):
    # The transfer protocol fixes these tolerances for arithmetic. Identities,
    # integer counts, missing values, dates, keys and ordering remain exact.
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(transfer_equal(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(transfer_equal(x, y) for x, y in zip(a, b))
    if isinstance(a, float):
        return math.isclose(a, b, rel_tol=3e-10, abs_tol=2e-8)
    return a == b


def read_transfer_table(path):
    with path.open(encoding="utf-8", newline="") as reader:
        return [
            [float(v) if 0 < i < 7 and v else v for i, v in enumerate(row)]
            if n
            else row
            for n, row in enumerate(csv.reader(reader))
        ]


def reproduce(out):
    out.mkdir(parents=True, exist_ok=False)
    env = {k: v for k, v in os.environ.items() if not k.startswith("OPENAI_")}
    env.pop("PYTHONOPTIMIZE", None)
    env["PYTHONPATH"] = os.pathsep.join(map(str, (ROOT / "src", ROOT)))

    def invoke(*args):
        subprocess.run(
            [sys.executable, "-B", *map(str, args)],
            check=True,
            cwd=ROOT,
            env=env,
            timeout=240,
            stdout=subprocess.DEVNULL,
        )

    checks = {}

    def match(actual, expected, compare=None):
        key = expected.relative_to(ROOT).as_posix()
        if actual.read_bytes() == expected.read_bytes():
            checks[key] = "byte-identical"
        elif compare is not None and compare(actual, expected):
            checks[key] = "numerically equivalent within transfer protocol tolerances"
        else:
            raise ValueError(f"Reproduction differed: {key}")

    for action, source, expected in (
        ("replay-public", "evidence.json", "receipt.json"),
        (
            "replay-reporting",
            "completed-reporting-input.json",
            "mechanical-reporting-check.json",
        ),
    ):
        invoke(
            "-m",
            "analyses.dated_v2_development",
            action,
            "--evidence",
            DEVELOPMENT / source,
            "--out",
            out / expected,
        )
        match(out / expected, DEVELOPMENT / expected)

    diagnostic = out / "contract-reconstruction"
    invoke(
        "-m", "studies.deterministic_repair_reference.benchmark", "--out", diagnostic
    )
    for file in ("inputs.json", "result.json"):
        match(diagnostic / file, REFERENCE / file)
    invoke(
        "-m",
        "studies.deterministic_repair_reference.synthesis",
        "--out",
        out / "agent-value.json",
    )
    match(out / "agent-value.json", REFERENCE / "agent-value.json")

    invoke("scripts/reproduce_ledger_review.py", "--output", out / "candidate-ledgers")
    for path in sorted((REVIEW / "examples").iterdir()):
        if path.is_file():
            match(out / "candidate-ledgers" / path.name, path)

    market = out / "market"
    invoke("-m", "studies.transfer_bitstamp_2026.run", ADMITTED, "--out", market)
    for file in ("summary.json", "ledger.json", "verification.json"):
        match(
            market / file,
            TRANSFER / file,
            lambda a, b: transfer_equal(read(a), read(b)),
        )
    match(
        market / "table.csv",
        TRANSFER / "table.csv",
        lambda a, b: transfer_equal(read_transfer_table(a), read_transfer_table(b)),
    )
    stdlib_out = out / "market-readback"
    invoke(
        ROOT / "studies/transfer_bitstamp_2026/verify_transfer_stdlib.py",
        "--root",
        ROOT,
        "--result",
        market,
        "--out",
        stdlib_out,
        "--bootstrap-starts",
        TRANSFER / "frozen-bootstrap-starts.json",
    )

    def audit_equivalent(actual, expected):
        observed, reference = read(actual), read(expected)
        # On a different platform, the checker must bind the exact bytes it
        # actually read. The four files have already passed their own comparisons.
        for name in ("ledger.json", "table.csv", "summary.json", "verification.json"):
            key = "result/" + name
            if reference["source_hashes"].get(key) != digest(TRANSFER / name):
                return False
            generated_hash = digest(market / name)
            if observed["source_hashes"].get(key) != generated_hash:
                return False
            reference["source_hashes"][key] = generated_hash
        return transfer_equal(observed, reference)

    match(
        stdlib_out / "receipt.json",
        TRANSFER / "independent-stdlib.json",
        audit_equivalent,
    )
    save(out / "public.json", project())
    match(out / "public.json", SYNTHESIS / "public.json")
    result = {
        "scope": "offline public evidence, deterministic examples and admitted session replay",
        "real_generation_calls": 0,
        "comparisons": checks,
    }
    save(out / "reproduction.json", result)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "--out", help="Fresh directory for a complete public replay", type=Path
    )
    group.add_argument(
        "--export", help="Write a new public projection from saved results", type=Path
    )
    args = parser.parse_args()
    if args.export:
        save(args.export, project())
    else:
        reproduce(args.out.resolve())
