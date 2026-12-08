"""One bounded revision per assigned slot, using the established transport and prices.

Imports are offline. Live setup requires a campaign-specific owner authorization,
fresh official tariffs, project metadata and a reconciled cumulative exposure.
"""
import base64
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import time

from matched_v2 import transport as established
from studies.authored_failure_feedback.pricing import refresh, validate_receipt

MODEL = "gpt-6-luna"
MAX_INPUT = 8192
MAX_OUTPUT = 4096
STUDY_ID = "dated-discrepancy-v2"
HARD_CUTOFF = datetime(2026, 12, 10, 15, 59, 59, tzinfo=timezone.utc)
STAGE_CAPS = {"development": 49_152_000, "scored": 196_608_000}
MAX_CUMULATIVE_NANOUSD = 100_000_000_000
MAX_SECONDS = 3600
MAX_REQUEST_BYTES = 60000
MAX_RESPONSE_BYTES = established.MAX_RESPONSE_BYTES
TRANSPORT_SHA256 = "387b805acf508b57318900200417c91694791305dd3170b76b84fd449dd7d8d0"
PRICES = dict(zip(established.PRICE_KEYS, (100, 10, 125, 250, 500, 0)))
RESERVATION = MAX_INPUT * 250 + MAX_OUTPUT * 500
SHARED_KEYS = {"starting_program", "financial_specification", "public_inputs",
               "ordinary_test_results", "financial_verdict"}
ARMS = ("verdict", "dated")
WINNERS = ("active", "passive", "tie", "undefined")


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(value):
    return sha256(value).hexdigest()


def utc():
    return datetime.now(timezone.utc)


def require(value, code):
    if not value:
        raise ValueError("dated_v2_provider/" + code)


def config():
    return dict(prices=dict(PRICES), max_input_tokens=MAX_INPUT,
                max_output_tokens=MAX_OUTPUT, reasoning={"effort": "low"})


def maximum_exposure(assignments):
    require(type(assignments) is int and 0 <= assignments <= 120, "assignment_count")
    return assignments * RESERVATION


# Public evidence and financial response contract are frozen v1 functions.
from studies.dated_discrepancy.provider import prompt, response_format, parse_answer


def request(text):
    body = dict(model=MODEL, instructions="Follow the supplied financial repair specification.",
                input=[{"role": "user", "content": text}],
                text={"format": response_format()}, reasoning={"effort": "low"},
                max_output_tokens=MAX_OUTPUT, store=False, stream=False, tools=[],
                parallel_tool_calls=False, service_tier="default")
    require(len(canonical(body)) <= MAX_REQUEST_BYTES, "request_bytes")
    return body


def check_access(tariff, *, project_env="OPENAI_PROJECT_ID", key_env="OPENAI_API_KEY",
                 transport=None, clock=utc):
    """One model-metadata GET; no counting or generation, no credential printing."""
    require(clock() < HARD_CUTOFF, "hard_cutoff")
    validate_receipt(tariff, at=clock())
    project = os.environ.get(project_env)
    require(isinstance(project, str) and re.fullmatch(r"proj_[A-Za-z0-9_-]{1,100}", project),
            "project_environment_missing")
    transport = transport or established.LiveTransport({MODEL: config()}, project, key_env)
    left = min(60, (HARD_CUTOFF - clock()).total_seconds())
    require(left > 0, "hard_cutoff")
    meta, raw = established.previous.invoke(transport, "access", {"model": MODEL}, left, lambda: False)
    if meta["status"] != 200 or meta["fault"] is not None:
        code = "unknown"
        try:
            error = json.loads(raw).get("error", {}).get("code")
            if isinstance(error, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,80}", error):
                code = error
        except (ValueError, AttributeError, TypeError):
            pass
        status = meta["status"] if type(meta["status"]) is int else "unknown"
        raise ValueError(f"dated_v2_provider/metadata_access_failed/http_{status}/{code}")
    body = json.loads(raw, object_pairs_hook=established.previous.pilot.unique)
    require(isinstance(body, dict) and body.get("id") == MODEL, "metadata_identity")
    at = clock()
    return dict(project_id=project, model=MODEL, available=True, access_http_status=200,
                evidence_kind="live_read_only" if type(transport) is established.LiveTransport else "offline_mock",
                verified_at=at.isoformat(), expires_at=min(at + timedelta(hours=1),
                    datetime.fromisoformat(tariff["expires_at"])).isoformat(),
                tariff_sha256=digest(canonical(tariff)))


class Gateway:
    """Persistent single-dispatch ledger with no uncertain-request retry.

    The caller supplies a manifest-bound owner grant and independently reconciled
    spending receipt. Prior exposure includes both settled amounts and held sums.
    """
    def __init__(self, directory, *, manifest_sha256, slots, stage, allocation_nanousd,
                 authorization, risk_receipt, tariff, qualification, transport=None,
                 clock=utc, cancelled=lambda: False, monotonic=time.monotonic, risk_guard=None):
        require(digest(Path(established.__file__).read_bytes()) == TRANSPORT_SHA256, "transport_source_changed")
        require(re.fullmatch(r"[a-f0-9]{64}", manifest_sha256 or ""), "manifest_digest")
        require(stage in ("development", "scored"), "stage")
        require(isinstance(slots, list) and slots and len(slots) == len(set(slots))
                and len(slots) <= {"development": 12, "scored": 48}[stage] and all(re.fullmatch(r"[a-zA-Z0-9_.:-]{1,100}", s) for s in slots),
                "registered_slots")
        require(type(allocation_nanousd) is int and 0 < allocation_nanousd <= min(maximum_exposure(len(slots)), STAGE_CAPS[stage]),
                "additional_allocation")
        require(isinstance(authorization, dict)
                and authorization.get("manifest_sha256") == manifest_sha256
                and authorization.get("stage") == stage
                and authorization.get("authorized_new_nanousd") == allocation_nanousd
                and authorization.get("owner_message_id"), "campaign_authorization_required")
        require(risk_receipt.get("passed") is True
                and risk_receipt.get("unaccounted_local_live_ledgers") == 0
                and type(risk_receipt.get("total_exposure_nanousd")) is int
                and risk_receipt["total_exposure_nanousd"] >= 0
                and re.fullmatch(r"[a-f0-9]{64}", risk_receipt.get("inventory_sha256", "")),
                "reconciled_prior_exposure_required")
        require(type(authorization.get("authorized_cumulative_nanousd")) is int
                and 0 < authorization["authorized_cumulative_nanousd"] <= MAX_CUMULATIVE_NANOUSD,
                "maximum_cumulative_grant")
        require(risk_receipt["total_exposure_nanousd"] + allocation_nanousd
                <= authorization.get("authorized_cumulative_nanousd", 0), "cumulative_ceiling")
        self.clock, self.cancelled, self.monotonic = clock, cancelled, monotonic
        self.started = monotonic()
        self.at = clock()
        self.tariff, self.qualification = tariff, qualification
        self.live = transport is None or type(transport) is established.LiveTransport
        require(not self.live or callable(risk_guard), "live_risk_guard_required")
        self.risk_guard = risk_guard or (lambda: None)
        self._qualify()
        self.transport = transport or established.LiveTransport({MODEL: config()}, qualification["project_id"], "OPENAI_API_KEY")
        root = Path(directory).expanduser()
        if self.live:
            expected = Path.home() / ".local/share/agenthon-quant-lab/dated-discrepancy-v2/live" / stage / "gateway"
            require(root.resolve() == expected.resolve(), "canonical_live_ledger_required")
        require(not root.is_symlink(), "private_root")
        root.mkdir(parents=True, exist_ok=True, mode=0o700)
        require(root.stat().st_mode & 0o077 == 0, "private_permissions")
        path = root / "calls.sqlite3"
        require(not path.is_symlink(), "ledger_symlink")
        self.db = sqlite3.connect(path, isolation_level=None, timeout=5)
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("CREATE TABLE IF NOT EXISTS header (id INTEGER PRIMARY KEY, body BLOB NOT NULL)")
        self.db.execute("CREATE TABLE IF NOT EXISTS calls (slot TEXT PRIMARY KEY, reserved INTEGER NOT NULL, "
                        "settled INTEGER, generated INTEGER NOT NULL, state TEXT NOT NULL, record BLOB NOT NULL)")
        self.db.execute("CREATE TABLE IF NOT EXISTS provider_ids (kind TEXT, identity TEXT, slot TEXT, PRIMARY KEY(kind,identity))")
        path.chmod(0o600)
        identity = dict(study_id=STUDY_ID, hard_cutoff_utc=HARD_CUTOFF.isoformat(), manifest_sha256=manifest_sha256, slots=slots, stage=stage,
                        allocation_nanousd=allocation_nanousd, authorization=authorization,
                        prior=risk_receipt, model=MODEL, config=config(),
                        tariff_sha256=digest(canonical(tariff)), qualification=qualification,
                        mode="live" if self.live else "offline_mock")
        old = self.db.execute("SELECT body FROM header WHERE id=1").fetchone()
        if old is None:
            identity["opened_utc"] = self.at.isoformat()
            identity["deadline_utc"] = min(self.at + timedelta(seconds=MAX_SECONDS), HARD_CUTOFF).isoformat()
            self.db.execute("INSERT INTO header VALUES (1,?)", (canonical(identity),))
        else:
            previous = json.loads(old[0])
            require(all(previous.get(k) == v for k, v in identity.items()), "campaign_identity_changed")
            identity = previous
        self.header = identity
        self.deadline = datetime.fromisoformat(identity["deadline_utc"])

    def _qualify(self):
        require(self.clock() < HARD_CUTOFF, "hard_cutoff")
        self.risk_guard()
        at = self.clock()
        validate_receipt(self.tariff, at=at)
        q = self.qualification
        require(q.get("model") == MODEL and q.get("available") is True
                and q.get("access_http_status") == 200
                and q.get("tariff_sha256") == digest(canonical(self.tariff))
                and re.fullmatch(r"proj_[A-Za-z0-9_-]{1,100}", q.get("project_id", "")),
                "qualified_project_access")
        require(datetime.fromisoformat(q["verified_at"]) <= at
                < datetime.fromisoformat(q["expires_at"]), "access_expired")
        require(not self.live or q.get("evidence_kind") == "live_read_only", "live_metadata_required")

    def totals(self):
        settled, held, count = self.db.execute(
            "SELECT COALESCE(SUM(settled),0), COALESCE(SUM(CASE WHEN settled IS NULL "
            "THEN reserved ELSE 0 END),0),COUNT(*) FROM calls").fetchone()
        return dict(settled_nanousd=settled, held_nanousd=held, attempts=count,
                    prior_exposure_nanousd=self.header["prior"]["total_exposure_nanousd"],
                    total_exposure_nanousd=self.header["prior"]["total_exposure_nanousd"] + settled + held)

    def records(self):
        return [json.loads(row[0]) for row in self.db.execute("SELECT record FROM calls ORDER BY rowid")]

    def close(self):
        self.db.close()

    def _save(self, record):
        self.db.execute("UPDATE calls SET reserved=?,settled=?,generated=?,state=?,record=? WHERE slot=?",
                        (record["reserved_nanousd"], record.get("settled_nanousd"),
                         int(record["generation_dispatched"]), record["state"], canonical(record), record["slot"]))

    def _bind_id(self, kind, identity, slot):
        prefix = "resp_" if kind == "response" else "req_"
        require(isinstance(identity, str) and re.fullmatch(prefix + r"[A-Za-z0-9_-]{1,160}", identity),
                "provider_id_missing")
        self.db.execute("INSERT INTO provider_ids VALUES (?,?,?)", (kind, identity, slot))

    def _pre_dispatch(self):
        self._qualify()
        totals = self.totals()
        require(totals["settled_nanousd"] + totals["held_nanousd"]
                <= self.header["allocation_nanousd"], "allocation_exhausted")
        require(totals["total_exposure_nanousd"]
                <= min(self.header["authorization"]["authorized_cumulative_nanousd"],
                       MAX_CUMULATIVE_NANOUSD), "cumulative_ceiling")
        return self._local_dispatch_timeout()

    def _local_dispatch_timeout(self):
        """Immediate local check only; never refresh metadata after send intent."""
        require(not self.cancelled(), "cancelled")
        left = min(60, (self.deadline - self.clock()).total_seconds(),
                   (HARD_CUTOFF - self.clock()).total_seconds(),
                   MAX_SECONDS - (self.monotonic() - self.started))
        require(left > 0, "deadline")
        return left

    def _invoke(self, op, body):
        left = self._pre_dispatch()
        return established.previous.invoke(self.transport, op, body, left, self.cancelled)

    def call(self, slot, text):
        require(slot in self.header["slots"], "unregistered_slot")
        body = request(text)
        record = dict(slot=slot, model=MODEL, state="count_intent", reserved_nanousd=RESERVATION,
                      settled_nanousd=None, generation_dispatched=False, request=body,
                      request_sha256=digest(canonical(body)), created_utc=self.clock().isoformat())
        self.db.execute("BEGIN IMMEDIATE")
        try:
            require(self.db.execute("SELECT COUNT(*) FROM calls WHERE slot=?", (slot,)).fetchone()[0] == 0,
                    "already_attempted_no_retry")
            require(self.totals()["held_nanousd"] == 0, "unresolved_prior_request")
            exposure = self.totals()["settled_nanousd"]
            require(exposure + RESERVATION <= self.header["allocation_nanousd"], "allocation_exhausted")
            self.db.execute("INSERT INTO calls VALUES (?,?,NULL,0,'count_intent',?)",
                            (slot, RESERVATION, canonical(record)))
            self.db.execute("COMMIT")
        except BaseException:
            self.db.execute("ROLLBACK")
            raise
        try:
            count_body = {key: body[key] for key in established.previous.COUNT_KEYS}
            meta, raw = self._invoke("count", count_body)
            record.update(count_transport=meta, count_raw_sha256=digest(raw),
                          count_raw_base64=base64.b64encode(raw).decode())
            self._save(record)
            require(meta["status"] == 200 and meta["fault"] is None, "count_transport")
            self._bind_id("count", meta["request_id"], slot)
            count = json.loads(raw, object_pairs_hook=established.previous.pilot.unique)
            require(set(count) == {"object", "input_tokens"} and count["object"] == "response.input_tokens"
                    and type(count["input_tokens"]) is int and 0 < count["input_tokens"] <= MAX_INPUT,
                    "input_token_bound")
            tokens = count["input_tokens"]
            record.update(counted_input=tokens, reserved_nanousd=tokens*250 + MAX_OUTPUT*500)
            self._pre_dispatch()
            record.update(state="dispatched", generation_dispatched=True, dispatched_utc=self.clock().isoformat())
            self._save(record)
            entered = False
            def send_generation(op, payload, timeout, cancelled):
                nonlocal entered
                entered = True
                return self.transport(op, payload, timeout, cancelled)
            try:
                # The full preflight above finished before persisted intent.
                # Track actual transport entry: a local cancellation/deadline
                # rejection cannot become a fictitious ambiguous generation.
                left = self._local_dispatch_timeout()
                meta, raw = established.previous.invoke(send_generation, "generate", body, left, self.cancelled)
            except BaseException:
                if not entered:
                    record["generation_dispatched"] = False
                    record.pop("dispatched_utc", None)
                raise
            record.update(transport=meta, response_sha256=digest(raw),
                          response_raw_base64=base64.b64encode(raw).decode())
            self._save(record)
            require(meta["fault"] is None and type(meta.get("latency_seconds")) in (int, float)
                    and math.isfinite(meta["latency_seconds"]) and 0 <= meta["latency_seconds"] <= 120,
                    "generation_transport")
            self._bind_id("request", meta["request_id"], slot)
            value, usage, amount = established.priced_response(raw, meta["status"], MODEL, config(), tokens)
            self._bind_id("response", value["id"], slot)
            require(amount <= record["reserved_nanousd"], "settlement_exceeds_reservation")
            record.update(state="settled", settled_nanousd=amount, usage=usage,
                          response_id=value["id"], response=value)
            self._save(record)
            require(value.get("status") == "completed", "incomplete_response")
            messages = [item for item in value["output"] if item.get("type") == "message"]
            require(len(messages) == 1 and messages[0].get("status") == "completed"
                    and messages[0].get("role") == "assistant", "message_shape")
            content = messages[0].get("content")
            require(isinstance(content, list) and len(content) == 1
                    and content[0].get("type") == "output_text", "content_shape")
            answer = parse_answer(content[0].get("text"))
            record.update(state="complete", answer=answer)
            self._save(record)
            return answer
        except BaseException as error:
            if not record["generation_dispatched"]:
                record.update(state="confirmed_unsent", settled_nanousd=0)
            else:
                record["state"] = "invalid_response" if record.get("settled_nanousd") is not None else "unknown"
            record["failure_code"] = (str(error) if isinstance(error, ValueError) else type(error).__name__)[:180]
            self._save(record)
            raise
