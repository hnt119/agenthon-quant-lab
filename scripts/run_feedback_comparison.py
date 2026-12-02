"""Run one explicitly authorized two-model comparison with one durable budget.

Importing this module makes no request. Test transports cannot create live evidence.
"""
import argparse
import base64
from datetime import datetime, timezone, timedelta
from decimal import Decimal
import fcntl
from hashlib import sha256
import json
import multiprocessing
import os
from pathlib import Path
import pickle
import re
import sqlite3
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import run_feedback_pilot as previous
from scripts import prepare_feedback_comparison as protocol

p = previous.pilot
MODELS = ("gpt-6-luna", "gpt-6.2-sol")
MAX_CAP = 20_000_000_000


def require(ok, code):
    if not ok:
        raise ValueError("comparison/" + code)


class OperationalStop(ValueError):
    def __init__(self, stage, reason, http_status=None):
        super().__init__(reason)
        self.stage = stage
        self.reason = reason
        self.http_status = http_status if type(http_status) is int and 100 <= http_status <= 599 else None


def stop_diagnostic(stage, error, http_status=None):
    if isinstance(error, OperationalStop):
        stage, reason, http_status = error.stage, error.reason, error.http_status
    elif isinstance(error, (KeyboardInterrupt, InterruptedError)):
        reason = "cancelled"
    elif isinstance(error, TimeoutError):
        reason = "deadline"
    else:
        text = str(error)
        match = re.fullmatch(r"(?:comparison|launch)/([a-z][a-z0-9_]{0,70})", text)
        reason = match.group(1) if match else "operation_failed"
    if not re.fullmatch(r"[a-z][a-z0-9_]{0,70}", reason):
        reason = "operation_failed"
    return dict(stage=stage, reason=reason, http_status=http_status)


def allocation(value):
    require(isinstance(value, str) and re.fullmatch(r"(?:0|[1-9][0-9]?)(?:\.[0-9]{1,9})?", value), "allocation")
    amount = Decimal(value) * 1_000_000_000
    require(amount == int(amount) and 0 < amount <= MAX_CAP, "allocation")
    return int(amount)


def model_prices(manifest, model):
    matches = [row["prices"] for row in manifest["models"] if row["id"] == model]
    require(len(matches) == 1 and model in MODELS, "model_tariff")
    result = matches[0]
    keys = ("ordinary_input_nanousd_per_token", "cached_input_nanousd_per_token",
            "output_nanousd_per_token", "reservation_input_nanousd_per_token")
    require(all(type(result[key]) is int and result[key] >= 0 for key in keys), "tariff_values")
    require(result[keys[3]] >= max(result[keys[0]], result[keys[1]]), "reservation_tariff")
    return result


def maximum_exposure(manifest):
    return sum(120 * (10000 * model_prices(manifest, model)["reservation_input_nanousd_per_token"]
                      + 512 * model_prices(manifest, model)["output_nanousd_per_token"])
               for model in MODELS)


def implementation_identity():
    paths = ("scripts/run_feedback_comparison.py", "scripts/prepare_feedback_comparison.py",
             "scripts/run_feedback_pilot.py", "scripts/score_feedback_pilot.py",
             "experiments/feedback-pilot-v1/pilot.py", "experiments/feedback-pilot-v1/gateway.py",
             "experiments/feedback-pilot-v1/prompt.txt")
    identities = {path: p.digest((ROOT / path).read_bytes()) for path in paths}
    return dict(files=identities, sha256=p.digest(p.canonical(identities)))


def verify_overlap(path, manifest):
    observation = previous.private_input(path)
    require(observation["status"] == "passed" and observation["generation_dispatches"] == 0
            and observation["settled_nanousd"] == observation["held_nanousd"] == 0
            and observation["previous_manifest_sha256"] == manifest["previous_manifest_sha256"],
            "overlap_observation")
    roots = observation["roots"]
    require(isinstance(roots, list) and 1 <= len(roots) <= 8, "overlap_roots")
    for entry in roots:
        folder = Path(entry["path"])
        require(folder.is_absolute() and not folder.is_symlink() and not folder.resolve().is_relative_to(ROOT),
                "overlap_private_path")
        header = folder / "campaign.json"
        expected = entry["campaign_sha256"]
        if expected is None:
            require(not header.exists() and not (folder / "reservations.sqlite").exists()
                    and not any(folder.glob("**/dispatch-intent.json")), "overlapping_campaign_appeared")
        else:
            require(header.is_file() and not header.is_symlink()
                    and p.digest(header.read_bytes()) == expected, "overlap_identity_changed")
            require(p.read(header)["mode"] == "scripted_mock", "overlapping_live_campaign")
    return observation


def gate(args, at):
    manifest = protocol.load_manifest(args.manifest)
    digest = p.digest(Path(args.manifest).read_bytes())
    require(digest == args.manifest_sha256, "exact_manifest")
    auth = previous.private_input(args.authorization)
    qualification, references, prices = [previous.bounded_input(path) for path in
                                         (args.qualification, args.references, args.prices)]
    require(auth["authorized_by"] == "hnt119" and auth["schema_version"] == 1
            and auth["manifest_sha256"] == digest and auth["project_id"] == args.project_id
            and auth["accept_model_alias_limitation"] is True
            and auth["launcher_sha256"] == p.digest(Path(__file__).read_bytes())
            and auth["implementation_sha256"] == implementation_identity()["sha256"]
            and auth["campaign_path_sha256"] == p.digest(str(Path(args.out).resolve()).encode()), "authorization_identity")
    cap = allocation(args.authorize_usd)
    require(cap == allocation(auth["maximum_usd"]) and
            previous.instant(auth["issued_utc"]) <= at <= previous.instant(auth["expires_utc"]), "authorization_window")
    require(previous.instant(auth["expires_utc"]) <= datetime(2026, 12, 9, 23, 59, 59, tzinfo=timezone.utc), "authorization_expiry")
    for name, path in (("qualification", args.qualification), ("reference", args.references), ("price", args.prices), ("overlap", args.overlap)):
        require(auth[name + "_sha256"] == p.digest(Path(path).read_bytes()), "authorization_receipt")
    require(qualification["manifest_sha256"] == digest and qualification["status"] == "passed"
            and qualification["generation_slots"] == 240 and qualification["model_calls"] == 0
            and qualification["implementation_sha256"] == implementation_identity()["sha256"],
            "offline_qualification")
    original = p.read(previous.HERE / "manifest.json")
    require(references["status"] == "passed" and references["cases"] == 20
            and references["families"] == 10
            and references["cases_sha256"] == original["private_commitments"]["cases_sha256"]
            and references["references_sha256"] == original["private_commitments"]["references_sha256"]
            and references["reference_arithmetic"] == "independent exact Fraction arithmetic", "reference_acceptance")
    require(prices["manifest_sha256"] == digest and prices["standard_global"] is True
            and prices["unknown_premiums"] == [] and prices["input_count_price_usd"] == "0"
            and previous.instant(prices["verified_utc"]) <= at <= previous.instant(prices["valid_until_utc"]),
            "price_window")
    require(prices["models"] == manifest["models"], "price_identity")
    require(maximum_exposure(manifest) <= cap, "whole_comparison_exceeds_allocation")
    require(re.fullmatch(r"proj_[A-Za-z0-9_-]{1,100}", args.project_id), "project_identity")
    # No previous dispatch can be ignored in a supposedly fresh comparison.
    verify_overlap(args.overlap, manifest)
    return manifest, auth, cap


class AggregateLedger:
    """A single transactionally enforced cap across both model assignments."""
    def __init__(self, path, cap, manifest):
        require(type(cap) is int and 0 < cap <= MAX_CAP, "ledger_cap")
        self.manifest = manifest
        self.db = sqlite3.connect(path, isolation_level=None)
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY,v TEXT NOT NULL)")
        self.db.execute("CREATE TABLE IF NOT EXISTS calls (id TEXT PRIMARY KEY,model TEXT NOT NULL,"
                        "reserved INTEGER NOT NULL,counted_input INTEGER NOT NULL,settled INTEGER,status TEXT NOT NULL)")
        Path(path).chmod(0o600)
        identity = {"allocation": str(cap), "manifest": p.digest(p.canonical(manifest))}
        for key, value in identity.items():
            self.db.execute("INSERT OR IGNORE INTO meta VALUES (?,?)", (key, value))
            require(self.db.execute("SELECT v FROM meta WHERE k=?", (key,)).fetchone()[0] == value,
                    "ledger_identity_changed")

    def reserve(self, request_id, model, tokens):
        require(type(tokens) is int and 0 <= tokens <= 10000, "count_bound")
        prices = model_prices(self.manifest, model)
        amount = tokens * prices["reservation_input_nanousd_per_token"] + 512 * prices["output_nanousd_per_token"]
        self.db.execute("BEGIN IMMEDIATE")
        try:
            used, count = self.db.execute("SELECT COALESCE(SUM(COALESCE(settled,reserved)),0),COUNT(*) FROM calls").fetchone()
            model_count = self.db.execute("SELECT COUNT(*) FROM calls WHERE model=?", (model,)).fetchone()[0]
            cap = int(self.db.execute("SELECT v FROM meta WHERE k='allocation'").fetchone()[0])
            require(count < 240 and model_count < 120 and used + amount <= cap, "aggregate_budget_or_inventory_exhausted")
            self.db.execute("INSERT INTO calls VALUES (?,?,?,?,NULL,?)", (request_id, model, amount, tokens, "reserved"))
            self.db.execute("COMMIT")
        except BaseException:
            self.db.execute("ROLLBACK")
            raise
        return amount

    def settle(self, request_id, usage):
        i, o, c = (usage[key] for key in ("input_tokens", "output_tokens", "cached_input_tokens"))
        require(set(usage) == {"input_tokens", "output_tokens", "cached_input_tokens"}
                and all(type(v) is int and v >= 0 for v in (i, o, c))
                and c <= i <= 10000 and o <= 512, "usage_bound")
        self.db.execute("BEGIN IMMEDIATE")
        try:
            row = self.db.execute("SELECT model,reserved,counted_input,settled FROM calls WHERE id=?", (request_id,)).fetchone()
            require(row is not None and i == row[2], "counted_input_mismatch")
            prices = model_prices(self.manifest, row[0])
            amount = ((i-c) * prices["ordinary_input_nanousd_per_token"]
                      + c * prices["cached_input_nanousd_per_token"] + o * prices["output_nanousd_per_token"])
            require(amount <= row[1] and (row[3] is None or row[3] == amount), "usage_or_settlement_changed")
            self.db.execute("UPDATE calls SET settled=?,status='settled' WHERE id=?", (amount, request_id))
            self.db.execute("COMMIT")
        except BaseException:
            self.db.execute("ROLLBACK")
            raise
        return amount

    def totals(self):
        settled, held, count = self.db.execute("SELECT COALESCE(SUM(settled),0),"
            "COALESCE(SUM(CASE WHEN settled IS NULL THEN reserved ELSE 0 END),0),COUNT(*) FROM calls").fetchone()
        return dict(settled_nanousd=settled, held_nanousd=held, requests_reserved=count)

    def close(self):
        self.db.close()


def network_child(writer, model, operation, body, key, project, seconds):
    # A fresh bounded worker owns its model identity. The historical module file
    # stays immutable and no model-specific mutable state is shared with the parent.
    previous.pilot.MODEL = model
    previous.network_child(writer, operation, body, key, project, seconds)


class ModelTransport(previous.ProjectTransport):
    def __init__(self, model, project, key_env):
        require(model in MODELS, "transport_model")
        super().__init__(project, key_env)
        self.model = model

    def __call__(self, operation, body, timeout, cancelled):
        require(operation in ("access", "count", "generate"), "transport_operation")
        require(operation == "access" or body["model"] == self.model, "transport_request_model")
        ctx = multiprocessing.get_context("spawn")
        reader, writer = ctx.Pipe(duplex=False)
        process = ctx.Process(target=network_child,
            args=(writer, self.model, operation, body, self.key, self.project, timeout))
        deadline = time.monotonic() + timeout
        try:
            process.start()
            writer.close()
            while True:
                if cancelled():
                    raise InterruptedError("cancelled")
                remaining = deadline-time.monotonic()
                require(remaining > 0, "wall_deadline")
                if reader.poll(min(.1, remaining)):
                    return json.loads(reader.recv_bytes(400000), object_pairs_hook=p.unique)
                if not process.is_alive():
                    raise OSError("transport_child_exited")
        finally:
            writer.close()
            if process.pid is not None:
                if process.is_alive():
                    process.terminate()
                process.join(timeout=1)
                if process.is_alive():
                    process.kill()
                    process.join(timeout=1)
            reader.close()


def priced_response(raw, status, model):
    require(model in MODELS, "response_model")
    # The original validator checks the full priced envelope and rejects tools,
    # unknown usage, cache writes and unsupported service tiers. Normalize only
    # model identity for that shared validator, after checking the actual model.
    require(status == 200 and isinstance(raw, bytes) and 0 < len(raw) <= 131072, "http_or_response_bound")
    value = json.loads(raw, object_pairs_hook=p.unique)
    require(isinstance(value, dict) and value.get("model") == model, "response_model_identity")
    normalized = dict(value, model=p.MODEL)
    _, usage = previous.priced_response(p.canonical(normalized), status)
    return value, usage


def recover(raw, operation, ledger, request_id, status, model, provider_request_id):
    previous.bind_provider_id(ledger, "request", provider_request_id, request_id, p.digest(raw))
    body, usage = priced_response(raw, status, model)
    previous.bind_provider_id(ledger, "response", body["id"], request_id, p.digest(raw))
    amount = ledger.settle(request_id, usage)
    try:
        decision, _ = p.validate_response(p.canonical(dict(body, model=p.MODEL)), operation)
        state, error = "complete", None
    except (ValueError, KeyError, TypeError, AttributeError):
        decision, state, error = None, "invalid_response", "semantic_response_validation"
    return dict(status=state, decision=decision, response_id=body["id"], usage=usage,
                settled_nanousd=amount, error=error, billing_tier="default")


def slot_record(slot, ledger, folder, mode):
    row = ledger.db.execute("SELECT reserved,counted_input,settled FROM calls WHERE id=?", (slot["request_id"],)).fetchone()
    result = {key: slot[key] for key in ("model", "request_id", "case_id", "repetition", "condition", "index", "request_sha256")}
    result.update(status="unknown" if row else "not_run", decision=None, usage=None,
        reserved_nanousd=0 if row is None else row[0], counted_input=None if row is None else row[1],
        settled_nanousd=None if row is None else row[2], latency_seconds=None,
        mode=mode, model_calls=int(row is not None and mode == "live"),
        simulated_model_calls=int(row is not None and mode == "scripted_mock"),
        actual_paid_usd=0 if mode == "scripted_mock" else None, billing_tier=None,
        provider_request_id=None, response_id=None, http_status=None, error="unreconciled_dispatch" if row else None,
        count_requests=int((folder / "count-intent.json").exists()),
        response_sha256=p.digest((folder / "response.bin").read_bytes()) if (folder / "response.bin").is_file() else None)
    return result


def run_slot(slot, request, operation, campaign, ledger, transport, timeout, cancelled, mode):
    folder = campaign / "slots" / f"{slot['index']:03d}-{slot['request_id']}"
    folder.mkdir(mode=0o700, exist_ok=True)
    final = folder / "final.json"
    if final.exists():
        result = p.read(final)
        require(result["mode"] == mode and result["model"] == slot["model"], "saved_result_identity")
        return result
    prior = ledger.db.execute("SELECT reserved FROM calls WHERE id=?", (slot["request_id"],)).fetchone()
    metadata, raw_path = folder / "transport.json", folder / "response.bin"
    if prior is not None:
        if not (metadata.exists() and raw_path.exists()):
            return slot_record(slot, ledger, folder, mode)
    else:
        count_path = folder / "count.json"
        if not count_path.exists():
            require(not (folder / "count-intent.json").exists(), "uncertain_count_not_retried")
            previous.atomic(folder / "count-intent.json", dict(request_sha256=slot["request_sha256"]))
            result, raw = previous.invoke(transport, "count", {key: request[key] for key in previous.COUNT_KEYS}, timeout(), cancelled)
            previous.atomic(folder / "count-transport.json", result)
            if result["status"] != 200 or result["fault"] is not None:
                raise OperationalStop("count", "input_count_transport", result["status"])
            count = json.loads(raw, object_pairs_hook=p.unique)
            require(set(count) == {"object", "input_tokens"} and count["object"] == "response.input_tokens"
                    and type(count["input_tokens"]) is int and 0 <= count["input_tokens"] <= 10000, "input_count_schema")
            previous.atomic(count_path, count)
        require(not cancelled(), "cancelled_before_reservation")
        timeout()
        ledger.reserve(slot["request_id"], slot["model"], p.read(count_path)["input_tokens"])
        previous.atomic(folder / "dispatch-intent.json", dict(request_sha256=slot["request_sha256"], maximum_output_tokens=512))
        try:
            result, raw = previous.invoke(transport, "generate", request, timeout(), cancelled)
        except (OSError, ValueError, TimeoutError, InterruptedError, EOFError, pickle.PickleError):
            return slot_record(slot, ledger, folder, mode)
        previous.atomic(raw_path, raw)
        previous.atomic(metadata, result)
    result, raw = p.read(metadata), raw_path.read_bytes()
    record = slot_record(slot, ledger, folder, mode)
    record.update(latency_seconds=result["latency_seconds"], provider_request_id=result["request_id"], http_status=result["status"])
    try:
        record.update(recover(raw, operation, ledger, slot["request_id"], result["status"], slot["model"], result["request_id"]))
    except (ValueError, KeyError, TypeError, AttributeError):
        record.update(status="unknown", error=result["fault"] or "usage_or_identity_unreconciled")
    previous.atomic(final, record)
    return record


def snapshot(campaign, ledger, stop=None):
    header = p.read(campaign / "campaign.json")
    rows = []
    for slot in header["slots"]:
        folder = campaign / "slots" / f"{slot['index']:03d}-{slot['request_id']}"
        row = p.read(folder / "final.json") if (folder / "final.json").exists() else slot_record(slot, ledger, folder, header["mode"])
        require(row["mode"] == header["mode"], "snapshot_mode")
        rows.append(row)
    result = dict(mode=header["mode"], manifest_sha256=header["manifest_sha256"], records=rows, ledger=ledger.totals(),
        ledger_kind="provider_list_price" if header["mode"] == "live" else "simulated",
        actual_paid_usd=None if header["mode"] == "live" else 0,
        actual_model_calls=sum(row["model_calls"] for row in rows),
        outcome_counts={state:sum(row["status"] == state for row in rows)
                        for state in ("complete", "invalid_response", "unknown", "not_run")}, stop=stop)
    # Numbered projections preserve each previous view of interrupted work.
    number = len(list(campaign.glob("records-*.json")))
    previous.atomic(campaign / f"records-{number:04d}.json", result)
    path = campaign / "records.json"
    temporary = campaign / "records-new.json"
    previous.atomic(temporary, result)
    os.replace(temporary, path)
    return result


def launch(args, transport_factory=ModelTransport, clock=previous.now, monotonic=time.monotonic):
    require(args.live or transport_factory is not ModelTransport, "live_opt_in")
    at = clock()
    manifest, auth, cap = gate(args, at)
    cases = p.load_cases(args.bundle)
    campaign = Path(args.out).resolve()
    require(not campaign.is_relative_to(ROOT), "private_campaign_outside_source")
    campaign.mkdir(mode=0o700, parents=True, exist_ok=True)
    require(not campaign.is_symlink() and campaign.stat().st_mode & 0o077 == 0, "private_campaign_permissions")
    with (campaign / "campaign.lock").open("a") as lock:
        (campaign / "campaign.lock").chmod(0o600)
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        gates = {name: p.digest(Path(path).read_bytes()) for name, path in
                 (("manifest", args.manifest), ("authorization", args.authorization), ("qualification", args.qualification),
                  ("references", args.references), ("prices", args.prices), ("overlap", args.overlap))}
        mode = "live" if transport_factory is ModelTransport else "scripted_mock"
        slots = protocol.expected_slots(cases, manifest)
        header_path = campaign / "campaign.json"
        if not header_path.exists():
            for name in ("gates", "requests", "slots", "access"):
                (campaign / name).mkdir(mode=0o700, exist_ok=True)
            for name, path in (("manifest", args.manifest), ("authorization", args.authorization), ("qualification", args.qualification),
                               ("references", args.references), ("prices", args.prices), ("overlap", args.overlap)):
                previous.atomic(campaign / "gates" / (name + ".json"), Path(path).read_bytes())
            for slot in slots:
                request = protocol.request(next(case for case in cases if case["id"] == slot["case_id"]), slot["condition"], slot["model"])
                raw = p.canonical(request)
                require(p.digest(raw) == slot["request_sha256"] and len(raw) <= 16000, "request_identity")
                previous.atomic(campaign / "requests" / slot["filename"], raw)
            deadline = min(at + timedelta(seconds=3600), previous.instant(auth["expires_utc"]),
                           previous.instant(previous.bounded_input(args.prices)["valid_until_utc"]))
            previous.atomic(header_path, dict(mode=mode, manifest_sha256=args.manifest_sha256,
                project_id=args.project_id, allocation_nanousd=cap, opened_utc=at.isoformat(), deadline_utc=deadline.isoformat(),
                slots=slots, gates=gates, implementation=implementation_identity()))
        header = p.read(header_path)
        require(header["mode"] == mode and header["manifest_sha256"] == args.manifest_sha256
                and header["allocation_nanousd"] == cap and header["project_id"] == args.project_id
                and header["gates"] == gates and header["slots"] == slots
                and header["implementation"] == implementation_identity(), "campaign_identity_changed")
        for name, digest in gates.items():
            require(p.digest((campaign / "gates" / (name + ".json")).read_bytes()) == digest, "captured_gate_changed")
        ledger = AggregateLedger(campaign / "reservations.sqlite", cap, manifest)
        cancelled = lambda: args.cancel_file is not None and Path(args.cancel_file).exists()
        stage, stop = "deadline", None
        try:
            timeout = previous.bounded_timeout(previous.instant(header["deadline_utc"]), previous.instant(header["opened_utc"]), clock, monotonic)
            transports = {model: transport_factory(model, args.project_id, args.key_env) for model in MODELS}
            # Qualify both identities before the first generation. Each lookup has
            # an immutable intent and may be attempted once across all restarts.
            for model in MODELS:
                stage = "access"
                folder = campaign / "access" / model
                folder.mkdir(mode=0o700, exist_ok=True)
                if not (folder / "access.json").exists():
                    require(not (folder / "intent.json").exists(), "uncertain_access_not_retried")
                    previous.atomic(folder / "intent.json", dict(model=model))
                    meta, raw = previous.invoke(transports[model], "access", None, timeout(), cancelled)
                    previous.atomic(folder / "transport.json", meta)
                    if meta["status"] != 200 or meta["fault"] is not None:
                        raise OperationalStop("access", "project_access", meta["status"])
                    value = json.loads(raw, object_pairs_hook=p.unique)
                    require(value.get("id") == model and value.get("object") == "model"
                            and type(value.get("created")) is int and value["created"] > 0
                            and isinstance(value.get("owned_by"), str), "model_metadata_identity")
                    previous.atomic(folder / "access.json", value)
            access_hashes = {model:p.digest((campaign / "access" / model / "access.json").read_bytes()) for model in MODELS}
            go_identity = dict(manifest_sha256=args.manifest_sha256, implementation=implementation_identity(),
                qualification_sha256=gates["qualification"], price_sha256=gates["prices"],
                access_sha256=access_hashes, maximum_reservation_nanousd=maximum_exposure(manifest),
                allocation_nanousd=cap, generation_slots=len(slots), mode=mode,
                scope="Both model metadata identities confirmed; first scheduled count and generation establish live endpoint compatibility.")
            go_path = campaign / "go.json"
            if go_path.exists():
                require(p.read(go_path) == go_identity, "go_identity_changed")
            else:
                previous.atomic(go_path, go_identity)
            by_id = {case["id"]: case for case in cases}
            for slot in slots:
                if cancelled():
                    stop = dict(stage="campaign", reason="cancelled", http_status=None)
                    break
                stage = "deadline"
                timeout()
                row = ledger.db.execute("SELECT id FROM calls WHERE id=?", (slot["request_id"],)).fetchone()
                if ledger.totals()["held_nanousd"] and row is None:
                    stop = dict(stage="generation", reason="held_reservation", http_status=None)
                    break
                request = p.read(campaign / "requests" / slot["filename"])
                require(request == protocol.request(by_id[slot["case_id"]], slot["condition"], slot["model"])
                        and p.digest(p.canonical(request)) == slot["request_sha256"], "saved_request_changed")
                stage = "count_or_generation"
                outcome = run_slot(slot, request, by_id[slot["case_id"]]["program"]["operation"], campaign,
                    ledger, transports[slot["model"]], timeout, cancelled, mode)
                if outcome["status"] == "unknown":
                    stop = dict(stage="generation", reason="unreconciled_generation", http_status=outcome.get("http_status"))
                    break
            return snapshot(campaign, ledger, stop)
        except (ValueError, OSError, TypeError, AttributeError, KeyError, TimeoutError, InterruptedError,
                KeyboardInterrupt, EOFError, pickle.PickleError) as error:
            return snapshot(campaign, ledger, stop_diagnostic(stage, error))
        finally:
            ledger.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--manifest-sha256", required=True)
    for name in ("manifest", "bundle", "out", "authorization", "qualification", "references", "prices", "overlap"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--authorize-usd", required=True)
    parser.add_argument("--project-id", required=True)
    parser.add_argument("--key-env", default="OPENAI_API_KEY")
    parser.add_argument("--cancel-file", type=Path)
    args = parser.parse_args()
    try:
        result = launch(args)
        print(json.dumps(dict(mode=result["mode"], ledger=result["ledger"],
            complete=sum(row["status"] == "complete" for row in result["records"]),
            unknown=sum(row["status"] == "unknown" for row in result["records"]), stop=result["stop"]), sort_keys=True))
        return 0 if all(row["status"] in ("complete", "invalid_response") for row in result["records"]) else 3
    except (ValueError, OSError, KeyError, TypeError):
        parser.exit(2, "Comparison admission failed; no private details emitted\n")


if __name__ == "__main__":
    sys.exit(main())
