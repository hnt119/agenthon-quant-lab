"""Blind packet projection, independent preflight and paired assignment commitments."""
import hashlib
import json
import math
from pathlib import Path

from . import corpus, provider
from studies.dated_discrepancy import finance

ROOT = Path(__file__).resolve().parents[2]
STUDY = "dated-discrepancy-v2"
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
    # All study-specific code and the reused Decimal grader, prompts, pricing,
    # deadlines and billing dependencies are content bound, not just Git named.
    from studies.dated_discrepancy import registry as previous
    dependencies = previous.implementation()
    paths = [*HERE.glob("*.py"), HERE/"protocol.json"]
    return {**dependencies, **{p.relative_to(ROOT).as_posix(): file_hash(p) for p in sorted(paths)}}


def freeze(directory):
    """Pre-call freeze only. Do not use this all-scope reader after the stage opens."""
    directory = Path(directory)
    saved_manifest = load(directory/"manifest.json")
    cases, attempts = [], []
    scoped_attempts = {}
    for scope in SCOPES:
        cases.extend(load(directory/scope/"corpus.json")["cases"])
        scoped_attempts[scope] = load(directory/scope/"attempts.json")
    # Public commitments are ordered by opaque IDs, never by family or category.
    cases.sort(key=lambda c: next(i for i, r in enumerate(saved_manifest["cases"]) if r["id"] == c["id"]))
    attempts = sorted(scoped_attempts["scored"] + scoped_attempts["development"], key=lambda a: a["sequence"])
    check([a["sequence"] for a in attempts] == list(range(len(attempts))), "Attempt sequence changed")
    check(corpus.identity(attempts) == saved_manifest["attempts_sha256"], "Attempt history changed")
    corpus.validate_collection(cases)
    projected = corpus.projection({"cases": cases, "attempts": []})
    check(projected["cases"] == saved_manifest["cases"] and projected["counts"] == saved_manifest["counts"],
          "Invalid collection projection")
    return dict(study=STUDY, scheme=2, implementation=implementation(), corpus=saved_manifest,
                private_scope_sha256={scope: file_hash(directory/scope/"corpus.json") for scope in SCOPES},
                private_attempts_sha256={scope: file_hash(directory/scope/"attempts.json") for scope in SCOPES},
                assignments=make_assignments(cases), generated_model_observations=0,
                local_input_bound=dict(kind="conservative_byte_proxy_not_provider_tokens", max_request_bytes=21000,
                                       authoritative_count="gateway before each generation"))


def verified(directory, sha, scope="development"):
    """Read one stage only; campaign must clear its gate before requesting scored."""
    directory = Path(directory)
    check(scope in SCOPES, "Unknown stage")
    check(file_hash(REGISTER) == sha, "Registration SHA mismatch")
    reg = load(REGISTER)
    check(reg["study"] == STUDY and reg["implementation"] == implementation(), "Registered code or protocol differs")
    path = directory/scope/"corpus.json"
    check(file_hash(path) == reg["private_scope_sha256"][scope], "Private corpus changed")
    cases = load(path)["cases"]
    check(all(c["scope"] == scope for c in cases), "Cross-scope corpus")
    check(make_assignments(cases) == [a for a in reg["assignments"] if a["scope"] == scope],
          "Frozen requests or pair order changed")
    expected = [c for c in reg["corpus"]["cases"] if c["scope"] == scope]
    check(corpus.projection({"cases": cases, "attempts": []})["cases"] == expected, "Case commitment mismatch")
    return reg, cases
