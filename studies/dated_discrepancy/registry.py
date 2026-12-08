"""Blind packet projection, independent preflight and paired assignment commitments."""
import hashlib
import json
import math
from pathlib import Path

from . import corpus, finance, provider

ROOT = Path(__file__).resolve().parents[2]
STUDY = "dated-discrepancy-v1"
HERE = Path(__file__).resolve().parent
REGISTER = HERE / "registration.json"
CUSTODY = Path.home() / ".local/share/agenthon-quant-lab/custody" / STUDY
VAULT = Path.home() / ".local/share/agenthon-quant-lab" / STUDY
SCOPES = ("development", "scored")


def load(path):
    return json.loads(Path(path).read_bytes())


def write_new(path, data):
    with path.open("x") as file:
        json.dump(data, file, indent=2, sort_keys=True, allow_nan=False)
        file.write("\n")


def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(condition, message):
    if not condition:
        raise ValueError(message)


def packets(case):
    """No case IDs, seeds, held inputs, expected winners or family names on the wire."""
    path, program = case["public_path"], case["starting_program"]
    rows = finance.simulate(program, path)
    issue = finance.discrepancy(rows, finance.independent(path))
    check(issue == case["first_discrepancy"], "Public verifier disagrees with collection")
    # Same public starting-book observations in both conditions. Listing only
    # inputs, not full ledger rows, keeps the discrepancy a distinct treatment.
    metrics = finance.metrics(rows)
    finite = all(math.isfinite(row["equity"]) for row in rows)
    ndays = sum(b["date"] >= path["evaluation_start"] for b in path["bars"])
    shared = dict(starting_program=program, financial_specification=finance.contract_text(path),
                  public_inputs={k:v for k,v in path.items() if k not in {"id","synthetic"}},
                  ordinary_test_results={"two_daily_accounts": len(rows) == 2*ndays,
                                         "finite_closing_wealth": finite,
                                         "starting_program_summary": metrics},
                  financial_verdict="failed" if issue else "passed")
    return {arm: provider.prompt(shared, issue, arm) for arm in provider.ARMS}


def make_assignments(cases):
    records = []
    for scope in SCOPES:
        subset = [c for c in cases if c["scope"] == scope]
        # Random case hashes come from the private draw. Counterbalance which arm goes first.
        subset.sort(key=lambda c: corpus.identity(["case-order", corpus.identity(c)]))
        for i, case in enumerate(subset):
            arms = provider.ARMS if i % 2 == 0 else provider.ARMS[::-1]
            texts = packets(case)
            for arm in arms:
                request = provider.request(texts[arm])
                records.append(dict(scope=scope, case_id=case["id"], arm=arm,
                                    slot=case["id"]+"."+arm,
                                    request_sha256=provider.digest(provider.canonical(request))))
    return records


def implementation():
    # These are the modules actually used by this study and its existing billing stack.
    dependencies = ["matched_v2/transport.py", "scripts/run_feedback_comparison.py",
                    "scripts/prepare_feedback_comparison.py", "scripts/run_feedback_pilot.py",
                    "studies/authored_failure_feedback/pricing.py", "studies/authored_failure_feedback/policy.py",
                    "studies/authored_failure_feedback/risk.py", "studies/authored_failure_feedback/audit.py",
                    "experiments/feedback-pilot-v1/gateway.py", "experiments/feedback-pilot-v1/pilot.py",
                    "src/agenthon_quant/trading.py", "reports/authored-failure-feedback-v1/prior-exposure.json",
                    "reports/authored-failure-feedback-v1/independent-billing.json"]
    paths = list(HERE.glob("*.py")) + [HERE/"protocol.json"] + [ROOT / p for p in dependencies]
    return {p.relative_to(ROOT).as_posix(): file_hash(p) for p in sorted(paths)}


def freeze(directory):
    private = load(directory/"corpus.json")
    saved_manifest = load(directory/"manifest.json")
    attempts = load(directory/"attempts.json")
    check(corpus.projection({**private, "attempts": attempts}) == saved_manifest, "Invalid collection projection")
    cases = private["cases"]
    diversity = {}
    for scope, expected in zip(SCOPES, (6, 24), strict=True):
        diversity[scope] = {}
        selected = [c for c in cases if c["scope"] == scope]
        check(len(selected) == expected, "Unexpected roster size")
        for metric in ("sharpe", "wealth"):
            diversity[scope][metric] = {winner: sum(c["correct_public_conclusion"][metric] == winner for c in selected) for winner in ("active","passive","tie","undefined")}
            check({"active","passive"} <= {c["correct_public_conclusion"][metric] for c in selected},
                  "Correct winner diversity missing in "+scope+"/"+metric)
    return dict(study=STUDY, scheme=1, implementation=implementation(), corpus=saved_manifest,
                private_bundle_sha256=file_hash(directory/"corpus.json"),
                assignments=make_assignments(cases), correct_public_winner_counts=diversity, generated_model_observations=0)


def verified(directory, sha):
    check(file_hash(REGISTER) == sha, "Registration SHA mismatch")
    reg = load(REGISTER)
    check(reg["study"] == STUDY and reg["implementation"] == implementation(), "Registered code or protocol differs")
    check(file_hash(directory/"corpus.json") == reg["private_bundle_sha256"], "Private corpus changed")
    cases = load(directory/"corpus.json")["cases"]
    check(make_assignments(cases) == reg["assignments"], "Frozen requests or pair order changed")
    return reg, cases
