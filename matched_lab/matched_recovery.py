"""Read-only, aggregate-only salvage of an interrupted matched campaign.

Never completes a session from provider bytes. Only stored, authenticated terminal
rows can contribute outcomes; missing assignments retain their denominators.
"""
from pathlib import Path
import re
import sqlite3

from . import matched_audit as audit
from . import matched_cases as engine
from . import matched_runner as runner
from . import matched_score as score


def _require(value, code):
    if not value:
        raise ValueError("matched_recovery/" + code)


def _ledger(folder, manifest):
    """Keep ledger claims distinct from authenticated provider exposure."""
    root = folder / "provider-dispatch"
    header = audit._verify_header(folder, manifest, score.digest(manifest))
    db = sqlite3.connect((root / "reservations.sqlite").as_uri()+"?mode=ro", uri=True)
    try:
        rows = list(db.execute("SELECT id,model,reserved,counted_input,settled,status FROM calls"))
        operations = list(db.execute("SELECT id,sequence,request_sha,state FROM operations ORDER BY sequence"))
    finally:
        db.close()
    _require(len(rows) <= 576 and len(operations) <= 576, "ledger_bounds")
    _require([r[1] for r in operations] == list(range(len(operations))), "operation_order")
    ids = {r[0] for r in operations}
    _require(len(ids) == len(operations) and all(r[0] in ids for r in rows), "ledger_join")
    for _, model, reserve, count, settled, state in rows:
        _require(model == manifest["model"] and type(count) is int and 0 < count <= 3000
                 and type(reserve) is int and reserve == count*250 + 256*500,
                 "reservation_arithmetic")
        _require((settled is None and state != "settled") or
                 (type(settled) is int and 0 <= settled <= reserve and state == "settled"),
                 "settlement_arithmetic")
    settled = sum(r[4] or 0 for r in rows)
    held = sum(r[2] for r in rows if r[4] is None)
    _require(settled + held <= 505728000, "exposure_cap")
    return header, dict(status="ledger_claims_only", attempted_operations=len(operations),
        generation_reservations=len(rows), settled_nanousd=settled, held_nanousd=held,
        total_exposure_nanousd=settled+held, unresolved_reservations=sum(r[4] is None for r in rows),
        scope="Read-only SQLite claims; provider reconciliation is reported separately.")


def recover(folder, packet, manifest):
    """Return a stopped-campaign report without changing captures or dispatching."""
    folder = Path(folder).resolve()
    _require(score.digest(packet) == manifest["private_packet_sha256"], "packet_commitment")
    sessions = folder / "sessions"
    files = sorted(p for p in sessions.iterdir() if re.fullmatch(r"[0-9]{3}\.json", p.name)) if sessions.exists() else []
    _require(len(files) < 192 and [p.name for p in files] == [f"{i:03}.json" for i in range(len(files))], "terminal_prefix")
    records = [audit.read(p) for p in files]
    # Write-ahead evidence is never a terminal answer. Validate identity if present;
    # pre-marker campaigns remain recoverable from authenticated provider joins.
    schedule = audit.assignment_order(packet)
    markers = sorted(sessions.glob("*.opened.json")) if sessions.exists() else []
    for path in markers:
        _require(re.fullmatch(r"[0-9]{3}\.opened\.json", path.name), "marker_filename")
        index = int(path.name[:3])
        _require(index <= len(records) and index < 192, "marker_order")
        case, arm, repetition = schedule[index]
        marker = audit.read(path)
        identity = score.digest([manifest["study_id"], manifest["model"], case["id"], arm, repetition])[:32]
        _require(all(marker.get(key) == value for key, value in dict(case_id=case["id"],
                 arm=arm, repetition=repetition, session_id=identity,
                 manifest_sha256=score.digest(manifest)).items()), "marker_identity")
    header, exposure = _ledger(folder, manifest)
    prefix_audit = None
    failure = None
    try:
        helper = getattr(audit, "audit_prefix", None)
        if helper is not None:
            prefix_audit = helper(folder, records, manifest, score.digest(manifest), cases=packet)
        elif records:
            prefix_audit = audit.audit(folder, records, manifest, score.digest(manifest), cases=packet)
        else:
            failure = "no_authenticated_terminal_sessions"
    except (ValueError, TypeError, KeyError, OSError, StopIteration) as error:
        failure = "evidence_authentication_failed"
    authenticated = bool(prefix_audit and prefix_audit.get("authenticated_records") is True
                         and prefix_audit.get("records_sha256") == score.digest(records))
    arms = {}
    outcomes = []
    if authenticated:
        try:
            for (case, arm, rep), row in zip(audit.assignment_order(packet), records):
                outcomes.append(score._score_record(case, row, manifest, header["mode"], engine))
        except (ValueError, TypeError, KeyError, StopIteration):
            authenticated, outcomes, failure = False, [], "financial_scoring_failed"
    for arm in runner.ARMS:
        rows = [r for r in outcomes if r["arm"] == arm]
        arms[arm] = dict(assigned=48, defective_assignments=32, clean_assignments=16,
            authenticated_terminal_sessions=len(rows), completed=sum(r["complete"] for r in rows),
            absent_or_untrusted=48-len(rows), invalid=sum(r["invalid"] for r in rows),
            incomplete_recorded=sum(not r["complete"] and not r["invalid"] for r in rows),
            correct_completed=sum(r["final_correct"] for r in rows),
            repairs=sum(r["repair"] for r in rows), clean_preserved=sum(r["clean_preserved"] for r in rows),
            regressions=sum(r["regression"] for r in rows),
            treatment_verified_sessions=sum(r["treatment_verified"] for r in rows))
    if prefix_audit:
        for field in ("settled_nanousd", "held_nanousd"):
            _require(prefix_audit[field] == exposure[field], "audited_exposure_difference")
        exposure["status"] = "provider_reconciled" if prefix_audit.get("status") == "passed" else "ledger_claims_only"
    report = dict(schema_version=1, report_kind="stopped_campaign", status="stopped",
        study_id=manifest["study_id"], manifest_sha256=score.digest(manifest), mode=header["mode"],
        assigned=192, stored_terminal_sessions=len(records), authenticated_terminal_sessions=len(outcomes),
        records_sha256=score.digest(records), financial_evidence_authenticated=authenticated,
        write_ahead_markers=len(markers),
        failure=failure, arms=arms, exposure=exposure,
        unscored_tail=prefix_audit.get("unscored_tail") if prefix_audit else None,
        primary_benefit_supported=False,
        treatment_comparison="not_established", stop_reason="incomplete_campaign",
        actual_paid_usd=0 if header["mode"] == "scripted_mock" else None,
        limitation="Missing sessions are not reconstructed. No outcomes, clocks or treatment delivery are inferred from orphan provider operations. Partial outcomes are descriptive, not a completed matched comparison.")
    verify_public_recovery(report)
    return report


def verify_public_recovery(report):
    """Check safe stopped-report arithmetic; not an attestation of private bytes."""
    _require(report["report_kind"] == "stopped_campaign" and report["status"] == "stopped"
             and report["assigned"] == 192 and report["primary_benefit_supported"] is False
             and report["treatment_comparison"] == "not_established", "stopped_scope")
    _require(set(report["arms"]) == set(runner.ARMS), "arm_set")
    total = 0
    for row in report["arms"].values():
        _require(row["assigned"] == 48 and row["defective_assignments"] == 32 and row["clean_assignments"] == 16,
                 "denominators")
        _require(all(type(v) is int and v >= 0 for v in row.values()), "nonnegative_counts")
        n = row["authenticated_terminal_sessions"]
        _require(n + row["absent_or_untrusted"] == 48 and
                 row["completed"] + row["invalid"] + row["incomplete_recorded"] == n and
                 row["correct_completed"] == row["repairs"] + row["clean_preserved"] <= row["completed"]
                 and row["regressions"] <= row["completed"] and row["treatment_verified_sessions"] <= n,
                 "outcome_arithmetic")
        total += n
    _require(total == report["authenticated_terminal_sessions"] <= report["stored_terminal_sessions"] < 192,
             "prefix_counts")
    _require(type(report["financial_evidence_authenticated"]) is bool and
             (report["financial_evidence_authenticated"] or total == 0), "untrusted_outcomes")
    x = report["exposure"]
    _require(all(type(x[k]) is int and x[k] >= 0 for k in
                 ("attempted_operations", "generation_reservations", "settled_nanousd", "held_nanousd",
                  "total_exposure_nanousd", "unresolved_reservations")) and
             x["total_exposure_nanousd"] == x["settled_nanousd"] + x["held_nanousd"] <= 505728000 and
             x["unresolved_reservations"] <= x["generation_reservations"] <= x["attempted_operations"] <= 576,
             "exposure_arithmetic")
    return dict(status="passed", scope="Stopped aggregate counts and exposure arithmetic only; no missing answers inferred.")
