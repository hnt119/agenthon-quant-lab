"""Persistent dispatch admission for the single-model matched repair experiment.

The gated CLI owns authorization and project access. This adapter never chooses
tasks or judges financial answers. Mock transports cannot create live receipts.
"""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import time

from scripts import run_feedback_comparison as established

previous = established.previous
MODEL = "gpt-6-luna"
MAX_OPERATIONS = 576
MAX_INPUT = 3000
MAX_OUTPUT = 256
MAX_REQUEST_BYTES = 16000
MAX_RESPONSE_BYTES = 131072
MAX_EXPOSURE_NANOUSD = 505_728_000
PRICES = {"ordinary_input_nanousd_per_token": 100, "cached_input_nanousd_per_token": 10,
          "reservation_input_nanousd_per_token": 250, "output_nanousd_per_token": 500}
NAMED_LIVE_TRANSPORT = established.ModelTransport
UTC = timezone.utc


def require(condition, code):
    if not condition:
        raise ValueError("matched_transport/" + code)


def canonical(value):
    return previous.pilot.canonical(value)


def digest(value):
    return sha256(value).hexdigest()


def read(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= 400000,
            "record_file")
    with path.open("rb") as stream:
        raw = stream.read(400001)
    require(len(raw) <= 400000, "record_bound")
    return json.loads(raw, object_pairs_hook=previous.pilot.unique)


def utc():
    return datetime.now(UTC)


def instant(value):
    parsed = previous.instant(value)
    require(parsed.utcoffset() == timedelta(0), "utc_deadline")
    return parsed


class DispatchStop(ValueError):
    """An operational stop with the private receipt available to the runner."""
    def __init__(self, code, receipt=None):
        super().__init__("matched_transport/" + code)
        self.code = code
        self.receipt = receipt


def request_valid(request):
    fields = {"model", "instructions", "input", "text", "reasoning", "max_output_tokens",
              "store", "stream", "tools", "parallel_tool_calls", "service_tier"}
    require(isinstance(request, dict) and set(request) == fields, "request_fields")
    require(request["model"] == MODEL and request["max_output_tokens"] == MAX_OUTPUT
            and request["reasoning"] == {"effort": "low"} and request["store"] is False
            and request["stream"] is False and request["tools"] == []
            and request["parallel_tool_calls"] is False and request["service_tier"] == "default",
            "request_parameters")
    require(isinstance(request["instructions"], str) and isinstance(request["input"], list)
            and len(canonical(request)) <= MAX_REQUEST_BYTES, "request_size")
    format_spec = request["text"].get("format") if isinstance(request["text"], dict) else None
    require(isinstance(format_spec, dict) and format_spec.get("type") == "json_schema"
            and format_spec.get("strict") is True, "strict_response_schema")
    schema = format_spec.get("schema")
    require(isinstance(schema, dict) and schema.get("type") == "object"
            and schema.get("additionalProperties") is False and isinstance(schema.get("properties"), dict)
            and len(schema["properties"]) == 1, "response_schema")
    key, spec = next(iter(schema["properties"].items()))
    require(key in ("stage", "edit") and schema.get("required") == [key]
            and isinstance(spec, dict) and spec.get("type") == "string"
            and isinstance(spec.get("enum"), list) and 1 <= len(spec["enum"]) <= 40
            and all(isinstance(v, str) and 1 <= len(v) <= 80 for v in spec["enum"]),
            "bounded_choice_schema")


def semantic_valid(envelope, request):
    """Validate transport structure only; the runner checks the selected action."""
    require(envelope.get("status") == "completed", "incomplete_response")
    messages = [row for row in envelope["output"] if row.get("type") == "message"]
    require(len(messages) == 1 and messages[0].get("role") == "assistant"
            and messages[0].get("status") == "completed", "incomplete_message")
    content = messages[0].get("content")
    require(isinstance(content, list) and len(content) == 1 and isinstance(content[0], dict)
            and content[0].get("type") == "output_text" and isinstance(content[0].get("text"), str),
            "malformed_content")
    value = json.loads(content[0]["text"], object_pairs_hook=previous.pilot.unique)
    schema = request["text"]["format"]["schema"]
    key, field = next(iter(schema["properties"].items()))
    require(isinstance(value, dict) and set(value) == {key}
            and value[key] in field["enum"], "invalid_choice")


class _Dispatch:
    def __init__(self, campaign_dir, transport, *, project_id, allocation_nanousd, deadline_utc,
                 manifest_sha256, price_receipt_sha256, max_operations=MAX_OPERATIONS,
                 cancelled=lambda: False, clock=utc, monotonic=time.monotonic):
        require(re.fullmatch(r"proj_[A-Za-z0-9_-]{1,100}", project_id), "project_identity")
        require(all(isinstance(x, str) and re.fullmatch(r"[a-f0-9]{64}", x)
                    for x in (manifest_sha256, price_receipt_sha256)), "qualified_digest")
        require(type(allocation_nanousd) is int and 0 < allocation_nanousd <= 5_000_000_000,
                "allocation")
        require(type(max_operations) is int and 0 < max_operations <= MAX_OPERATIONS, "operation_cap")
        self.mode = "live" if type(transport) is NAMED_LIVE_TRANSPORT else "scripted_mock"
        self.transport, self.clock, self.monotonic, self.cancelled = transport, clock, monotonic, cancelled
        self.root = Path(campaign_dir) / "provider-dispatch"
        require(not self.root.is_symlink(), "private_path")
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        require(self.root.stat().st_mode & 0o077 == 0, "private_permissions")
        self.ops = self.root / "operations"
        require(not self.ops.is_symlink(), "operations_symlink")
        self.ops.mkdir(mode=0o700, exist_ok=True)
        self.header_path = self.root / "header.json"
        actual_deadline = instant(deadline_utc)
        at = self.clock()
        if not self.header_path.exists():
            require(at < actual_deadline <= at + timedelta(hours=3), "campaign_deadline")
            previous.atomic(self.header_path, {"mode": self.mode, "model": MODEL,
                "project_id": project_id, "allocation_nanousd": allocation_nanousd,
                "reservation_limit_nanousd": min(allocation_nanousd, MAX_EXPOSURE_NANOUSD),
                "manifest_sha256": manifest_sha256, "price_receipt_sha256": price_receipt_sha256,
                "max_operations": max_operations, "max_input": MAX_INPUT, "max_output": MAX_OUTPUT,
                "prices": PRICES, "opened_utc": at.isoformat(), "deadline_utc": actual_deadline.isoformat()})
        self.header = read(self.header_path)
        expected = dict(mode=self.mode, model=MODEL, project_id=project_id,
            allocation_nanousd=allocation_nanousd, manifest_sha256=manifest_sha256,
            price_receipt_sha256=price_receipt_sha256, max_operations=max_operations,
            max_input=MAX_INPUT, max_output=MAX_OUTPUT, prices=PRICES,
            deadline_utc=actual_deadline.isoformat(),
            reservation_limit_nanousd=min(allocation_nanousd, MAX_EXPOSURE_NANOUSD))
        require(all(self.header.get(k) == v for k, v in expected.items()), "campaign_identity_changed")
        require(instant(self.header["opened_utc"]) <= at, "clock_before_campaign")
        require(not (self.root / "reservations.sqlite").is_symlink(), "ledger_symlink")
        self.db = sqlite3.connect(self.root / "reservations.sqlite", isolation_level=None)
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("CREATE TABLE IF NOT EXISTS operations "
            "(id TEXT PRIMARY KEY,sequence INTEGER UNIQUE NOT NULL,request_sha TEXT NOT NULL,state TEXT NOT NULL)")
        self.db.execute("CREATE TABLE IF NOT EXISTS calls "
            "(id TEXT PRIMARY KEY,model TEXT NOT NULL,reserved INTEGER NOT NULL,"
            "counted_input INTEGER NOT NULL,settled INTEGER,status TEXT NOT NULL)")
        (self.root / "reservations.sqlite").chmod(0o600)
        self.started = self.monotonic()
        self.remaining_at_start = max(0, (actual_deadline-at).total_seconds())

    def close(self):
        self.db.close()

    def totals(self):
        settled, held, count = self.db.execute(
            "SELECT COALESCE(SUM(settled),0),COALESCE(SUM(CASE WHEN settled IS NULL THEN reserved ELSE 0 END),0),COUNT(*) FROM calls"
        ).fetchone()
        operations = self.db.execute("SELECT COUNT(*) FROM operations").fetchone()[0]
        return {"settled_nanousd": settled, "held_nanousd": held, "generations_reserved": count,
                "count_operations": operations, "mode": self.mode,
                "actual_model_calls": count if self.mode == "live" else 0,
                "simulated_model_calls": count if self.mode == "scripted_mock" else 0,
                "actual_paid_usd": None if self.mode == "live" else 0}

    def _reserve(self, operation_id, counted):
        require(type(counted) is int and 0 < counted <= MAX_INPUT, "input_token_bound")
        amount = counted * PRICES["reservation_input_nanousd_per_token"] + MAX_OUTPUT * PRICES["output_nanousd_per_token"]
        self.db.execute("BEGIN IMMEDIATE")
        try:
            used, count = self.db.execute(
                "SELECT COALESCE(SUM(COALESCE(settled,reserved)),0),COUNT(*) FROM calls").fetchone()
            require(count < self.header["max_operations"]
                    and used+amount <= self.header["reservation_limit_nanousd"], "budget_exhausted")
            self.db.execute("INSERT INTO calls VALUES (?,?,?,?,NULL,'reserved')",
                            (operation_id, MODEL, amount, counted))
            self.db.execute("UPDATE operations SET state='reserved' WHERE id=?", (operation_id,))
            self.db.execute("COMMIT")
        except BaseException:
            self.db.execute("ROLLBACK")
            raise

    def _timeout(self, call_deadline, wall_deadline):
        require(not self.cancelled(), "cancelled")
        at = self.clock()
        require(at >= instant(self.header["opened_utc"]), "clock_before_campaign")
        remaining = min(call_deadline-self.monotonic(),
                        self.remaining_at_start-(self.monotonic()-self.started),
                        (instant(self.header["deadline_utc"])-at).total_seconds(),
                        (wall_deadline-at).total_seconds())
        require(remaining > 0, "deadline")
        return min(30, remaining)

    def _record(self, operation_id, folder, state, request_sha, meta=None, usage=None):
        row = self.db.execute("SELECT reserved,counted_input,settled FROM calls WHERE id=?", (operation_id,)).fetchone()
        meta = meta or {}
        return {"mode": self.mode, "operation_id": operation_id, "status": state,
                "request_sha256": request_sha, "model": MODEL,
                "provider_request_id": meta.get("request_id"), "response_id": meta.get("response_id"),
                "usage": usage, "latency_seconds": meta.get("latency_seconds"),
                "reserved_nanousd": row[0] if row else 0, "counted_input": row[1] if row else None,
                "settled_nanousd": row[2] if row else None,
                "model_calls": int(row is not None and self.mode == "live"),
                "simulated_model_calls": int(row is not None and self.mode == "scripted_mock"),
                "actual_paid_usd": None if self.mode == "live" else 0,
                "raw_response_sha256": digest((folder/"response.bin").read_bytes()) if (folder/"response.bin").is_file() else None,
                "receipt_path": str(folder/"receipt.json")}

    def _recover(self, operation_id, folder, request):
        meta, raw = read(folder/"transport.json"), (folder/"response.bin").read_bytes()
        request_sha = digest(canonical(request))
        previous.bind_provider_id(self, "request", meta.get("request_id"), operation_id, digest(raw))
        body, usage = established.priced_response(raw, meta["status"], MODEL)
        require(usage["input_tokens"] <= MAX_INPUT and usage["output_tokens"] <= MAX_OUTPUT, "usage_limit")
        previous.bind_provider_id(self, "response", body["id"], operation_id, digest(raw))
        row = self.db.execute("SELECT reserved,counted_input,settled FROM calls WHERE id=?", (operation_id,)).fetchone()
        require(row is not None and usage["input_tokens"] == row[1], "counted_input_mismatch")
        cost = ((usage["input_tokens"]-usage["cached_input_tokens"])*PRICES["ordinary_input_nanousd_per_token"]
                + usage["cached_input_tokens"]*PRICES["cached_input_nanousd_per_token"]
                + usage["output_tokens"]*PRICES["output_nanousd_per_token"])
        require(cost <= row[0] and (row[2] is None or row[2] == cost), "usage_cost_envelope")
        if row[2] is None:
            self.db.execute("UPDATE calls SET settled=?,status='settled' WHERE id=?", (cost, operation_id))
        try:
            semantic_valid(body, request)
            state = "complete"
        except (ValueError, KeyError, TypeError, AttributeError):
            state = "invalid_response"
        info = dict(meta, response_id=body["id"])
        record = self._record(operation_id, folder, state, request_sha, info, usage)
        if not (folder/"receipt.json").exists():
            previous.atomic(folder/"receipt.json", record)
        require(read(folder/"receipt.json") == record, "stored_receipt_changed")
        self.db.execute("UPDATE operations SET state=? WHERE id=?", (state, operation_id))
        return dict(body, _dispatch={**record, "receipt_sha256": digest((folder/"receipt.json").read_bytes())})

    def __call__(self, request, context):
        require(isinstance(context, dict) and set(context) == {"operation_id","remaining_seconds"}, "dispatch_context")
        operation_id, remaining = context["operation_id"], context["remaining_seconds"]
        require(isinstance(operation_id, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,119}",operation_id),
                "operation_identity")
        require(type(remaining) in (int,float) and math.isfinite(remaining) and 0 < remaining <= 90,
                "arm_deadline")
        request_valid(request)
        raw_request = canonical(request)
        request_sha = digest(raw_request)
        folder = self.ops / digest(operation_id.encode())
        require(not folder.is_symlink(), "operation_symlink")
        folder.mkdir(mode=0o700, exist_ok=True)
        prior = self.db.execute("SELECT request_sha,state FROM operations WHERE id=?", (operation_id,)).fetchone()
        if prior:
            require(prior[0] == request_sha, "operation_request_changed")
            require((folder/"request.json").is_file() and
                    (folder/"request.json").read_bytes() == raw_request, "saved_request_changed")
            intent = read(folder/"intent.json")
            require(intent["operation_id"] == operation_id and intent["mode"] == self.mode and
                    intent["request_sha256"] == request_sha, "operation_intent_changed")
            if (folder/"response.bin").is_file() and (folder/"transport.json").is_file():
                try:
                    return self._recover(operation_id,folder,request)
                except (ValueError,TypeError,KeyError,AttributeError):
                    raise DispatchStop("uncertain_response",self._record(operation_id,folder,"unknown",request_sha)) from None
            raise DispatchStop("operation_already_attempted",self._record(operation_id,folder,"unknown",request_sha))
        require(self.totals()["held_nanousd"] == 0, "held_reservation")
        require(self.db.execute("SELECT COUNT(*) FROM operations WHERE state IN ('counting','unknown')").fetchone()[0] == 0,
                "uncertain_operation")
        opened = self.clock()
        wall_deadline = min(opened+timedelta(seconds=remaining), instant(self.header["deadline_utc"]))
        call_deadline = self.monotonic()+remaining
        try:
            self._timeout(call_deadline,wall_deadline)
            self.db.execute("BEGIN IMMEDIATE")
            count = self.db.execute("SELECT COUNT(*) FROM operations").fetchone()[0]
            pending = self.db.execute("SELECT COUNT(*) FROM operations WHERE state IN ('counting','unknown')").fetchone()[0]
            require(pending == 0, "uncertain_operation")
            require(count < self.header["max_operations"], "operation_inventory_exhausted")
            self.db.execute("INSERT INTO operations VALUES (?,?,?,'counting')",(operation_id,count,request_sha))
            self.db.execute("COMMIT")
        except BaseException:
            if self.db.in_transaction:
                self.db.execute("ROLLBACK")
            raise
        previous.atomic(folder/"request.json",raw_request)
        previous.atomic(folder/"intent.json",{"operation_id":operation_id,"mode":self.mode,
            "request_sha256":request_sha,"opened_utc":opened.isoformat(),"deadline_utc":wall_deadline.isoformat()})
        try:
            count_body = {key: request[key] for key in previous.COUNT_KEYS}
            result, raw = previous.invoke(self.transport,"count",count_body,
                                           self._timeout(call_deadline,wall_deadline),self.cancelled)
            previous.atomic(folder/"count-transport.json",result)
            require(result["status"] == 200 and result["fault"] is None, "count_transport")
            tokens = json.loads(raw,object_pairs_hook=previous.pilot.unique)
            require(isinstance(tokens,dict) and set(tokens) == {"object","input_tokens"}
                    and tokens["object"] == "response.input_tokens", "count_schema")
            previous.atomic(folder/"count.json",tokens)
            self._timeout(call_deadline,wall_deadline)
            self._reserve(operation_id,tokens["input_tokens"])
            previous.atomic(folder/"dispatch-intent.json",{"operation_id":operation_id,
                "request_sha256":request_sha,"max_output_tokens":MAX_OUTPUT})
            result, raw = previous.invoke(self.transport,"generate",request,
                                           self._timeout(call_deadline,wall_deadline),self.cancelled)
            previous.atomic(folder/"response.bin",raw)
            previous.atomic(folder/"transport.json",result)
            return self._recover(operation_id,folder,request)
        except (ValueError,OSError,TypeError,KeyError,AttributeError,TimeoutError,InterruptedError,
                KeyboardInterrupt,EOFError) as error:
            self.db.execute("UPDATE operations SET state='unknown' WHERE id=?",(operation_id,))
            record = self._record(operation_id,folder,"unknown",request_sha)
            if not (folder/"unknown.json").exists():
                previous.atomic(folder/"unknown.json",record)
            code = "cancelled" if isinstance(error,(KeyboardInterrupt,InterruptedError)) else "uncertain_dispatch"
            raise DispatchStop(code,record) from None

    def audit_records(self):
        result = []
        for operation_id, sequence, request_sha, state in self.db.execute(
                "SELECT id,sequence,request_sha,state FROM operations ORDER BY sequence"):
            folder = self.ops / digest(operation_id.encode())
            record = read(folder/"receipt.json") if (folder/"receipt.json").exists() else self._record(
                operation_id,folder,"unknown",request_sha)
            require(record["mode"] == self.mode and record["operation_id"] == operation_id, "receipt_identity")
            result.append(record)
        return result


def make_live_dispatch(campaign_dir, *, project_id, allocation_nanousd, deadline_utc,
                       manifest_sha256, price_receipt_sha256, key_env="OPENAI_API_KEY",
                       max_operations=MAX_OPERATIONS, cancelled=lambda: False):
    """Call only after the CLI has verified the separate live authorization gates."""
    transport = NAMED_LIVE_TRANSPORT(MODEL,project_id,key_env)
    return _Dispatch(campaign_dir,transport,project_id=project_id,allocation_nanousd=allocation_nanousd,
                     deadline_utc=deadline_utc,manifest_sha256=manifest_sha256,
                     price_receipt_sha256=price_receipt_sha256,max_operations=max_operations,cancelled=cancelled)


def make_mock_dispatch(campaign_dir, transport, **kwargs):
    """Offline qualification with explicit simulation records and zero real calls."""
    require(type(transport) is not NAMED_LIVE_TRANSPORT, "live_transport_cannot_be_mock")
    return _Dispatch(campaign_dir,transport,**kwargs)
