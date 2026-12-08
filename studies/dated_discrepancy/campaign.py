"""Stage-gated operator CLI. Checking, rehearsing and scoring require no API access."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path

from studies.authored_failure_feedback import audit as previous_audit, risk
from . import provider, receipt, registry, scoring

HERE, ROOT = registry.HERE, registry.ROOT
VAULT = registry.VAULT
load, check, write_new = registry.load, registry.check, registry.write_new
CAP = {"development": 30_720_000, "scored": 122_880_000}
HISTORICAL_CAP = 20_000_000_000


def spending(stage, project=None, *, active_stage=False):
    """Check old ledger bytes and recompute latest costs. Keep unknown spend reserved."""
    root = VAULT.parent
    old = root / "authored-failure-feedback-v1"
    previous = load(ROOT/"reports/authored-failure-feedback-v1/prior-exposure.json")
    inventory = risk.inventory(root, exclude_own=True)
    if active_stage:
        inventory.pop(f"{registry.STUDY}/live/{stage}/gateway/calls.sqlite3", None)
    development = f"{registry.STUDY}/live/development/gateway/calls.sqlite3"
    if stage == "scored":
        check(development in inventory, "Closed development ledger required")
        del inventory[development]
    check(risk.inventory_digest(inventory) == previous["inventory_sha256"],
          "Previously reconciled cost inventory differs or contains a new ledger")
    audited = previous_audit.audit_closed(old)
    qualified = load(ROOT/"reports/authored-failure-feedback-v1/independent-billing.json")["cumulative"]
    exposure = audited["totals"]["total_exposure_nanousd"]
    check(exposure == qualified["total_exposure_nanousd"], "Prior cumulative exposure differs")
    if project:
        with risk.readonly(old/"gateway/gateway.sqlite3") as db:
            header = json.loads(db.execute("SELECT identity FROM header").fetchone()[0])
            matched = [meta for p in (old/"preflight").glob("access-*/metadata.json")
                       if provider.digest(provider.canonical(meta := load(p))) == header["qualification_sha256"]]
            check(len(matched) == 1 and matched[0]["project_id"] == project,
                  "Project differs from the previous cost inventory")
    if stage == "scored":
        with risk.readonly(root/development) as db:
            settled, held = db.execute("SELECT COALESCE(SUM(settled),0), COALESCE(SUM(CASE WHEN settled IS NULL THEN reserved ELSE 0 END),0) FROM calls").fetchone()
        check(held == 0, "Unresolved development exposure")
        exposure += settled
    return dict(passed=True, total_exposure_nanousd=exposure,
                historical_held_nanousd=qualified["historical_held_nanousd"],
                unaccounted_local_live_ledgers=0, inventory_sha256=risk.inventory_digest(inventory))


def decoded(record):
    if record.get("state") == "complete":
        return record["answer"]
    if record.get("state") not in ("settled", "invalid_response"):
        return None
    # Billing was reconciled first. Salvage separately identifiable deliverables.
    try:
        value = receipt.completed_answer(record["response"])
        return value if isinstance(value, dict) else {}
    except (IndexError, KeyError, TypeError, ValueError):
        return {}


def score_stage(stage, digest, cases, assignments):
    """Read originals, bind each request to its registered slot, and regrade every pair."""
    path = VAULT / "live" / stage / "gateway/calls.sqlite3"
    return grade_records(path, "live", stage, digest, cases, assignments)


def grade_records(path, mode, stage, digest, cases, assignments):
    check(path.is_file(), "Stage ledger unavailable")
    assigned = {p["slot"]: p for p in assignments if p["scope"] == stage}
    submissions = []
    with risk.readonly(path) as db:
        db.execute("BEGIN")
        header = json.loads(db.execute("SELECT body FROM header WHERE id=1").fetchone()[0])
        check(header["mode"] == mode and header["manifest_sha256"] == digest and
              header["stage"] == stage and header["slots"] == list(assigned), "Ledger header binding")
        response_ids, request_ids = set(), set()
        held = settled = dispatched = 0
        for slot, reserved, charged, generated, state, raw in db.execute(
                "SELECT slot,reserved,settled,generated,state,record FROM calls ORDER BY rowid"):
            info = json.loads(raw)
            check(slot in assigned, "Unexpected receipt slot")
            audit = receipt.check_record(info, assigned[slot], reserved, charged, generated, state)
            for identity, seen in ((audit["response_id"], response_ids),
                                   ((info.get("transport") or {}).get("request_id"), request_ids)):
                if identity:
                    check(identity not in seen, "Repeated provider identity")
                    seen.add(identity)
            held += audit["held_nanousd"]
            if audit["settled_nanousd"] is not None:
                settled += audit["settled_nanousd"]
            dispatched += generated
            submissions.append(dict(case_id=assigned[slot]["case_id"], arm=assigned[slot]["arm"],
                                    answer=decoded(info)))
    result = scoring.score([c for c in cases if c["scope"] == stage], submissions)
    return dict(stage=stage, registration_sha256=digest, model_dispatches=dispatched,
                settled_nanousd=settled, held_nanousd=held, results=result)


def check_dev(digest, cases, assignments):
    closed = load(VAULT/"live/development/closure.json")
    check(closed["status"] == "complete" and closed["registration_sha256"] == digest, "Development did not close cleanly")
    dev = score_stage("development", digest, cases, assignments)
    result = dev["results"]
    check(dev["held_nanousd"] == 0 and dev["model_dispatches"] == 12 and
          not result["development_operational_stop"], "Development admissions incomplete")
    check(not result["development_primary_ceiling"], "Stop at the development repair ceiling")


def launch(args, reg, cases):
    stage = args.stage
    check(args.authorize_usd == {"development":"0.03072","scored":"0.12288"}[stage],
          "Explicit exact stage allocation required")
    if stage == "scored":
        check_dev(args.registration_sha256, cases, reg["assignments"])
    parent = VAULT / "live" / stage
    check(not parent.exists(), "Stage already claimed; use score. No redispatch.")
    budget = spending(stage, os.environ.get("OPENAI_PROJECT_ID"))
    # Fail before claiming a stage if project credentials/pricing are unavailable.
    tariff, _ = provider.refresh(VAULT / "qualification")
    access = provider.check_access(tariff)
    parent.mkdir(mode=0o700, parents=True, exist_ok=False)
    assignments = [a for a in reg["assignments"] if a["scope"] == stage]
    grant = dict(manifest_sha256=args.registration_sha256, stage=stage,
                 authorized_new_nanousd=CAP[stage], authorized_cumulative_nanousd=HISTORICAL_CAP,
                 owner_message_id="manual exact stage and registration confirmation")
    by_id = {c["id"]: c for c in cases}
    def guard_previous_spending():
        current = spending(stage, os.environ.get("OPENAI_PROJECT_ID"), active_stage=True)
        check(current == budget, "Previous spending changed before dispatch")

    gateway = provider.Gateway(parent/"gateway", manifest_sha256=args.registration_sha256,
                slots=[a["slot"] for a in assignments], stage=stage, allocation_nanousd=CAP[stage],
                authorization=grant, risk_receipt=budget, tariff=tariff, qualification=access,
                risk_guard=guard_previous_spending)
    status, reason = "complete", None
    try:
        for a in assignments:
            text = registry.packets(by_id[a["case_id"]])[a["arm"]]
            check(provider.digest(provider.canonical(provider.request(text))) == a["request_sha256"], "Dispatch identity mismatch")
            gateway.call(a["slot"], text)
    except (Exception, KeyboardInterrupt) as error:
        status, reason = "stopped", str(error)[:180] if isinstance(error, ValueError) else type(error).__name__
    finally:
        costs = gateway.totals()
        gateway.close()
        write_new(parent/"closure.json", dict(status=status, reason=reason, stage=stage, costs=costs,
                  registration_sha256=args.registration_sha256, closed_utc=datetime.now(timezone.utc).isoformat()))
    result = score_stage(stage, args.registration_sha256, cases, reg["assignments"])
    write_new(parent/"grades.json", result)
    print(json.dumps(dict(status=status, reason=reason, model_dispatches=result["model_dispatches"],
                          settled_nanousd=result["settled_nanousd"], held_nanousd=result["held_nanousd"],
                          development_primary_ceiling=result["results"]["development_primary_ceiling"])))
    return 0 if status == "complete" else 2


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("check", "run", "score"):
        p = sub.add_parser(name)
        p.add_argument("--registration-sha256", required=True)
        if name in ("run", "score"):
            p.add_argument("--stage", choices=registry.SCOPES, required=True)
        if name == "run":
            p.add_argument("--authorize-usd", required=True)
        if name == "score":
            p.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    reg, cases = registry.verified(registry.CUSTODY, args.registration_sha256)
    if args.command == "check":
        print(f"Verified {len(cases)} cases and {len(reg['assignments'])} frozen requests offline.")
    elif args.command == "score":
        write_new(args.out, score_stage(args.stage, args.registration_sha256, cases, reg["assignments"]))
    else:
        return launch(args, reg, cases)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
