"""Read-only operational inspection of an incomplete successor capture.

Missing answers remain missing. A private record contributes financial outcomes
only when the independent phase audit authenticates its provider joins. This
module performs no dispatch, accounting mutation or release of unseen cases.
"""
import base64
from hashlib import sha256
from pathlib import Path
import re
import sqlite3

from . import audit, runner

PHASES = ("smoke", "evaluation")


def require(value, code):
    if not value:
        raise ValueError("successor_stopped/" + code)


def _inventory(folder, phase, packet, manifest):
    sessions = folder/phase/"sessions"
    if not sessions.exists():
        return [], 0, None
    require(sessions.is_dir() and not sessions.is_symlink(), "sessions_path")
    files = sorted(p for p in sessions.iterdir() if re.fullmatch(r"[0-9]{3}\.json", p.name))
    markers = sorted(sessions.glob("[0-9][0-9][0-9].opened.json"))
    schedule = runner.assignment_order(packet, manifest, phase)
    require(len(files) <= len(schedule) and [p.name for p in files] ==
            [f"{i:03}.json" for i in range(len(files))], "terminal_prefix")
    records = [audit.read(path) for path in files]
    require(len(markers) <= len(schedule), "marker_count")
    for index, marker_path in enumerate(markers):
        require(marker_path.name == f"{index:03}.opened.json" and index <= len(records), "marker_prefix")
        case, model, arm, repetition = schedule[index]
        marker = audit.read(marker_path)
        expected = dict(case_id=case["id"], model=model, arm=arm, repetition=repetition,
            phase=phase, session_id=runner.fingerprint([manifest["study_id"],phase,model,
                case["id"],arm,repetition])[:32], manifest_sha256=audit.digest(manifest))
        require(marker == expected, "marker_identity")
    states = {}
    for row in records:
        require(isinstance(row,dict) and isinstance(row.get("turns"),list) and len(row["turns"])==3
                and all(isinstance(turn,dict) and "request" in turn and isinstance(turn.get("operation_id"),str)
                        for turn in row["turns"]), "stored_record_structure")
        require(row.get("status") in ("complete","not_run","unknown","invalid_response","timeout","cancelled"),
                "stored_status")
        state = row["status"]
        states[state] = states.get(state, 0)+1
    return records, len(markers), states


def _exposure(folder, manifest):
    """Independently reconstruct the ledger's original claims; do not settle it."""
    root = folder/"provider-dispatch"
    header = audit.read(root/"header.json")
    require(header["manifest_sha256"] == audit.digest(manifest)
            and header["models"] == manifest["models"]
            and header["phase_limits"] == manifest["phase_limits"]
            and header["prior_exposure_nanousd"] == manifest["prior_exposure_nanousd"]
            and header["allocation_nanousd"] == manifest["allocation_nanousd"]
            and header["mode"] in ("live","scripted_mock"), "ledger_header")
    path = root/"reservations.sqlite"
    require(path.is_file() and not path.is_symlink(), "ledger_path")
    db = sqlite3.connect(path.as_uri()+"?mode=ro",uri=True)
    try:
        db.row_factory=sqlite3.Row
        rows=[dict(row) for row in db.execute("SELECT * FROM operations ORDER BY sequence")]
    finally: db.close()
    require([row["sequence"] for row in rows] == list(range(len(rows))), "operation_sequence")
    require(len({row["id"] for row in rows}) == len(rows), "operation_identity")
    settled=held=0
    counts={phase:{model:0 for model in manifest["models"]} for phase in PHASES}
    details={phase:dict(count_operations=0,generation_dispatch_attempts=0,
        settled_nanousd=0,held_nanousd=0,unresolved_operations=0,
        independently_priced_generation_nanousd=0,priced_generation_records=0,
        unknown_or_absent_generation_usage=0,unscored_operations=0) for phase in PHASES}
    for row in rows:
        phase,model=row["phase"],row["model"]
        require(row["state"] in ("counting","dispatched","settling","unknown","complete","invalid_response"),
                "operation_state")
        require(phase in PHASES and model in manifest["models"], "operation_assignment")
        counts[phase][model]+=1
        require(counts[phase][model] <= manifest["phase_limits"][phase][model], "phase_cap")
        config=manifest["models"][model]; prices=config["prices"]
        count=row["counted_input"]
        require(count is None or type(count) is int and 0<count<=config["max_input_tokens"], "count_bound")
        limit=(count if count is not None else config["max_input_tokens"])*max(prices[k] for k in audit.PRICE_KEYS[:4])
        limit+=config["max_output_tokens"]*prices["output_nanousd_per_token"]+prices["input_count_nanousd_per_request"]
        require(type(row["reserved"]) is int and row["reserved"] == limit
                and type(row["generated"]) is int and row["generated"] in (0,1)
                and (not row["generated"] or count is not None), "reservation")
        require(row["settled"] is None or type(row["settled"]) is int and 0<=row["settled"]<=limit,
                "settlement_bound")
        entry=details[phase]
        entry["count_operations"]+=1
        entry["generation_dispatch_attempts"]+=row["generated"]
        entry["unresolved_operations"]+=int(row["settled"] is None)
        value=row["settled"] if row["settled"] is not None else 0
        reserve=limit if row["settled"] is None else 0
        entry["settled_nanousd"]+=value;entry["held_nanousd"]+=reserve
        settled+=value;held+=reserve
        operation=root/"operations"/sha256(row["id"].encode()).hexdigest()
        if row["generated"]:
            try:
                require(not operation.is_symlink(),"operation_path")
                raw=(operation/"response.bin").read_bytes();meta=audit.read(operation/"transport.json")
                request=audit.read(operation/"request.json");intent=audit.read(operation/"intent.json")
                require(audit.digest(request)==row["request_sha"] and request["model"]==model
                        and intent["request_sha256"]==row["request_sha"] and intent["operation_id"]==row["id"]
                        and base64.b64decode(meta["raw"],validate=True)==raw,"retained_response_join")
                body,usage,amount=audit.billed(raw,meta["status"],model,config,count)
                # These figures describe the same request as its existing hold.
                # They never release or add to that original reservation.
                entry["independently_priced_generation_nanousd"]+=amount
                entry["priced_generation_records"]+=1
            except (ValueError,KeyError,TypeError,OSError):
                entry["unknown_or_absent_generation_usage"]+=1
    prior=header["prior_exposure_nanousd"]
    require(prior+settled+held <= header["allocation_nanousd"] <= 20_000_000_000, "whole_allocation")
    return header, rows, dict(status="original_ledger_claims_checked",settled_nanousd=settled,
        held_nanousd=held,prior_exposure_nanousd=prior,total_exposure_nanousd=prior+settled+held,
        invoice_usd=None,scope="Original shared ledger claims. Independent provider authentication is reported per phase.",
        phase_totals=details)


def inspect_stopped(folder, packets, manifest):
    """Return an aggregate-only inspection; unopened evaluation inputs stay private."""
    folder=Path(folder).resolve()
    require(set(packets) == set(PHASES),"packet_phases")
    require(all(audit.digest(packets[phase]) == manifest["packet_sha256"][phase] for phase in PHASES),
            "packet_commitment")
    launch=audit.read(folder/"launch.json")
    require(launch["manifest_sha256"] == audit.digest(manifest)
            and launch["mode"] in ("live","scripted_mock"),"launch_identity")
    phase_rows={}; reports={}
    for phase in PHASES:
        assigned=len(packets[phase])*len(manifest["models"])*len(audit.ARMS)*manifest["repetitions"]
        try:
            records,markers,states=_inventory(folder,phase,packets[phase],manifest)
            phase_rows[phase]=records
            reports[phase]=dict(assigned=assigned,stored_terminal_sessions=len(records),
                write_ahead_markers=markers,stored_status_counts=states or {},
                missing_terminal_sessions=assigned-len(records),
                inventory_status="checked",financial_evidence_status="not_verified",
                authenticated_completed_answers=None,repairs=None,clean_preserved=None,regressions=None,
                treatment_deliveries=None,orphan_operations=0)
        except (ValueError,TypeError,KeyError,OSError):
            phase_rows[phase]=None
            reports[phase]=dict(assigned=assigned,inventory_status="invalid_or_unreadable",
                financial_evidence_status="not_verified",authenticated_completed_answers=None,
                repairs=None,clean_preserved=None,regressions=None,treatment_deliveries=None)
    try:
        header,operations,exposure=_exposure(folder,manifest)
        require(header["mode"] == launch["mode"],"mode_identity")
    except (ValueError,TypeError,KeyError,OSError,sqlite3.DatabaseError):
        operations=[]
        exposure=dict(status="invalid_or_unreadable",settled_nanousd=None,held_nanousd=None,
            prior_exposure_nanousd=manifest["prior_exposure_nanousd"],total_exposure_nanousd=None,invoice_usd=None)
    for phase in PHASES:
        records=phase_rows[phase]
        if records is None:continue
        joined={turn["operation_id"] for row in records for turn in row["turns"] if turn["request"] is not None}
        reports[phase]["orphan_operations"]=sum(row["phase"]==phase and row["id"] not in joined for row in operations)
        if exposure["status"] != "original_ledger_claims_checked":continue
        if not records and not any(row["phase"]==phase for row in operations):
            reports[phase].update(financial_evidence_status="not_started",authenticated_completed_answers=0)
            continue
        try:
            checked=audit.audit(folder,records,manifest,cases=packets[phase],phase=phase)
            outcomes=[audit.verify_record(next(c for c in packets[phase] if c["id"]==row["case_id"]),row,manifest)
                      for row in records]
            reports[phase].update(financial_evidence_status="authenticated",independent_phase_audit_sha256=audit.digest(checked),
                authenticated_completed_answers=sum(row["complete"] for row in outcomes),
                repairs=sum(row["defective"] and row["final_correct"] for row in outcomes),
                clean_preserved=sum(not row["defective"] and row["final_correct"] for row in outcomes),
                regressions=sum(not row["defective"] and row["complete"] and not row["final_correct"] for row in outcomes),
                treatment_deliveries=sum(row["delivery_verified"] for row in outcomes))
        except (ValueError,TypeError,KeyError,OSError,AttributeError,StopIteration):
            reports[phase]["financial_evidence_status"]="not_authenticated"
    return dict(schema_version=1,report_kind="successor_operational_readback",study_id=manifest["study_id"],
        manifest_sha256=audit.digest(manifest),mode=launch["mode"],status="observed_capture",
        phases=reports,exposure=exposure,provider_requests=0,
        method_comparison="not_established_by_this_operational_inspection",
        limitation="Stored status counts are file claims. Financial outcomes are reported only after independent provider-joined phase verification. Missing rows and orphan operations are never reconstructed as answers. Priced usage and a held reservation can refer to the same request and must not be added.")
