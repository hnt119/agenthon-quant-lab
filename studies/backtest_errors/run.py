"""Run the four registered books and admit results only after independent replay."""
import csv
from hashlib import sha256
import json
import math
from pathlib import Path

from . import books, independent
from .figure import render_figure
from .summary import case_row, first_economic_change, snapshot

FREEZE = "ec67f3d585fe26f0151a3948aa7eeea0b3cce510"
PROTOCOL_SHA = "d7f7908418517550f75674f3aae8059fd419d94b6f7e81f617219af35fe2bb38"


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n")


def require_pass(record, label):
    if record["status"] != "passed":
        detail = {k: v for k, v in record.items() if not k.endswith("_book")}
        raise ValueError(f"{label}: {detail}")


def measure(inputs):
    protocol = inputs["protocol"]
    rules = protocol["rules"]
    data = books.ROOT / "experiments/btc-financial-v1/sessions.csv"
    clean_reference = independent.reconstruct(data, protocol=protocol)
    clean_ranks = None
    rows, events, checks = [], {}, {}
    for item in protocol["cases"]:
        case = item["id"]
        trial = books.evaluate(inputs, case)
        reference = clean_reference if case == "clean" else independent.reconstruct(data, case, protocol)
        day_check = independent.audit(trial["entries"], reference)
        metric_check = independent.check_metrics(trial["portfolios"], reference)
        require_pass(day_check, f"{case} daily mechanism replay")
        require_pass(metric_check, f"{case} metric replay")
        contract = independent.audit(trial["entries"], clean_reference)
        daily = [e for e in trial["entries"] if e["arm"] == "momentum20"]
        if case == "clean":
            require_pass(contract, "clean contract")
            require_pass(trial["existing_decision_check"], "original clean decisions")
            require_pass(trial["existing_verification"], "original clean replay")
            clean_daily = daily
            clean_dates = {e["date"]: e for e in daily}
        ok = contract["status"] == "passed"
        if ok != (case == "clean"):
            raise ValueError(f"Unexpected clean-contract verdict for {case}")
        first = None
        if not ok:
            day = contract["date"]
            first = dict(date=day, field=contract["field"], required=contract["expected"],
                         observed=contract["actual"], correct=snapshot(clean_dates[day]),
                         candidate=snapshot(contract["candidate_book"]))
        economic = first_economic_change(clean_daily, daily, rules["financial_checks"])
        events[case] = {"first_contract_violation": first, "first_economic_change": economic}

        checks[case] = {
            "ordinary_completion": trial["completion"],
            "archived_decision_signatures": trial["existing_decision_check"],
            "existing_cost_verifier": trial["existing_verification"],
            "independent_clean_contract": {k: v for k, v in contract.items() if not k.endswith("_book")},
            "declared_mechanism_daily_replay": day_check,
            "declared_mechanism_portfolio_replay": metric_check,
            "clean_frozen_grid": trial["frozen_comparison"],
        }
        row = case_row(case, trial["portfolios"], rules, clean_ranks)
        if case == "clean":
            clean_ranks = row["sharpe_rank"], row["wealth_rank"]
        row.update(financially_correct=ok, first_contract_date=first["date"] if first else None,
                   first_contract_field=first["field"] if first else None,
                   first_economic_date=economic["date"] if economic else None,
                   report_generation=trial["completion"]["status"],
                   archived_decision_check=trial["existing_decision_check"]["status"],
                   existing_cost_verifier=trial["existing_verification"]["status"],
                   independent_contract=contract["status"])
        rows.append(row)
    return rows, events, checks


def check_table(fresh, reference, rules):
    """Allow frozen financial tolerances for computed floats only; metadata and counts are exact."""
    with reference.open(newline="") as source:
        reader = csv.DictReader(source)
        if reader.fieldnames != list(fresh[0]):
            raise ValueError("Saved case table column mismatch")
        for row, saved in zip(fresh, reader, strict=True):
            for key, value in row.items():
                if isinstance(value, float):
                    ok = math.isclose(value, float(saved[key]), rel_tol=rules["relative"],
                                      abs_tol=rules["absolute"])
                else:
                    ok = saved[key] == ("" if value is None else str(value))
                if not ok:
                    raise ValueError(f"Published case table mismatch: {row['case_id']} {key}")


def run(out, check=None):
    out = Path(out)
    if out.exists():
        raise FileExistsError(f"Choose a fresh output directory: {out}")
    if digest(books.PROTOCOL_PATH) != PROTOCOL_SHA:
        raise ValueError("The pre-measurement study protocol has changed")
    inputs = books.load_inputs()
    rows, events, checks = measure(inputs)
    if check is not None:
        check_table(rows, Path(check), inputs["protocol"]["rules"]["financial_checks"])
    out.mkdir(parents=True, exist_ok=False)
    with (out / "cases.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    (out / "comparison.svg").write_text(render_figure(rows))
    write_json(out / "first-events.json", events)
    sources = sorted(Path(__file__).parent.glob("*.py")) + [books.ROOT / "scripts/backtest_errors.py"]
    write_json(out / "verification.json", {
        "study": inputs["protocol"]["study"], "protocol_commit": FREEZE,
        "protocol_sha256": PROTOCOL_SHA, "inputs_sha256": inputs["input_sha256"],
        "study_code_sha256": {str(p.relative_to(books.ROOT)): digest(p) for p in sources},
        "cases": checks,
        "outputs_sha256": {name: digest(out / name) for name in
                           ("cases.csv", "comparison.svg", "first-events.json")},
    })
    print(f"Replayed {len(rows)} cases. Wrote {out / 'cases.csv'} and {out / 'verification.json'}.")
