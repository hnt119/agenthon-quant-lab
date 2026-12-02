"""Explicitly authorized, bounded live transport for the separate feedback pilot.

Importing this module makes no request. Tests inject a transport. The real
launcher requires separate exact-manifest authorization and qualified receipts.
"""
import argparse
import base64
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from hashlib import sha256
import http.client
import importlib.util
import json
import multiprocessing
import os
from pathlib import Path
import re
import signal
import ssl
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / "experiments/feedback-pilot-v1"
SPEC = importlib.util.spec_from_file_location("feedback_pilot_launch_primitives", HERE / "pilot.py")
pilot = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(pilot)
UTC = timezone.utc
COUNT_KEYS = ("model", "instructions", "input", "text", "reasoning", "tools", "parallel_tool_calls")


def require(ok, code):
    if not ok:
        raise ValueError("launch/" + code)


def now():
    return datetime.now(UTC)


def instant(value):
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    require(parsed.utcoffset() == timedelta(0), "expected_utc")
    return parsed


def atomic(path, value):
    """Create one immutable private record and synchronize it before continuing."""
    path = Path(path)
    data = value if isinstance(value, bytes) else pilot.canonical(value)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(descriptor, "wb") as file:
        file.write(data)
        file.flush()
        os.fsync(file.fileno())
    directory = os.open(path.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def private_input(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink() and path.stat().st_mode & 0o077 == 0,
            "gate_file_must_be_private")
    require(path.stat().st_size <= 1_000_000, "gate_file_too_large")
    with path.open("rb") as file:
        raw = file.read(1_000_001)
    require(len(raw) <= 1_000_000, "gate_file_too_large")
    return json.loads(raw,object_pairs_hook=pilot.unique)


def bounded_input(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= 1_000_000,
            "qualification_file_bound")
    with path.open("rb") as file:
        raw = file.read(1_000_001)
    require(len(raw) <= 1_000_000, "qualification_file_bound")
    return json.loads(raw,object_pairs_hook=pilot.unique)


def allocation(text):
    require(isinstance(text, str) and re.fullmatch(r"(?:0|[1-5])(?:\.[0-9]{1,9})?", text), "allocation")
    amount = Decimal(text) * 1_000_000_000
    require(0 < amount <= pilot.MAX_ALLOCATION_NANOUSD and amount == int(amount), "allocation")
    return int(amount)


def gate(manifest_hash, auth_path, qualification_path, reference_path, price_path, usd, project, at):
    manifest = pilot.manifest_valid()
    actual = pilot.digest((HERE / "manifest.json").read_bytes())
    require(actual == manifest_hash and re.fullmatch(r"[a-f0-9]{64}", actual), "exact_manifest")
    auth = private_input(auth_path)
    qualification, reference, prices = [bounded_input(p) for p in (qualification_path, reference_path, price_path)]
    require(auth["schema_version"] == 1 and auth["authorized_by"] == "hnt119"
            and auth["manifest_sha256"] == actual and auth["project_id"] == project
            and auth["accept_model_alias_limitation"] is True
            and auth["launcher_sha256"] == pilot.digest(Path(__file__).read_bytes()),
            "separate_owner_authorization")
    cap = allocation(usd)
    require(cap == allocation(auth["maximum_usd"]) and
            instant(auth["issued_utc"]) <= at <= instant(auth["expires_utc"]), "authorization_date_or_cap")
    for key, path in (("qualification_sha256", qualification_path), ("reference_sha256", reference_path),
                      ("price_sha256", price_path)):
        require(auth[key] == pilot.digest(Path(path).read_bytes()), "authorization_receipt_digest")
    require(qualification["manifest_sha256"] == actual
            and qualification["authorized_usd"] == 0
            and qualification["request_preparation"]["requests"] == 120
            and qualification["mock_campaign"]["requests"] == 120
            and qualification["mock_campaign"]["live_calls"] == 0, "offline_qualification")
    require(reference["manifest_sha256"] == actual and reference["status"] == "passed"
            and reference["cases"] == 20 and reference["families"] == 10
            and reference["reference_arithmetic"] == "independent exact Fraction arithmetic"
            and reference["cases_sha256"] == manifest["private_commitments"]["cases_sha256"]
            and reference["references_sha256"] == manifest["private_commitments"]["references_sha256"],
            "independent_reference_acceptance")
    require(prices["manifest_sha256"] == actual and prices["model"] == pilot.MODEL
            and prices["prices"] == manifest["prices"] and prices["standard_global"] is True
            and prices["unknown_premiums"] == [] and prices["input_count_price_usd"] == "0"
            and prices["input_count_pricing_source"] ==
            "https://help.openai.com/en/articles/4936856-understanding-and-counting-tokens"
            and instant(prices["verified_utc"]) <= at <= instant(prices["valid_until_utc"])
            and at.date().isoformat() <= manifest["prices"]["expires_after"], "dated_price_qualification")
    require(re.fullmatch(r"proj_[A-Za-z0-9_-]{1,100}", project), "project_identity")
    return manifest, auth, cap


def trust_context():
    context = ssl.create_default_context()
    if not context.cert_store_stats()["x509_ca"]:
        require(not os.getenv("SSL_CERT_FILE") and not os.getenv("SSL_CERT_DIR"), "configured_ca_unavailable")
        context.load_verify_locations(cafile="/etc/ssl/cert.pem")
    require(context.cert_store_stats()["x509_ca"] > 0 and context.check_hostname
            and context.verify_mode == ssl.CERT_REQUIRED, "verified_tls_required")
    return context


def network_child(writer, operation, body, key, project, seconds):
    """One fixed-origin HTTP operation; no redirects and no retry."""
    connection = None
    started = time.monotonic()
    result = {"status": None, "request_id": None, "raw": "", "fault": None}
    phase = "connect"
    try:
        routes = {"access": ("GET", "/v1/models/" + pilot.MODEL, None),
                  "count": ("POST", "/v1/responses/input_tokens", body),
                  "generate": ("POST", "/v1/responses", body)}
        method, route, payload = routes[operation]
        limit = pilot.MAX_RESPONSE_BYTES if operation == "generate" else 8192
        connection = http.client.HTTPSConnection("api.openai.com", timeout=seconds, context=trust_context())
        connection.connect()
        remaining = seconds - (time.monotonic() - started)
        require(remaining > 0, "deadline_before_send")
        connection.sock.settimeout(remaining)
        phase = "send"
        connection.request(method, route, body=None if payload is None else pilot.canonical(payload),
                           headers={"Authorization": "Bearer " + key, "OpenAI-Project": project,
                                    "Content-Type": "application/json", "Accept": "application/json"})
        phase = "read"
        response = connection.getresponse()
        result["status"] = response.status
        rid = response.getheader("x-request-id", "")
        if re.fullmatch(r"req_[A-Za-z0-9_-]{1,120}", rid):
            result["request_id"] = rid
        chunks, observed = [], 0
        while observed <= limit:
            remaining = seconds - (time.monotonic() - started)
            require(remaining > 0, "read_deadline")
            connection.sock.settimeout(remaining)
            chunk = response.read(min(16384, limit + 1 - observed))
            if not chunk:
                break
            chunks.append(chunk)
            observed += len(chunk)
        raw = b"".join(chunks)
        result["raw"] = base64.b64encode(raw).decode()
        if len(raw) > limit:
            result["fault"] = "response_too_large"
        elif not raw:
            result["fault"] = "empty_response"
        elif response.status != 200:
            result["fault"] = "http_non_success"
    except (ValueError, OSError, http.client.HTTPException) as error:
        result["fault"] = "transport_" + phase + "_" + type(error).__name__
    finally:
        if connection:
            connection.close()
    result["latency_seconds"] = time.monotonic() - started
    try:
        writer.send_bytes(pilot.canonical(result))
    finally:
        writer.close()


class ProjectTransport:
    def __init__(self, project, key_env="OPENAI_API_KEY"):
        require(re.fullmatch(r"[A-Z][A-Z0-9_]{0,80}", key_env), "credential_environment_name")
        self.key = os.environ.get(key_env)
        require(isinstance(self.key, str) and self.key.isascii() and self.key
                and not any(c.isspace() for c in self.key), "missing_project_credential")
        self.project = project
        trust_context()

    def __call__(self, operation, body, timeout, cancelled):
        context = multiprocessing.get_context("spawn")
        reader, writer = context.Pipe(duplex=False)
        process = context.Process(target=network_child,
                                  args=(writer, operation, body, self.key, self.project, timeout))
        process.start()
        writer.close()
        deadline = time.monotonic() + timeout
        try:
            while True:
                if cancelled():
                    raise InterruptedError("cancelled")
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError("wall_deadline")
                if reader.poll(min(0.1, remaining)):
                    data = reader.recv_bytes(400000)
                    return json.loads(data, object_pairs_hook=pilot.unique)
                if not process.is_alive():
                    raise OSError("transport_child_exited")
        finally:
            if process.is_alive():
                process.terminate()
            process.join(timeout=1)
            if process.is_alive():
                process.kill()
                process.join(timeout=1)
            reader.close()


def invoke(transport, operation, body, timeout, cancelled):
    require(timeout > 0 and not cancelled(), "cancelled_or_deadline")
    result = transport(operation, body, timeout, cancelled)
    require(isinstance(result, dict) and set(result) == {
        "status", "request_id", "raw", "fault", "latency_seconds"}, "transport_schema")
    raw = base64.b64decode(result["raw"], validate=True)
    limit = pilot.MAX_RESPONSE_BYTES if operation == "generate" else 8192
    require(len(raw) <= limit + 1, "transport_bound")
    return result, raw


def bind_provider_id(ledger, kind, identity, request_id, raw_sha):
    """Bind a returned provider identity once before any accounting settlement."""
    if identity is None:
        return
    prefix = "resp_" if kind == "response" else "req_"
    require(isinstance(identity, str) and
            re.fullmatch(prefix + r"[A-Za-z0-9_-]{1,120}", identity), "provider_identity")
    ledger.db.execute("CREATE TABLE IF NOT EXISTS provider_ids "
                      "(kind TEXT NOT NULL,id TEXT NOT NULL,slot TEXT NOT NULL,raw_sha TEXT NOT NULL,"
                      "PRIMARY KEY(kind,id),UNIQUE(kind,slot))")
    ledger.db.execute("BEGIN IMMEDIATE")
    try:
        old = ledger.db.execute("SELECT slot,raw_sha FROM provider_ids WHERE kind=? AND id=?",
                                (kind,identity)).fetchone()
        require(old is None or old == (request_id,raw_sha), "duplicate_provider_identity")
        prior = ledger.db.execute("SELECT id,raw_sha FROM provider_ids WHERE kind=? AND slot=?",
                                  (kind,request_id)).fetchone()
        require(prior is None or prior == (identity,raw_sha), "changed_provider_identity")
        ledger.db.execute("INSERT OR IGNORE INTO provider_ids VALUES (?,?,?,?)",
                          (kind,identity,request_id,raw_sha))
        ledger.db.execute("COMMIT")
    except BaseException:
        ledger.db.execute("ROLLBACK")
        raise


def priced_response(raw, status):
    """Accept only the explicitly priced Standard, text-only accounting envelope."""
    require(status == 200 and isinstance(raw,bytes) and 0 < len(raw) <= pilot.MAX_RESPONSE_BYTES,
            "http_or_response_bound")
    envelope = json.loads(raw,object_pairs_hook=pilot.unique)
    require(isinstance(envelope,dict), "response_envelope_not_object")
    require(envelope.get("model") == pilot.MODEL and
            isinstance(envelope.get("id"),str), "priced_model_identity")
    require(envelope.get("service_tier") == "default", "unpriced_service_tier")
    require(envelope.get("tools",[]) == [], "unpriced_hosted_tools")
    items = envelope.get("output")
    require(isinstance(items,list) and len(items) <= 8 and all(isinstance(i,dict) and
            i.get("type") in ("message","reasoning") for i in items), "unpriced_output_item")
    hosted = envelope.get("tool_usage",{})
    def zero(value, depth=0):
        if isinstance(value,dict):
            return depth < 5 and len(value) <= 16 and all(zero(v,depth+1) for v in value.values())
        return type(value) is int and value == 0
    require(isinstance(hosted,dict) and set(hosted) <= {"image_gen","web_search"}
            and all(isinstance(v,dict) and zero(v) for v in hosted.values()), "unpriced_tool_usage")
    usage = envelope.get("usage")
    require(isinstance(usage,dict), "missing_usage")
    details = usage.get("input_tokens_details")
    require(isinstance(details,dict) and "cached_tokens" in details and
            set(details) <= {"cached_tokens","cache_write_tokens","cache_write_tokens_details"},
            "unknown_cache_details")
    writes = details.get("cache_write_tokens_details",{})
    require(isinstance(writes,dict) and set(writes) <= {"ttl_30m_tokens","ttl_12h_tokens"}
            and all(type(v) is int and v == 0 for v in
                    [details.get("cache_write_tokens",0),*writes.values()]), "unpriced_cache_write")
    clean_usage = {**usage,"input_tokens_details":{"cached_tokens":details["cached_tokens"]}}
    normalized = pilot.normalize_usage(clean_usage)
    return envelope,normalized


def recover(raw, operation, ledger, request_id, status, provider_request_id=None):
    row = ledger.db.execute("SELECT settled,counted_input FROM calls WHERE id=?", (request_id,)).fetchone()
    require(row is not None, "missing_reservation")
    raw_sha = pilot.digest(raw)
    bind_provider_id(ledger,"request",provider_request_id,request_id,raw_sha)
    envelope,usage = priced_response(raw,status)
    bind_provider_id(ledger,"response",envelope["id"],request_id,raw_sha)
    i,o,c = (usage[k] for k in ("input_tokens","output_tokens","cached_input_tokens"))
    cost = (i-c)*100+c*10+o*500
    require(i == row[1], "counted_input_mismatch")
    if row[0] is None:
        cost = ledger.settle(request_id,usage)
    else:
        require(cost == row[0], "recovery_usage")
    try:
        decision,_ = pilot.validate_response(raw,operation)
        state,error = "complete",None
    except (ValueError,KeyError,TypeError,AttributeError):
        decision,state,error = None,"invalid_response","semantic_response_validation"
    return {"status":state,"decision":decision,"response_id":envelope["id"],
            "usage":usage,"settled_nanousd":cost,"error":error,"billing_tier":"default"}


def evidence_mode(campaign):
    header = Path(campaign) / "campaign.json"
    mode = pilot.read(header)["mode"] if header.exists() else "scripted_mock"
    require(mode in ("live","scripted_mock"), "capture_mode")
    return mode


def slot_record(slot, ledger, folder):
    mode = evidence_mode(folder.parent)
    base = {key: slot[key] for key in ("request_id", "case_id", "repetition", "condition", "index", "request_sha256")}
    row = ledger.db.execute("SELECT reserved,counted_input,settled FROM calls WHERE id=?",
                            (slot["request_id"],)).fetchone()
    raw_file = folder / "response.bin"
    base.update(status="unknown" if row else "not_run", decision=None, usage=None,
                settled_nanousd=None if row is None else row[2], reserved_nanousd=0 if row is None else row[0],
                counted_input=None if row is None else row[1], latency_seconds=None,
                mode=mode, model_calls=int(row is not None and mode == "live"),
                simulated_model_calls=int(row is not None and mode == "scripted_mock"),
                actual_paid_usd=0 if mode == "scripted_mock" else None,
                billing_tier=None, provider_request_id=None, error="unreconciled_dispatch" if row else
                "input_count_unresolved" if (folder / "count-intent.json").exists()
                and not (folder / "count.json").exists() else None, response_id=None,
                count_requests=int((folder / "count-intent.json").exists()),
                response_sha256=pilot.digest(raw_file.read_bytes()) if raw_file.is_file() else None)
    return base


def expected_slots(cases):
    slots = []
    for rep in range(3):
        for index, case in enumerate(cases):
            arms = ("masked", "verifier") if (rep + index) % 2 == 0 else ("verifier", "masked")
            for arm in arms:
                raw = pilot.canonical(pilot.request(case, arm))
                rid = pilot.digest(pilot.canonical([case["id"], rep, arm]))[:24]
                slots.append({"request_id": rid, "case_id": case["id"], "repetition": rep,
                              "condition": arm, "filename": rid + ".json",
                              "request_sha256": pilot.digest(raw), "request_bytes": len(raw), "index": len(slots)})
    return slots


def run_slot(slot, request, operation, campaign, ledger, transport, timeout, cancelled):
    folder = campaign / f"{slot['index']:03d}-{slot['request_id']}"
    folder.mkdir(mode=0o700, exist_ok=True)
    final = folder / "final.json"
    if final.is_file():
        stored = pilot.read(final)
        require(stored["mode"] == evidence_mode(campaign), "final_evidence_mode_changed")
        return stored
    row = ledger.db.execute("SELECT reserved FROM calls WHERE id=?", (slot["request_id"],)).fetchone()
    metadata, raw_file = folder / "transport.json", folder / "response.bin"
    if row is not None:
        if not (metadata.is_file() and raw_file.is_file()):
            return slot_record(slot, ledger, folder)
    else:
        count_file = folder / "count.json"
        if not count_file.exists():
            require(not (folder / "count-intent.json").exists(), "uncertain_count_not_retried")
            atomic(folder / "count-intent.json", {"request_sha256": slot["request_sha256"]})
            count_body = {key: request[key] for key in COUNT_KEYS}
            result, raw = invoke(transport, "count", count_body, timeout(), cancelled)
            atomic(folder / "count-transport.json", result)
            require(result["status"] == 200 and result["fault"] is None, "input_count_transport")
            counted = json.loads(raw, object_pairs_hook=pilot.unique)
            require(set(counted) == {"object", "input_tokens"} and counted["object"] == "response.input_tokens"
                    and type(counted["input_tokens"]) is int and 0 <= counted["input_tokens"] <= 10000,
                    "provider_input_count")
            atomic(count_file, counted)
        counted = pilot.read(count_file)["input_tokens"]
        require(not cancelled(), "cancelled_before_reservation")
        ledger.reserve(slot["request_id"], counted)
        atomic(folder / "dispatch-intent.json", {"request_sha256": slot["request_sha256"],
                                                "maximum_output_tokens": 512})
        try:
            result, raw = invoke(transport, "generate", request, timeout(), cancelled)
        except (OSError, ValueError, TimeoutError, InterruptedError):
            return slot_record(slot, ledger, folder)
        atomic(raw_file, raw)
        atomic(metadata, result)
    result, raw = pilot.read(metadata), raw_file.read_bytes()
    record = slot_record(slot, ledger, folder)
    record["latency_seconds"] = result["latency_seconds"]
    record["provider_request_id"] = result["request_id"]
    try:
        body = json.loads(raw,object_pairs_hook=pilot.unique)
        if isinstance(body,dict) and isinstance(body.get("id"),str) and re.fullmatch(r"resp_[A-Za-z0-9_-]{1,120}",body["id"]):
            record["response_id"] = body["id"]
    except (ValueError,TypeError):
        pass
    try:
        settled = recover(raw, operation, ledger, slot["request_id"], result["status"],result["request_id"])
        record.update(settled)
        if record["status"] == "invalid_response":
            record["error"] = "semantic_response_validation"
    except (ValueError, KeyError, TypeError, AttributeError, json.JSONDecodeError):
        record["status"], record["error"] = "unknown", result["fault"] or "usage_or_identity_unreconciled"
    atomic(final, record)
    return record


def snapshot(campaign, ledger):
    header = pilot.read(campaign / "campaign.json")
    mode = evidence_mode(campaign)
    rows = []
    for slot in header["slots"]:
        folder = campaign / f"{slot['index']:03d}-{slot['request_id']}"
        final = folder / "final.json"
        row = pilot.read(final) if final.exists() else slot_record(slot, ledger, folder)
        require(row["mode"] == mode and (mode != "scripted_mock" or
                row["model_calls"] == row["actual_paid_usd"] == 0), "snapshot_evidence_mode_changed")
        rows.append(row)
    totals = ledger.totals()
    result = {"mode": mode, "manifest_sha256": header["manifest_sha256"], "records": rows,
              "ledger": totals, "ledger_kind": "provider_list_price" if mode == "live" else "simulated",
              "actual_model_calls": sum(r["model_calls"] for r in rows) if mode == "live" else 0,
              "actual_paid_usd": None if mode == "live" else 0,
              "simulated_model_calls": sum(r["simulated_model_calls"] for r in rows)}
    folder = campaign / "snapshots"
    folder.mkdir(mode=0o700, exist_ok=True)
    atomic(folder / f"{len(list(folder.glob('*.json'))):04d}.json", result)
    import tempfile
    descriptor, name = tempfile.mkstemp(prefix=".records-", dir=campaign)
    os.close(descriptor)
    tmp = Path(name)
    tmp.unlink()
    atomic(tmp, result)
    os.replace(tmp, campaign / "records.json")
    return result


def bounded_timeout(deadline, opened, clock, monotonic):
    initial = clock()
    require(opened <= initial < deadline, "campaign_deadline")
    started = monotonic()
    remaining_start = (deadline - initial).total_seconds()
    def remaining():
        require(clock() >= opened, "clock_before_campaign")
        seconds = min((deadline - clock()).total_seconds(), remaining_start - (monotonic() - started))
        require(seconds > 0, "whole_campaign_deadline")
        return min(30, seconds)
    return remaining


def launch(args, transport_factory=ProjectTransport, clock=now, monotonic=time.monotonic):
    require(args.live is True, "separate_live_opt_in_required")
    mode = "live" if transport_factory is ProjectTransport else "scripted_mock"
    at = clock()
    manifest, auth, cap = gate(args.manifest_sha256, args.authorization, args.qualification,
                               args.references, args.prices, args.authorize_usd, args.project_id, at)
    cases = pilot.load_cases(args.bundle, manifest)
    require(not args.out.is_symlink(), "campaign_symlink")
    campaign = args.out.resolve()
    require(not campaign.is_relative_to(ROOT), "campaign_must_be_private_outside_checkout")
    campaign.mkdir(mode=0o700, parents=False, exist_ok=True)
    require(not campaign.is_symlink() and campaign.stat().st_mode & 0o077 == 0, "campaign_permissions")
    import fcntl
    with (campaign / "lock").open("a") as lock:
        os.chmod(campaign / "lock", 0o600)
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        header_file = campaign / "campaign.json"
        gates = {name: pilot.digest(Path(path).read_bytes()) for name, path in (
            ("authorization", args.authorization), ("qualification", args.qualification),
            ("references", args.references), ("prices", args.prices))}
        if not header_file.exists():
            captured_gates = campaign / "gates"
            captured_gates.mkdir(mode=0o700)
            for name,path in (("authorization",args.authorization),("qualification",args.qualification),
                              ("references",args.references),("prices",args.prices)):
                raw = Path(path).read_bytes()
                require(pilot.digest(raw) == gates[name], "gate_changed_during_capture")
                atomic(captured_gates / (name + ".json"),raw)
            atomic(captured_gates / "manifest.json",(HERE / "manifest.json").read_bytes())
            pilot.prepare(args.bundle, campaign / "requests")
            slots = pilot.read(campaign / "requests/requests.json")["requests"]
            for index, slot in enumerate(slots):
                slot["index"] = index
            atomic(header_file, {"mode":mode,"manifest_sha256": args.manifest_sha256, "gates": gates, "slots": slots,
                                 "project_id": args.project_id, "allocation_nanousd": cap,
                                 "opened_utc": at.isoformat(),
                                 "deadline_utc": min(at + timedelta(seconds=3600), instant(auth["expires_utc"]),
                                     instant(bounded_input(args.prices)["valid_until_utc"])).isoformat()})
        header = pilot.read(header_file)
        require(header["mode"] == mode, "transport_evidence_mode_changed")
        require(header["manifest_sha256"] == args.manifest_sha256 and header["gates"] == gates
                and header["project_id"] == args.project_id and header["allocation_nanousd"] == cap
                and len(header["slots"]) == 120, "campaign_identity_changed")
        require(all(pilot.digest((campaign / "gates" / (name + ".json")).read_bytes()) == value
                    for name,value in gates.items()), "captured_qualification_changed")
        require(pilot.digest((campaign / "gates/manifest.json").read_bytes()) == args.manifest_sha256,
                "captured_manifest_changed")
        timeout = bounded_timeout(instant(header["deadline_utc"]), instant(header["opened_utc"]), clock, monotonic)
        cancelled = lambda: args.cancel_file is not None and args.cancel_file.exists()
        ledger = pilot.BudgetLedger(campaign / "reservations.sqlite", cap)
        try:
            require(header["slots"] == expected_slots(cases), "slot_order_or_identity_changed")
            transport = transport_factory(args.project_id, args.key_env)
            if not (campaign / "access.json").exists():
                require(not (campaign / "access-intent.json").exists(), "uncertain_access_not_retried")
                atomic(campaign / "access-intent.json", {"project_id": args.project_id, "model": pilot.MODEL})
                result, raw = invoke(transport, "access", None, timeout(), cancelled)
                atomic(campaign / "access-transport.json", result)
                require(result["status"] == 200 and result["fault"] is None, "project_model_access")
                model = json.loads(raw, object_pairs_hook=pilot.unique)
                require(model.get("id") == pilot.MODEL and model.get("object") == "model"
                        and type(model.get("created")) is int and model["created"] > 0
                        and isinstance(model.get("owned_by"), str), "project_model_identity")
                atomic(campaign / "access.json", model)
            case_map = {case["id"]: case for case in cases}
            for slot in header["slots"]:
                if cancelled():
                    break
                timeout()
                request_file = campaign / "requests" / slot["filename"]
                request = pilot.read(request_file)
                case = case_map[slot["case_id"]]
                require(pilot.digest(request_file.read_bytes()) == slot["request_sha256"]
                        and request == pilot.request(case, slot["condition"]), "rendered_request_changed")
                held = ledger.totals()["held_nanousd"]
                existing = ledger.db.execute("SELECT 1 FROM calls WHERE id=?", (slot["request_id"],)).fetchone()
                if held and existing is None:
                    break
                record = run_slot(slot, request, case["program"]["operation"], campaign,
                                  ledger, transport, timeout, cancelled)
                if record["status"] == "unknown":
                    break
            return snapshot(campaign, ledger)
        except (ValueError, OSError, TypeError, AttributeError, KeyError, TimeoutError, InterruptedError, KeyboardInterrupt):
            return snapshot(campaign, ledger)
        finally:
            ledger.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Separate future explicit live opt-in")
    parser.add_argument("--manifest-sha256", required=True)
    for name in ("bundle", "out", "authorization", "qualification", "references", "prices"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--authorize-usd", required=True)
    parser.add_argument("--project-id", required=True)
    parser.add_argument("--key-env", default="OPENAI_API_KEY")
    parser.add_argument("--cancel-file", type=Path)
    args = parser.parse_args()
    try:
        result = launch(args)
        print(json.dumps({"slots": len(result["records"]), "ledger": result["ledger"],
                          "complete": sum(r["status"] == "complete" for r in result["records"]),
                          "unknown": sum(r["status"] == "unknown" for r in result["records"])}, sort_keys=True))
    except (ValueError, OSError, KeyError) as error:
        parser.exit(1, "Stopped: " + str(error) + "\n")


if __name__ == "__main__":
    main()
