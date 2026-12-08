"""Exact-grant, stage-selective successor CLI. Importing performs no I/O."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path

from studies.authored_failure_feedback import risk
from studies.dated_discrepancy import scoring
from . import baselines, provider, receipt, registry

VAULT = registry.VAULT
load, check, write_new = registry.load, registry.check, registry.write_new
CAP = {"development": 49_152_000, "scored": 196_608_000}
USD = {"development": "0.049152", "scored": "0.196608"}
HISTORICAL_CAP = 100_000_000_000
CUTOFF = datetime(2026, 12, 10, 15, 59, 59, tzinfo=timezone.utc)


def before_cutoff():
    check(provider.utc() < CUTOFF, "Successor deadline reached; no further attempt")


def spending(stage, project=None, *, active_stage=False):
    """Recheck the independently reconciled inventory, including all v1 holds.

    Parent preflight supplies the immutable prior snapshot; only the active v2
    ledger is excluded. The v2 development ledger is counted once for scored.
    """
    prior = load(registry.CUSTODY / "prior-risk.json")
    public = load(registry.ROOT / "reports/dated-discrepancy-v2/prior-exposure.json")
    check(prior.get("passed") is True and prior.get("unaccounted_local_live_ledgers") == 0,
          "Independently reconciled previous exposure required")
    check(project is not None and prior.get("project_id") == project, "Previous project mismatch")
    expected = prior["inventory"]
    check(risk.inventory_digest(expected) == prior["inventory_sha256"], "Risk inventory binding")
    for field in ("inventory_sha256", "total_exposure_nanousd", "prior_held_nanousd"):
        check(prior.get(field) == public[field], "Public prior exposure mismatch: " + field)
    check(provider.digest(project.encode()) == public["project_sha256"], "Public project mismatch")
    protocol = load(registry.HERE / "protocol.json")
    check(registry.file_hash(registry.ROOT / "reports/dated-discrepancy-v2/prior-exposure.json") == protocol["prior_exposure_sha256"], "Protocol prior exposure binding")
    baseline = "reports/dated-discrepancy-v1/development.json"
    check(protocol["prior_baseline_receipt_path"] == baseline, "Prior baseline path changed")
    check(registry.file_hash(registry.ROOT / baseline) == public["baseline_receipt_sha256"], "Prior baseline receipt changed")
    current = risk.inventory(VAULT.parent)
    own = f"{registry.STUDY}/live/{stage}/gateway/calls.sqlite3"
    if active_stage:
        current.pop(own, None)
    development = f"{registry.STUDY}/live/development/gateway/calls.sqlite3"
    development_sha256 = None
    exposure = prior["total_exposure_nanousd"]
    check(type(exposure) is int and 0 <= exposure < HISTORICAL_CAP, "Previous exposure bound")
    if stage == "scored":
        check(development in current, "Closed development ledger required")
        development_sha256 = current.pop(development)
        with risk.readonly(VAULT.parent / development) as db:
            settled, held = db.execute("SELECT COALESCE(SUM(settled),0), COALESCE(SUM(CASE WHEN settled IS NULL THEN reserved ELSE 0 END),0) FROM calls").fetchone()
        check(held == 0, "Unresolved development exposure")
        exposure += settled
    check(current == expected, "Previous local inventory changed or unknown ledger found")
    check(exposure + CAP[stage] <= HISTORICAL_CAP, "Cumulative $100 ceiling")
    return dict(passed=True, total_exposure_nanousd=exposure,
                historical_held_nanousd=prior["prior_held_nanousd"],
                unaccounted_local_live_ledgers=0, inventory_sha256=risk.inventory_digest(current),
                development_ledger_sha256=development_sha256)


def decoded(record):
    if record.get("state") == "complete":
        return record["answer"]
    if record.get("state") in ("settled", "invalid_response"):
        try:
            value = receipt.completed_answer(record["response"])
            return value if isinstance(value, dict) else {}
        except (IndexError, KeyError, TypeError, ValueError):
            return {}
    return None


def grade_records(path, mode, stage, digest, cases, assignments):
    """Independent v2 wire/cost checker, then frozen v1 financial grader."""
    check(path.is_file(), "Stage ledger unavailable")
    assigned = {p["slot"]: p for p in assignments if p["scope"] == stage}
    submissions = []
    delivery = {slot: "unrun" for slot in assigned}
    closure = path.parent.parent / "closure.json"
    if stage == "scored":
        check(closure.is_file(), "Scored stage has not closed; inputs and baselines remain sealed")
    with risk.readonly(path) as db:
        db.execute("BEGIN")
        header = json.loads(db.execute("SELECT body FROM header WHERE id=1").fetchone()[0])
        check(header["mode"] == mode and header["manifest_sha256"] == digest and
              header["stage"] == stage and header["slots"] == list(assigned), "Ledger header binding")
        response_ids, request_ids = set(), set()
        held = settled = dispatched = complete = 0
        for slot, reserved, charged, generated, state, raw in db.execute(
                "SELECT slot,reserved,settled,generated,state,record FROM calls ORDER BY rowid"):
            info = json.loads(raw)
            delivery[slot] = ("incomplete" if info.get("response", {}).get("status") == "incomplete"
                              else "invalid" if state == "invalid_response" else state)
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
            complete += state == "complete"
            submissions.append(dict(case_id=assigned[slot]["case_id"], arm=assigned[slot]["arm"], answer=decoded(info)))
    result = scoring.score([c for c in cases if c["scope"] == stage], submissions)
    return dict(stage=stage, registration_sha256=digest, model_dispatches=dispatched,
                settled_nanousd=settled, held_nanousd=held, complete_replies=complete, results=result,
                delivery_states=delivery, no_call_baselines=baselines.evaluate(
                    [c for c in cases if c["scope"] == stage], scored_closed=stage == "scored" and closure.is_file()))


def score_stage(stage, digest, cases, assignments):
    return grade_records(VAULT / "live" / stage / "gateway/calls.sqlite3", "live", stage, digest, cases, assignments)


def check_dev(digest, cases, assignments):
    closed = load(VAULT / "live/development/closure.json")
    check(closed["status"] == "complete" and closed["registration_sha256"] == digest,
          "Development did not close cleanly")
    dev = score_stage("development", digest, cases, assignments)
    result = dev["results"]
    check(dev["held_nanousd"] == 0 and dev["model_dispatches"] == 12 and dev["complete_replies"] == 12,
          "Development replies or billing incomplete")
    check(not result["development_operational_stop"] and not any(a["abstentions"] for a in result["arms"].values()),
          "Development has invalid, missing or abstained replies")
    check(not result["development_primary_ceiling"], "Stop at the development repair ceiling")
    check(closed["costs"]["settled_nanousd"] == dev["settled_nanousd"] and
          closed["costs"]["held_nanousd"] == 0, "Development closure costs differ")
    return dev


def launch(args, reg, cases):
    stage = args.stage
    check(args.authorize_usd == USD[stage], "Explicit exact stage allocation required")
    before_cutoff()
    if stage == "scored":
        check(args.confirm_qualified_development == args.registration_sha256,
              "Separate owner confirmation of qualified development required")
        _, dev_cases = registry.verified(registry.CUSTODY, args.registration_sha256, scope="development")
        check_dev(args.registration_sha256, dev_cases, reg["assignments"])
    parent = VAULT / "live" / stage
    check(not parent.exists(), "Stage already claimed; no redispatch")
    budget = spending(stage, os.environ.get("OPENAI_PROJECT_ID"))
    tariff, _ = provider.refresh(VAULT / "qualification")
    access = provider.check_access(tariff)
    parent.mkdir(mode=0o700, parents=True, exist_ok=False)
    assignments = [a for a in reg["assignments"] if a["scope"] == stage]
    check(len(assignments) == {"development": 12, "scored": 48}[stage], "Stage assignment count")
    grant = dict(manifest_sha256=args.registration_sha256, stage=stage,
                 authorized_new_nanousd=CAP[stage], authorized_cumulative_nanousd=HISTORICAL_CAP,
                 owner_message_id="manual exact stage and registration confirmation")
    by_id = {c["id"]: c for c in cases}

    def guard_previous_spending():
        before_cutoff()
        fresh_tariff, _ = provider.refresh(VAULT / "qualification")
        fresh_access = provider.check_access(fresh_tariff)
        check(fresh_tariff["rates"] == tariff["rates"], "Tariff changed before dispatch")
        check(fresh_access["project_id"] == access["project_id"], "Project changed before dispatch")
        current = spending(stage, os.environ.get("OPENAI_PROJECT_ID"), active_stage=True)
        check(current == budget, "Previous spending changed before dispatch")

    gateway = provider.Gateway(parent / "gateway", manifest_sha256=args.registration_sha256,
                slots=[a["slot"] for a in assignments], stage=stage, allocation_nanousd=CAP[stage],
                authorization=grant, risk_receipt=budget, tariff=tariff, qualification=access,
                risk_guard=guard_previous_spending)
    status, reason = "complete", None
    try:
        for a in assignments:
            before_cutoff()
            text = registry.packets(by_id[a["case_id"]])[a["arm"]]
            check(provider.digest(provider.canonical(provider.request(text))) == a["request_sha256"], "Dispatch identity mismatch")
            answer = gateway.call(a["slot"], text)
            if stage == "development":
                delivered = scoring.grade(by_id[a["case_id"]], answer)
                check(not delivered["invalid_submission"] and delivered["delivered_program"]
                      and delivered["claims"]["valid"], "Development reply invalid or undelivered; stop before next slot")
    except (Exception, KeyboardInterrupt) as error:
        status, reason = "stopped", str(error)[:180] if isinstance(error, ValueError) else type(error).__name__
    finally:
        costs = gateway.totals()
        gateway.close()
        write_new(parent / "closure.json", dict(status=status, reason=reason, stage=stage, costs=costs,
                  registration_sha256=args.registration_sha256, closed_utc=provider.utc().isoformat()))
    result = score_stage(stage, args.registration_sha256, cases, reg["assignments"])
    write_new(parent / "grades.json", result)
    print(json.dumps(dict(status=status, reason=reason, model_dispatches=result["model_dispatches"],
                          settled_nanousd=result["settled_nanousd"], held_nanousd=result["held_nanousd"],
                          development_primary_ceiling=result["results"]["development_primary_ceiling"])))
    return 0 if status == "complete" else 2


def main(argv=None):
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
            p.add_argument("--confirm-qualified-development")
        if name == "score":
            p.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)
    scope = getattr(args, "stage", "development")
    if args.command == "run":
        check(args.authorize_usd == USD[scope], "Explicit exact stage allocation required")
        before_cutoff()
        check(not (VAULT / "live" / scope).exists(), "Stage already claimed; no redispatch")
    if args.command == "score":
        closed_path = VAULT / "live" / scope / "closure.json"
        check(closed_path.is_file(), "Stage has not closed; score inputs remain sealed")
        closure = load(closed_path)
        check(closure["registration_sha256"] == args.registration_sha256 and
              closure["status"] in ("complete", "stopped"), "Terminal stage closure required")
    if scope == "scored":
        reg, dev = registry.verified(registry.CUSTODY, args.registration_sha256, scope="development")
        if args.command == "run":
            check(args.confirm_qualified_development == args.registration_sha256,
                  "Separate owner confirmation of qualified development required")
        check_dev(args.registration_sha256, dev, reg["assignments"])
    reg, cases = registry.verified(registry.CUSTODY, args.registration_sha256, scope=scope)
    if args.command == "check":
        print(f"Verified {len(cases)} development cases offline; scored inputs were not opened.")
    elif args.command == "score":
        write_new(args.out, score_stage(scope, args.registration_sha256, cases, reg["assignments"]))
    else:
        return launch(args, reg, cases)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
