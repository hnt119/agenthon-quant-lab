"""Rebuild the shareable development result from private receipts, entirely offline."""
import argparse
from collections import Counter
from contextlib import closing
import json
from pathlib import Path
import sqlite3

from studies.dated_discrepancy import campaign, registry


def audit():
    root = registry.VAULT / "live/development"
    ledger = root / "gateway/calls.sqlite3"
    closure = registry.load(root / "closure.json")
    digest = registry.file_hash(registry.REGISTER)
    reg = registry.load(registry.REGISTER)
    require = registry.check
    require(closure["stage"] == "development" and closure["registration_sha256"] == digest
            and reg["implementation"] == registry.implementation(), "Registration changed")
    source = registry.CUSTODY / "corpus.json"
    require(registry.file_hash(source) == reg["private_bundle_sha256"], "Private bundle changed")
    # Only development programs and paths leave the JSON selector for scoring.
    with closing(sqlite3.connect(":memory:")) as db:
        rows = db.execute("SELECT value FROM json_each(?, '$.cases') "
                          "WHERE json_extract(value, '$.scope') = 'development'", (source.read_text(),))
        cases = [json.loads(value) for value, in rows]
    slots = [a for a in reg["assignments"] if a["scope"] == "development"]
    require(registry.make_assignments(cases) == slots, "Development requests differ")
    grades = campaign.grade_records(ledger, "live", "development", digest, cases, slots)
    require(grades == registry.load(root / "grades.json"), "Private grades differ")
    result = grades["results"]
    usage, states = Counter(), Counter()
    with closing(campaign.risk.readonly(ledger)) as db:
        records = [json.loads(raw) for raw, in db.execute("SELECT record FROM calls ORDER BY rowid")]
    for record in records:
        states[record["state"]] += 1
        usage.update(record.get("usage", {}))
    prior = registry.load(registry.ROOT / "reports/authored-failure-feedback-v1/independent-billing.json")["cumulative"]
    settled, held = grades["settled_nanousd"], grades["held_nanousd"]
    total = prior["total_exposure_nanousd"] + settled + held
    require(closure["costs"] == dict(attempts=len(records), prior_exposure_nanousd=prior["total_exposure_nanousd"],
            settled_nanousd=settled, held_nanousd=held, total_exposure_nanousd=total), "Closure billing differs")
    require(closure["status"] == "stopped" and result["development_operational_stop"]
            and records[-1]["failure_code"] == closure["reason"], "Operational stop differs")
    return dict(stage="development", registration_sha256=digest, status=closure["status"],
                stop_reason=closure["reason"], provider_reason=records[-1]["response"]["incomplete_details"]["reason"],
                closed_utc=closure["closed_utc"], assigned_revisions=len(slots),
                dispatched=grades["model_dispatches"], never_dispatched=len(slots)-grades["model_dispatches"],
                receipt_states=dict(states), arms=result["arms"], defective_pairs=result["paired"]["counts"],
                tokens=dict(usage), stage_settled_nanousd=settled, stage_held_nanousd=held,
                cumulative_exposure_nanousd=total, cumulative_held_nanousd=prior["historical_held_nanousd"] + held,
                ledger_sha256=registry.file_hash(ledger), closure_sha256=registry.file_hash(root / "closure.json"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="Fresh file for the aggregate only")
    registry.write_new(parser.parse_args().out, audit())
