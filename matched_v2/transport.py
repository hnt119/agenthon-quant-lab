"""Bounded two-model dispatch with one durable smoke/evaluation allocation.

Only this successor module prices cache writes. Historical receipts and ledgers
remain readable by their original code. Importing this module makes no request.
"""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import math
from pathlib import Path
import re
import sqlite3
import time

from scripts import run_feedback_comparison as established

previous = established.previous
MODELS = ("gpt-6-luna", "gpt-6.2-sol")
MAX_CAP = 20_000_000_000
MAX_RESPONSE_BYTES = 131072
MAX_REQUEST_BYTES = 60000
PRICE_KEYS = ("ordinary_input_nanousd_per_token", "cached_input_nanousd_per_token",
              "short_cache_write_nanousd_per_token", "long_cache_write_nanousd_per_token",
              "output_nanousd_per_token", "input_count_nanousd_per_request")
USAGE_KEYS = ("input_tokens", "ordinary_input_tokens", "cached_input_tokens",
              "short_cache_write_tokens", "long_cache_write_tokens", "output_tokens",
              "reasoning_tokens", "total_tokens")
UTC = timezone.utc


def require(value, code):
    if not value:
        raise ValueError("successor_transport/" + code)


def canonical(value):
    return previous.pilot.canonical(value)


def digest(value):
    return sha256(value).hexdigest()


def read(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= 400000,
            "record_file")
    return json.loads(path.read_bytes(), object_pairs_hook=previous.pilot.unique)


def utc():
    return datetime.now(UTC)


def instant(value):
    parsed = previous.instant(value)
    require(parsed.utcoffset() == timedelta(0), "utc_deadline")
    return parsed


def validate_config(config):
    require(isinstance(config, dict) and set(config) ==
            {"prices", "max_input_tokens", "max_output_tokens", "reasoning"}, "model_config")
    prices = config["prices"]
    require(isinstance(prices, dict) and set(prices) == set(PRICE_KEYS)
            and all(type(v) is int and 0 <= v <= 1_000_000 for v in prices.values()), "tariff")
    require(type(config["max_input_tokens"]) is int and 1 <= config["max_input_tokens"] <= 16000
            and type(config["max_output_tokens"]) is int and 256 <= config["max_output_tokens"] <= 4096,
            "token_limits")
    require(isinstance(config["reasoning"], dict) and set(config["reasoning"]) == {"effort"}
            and config["reasoning"]["effort"] in ("none", "minimal", "low", "medium", "high"),
            "reasoning_config")
    return config


def input_reservation_price(prices):
    return max(prices[key] for key in PRICE_KEYS[:4])


def usage_price(usage, config, counted_input=None):
    """Validate disjoint input buckets and charge output, including reasoning, once."""
    validate_config(config)
    require(isinstance(usage, dict) and set(usage) == {"input_tokens", "output_tokens", "total_tokens",
            "input_tokens_details", "output_tokens_details"}, "usage_schema")
    detail, output = usage["input_tokens_details"], usage["output_tokens_details"]
    require(isinstance(detail, dict) and "cached_tokens" in detail and
            set(detail) <= {"cached_tokens", "cache_write_tokens", "cache_write_tokens_details"},
            "cache_schema")
    require(isinstance(output, dict) and set(output) <= {"reasoning_tokens"}, "output_usage_schema")
    writes = detail.get("cache_write_tokens_details", {})
    require(isinstance(writes, dict) and set(writes) <= {"ttl_30m_tokens", "ttl_12h_tokens"},
            "write_ttl_schema")
    i, o, total = (usage[k] for k in ("input_tokens", "output_tokens", "total_tokens"))
    cached, written = detail["cached_tokens"], detail.get("cache_write_tokens", 0)
    short, long = writes.get("ttl_30m_tokens", 0), writes.get("ttl_12h_tokens", 0)
    reasoning = output.get("reasoning_tokens", 0)
    require(all(type(v) is int and v >= 0 for v in (i, o, total, cached, written, short, long, reasoning))
            and 0 < i <= config["max_input_tokens"] and o <= config["max_output_tokens"]
            and total == i+o and reasoning <= o and short+long == written
            and cached+written <= i, "usage_bounds")
    require(counted_input is None or i == counted_input, "counted_input_mismatch")
    ordinary = i-cached-written
    normalized = dict(input_tokens=i, ordinary_input_tokens=ordinary, cached_input_tokens=cached,
        short_cache_write_tokens=short, long_cache_write_tokens=long, output_tokens=o,
        reasoning_tokens=reasoning, total_tokens=total)
    prices = config["prices"]
    amount = (ordinary*prices[PRICE_KEYS[0]] + cached*prices[PRICE_KEYS[1]]
              + short*prices[PRICE_KEYS[2]] + long*prices[PRICE_KEYS[3]]
              + o*prices[PRICE_KEYS[4]])
    return normalized, amount


def priced_response(raw, status, model, config, counted_input=None):
    """Validate all potentially billed components before interpreting an answer."""
    require(model in MODELS and type(status) is int and status == 200
            and isinstance(raw, bytes) and 0 < len(raw) <= MAX_RESPONSE_BYTES, "http_or_response_bound")
    body = json.loads(raw, object_pairs_hook=previous.pilot.unique)
    require(isinstance(body, dict) and body.get("model") == model and
            isinstance(body.get("id"), str) and re.fullmatch(r"resp_[A-Za-z0-9_-]{1,160}", body["id"]),
            "response_identity")
    require(body.get("service_tier") == "default" and body.get("tools", []) == [], "unpriced_service")
    items = body.get("output")
    require(isinstance(items, list) and len(items) <= 8 and all(isinstance(row, dict) and
            row.get("type") in ("message", "reasoning") for row in items), "unpriced_output")
    def zero(value, depth=0):
        if isinstance(value, dict):
            return depth < 5 and len(value) <= 16 and all(zero(v, depth+1) for v in value.values())
        return type(value) is int and value == 0
    hosted = body.get("tool_usage", {})
    require(isinstance(hosted, dict) and set(hosted) <= {"image_gen", "web_search"}
            and all(isinstance(v, dict) and zero(v) for v in hosted.values()), "unpriced_hosted_usage")
    usage, amount = usage_price(body.get("usage"), config, counted_input)
    return body, usage, amount


def request_valid(request, models):
    fields = {"model", "instructions", "input", "text", "reasoning", "max_output_tokens",
              "store", "stream", "tools", "parallel_tool_calls", "service_tier"}
    require(isinstance(request, dict) and set(request) == fields and request["model"] in models,
            "request_fields")
    config = models[request["model"]]
    require(request["max_output_tokens"] == config["max_output_tokens"] and
            request["reasoning"] == config["reasoning"] and request["store"] is False
            and request["stream"] is False and request["tools"] == []
            and request["parallel_tool_calls"] is False and request["service_tier"] == "default",
            "request_parameters")
    require(isinstance(request["instructions"], str) and isinstance(request["input"], list)
            and len(canonical(request)) <= MAX_REQUEST_BYTES, "request_size")
    spec = request["text"].get("format") if isinstance(request["text"], dict) else None
    require(isinstance(spec, dict) and spec.get("type") == "json_schema"
            and spec.get("strict") is True, "strict_response_schema")
    schema = spec.get("schema")
    require(isinstance(schema, dict) and schema.get("type") == "object"
            and schema.get("additionalProperties") is False and isinstance(schema.get("properties"), dict)
            and len(schema["properties"]) == 1, "response_schema")
    key, field = next(iter(schema["properties"].items()))
    require(key in ("stage", "edit") and schema.get("required") == [key]
            and isinstance(field, dict) and field.get("type") == "string"
            and isinstance(field.get("enum"), list) and 1 <= len(field["enum"]) <= 120
            and all(isinstance(x, str) and 1 <= len(x) <= 160 for x in field["enum"]), "choice_schema")


def semantic_valid(body, request):
    require(body.get("status") == "completed", "incomplete_response")
    messages = [row for row in body["output"] if row.get("type") == "message"]
    require(len(messages) == 1 and messages[0].get("role") == "assistant"
            and messages[0].get("status") == "completed", "incomplete_message")
    content = messages[0].get("content")
    require(isinstance(content, list) and len(content) == 1 and isinstance(content[0], dict)
            and content[0].get("type") == "output_text" and isinstance(content[0].get("text"), str),
            "malformed_content")
    answer = json.loads(content[0]["text"], object_pairs_hook=previous.pilot.unique)
    key, spec = next(iter(request["text"]["format"]["schema"]["properties"].items()))
    require(isinstance(answer, dict) and set(answer) == {key} and answer[key] in spec["enum"],
            "invalid_choice")


class DispatchStop(ValueError):
    def __init__(self, code, receipt=None):
        super().__init__("successor_transport/"+code)
        self.code, self.receipt = code, receipt


class LiveTransport:
    """Named aggregate wrapper around the established bounded provider transport."""
    def __init__(self, models, project, key_env):
        self.transports = {model: established.ModelTransport(model, project, key_env) for model in models}

    def __call__(self, operation, body, timeout, cancelled):
        return self.transports[body["model"]](operation, body, timeout, cancelled)


class Dispatch:
    def __init__(self, campaign_dir, transport, *, project_id, allocation_nanousd,
                 prior_exposure_nanousd, deadline_utc, manifest_sha256, price_receipt_sha256,
                 models, phase_limits, cancelled=lambda: False, clock=utc, monotonic=time.monotonic):
        require(re.fullmatch(r"proj_[A-Za-z0-9_-]{1,100}", project_id), "project_identity")
        require(type(allocation_nanousd) is int and 0 < allocation_nanousd <= MAX_CAP
                and type(prior_exposure_nanousd) is int and 0 <= prior_exposure_nanousd < allocation_nanousd,
                "allocation")
        require(all(isinstance(h, str) and re.fullmatch(r"[a-f0-9]{64}", h)
                    for h in (manifest_sha256, price_receipt_sha256)), "qualified_digest")
        require(isinstance(models, dict) and 1 <= len(models) <= 2 and set(models) <= set(MODELS), "models")
        for config in models.values():
            validate_config(config)
        require(isinstance(phase_limits, dict) and set(phase_limits) == {"smoke", "evaluation"}
                and all(isinstance(limits, dict) and set(limits) == set(models)
                        and all(type(n) is int and 0 <= n <= 10000 for n in limits.values())
                        for limits in phase_limits.values())
                and 0 < sum(sum(limits.values()) for limits in phase_limits.values()) <= 10000, "phase_limits")
        self.mode = "live" if type(transport) is LiveTransport else "scripted_mock"
        self.transport, self.cancelled, self.clock, self.monotonic = transport, cancelled, clock, monotonic
        self.root = Path(campaign_dir)/"provider-dispatch"
        require(not self.root.is_symlink(), "private_path")
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        require(self.root.stat().st_mode & 0o077 == 0, "private_permissions")
        self.ops = self.root/"operations"
        require(not self.ops.is_symlink(), "operations_symlink")
        self.ops.mkdir(mode=0o700, exist_ok=True)
        at, deadline = clock(), instant(deadline_utc)
        identity = dict(mode=self.mode, project_id=project_id, allocation_nanousd=allocation_nanousd,
            prior_exposure_nanousd=prior_exposure_nanousd, deadline_utc=deadline.isoformat(),
            manifest_sha256=manifest_sha256, price_receipt_sha256=price_receipt_sha256,
            models=models, phase_limits=phase_limits)
        header = self.root/"header.json"
        if not header.exists():
            require(at < deadline <= at+timedelta(hours=12), "campaign_deadline")
            previous.atomic(header, identity | {"opened_utc": at.isoformat()})
        self.header = read(header)
        require(all(self.header.get(k) == v for k, v in identity.items()), "campaign_identity_changed")
        require(instant(self.header["opened_utc"]) <= at, "clock_before_campaign")
        path = self.root/"reservations.sqlite"
        require(not path.is_symlink(), "ledger_symlink")
        self.db = sqlite3.connect(path, isolation_level=None, timeout=5)
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("CREATE TABLE IF NOT EXISTS operations (id TEXT PRIMARY KEY,sequence INTEGER UNIQUE NOT NULL,"
            "phase TEXT NOT NULL,model TEXT NOT NULL,request_sha TEXT NOT NULL,state TEXT NOT NULL,"
            "reserved INTEGER NOT NULL,counted_input INTEGER,settled INTEGER,generated INTEGER NOT NULL DEFAULT 0)")
        self.db.execute("CREATE TABLE IF NOT EXISTS provider_ids (kind TEXT NOT NULL,identity TEXT NOT NULL,"
            "operation_id TEXT NOT NULL,raw_sha TEXT NOT NULL,PRIMARY KEY(kind,identity))")
        path.chmod(0o600)
        self.started, self.remaining_at_start = monotonic(), max(0, (deadline-at).total_seconds())

    def close(self):
        self.db.close()

    def totals(self):
        settled, held, operations, generations = self.db.execute("SELECT COALESCE(SUM(settled),0),"
            "COALESCE(SUM(CASE WHEN settled IS NULL THEN reserved ELSE 0 END),0),COUNT(*),COALESCE(SUM(generated),0) "
            "FROM operations").fetchone()
        prior = self.header["prior_exposure_nanousd"]
        return dict(settled_nanousd=settled, held_nanousd=held, prior_exposure_nanousd=prior,
            total_exposure_nanousd=prior+settled+held, count_operations=operations,
            generations_reserved=generations, mode=self.mode,
            actual_model_calls=generations if self.mode == "live" else 0,
            simulated_model_calls=generations if self.mode == "scripted_mock" else 0,
            actual_paid_usd=None if self.mode == "live" else 0)

    def _bind_id(self, kind, identity, operation_id, raw_sha):
        prefix = "resp_" if kind == "response" else "req_"
        require(isinstance(identity, str) and re.fullmatch(prefix+r"[A-Za-z0-9_-]{1,160}", identity), "provider_identity")
        old = self.db.execute("SELECT operation_id,raw_sha FROM provider_ids WHERE kind=? AND identity=?",
                              (kind, identity)).fetchone()
        require(old is None or old == (operation_id, raw_sha), "duplicate_provider_identity")
        self.db.execute("INSERT OR IGNORE INTO provider_ids VALUES (?,?,?,?)", (kind, identity, operation_id, raw_sha))

    def _timeout(self, monotonic_deadline, wall_deadline):
        require(not self.cancelled(), "cancelled")
        at = self.clock()
        require(at >= instant(self.header["opened_utc"]), "clock_before_campaign")
        remaining = min(monotonic_deadline-self.monotonic(),
            self.remaining_at_start-(self.monotonic()-self.started),
            (instant(self.header["deadline_utc"])-at).total_seconds(), (wall_deadline-at).total_seconds())
        require(remaining > 0, "deadline")
        return min(60, remaining)

    def _admit(self, operation_id, phase, request_sha, model):
        config = self.header["models"][model]
        prices = config["prices"]
        amount = (config["max_input_tokens"]*input_reservation_price(prices)
                  + config["max_output_tokens"]*prices["output_nanousd_per_token"]
                  + prices["input_count_nanousd_per_request"])
        self.db.execute("BEGIN IMMEDIATE")
        try:
            rows = self.db.execute("SELECT COALESCE(SUM(COALESCE(settled,reserved)),0),COUNT(*) FROM operations").fetchone()
            active = self.db.execute("SELECT COUNT(*) FROM operations WHERE settled IS NULL OR "
                "state IN ('unknown','counting','dispatched','settling')").fetchone()[0]
            phase_count = self.db.execute("SELECT COUNT(*) FROM operations WHERE phase=? AND model=?", (phase, model)).fetchone()[0]
            require(active == 0, "unresolved_operation")
            require(phase_count < self.header["phase_limits"][phase][model], "phase_inventory_exhausted")
            require(self.header["prior_exposure_nanousd"]+rows[0]+amount <= self.header["allocation_nanousd"],
                    "budget_exhausted")
            self.db.execute("INSERT INTO operations VALUES (?,?,?,?,?,'counting',?,NULL,NULL,0)",
                            (operation_id, rows[1], phase, model, request_sha, amount))
            self.db.execute("COMMIT")
        except BaseException:
            self.db.execute("ROLLBACK")
            raise

    def _record(self, operation_id, folder, state, meta=None, usage=None):
        model, phase, request_sha, reserved, counted, settled, generated = self.db.execute(
            "SELECT model,phase,request_sha,reserved,counted_input,settled,generated FROM operations WHERE id=?",
            (operation_id,)).fetchone()
        meta = meta or {}
        return dict(mode=self.mode, operation_id=operation_id, phase=phase, status=state,
            request_sha256=request_sha, model=model, provider_request_id=meta.get("request_id"),
            response_id=meta.get("response_id"), usage=usage, latency_seconds=meta.get("latency_seconds"),
            reserved_nanousd=reserved, counted_input=counted, settled_nanousd=settled,
            model_calls=generated if self.mode == "live" else 0,
            simulated_model_calls=generated if self.mode == "scripted_mock" else 0,
            actual_paid_usd=None if self.mode == "live" else 0,
            raw_response_sha256=digest((folder/"response.bin").read_bytes()) if (folder/"response.bin").is_file() else None,
            receipt_path=str(folder/"receipt.json"))

    def _recover(self, operation_id, folder, request):
        meta, raw = read(folder/"transport.json"), (folder/"response.bin").read_bytes()
        require(meta["fault"] is None and type(meta["latency_seconds"]) in (int, float)
                and math.isfinite(meta["latency_seconds"]) and 0 <= meta["latency_seconds"] <= 120,
                "generation_transport")
        self._bind_id("request", meta["request_id"], operation_id, digest(raw))
        row = self.db.execute("SELECT reserved,counted_input,settled FROM operations WHERE id=?", (operation_id,)).fetchone()
        config = self.header["models"][request["model"]]
        body, usage, amount = priced_response(raw, meta["status"], request["model"], config, row[1])
        self._bind_id("response", body["id"], operation_id, digest(raw))
        amount += config["prices"]["input_count_nanousd_per_request"]
        require(amount <= row[0] and (row[2] is None or row[2] == amount), "settlement_changed")
        try:
            semantic_valid(body, request)
            state = "complete"
        except (ValueError, TypeError, KeyError, AttributeError):
            state = "invalid_response"
        self.db.execute("UPDATE operations SET settled=?,state='settling' WHERE id=?", (amount, operation_id))
        record = self._record(operation_id, folder, state, dict(meta, response_id=body["id"]), usage)
        destination = folder/"receipt.json"
        if not destination.exists():
            previous.atomic(destination, record)
        require(read(destination) == record, "stored_receipt_changed")
        self.db.execute("UPDATE operations SET state=? WHERE id=?", (state, operation_id))
        return dict(body, _dispatch=record | {"receipt_sha256": digest(destination.read_bytes())})

    def __call__(self, request, context):
        require(isinstance(context, dict) and set(context) == {"operation_id", "remaining_seconds", "phase"},
                "dispatch_context")
        operation_id, remaining, phase = context["operation_id"], context["remaining_seconds"], context["phase"]
        require(isinstance(operation_id, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,159}", operation_id), "operation_id")
        require(phase in self.header["phase_limits"] and type(remaining) in (int, float)
                and math.isfinite(remaining) and 0 < remaining <= 120, "remaining_seconds")
        request_valid(request, self.header["models"])
        raw_request = canonical(request)
        request_sha = digest(raw_request)
        folder = self.ops/digest(operation_id.encode())
        old = self.db.execute("SELECT request_sha,phase,model,state FROM operations WHERE id=?", (operation_id,)).fetchone()
        if old:
            require(old[:3] == (request_sha, phase, request["model"]), "operation_identity_changed")
            require(not folder.is_symlink() and (folder/"request.json").is_file()
                    and (folder/"request.json").read_bytes() == raw_request, "saved_request_changed")
            if old[3] in ("complete", "invalid_response"):
                return self._recover(operation_id, folder, request)
            raise DispatchStop("operation_already_attempted", self._record(operation_id, folder, old[3]))
        self._timeout(self.monotonic()+remaining, self.clock()+timedelta(seconds=remaining))
        self._admit(operation_id, phase, request_sha, request["model"])
        require(not folder.is_symlink(), "operation_symlink")
        folder.mkdir(mode=0o700)
        previous.atomic(folder/"request.json", raw_request)
        opened = self.clock()
        wall_deadline = min(opened+timedelta(seconds=remaining), instant(self.header["deadline_utc"]))
        monotonic_deadline = self.monotonic()+remaining
        previous.atomic(folder/"intent.json", dict(operation_id=operation_id, request_sha256=request_sha,
            phase=phase, model=request["model"], opened_utc=opened.isoformat(), deadline_utc=wall_deadline.isoformat(), mode=self.mode))
        try:
            count_body = {key: request[key] for key in previous.COUNT_KEYS}
            result, raw = previous.invoke(self.transport, "count", count_body,
                self._timeout(monotonic_deadline, wall_deadline), self.cancelled)
            previous.atomic(folder/"count-transport.json", result)
            require(type(result["status"]) is int and result["status"] == 200 and result["fault"] is None
                    and type(result["latency_seconds"]) in (int, float)
                    and math.isfinite(result["latency_seconds"]) and 0 <= result["latency_seconds"] <= 120,
                    "count_transport")
            self._bind_id("count_request", result["request_id"], operation_id, digest(raw))
            counted = json.loads(raw, object_pairs_hook=previous.pilot.unique)
            require(isinstance(counted, dict) and set(counted) == {"object", "input_tokens"}
                    and counted["object"] == "response.input_tokens", "count_schema")
            previous.atomic(folder/"count.json", counted)
            config = self.header["models"][request["model"]]
            tokens = counted["input_tokens"]
            require(type(tokens) is int and 0 < tokens <= config["max_input_tokens"], "count_bound")
            prices = config["prices"]
            reserve = tokens*input_reservation_price(prices)+config["max_output_tokens"]*prices["output_nanousd_per_token"]+prices["input_count_nanousd_per_request"]
            self.db.execute("UPDATE operations SET reserved=?,counted_input=? WHERE id=?", (reserve, tokens, operation_id))
            self._timeout(monotonic_deadline, wall_deadline)
            previous.atomic(folder/"dispatch-intent.json", dict(operation_id=operation_id, request_sha256=request_sha,
                max_output_tokens=config["max_output_tokens"]))
            self.db.execute("UPDATE operations SET generated=1,state='dispatched' WHERE id=?", (operation_id,))
            result, raw = previous.invoke(self.transport, "generate", request,
                self._timeout(monotonic_deadline, wall_deadline), self.cancelled)
            previous.atomic(folder/"response.bin", raw)
            previous.atomic(folder/"transport.json", result)
            return self._recover(operation_id, folder, request)
        except (ValueError, OSError, TypeError, KeyError, AttributeError, TimeoutError, InterruptedError,
                KeyboardInterrupt, EOFError):
            self.db.execute("UPDATE operations SET state='unknown' WHERE id=?", (operation_id,))
            meta = read(folder/"transport.json") if (folder/"transport.json").is_file() else {}
            record = self._record(operation_id, folder, "unknown", meta)
            if not (folder/"unknown.json").exists():
                previous.atomic(folder/"unknown.json", record)
            raise DispatchStop("uncertain_dispatch", record) from None

    def audit_records(self):
        rows = []
        for operation_id, state in self.db.execute("SELECT id,state FROM operations ORDER BY sequence"):
            folder = self.ops/digest(operation_id.encode())
            path = folder/"receipt.json"
            record = read(path) if path.is_file() else self._record(operation_id, folder, state)
            require(record["operation_id"] == operation_id and record["mode"] == self.mode, "receipt_identity")
            rows.append(record)
        return rows


def make_live_dispatch(campaign_dir, *, project_id, models, key_env="OPENAI_API_KEY", **kwargs):
    return Dispatch(campaign_dir, LiveTransport(models, project_id, key_env), project_id=project_id, models=models, **kwargs)


def make_mock_dispatch(campaign_dir, transport, **kwargs):
    require(type(transport) is not LiveTransport, "live_transport_cannot_be_mock")
    return Dispatch(campaign_dir, transport, **kwargs)
