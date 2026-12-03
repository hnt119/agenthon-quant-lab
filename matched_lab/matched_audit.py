"""Read-only join of private requests, provider bytes, budgets and arm records.

The return value contains aggregate verification facts and commitments only.
Financial judgments use the separately checked scorer; no provider is contacted.
"""
import base64
from copy import deepcopy
from decimal import Decimal, localcontext
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
import re
import sqlite3

from . import matched_cases as cases_engine
from . import matched_runner as runner
from . import matched_score as score
from . import matched_transport as transport

LIMITS = dict(calls_per_arm=3, input_tokens_per_call=3000, output_tokens_per_call=256,
              seconds_per_arm=90, arm_assignments=192, generation_slots=576)
PRICES = dict(ordinary_input_nanousd_per_token=100, cached_input_nanousd_per_token=10,
              reservation_input_nanousd_per_token=250, output_nanousd_per_token=500)


def require(value, code):
    if not value:
        raise ValueError("matched_audit/" + code)


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def digest(raw):
    return sha256(raw).hexdigest()


def read(path, bound=400000):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= bound, "private_file")
    raw = path.read_bytes()
    require(len(raw) <= bound, "private_file_bound")
    return json.loads(raw, object_pairs_hook=runner.unique)


def finite_text(value):
    with localcontext() as context:
        context.prec = 256
        amount = Decimal(value.numerator) / Decimal(value.denominator)
        if amount == 0:
            return "0"
        result = format(amount, "f")
        return result.rstrip("0").rstrip(".") if "." in result else result


def public_view(case):
    original = score.declared_output(case["program"], case["inputs"])
    return deepcopy(dict(spec=case["spec"], inputs=case["inputs"], program=case["program"],
        allowed_edits={"KEEP": dict(stage=None, expression="preserve the original declaration"),
                       **cases_engine.EDIT_RULES},
        original_output={key: finite_text(original[key]) for key in ("closing_cash", "closing_units", "closing_wealth")}))


def expected_schema(turn, arm):
    key = "stage" if turn == 1 else "edit"
    options = list(cases_engine.INSPECTION_STAGES) if turn == 1 and arm in ("inspection", "combined") else (
        ["NOOP"] if turn == 1 else list(cases_engine.EDITS))
    return dict(type="object", properties={key: dict(type="string", enum=options)},
                required=[key], additionalProperties=False)


def expected_request(case, arm, turn, history, observations, manifest):
    messages = [dict(role="user", content=canonical(dict(task=public_view(case), turn=1)).decode())]
    for index, (declaration, receipt) in enumerate(zip(history, observations), start=1):
        messages.append(dict(role="assistant", content=canonical(declaration).decode()))
        messages.append(dict(role="user", content=canonical(dict(turn=index+1, observation=receipt)).decode()))
    return dict(model=manifest["model"], instructions=runner.INSTRUCTIONS, input=messages,
        text=dict(format=dict(type="json_schema", name="matched_financial_declaration", strict=True,
                              schema=expected_schema(turn, arm))), reasoning=dict(effort="low"),
        service_tier="default", store=False, stream=False, tools=[], parallel_tool_calls=False,
        max_output_tokens=256)


def pad(slot, status, data):
    value = dict(slot=slot, status=status, data=data, padding="")
    size = len(canonical(value))
    require(size <= 1024, "observation_bound")
    value["padding"] = " "*(1024-size)
    return canonical(value).decode()


def original_inspection(case, stage):
    output = score.declared_output(case["program"], case["inputs"])
    if stage == "executed_unit_price":
        expression, amount = case["program"]["fill_price"], output["fill_price"]
    elif stage == "executed_quantity":
        expression, amount = "quantity", score.number(case["inputs"]["quantity"])
    elif stage == "cash_after_fees":
        expression, amount = case["program"]["closing_cash"], output["closing_cash"]
    else:
        require(stage == "cash_before_fees", "stage_choice")
        cash, direction = score.number(case["inputs"]["cash"]), (1 if case["inputs"]["side"] == "BUY" else -1)
        expression = case["program"]["closing_cash"]
        # The frozen starts all use this cash expression. A changed original
        # must be requalified before using this observer.
        require(expression == "cash - direction * notional - fee", "original_cash_contract")
        expression, amount = "cash - direction * notional", cash-direction*output["notional"]
    return dict(stage=stage, expression=expression, value=finite_text(amount), inputs=case["inputs"])


def provisional_output(case, edit):
    observed = score.declared_output(score.edit_program(case["program"], edit), case["inputs"])
    reference = score.settlement(case["inputs"], case["spec"])
    return dict(closing_cash=finite_text(observed["closing_cash"]),
                residual=finite_text(observed["closing_cash"]-reference["closing_cash"]))


def counted(folder):
    meta = read(folder / "count-transport.json")
    raw = base64.b64decode(meta["raw"], validate=True)
    require(len(raw) <= 8192 and meta["status"] == 200 and meta["fault"] is None, "count_transport")
    body = json.loads(raw, object_pairs_hook=runner.unique)
    require(body == read(folder / "count.json") and set(body) == {"object", "input_tokens"}
            and body["object"] == "response.input_tokens" and type(body["input_tokens"]) is int
            and 0 < body["input_tokens"] <= 3000, "counted_input")
    return body["input_tokens"]


def billed(raw, status, counted_input):
    """Derive only the expressly supported token charges using integer arithmetic."""
    require(status == 200 and 0 < len(raw) <= 131072, "unpriced_response")
    body = json.loads(raw, object_pairs_hook=runner.unique)
    require(isinstance(body, dict) and body.get("model") == "gpt-6-luna"
            and isinstance(body.get("id"), str) and re.fullmatch(r"resp_[A-Za-z0-9_-]{1,120}", body["id"]), "priced_identity")
    require(body.get("service_tier") == "default" and body.get("tools", []) == [], "unpriced_service")
    items = body.get("output")
    require(isinstance(items, list) and len(items) <= 8 and all(isinstance(row, dict) and
            row.get("type") in ("message", "reasoning") for row in items), "unpriced_output")
    def zero(value, depth=0):
        if isinstance(value, dict):
            return depth < 5 and len(value) <= 16 and all(zero(v, depth+1) for v in value.values())
        return type(value) is int and value == 0
    tools = body.get("tool_usage", {})
    require(isinstance(tools, dict) and set(tools) <= {"image_gen", "web_search"}
            and all(isinstance(v, dict) and zero(v) for v in tools.values()), "unpriced_tools")
    usage = body.get("usage")
    require(isinstance(usage, dict) and set(usage) == {"input_tokens", "output_tokens", "total_tokens", "input_tokens_details", "output_tokens_details"}, "usage_schema")
    inside, outside = usage["input_tokens_details"], usage["output_tokens_details"]
    require(isinstance(inside, dict) and "cached_tokens" in inside and
            set(inside) <= {"cached_tokens", "cache_write_tokens", "cache_write_tokens_details"}, "cache_schema")
    writes = inside.get("cache_write_tokens_details", {})
    require(isinstance(writes, dict) and set(writes) <= {"ttl_30m_tokens", "ttl_12h_tokens"}
            and all(type(v) is int and v == 0 for v in [inside.get("cache_write_tokens", 0), *writes.values()]), "unpriced_writes")
    require(isinstance(outside, dict) and set(outside) == {"reasoning_tokens"}, "output_usage_schema")
    i, o, total, cached, reasoning = usage["input_tokens"], usage["output_tokens"], usage["total_tokens"], inside["cached_tokens"], outside["reasoning_tokens"]
    require(all(type(v) is int and v >= 0 for v in (i, o, total, cached, reasoning))
            and total == i+o and i == counted_input <= 3000 and o <= 256 and cached <= i and reasoning <= o,
            "usage_bounds")
    normalized = dict(input_tokens=i, output_tokens=o, cached_input_tokens=cached)
    return body, normalized, (i-cached)*100+cached*10+o*500


def assignment_order(cases):
    result = []
    for repetition in (1, 2):
        for index, case in enumerate(cases):
            shift = (index+repetition-1) % 4
            arms = runner.ARMS[shift:] + runner.ARMS[:shift]
            result.extend((case, arm, repetition) for arm in arms)
    return result


def _verify_header(campaign, manifest, manifest_sha256):
    require(manifest["limits"] == LIMITS and manifest["model"] == "gpt-6-luna"
            and manifest["repetitions"] == 2 and manifest["families"] == 8
            and manifest["arms"] == list(runner.ARMS), "registered_caps")
    require(score.digest(manifest) == manifest_sha256, "manifest_digest")
    launch = read(campaign / "launch.json")
    header = read(campaign / "provider-dispatch" / "header.json")
    require(launch["manifest_sha256"] == header["manifest_sha256"] == manifest_sha256
            and launch["mode"] == header["mode"] and header["mode"] in ("live", "scripted_mock"), "campaign_mode_manifest")
    require(header["model"] == manifest["model"] and header["max_operations"] == 576
            and header["max_input"] == 3000 and header["max_output"] == 256 and header["prices"] == PRICES
            and header["price_receipt_sha256"] == manifest["price_sha256"], "provider_caps")
    require(type(header["allocation_nanousd"]) is int and 0 < header["allocation_nanousd"] <= 5_000_000_000
            and header["allocation_nanousd"] == header["reservation_limit_nanousd"] == 505_728_000, "reservation_cap")
    require(launch["project_sha256"] == digest(header["project_id"].encode()), "project_identity")
    opened, deadline = transport.instant(header["opened_utc"]), transport.instant(header["deadline_utc"])
    require(launch["deadline_utc"] == header["deadline_utc"] and
            transport.instant(launch["opened_utc"]) <= opened and
            0 < (deadline-transport.instant(launch["opened_utc"])).total_seconds() <= 10800, "campaign_deadline")
    return header


def _audit_unscored_tail(root, tail_ids, operations, calls, assignment, manifest,
                         raw_bindings, provider_ids, start_sequence):
    """Check a single interrupted session without manufacturing an arm outcome."""
    require(1 <= len(tail_ids) <= 3, "tail_operation_bound")
    case, arm, repetition = assignment
    session = digest(canonical([manifest["study_id"], manifest["model"], case["id"], arm, repetition]))[:32]
    ordered = sorted(tail_ids, key=lambda key: operations[key][0])
    require([operations[key][0] for key in ordered] == list(range(start_sequence, start_sequence+len(ordered))),
            "tail_operation_sequence")
    history, observations = [], []
    for turn, operation_id in enumerate(ordered, start=1):
        require(operation_id == "mfr-"+session+"-t"+str(turn), "tail_must_be_next_single_session")
        folder = root / "operations" / digest(operation_id.encode())
        request = expected_request(case, arm, turn, history, observations, manifest)
        require(read(folder / "request.json") == request and operations[operation_id][1] == digest(canonical(request))
                == digest((folder / "request.json").read_bytes()), "tail_reconstructed_request")
        allowed_files = {"request.json", "intent.json", "count-transport.json", "count.json",
                         "dispatch-intent.json", "response.bin", "transport.json", "receipt.json", "unknown.json"}
        require(all(path.is_file() and not path.is_symlink() and path.name in allowed_files
                    for path in folder.iterdir()), "unexpected_tail_file")
        intent = read(folder / "intent.json")
        require(intent["operation_id"] == operation_id and intent["request_sha256"] == operations[operation_id][1],
                "tail_intent_identity")
        row = calls.get(operation_id)
        if row is not None:
            count = counted(folder)
            require(row[0] == manifest["model"] and row[1] == count*250+256*500 and row[2] == count,
                    "tail_reservation_arithmetic")
        raw_path, meta_path = folder / "response.bin", folder / "transport.json"
        if not (raw_path.exists() and meta_path.exists()):
            require(turn == len(ordered) and (row is None or row[3] is None), "tail_missing_raw_settled")
            continue
        require(row is not None, "tail_raw_without_reservation")
        raw, meta = raw_path.read_bytes(), read(meta_path)
        require(len(raw) <= 131073 and base64.b64decode(meta["raw"], validate=True) == raw,
                "tail_transport_bytes")
        raw_bindings[operation_id] = (digest(raw), meta.get("request_id"), raw)
        known = True
        try:
            body, usage, cost = billed(raw, meta["status"], row[2] if row else None)
        except (ValueError, TypeError, KeyError):
            known = False
        if row is not None and row[3] is not None:
            require(known and row[3] == cost and row[4] == "settled", "tail_settled_usage_cost")
        else:
            require(turn == len(ordered), "tail_dispatch_after_unreconciled")
        if known and row[3] is not None:
            for kind, identity in (("request", meta["request_id"]), ("response", body["id"])):
                if identity is not None:
                    prior = provider_ids.setdefault((kind, identity), operation_id)
                    require(prior == operation_id, "duplicate_provider_identity")
        if not known:
            require(turn == len(ordered), "tail_dispatch_after_unpriced")
            continue
        # Future requests in this interrupted session must follow only a complete,
        # valid declaration. The final tail response can remain invalid or absent.
        try:
            schema = expected_schema(turn, arm)
            declaration = runner.parse_response(body, schema, manifest["model"])
        except (ValueError, TypeError, KeyError):
            require(turn == len(ordered), "tail_dispatch_after_invalid")
            continue
        history.append(declaration)
        if turn == 1:
            visible = arm in ("inspection", "combined")
            data = original_inspection(case, declaration["stage"]) if visible else {}
            observations.append(pad("original_stage", "delivered" if visible else "masked_noop", data))
        elif turn == 2:
            visible = arm in ("execution", "combined")
            data = provisional_output(case, declaration["edit"]) if visible else {}
            observations.append(pad("provisional_execution", "delivered" if visible else "masked_noop", data))
    return dict(operation_count=len(ordered), generations_reserved=sum(key in calls for key in ordered),
                scope="exposure_only_unscored", arm_outcome_inferred=False)


def audit(campaign, records, manifest, manifest_sha256, *, cases, _allow_unjoined_tail=False):
    campaign = Path(campaign).resolve()
    require(score.digest(cases) == manifest["private_packet_sha256"], "private_packet_commitment")
    require(isinstance(records, list) and (0 if _allow_unjoined_tail else 1) <= len(records) <= 192, "record_count")
    header = _verify_header(campaign, manifest, manifest_sha256)
    root = campaign / "provider-dispatch"
    db = sqlite3.connect((root / "reservations.sqlite").as_uri()+"?mode=ro", uri=True)
    try:
        operations = {row[0]: row[1:] for row in db.execute("SELECT id,sequence,request_sha,state FROM operations")}
        calls = {row[0]: row[1:] for row in db.execute("SELECT id,model,reserved,counted_input,settled,status FROM calls")}
        require(len(operations) <= 576 and set(calls) <= set(operations), "ledger_inventory")
        observed_ids, provider_ids, sequences, raw_bindings = set(), {}, [], {}
        schedule = assignment_order(cases)
        for index, record in enumerate(records):
            case, arm, repetition = schedule[index]
            require((record["case_id"], record["arm"], record["repetition"]) == (case["id"], arm, repetition), "assignment_order")
            require(record["study_id"] == manifest["study_id"] and record["mode"] in (None, header["mode"]), "record_mode")
            session = digest(canonical([manifest["study_id"], manifest["model"], case["id"], arm, repetition]))[:32]
            require(record["session_id"] == session and len(record["turns"]) == 3, "session_identity")
            history, observations = [], []
            for turn, row in enumerate(record["turns"], start=1):
                operation_id = "mfr-"+session+"-t"+str(turn)
                require(row["operation_id"] == operation_id and row["turn"] == turn, "turn_identity")
                if row["request"] is None:
                    require(operation_id not in operations and row["status"] == "not_run", "unrequested_operation")
                    continue
                expected = expected_request(case, arm, turn, history, observations, manifest)
                require(row["request"] == expected and row["request_sha256"] == digest(canonical(expected))
                        and row["delivered_receipts"] == observations, "reconstructed_request")
                require(operation_id in operations and operation_id not in observed_ids, "attempted_operation_join")
                observed_ids.add(operation_id)
                sequence, request_sha, state = operations[operation_id]
                sequences.append(sequence)
                folder = root / "operations" / digest(operation_id.encode())
                require(read(folder / "request.json") == expected and digest((folder / "request.json").read_bytes()) == request_sha == row["request_sha256"], "persisted_request")
                intent = read(folder / "intent.json")
                require(intent["operation_id"] == operation_id and intent["request_sha256"] == request_sha
                        and intent["mode"] == header["mode"], "request_intent")
                duration = (transport.instant(intent["deadline_utc"])-transport.instant(intent["opened_utc"])).total_seconds()
                require(0 < duration <= 30 and transport.instant(intent["deadline_utc"]) <= transport.instant(header["deadline_utc"]), "request_deadline")
                allowed_files = {"request.json", "intent.json", "count-transport.json", "count.json",
                                 "dispatch-intent.json", "response.bin", "transport.json", "receipt.json", "unknown.json"}
                require(all(path.is_file() and not path.is_symlink() and path.name in allowed_files
                            for path in folder.iterdir()), "unexpected_operation_file")
                if (folder / "count-transport.json").exists():
                    count_meta = read(folder / "count-transport.json")
                    count_raw = base64.b64decode(count_meta["raw"], validate=True)
                    require(len(count_raw) <= 8193 and type(count_meta["latency_seconds"]) in (int, float)
                            and isfinite(count_meta["latency_seconds"]) and count_meta["latency_seconds"] >= 0, "count_metadata")
                    if (folder / "count.json").exists():
                        require(json.loads(count_raw, object_pairs_hook=runner.unique) == read(folder / "count.json"), "count_response_bytes")
                response = row["response"]
                attachment = response.get("_dispatch") if isinstance(response, dict) else None
                unknown = attachment is None
                if unknown:
                    require(isinstance(response, dict) and set(response) == {"dispatch_stop", "receipt"}
                            and row["status"] == "unknown" and record["stop_dispatch"] is True, "unknown_record")
                    attachment = response["receipt"]
                    require(attachment is not None, "unreceipted_operation_stop")
                require(isinstance(attachment, dict) and attachment["operation_id"] == operation_id
                        and attachment["request_sha256"] == request_sha and attachment["model"] == header["model"]
                        and attachment["mode"] == header["mode"], "dispatch_attachment")
                ledger = calls.get(operation_id)
                reserved = attachment["reserved_nanousd"]
                require((ledger is None and reserved == 0 and attachment["counted_input"] is None and attachment["settled_nanousd"] is None)
                        or (ledger is not None and ledger[0] == header["model"] and ledger[1:4] ==
                            (reserved, attachment["counted_input"], attachment["settled_nanousd"])), "ledger_receipt_join")
                require(attachment["model_calls"] == int(ledger is not None and header["mode"] == "live")
                        and attachment["simulated_model_calls"] == int(ledger is not None and header["mode"] == "scripted_mock")
                        and attachment["actual_paid_usd"] == (None if header["mode"] == "live" else 0), "mode_accounting")
                require(Path(attachment["receipt_path"]).resolve() == (folder / "receipt.json").resolve(), "receipt_path")
                if ledger is not None:
                    count = counted(folder)
                    require(count == ledger[2] and reserved == count*250+256*500, "reservation_arithmetic")
                    dispatch = read(folder / "dispatch-intent.json")
                    require(dispatch == dict(operation_id=operation_id, request_sha256=request_sha, max_output_tokens=256), "generation_intent")
                raw_path, meta_path = folder / "response.bin", folder / "transport.json"
                if raw_path.exists() or meta_path.exists():
                    require(raw_path.exists() and meta_path.exists() and ledger is not None, "partial_raw_requires_reconciliation")
                    raw, meta = raw_path.read_bytes(), read(meta_path)
                    require(len(raw) <= 131073 and digest(raw) == attachment["raw_response_sha256"], "raw_response_hash")
                    require(base64.b64decode(meta["raw"], validate=True) == raw, "transport_bytes")
                    raw_bindings[operation_id] = (digest(raw), meta.get("request_id"), raw)
                    known = True
                    try:
                        body, usage, cost = billed(raw, meta["status"], ledger[2])
                    except (ValueError, TypeError, KeyError):
                        known = False
                    if known:
                        for kind, identity in (("request", meta["request_id"]), ("response", body["id"])):
                            if identity is not None:
                                require(re.fullmatch(("req_" if kind == "request" else "resp_")+r"[A-Za-z0-9_-]{1,120}", identity), "provider_identity_format")
                                prior = provider_ids.setdefault((kind, identity), operation_id)
                                require(prior == operation_id, "duplicate_provider_identity")
                        require(ledger[3] == cost and ledger[4] == "settled" and attachment["usage"] == usage
                                and attachment["settled_nanousd"] == cost, "confirmed_usage_cost")
                        require(attachment["provider_request_id"] == meta["request_id"]
                                and attachment["response_id"] == body["id"] and attachment["latency_seconds"] == meta["latency_seconds"]
                                and type(meta["latency_seconds"]) in (int, float) and isfinite(meta["latency_seconds"])
                                and 0 <= meta["latency_seconds"] <= 30, "provider_metadata")
                    else:
                        require(unknown and ledger[3] is None and attachment["settled_nanousd"] is None, "unknown_usage_kept_held")
                    if not unknown:
                        require({key: value for key, value in response.items() if key != "_dispatch"} == body, "captured_provider_body")
                        receipt = read(folder / "receipt.json")
                        expected_attachment = dict(receipt, receipt_sha256=digest((folder / "receipt.json").read_bytes()))
                        require(attachment == expected_attachment and state == attachment["status"], "stored_dispatch_receipt")
                else:
                    require(unknown and attachment["raw_response_sha256"] is None and
                            (ledger is None or ledger[3] is None), "missing_raw_requires_unknown")
                if unknown:
                    require(state == "unknown" and attachment["status"] == "unknown", "unknown_operation_state")
                    require(not any(later["request"] is not None for later in record["turns"][turn:]), "dispatch_after_unknown")
                    continue
                if row["declaration"] is None:
                    require(row["status"] in ("invalid_response", "timeout"), "unparsed_response_status")
                    continue
                declaration = row["declaration"]
                schema = expected_schema(turn, arm)
                key = schema["required"][0]
                require(set(declaration) == {key} and declaration[key] in schema["properties"][key]["enum"], "typed_declaration")
                history.append(declaration)
                if turn == 1:
                    visible = arm in ("inspection", "combined")
                    data = original_inspection(case, declaration["stage"]) if visible else {}
                    observations.append(pad("original_stage", "delivered" if visible else "masked_noop", data))
                elif turn == 2:
                    actual = provisional_output(case, declaration["edit"])
                    require(record["provisional_output"] == actual, "independent_provisional_output")
                    visible = arm in ("execution", "combined")
                    observations.append(pad("provisional_execution", "delivered" if visible else "masked_noop", actual if visible else {}))
            readings = record["clock_readings"]
            require(isinstance(readings, list) and readings and readings[0]["elapsed_seconds"] == 0
                    and readings[-1]["elapsed_seconds"] == record["elapsed_seconds"], "recorded_elapsed")
            clocks = iter(readings)
            last_point = [None]
            def replay_clock():
                reading = next(clocks)
                last_point[0] = reading["point"]
                return reading["elapsed_seconds"]
            first_unrequested = next((row["turn"] for row in record["turns"] if row["request"] is None), None)
            def replay_cancelled():
                return record["status"] == "cancelled" and last_point[0] == "before_turn"+str(first_unrequested)
            returned = iter(row for row in record["turns"] if row["request"] is not None)
            def replay_dispatch(request, context):
                row = next(returned)
                require(request == row["request"] and context["operation_id"] == row["operation_id"], "replayed_dispatch")
                if row["status"] == "unknown":
                    raise transport.DispatchStop(row["response"]["dispatch_stop"], row["response"]["receipt"])
                return deepcopy(row["response"])
            replayed = runner.run_arm(case, arm, repetition, manifest, replay_dispatch,
                clock=replay_clock, cancelled=replay_cancelled, engine=cases_engine)
            require(replayed == record, "recorded_arm_replay")
            require(next(clocks, None) is None and next(returned, None) is None, "replay_consumed_all")
        tail_ids = set(operations)-observed_ids
        tail = None
        if tail_ids:
            require(_allow_unjoined_tail and len(records) < len(schedule)
                    and not any(record["stop_dispatch"] for record in records), "orphan_or_unjoined_operation")
            tail = _audit_unscored_tail(root, tail_ids, operations, calls, schedule[len(records)], manifest,
                                        raw_bindings, provider_ids, len(sequences))
        require(observed_ids <= set(operations) and sequences == list(range(len(sequences))), "operation_sequence")
        folders = {path.name for path in (root / "operations").iterdir() if path.is_dir()}
        require(folders == {digest(key.encode()) for key in operations}, "orphan_operation_directory")
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        registry = list(db.execute("SELECT kind,id,slot,raw_sha FROM provider_ids")) if "provider_ids" in tables else []
        registered = {}
        for kind, identity, operation_id, raw_sha in registry:
            require(operation_id in raw_bindings and raw_sha == raw_bindings[operation_id][0]
                    and kind in ("request", "response"), "provider_registry_join")
            raw_digest, request_identity, raw = raw_bindings[operation_id]
            if kind == "request":
                require(identity == request_identity, "provider_request_registry")
            else:
                body = json.loads(raw, object_pairs_hook=runner.unique)
                require(isinstance(body, dict) and identity == body.get("id"), "provider_response_registry")
            require((kind, identity) not in registered, "provider_registry_duplicate")
            registered[(kind, identity)] = operation_id
        for key, operation_id in provider_ids.items():
            require(registered.get(key) == operation_id, "missing_provider_registry")
        settled = sum(row[3] or 0 for row in calls.values())
        held = sum(row[1] for row in calls.values() if row[3] is None)
        require(settled+held <= header["reservation_limit_nanousd"] and len(calls) <= 576, "campaign_exposure")
        require(not any(record["stop_dispatch"] for record in records[:-1]), "assignments_after_operational_stop")
        return dict(status="passed", mode=header["mode"], manifest_sha256=score.digest(manifest),
            records_sha256=score.digest(records), equivalent_caps=True, authenticated_records=True,
            arm_records=len(records), attempted_turns=len(operations), generations_reserved=len(calls),
            settled_nanousd=settled, held_nanousd=held, unscored_tail=tail,
            authentication_scope="Local cross-check of captured provider bytes and IDs; no provider signature or independent invoice attestation.")
    finally:
        db.close()


def audit_prefix(campaign, records, manifest, manifest_sha256, *, cases):
    """Authenticate complete records and account for one unscored interrupted tail.

    This never infers an arm's completion or reconstructs its missing timing.
    The ordinary full audit still rejects any unjoined provider operation.
    """
    return audit(campaign, records, manifest, manifest_sha256, cases=cases, _allow_unjoined_tail=True)
