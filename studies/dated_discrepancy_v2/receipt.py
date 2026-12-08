"""Independent read-only audit of frozen requests, wire responses and list costs.

The original response bytes are evidence. Parsed answers and normalized usage in
an operational ledger are assertions to check against those bytes.
"""
import base64
from hashlib import sha256
import json
import re

MODEL = "gpt-6-luna"
INPUT_CAP, OUTPUT_CAP = 8192, 4096
MAX_RESERVATION = INPUT_CAP * 250 + OUTPUT_CAP * 500
RAW_CAP = 131072
RATES = (100, 10, 125, 250, 500)
STATES = {"count_intent", "dispatched", "settled", "complete", "invalid_response",
          "confirmed_unsent", "unknown"}
WINNERS = {"active", "passive", "tie", "undefined"}


def _check(condition, label):
    if not condition:
        raise ValueError("dated_v2_receipt/" + label)


def _unique(pairs):
    result = {}
    for name, value in pairs:
        _check(name not in result, "duplicate_key")
        result[name] = value
    return result


def _json(raw):
    def invalid_constant(value):
        raise ValueError("dated_v2_receipt/nonfinite_json")
    return json.loads(raw, object_pairs_hook=_unique, parse_constant=invalid_constant)


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def _same(a, b):
    return _canonical(a) == _canonical(b)


def _wire(info, prefix, required=False):
    key = prefix + "_raw_base64"
    hash_key = "count_raw_sha256" if prefix == "count" else "response_sha256"
    if key not in info:
        _check(not required and hash_key not in info, prefix + "_wire_missing")
        return None
    encoded = info[key]
    _check(isinstance(encoded, str) and len(encoded) <= (RAW_CAP+2)//3*4, prefix + "_wire_bound")
    try:
        raw = base64.b64decode(encoded, validate=True)
    except (ValueError, TypeError) as error:
        raise ValueError("dated_v2_receipt/" + prefix + "_base64") from error
    _check(len(raw) <= RAW_CAP and sha256(raw).hexdigest() == info[hash_key],
           prefix + "_hash")
    return raw


def _usage(body, counted):
    usage = body.get("usage")
    _check(isinstance(usage, dict) and set(usage) == {
        "input_tokens", "output_tokens", "total_tokens", "input_tokens_details", "output_tokens_details"},
        "usage_schema")
    details, output = usage["input_tokens_details"], usage["output_tokens_details"]
    _check(isinstance(details, dict) and "cached_tokens" in details and set(details) <= {
        "cached_tokens", "cache_write_tokens", "cache_write_tokens_details"}, "input_usage_schema")
    _check(isinstance(output, dict) and set(output) <= {"reasoning_tokens"}, "output_usage_schema")
    writes = details.get("cache_write_tokens_details", {})
    _check(isinstance(writes, dict) and set(writes) <= {"ttl_30m_tokens", "ttl_12h_tokens"}, "cache_schema")
    input_tokens, output_tokens, total = (usage[k] for k in ("input_tokens", "output_tokens", "total_tokens"))
    cached, written = details["cached_tokens"], details.get("cache_write_tokens", 0)
    short, long = writes.get("ttl_30m_tokens", 0), writes.get("ttl_12h_tokens", 0)
    reasoning = output.get("reasoning_tokens", 0)
    values = (input_tokens, output_tokens, total, cached, written, short, long, reasoning)
    _check(all(type(v) is int and v >= 0 for v in values)
           and 0 < input_tokens <= INPUT_CAP and output_tokens <= OUTPUT_CAP
           and total == input_tokens + output_tokens and reasoning <= output_tokens
           and cached + written <= input_tokens and written == short + long
           and input_tokens == counted, "usage_bounds")
    ordinary = input_tokens-cached-written
    normalized = dict(input_tokens=input_tokens, ordinary_input_tokens=ordinary,
                      cached_input_tokens=cached, short_cache_write_tokens=short,
                      long_cache_write_tokens=long, output_tokens=output_tokens,
                      reasoning_tokens=reasoning, total_tokens=total)
    amount = sum(n * rate for n, rate in zip((ordinary, cached, short, long, output_tokens), RATES, strict=True))
    return normalized, amount


def completed_answer(body):
    """Extract one complete output; incomplete replies cannot yield a final answer."""
    _check(body.get("status") == "completed", "incomplete_response")
    messages = [item for item in body["output"] if item.get("type") == "message"]
    _check(len(messages) == 1 and messages[0].get("role") == "assistant"
           and messages[0].get("status") == "completed", "message_shape")
    content = messages[0].get("content")
    _check(isinstance(content, list) and len(content) == 1
           and content[0].get("type") == "output_text", "content_shape")
    text = content[0].get("text")
    _check(isinstance(text, str) and 0 < len(text.encode()) <= 12000, "answer_bound")
    return _json(text)


def _semantic(answer):
    from studies.dated_discrepancy.finance import validate_program
    _check(isinstance(answer, dict) and set(answer) == {"action", "program", "conclusions"}, "answer_schema")
    _check(answer["action"] in ("replace", "unchanged", "abstain"), "answer_action")
    if answer["action"] == "replace":
        validate_program(answer["program"])
    else:
        _check(answer["program"] is None, "unexpected_program")
    claims = answer["conclusions"]
    _check(isinstance(claims, dict) and set(claims) == {"sharpe", "wealth"}
           and all(isinstance(v, str) and v in WINNERS for v in claims.values()), "conclusions")


def _zero_usage(value, depth=0):
    if isinstance(value, dict):
        return depth < 5 and len(value) <= 16 and all(_zero_usage(v, depth+1) for v in value.values())
    return type(value) is int and value == 0


def check_record(info, slot_record, reserved, settled, generated, state):
    """Reject edits to a receipt while accepting interrupted and held reservations."""
    _check(isinstance(info, dict) and state in STATES, "record_state")
    _check(type(reserved) is int and 0 < reserved <= MAX_RESERVATION, "reservation_bound")
    _check(type(generated) is int and generated in (0, 1)
           and type(info.get("generation_dispatched")) is bool
           and generated == int(info["generation_dispatched"]), "dispatch_binding")
    _check(info.get("slot") == slot_record["slot"] and info.get("model") == MODEL
           and info.get("state") == state and info.get("reserved_nanousd") == reserved
           and info.get("settled_nanousd") == settled, "sql_binding")
    request = info.get("request")
    _check(isinstance(request, dict) and request.get("model") == MODEL
           and request.get("max_output_tokens") == OUTPUT_CAP
           and sha256(_canonical(request)).hexdigest() == info.get("request_sha256")
           == slot_record["request_sha256"], "frozen_request")
    counted = info.get("counted_input")
    if counted is not None:
        _check(type(counted) is int and 0 < counted <= INPUT_CAP
               and reserved == counted * 250 + OUTPUT_CAP * 500, "counted_reservation")
    else:
        _check(reserved == MAX_RESERVATION, "uncounted_reservation")
    count_raw = _wire(info, "count", required="count_transport" in info)
    if counted is not None:
        _check(count_raw is not None, "count_wire_missing")
        count = _json(count_raw)
        _check(count == {"object": "response.input_tokens", "input_tokens": counted}
               and info["count_transport"].get("status") == 200
               and info["count_transport"].get("fault") is None, "count_evidence")
    response_raw = _wire(info, "response", required="response_sha256" in info)
    if settled is None:
        _check(state in {"count_intent", "dispatched", "unknown"}, "unsettled_state")
        _check(state != "count_intent" or not generated, "count_intent_dispatch")
        _check(state != "dispatched" or generated, "missing_dispatch")
        _check("usage" not in info and "answer" not in info and "response" not in info,
               "unsettled_interpretation")
        return dict(settled_nanousd=None, held_nanousd=reserved, response_id=None)
    _check(type(settled) is int and 0 <= settled <= reserved, "settlement_bound")
    if not generated:
        _check(state == "confirmed_unsent" and settled == 0 and "response" not in info
               and response_raw is None and "usage" not in info and "answer" not in info,
               "confirmed_unsent")
        return dict(settled_nanousd=0, held_nanousd=0, response_id=None)
    _check(state in {"settled", "complete", "invalid_response"} and counted is not None,
           "settled_state")
    _check(response_raw is not None and 0 < len(response_raw) <= RAW_CAP,
           "response_wire_missing")
    body = _json(response_raw)
    transport = info.get("transport", {})
    _check(transport.get("status") == 200 and transport.get("fault") is None,
           "settled_transport")
    _check(isinstance(body, dict) and body.get("model") == MODEL
           and isinstance(body.get("id"), str) and re.fullmatch(r"resp_[A-Za-z0-9_-]{1,160}", body["id"])
           and body["id"] == info.get("response_id")
           and _same(body, info.get("response")), "response_identity")
    _check(body.get("service_tier") == "default" and body.get("tools", []) == [], "unpriced_service")
    items = body.get("output")
    _check(isinstance(items, list) and len(items) <= 8
           and all(isinstance(item, dict) and item.get("type") in {"message", "reasoning"} for item in items),
           "output_schema")
    hosted = body.get("tool_usage", {})
    _check(isinstance(hosted, dict) and set(hosted) <= {"image_gen", "web_search"}
           and all(isinstance(v, dict) and _zero_usage(v) for v in hosted.values()), "unpriced_hosted_usage")
    usage, amount = _usage(body, counted)
    _check(_same(usage, info.get("usage")) and amount == settled, "independent_settlement")
    if state == "complete":
        extracted = completed_answer(body)
        _semantic(extracted)
        _check(_same(extracted, info.get("answer")), "answer_binding")
    else:
        _check("answer" not in info, "partial_answer_binding")
    return dict(settled_nanousd=amount, held_nanousd=0, response_id=body["id"])
