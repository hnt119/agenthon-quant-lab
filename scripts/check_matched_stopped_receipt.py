"""Read-only reconciliation of the first stopped matched-repair request.

This supplement authenticates retained provider bytes and prices their explicit
cache-write usage. It never updates the original ledger or grades an answer.
"""
import argparse
import base64
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
STUDY = "matched-financial-repair-v1"
PRIVATE = Path.home()/".local/share/agenthon-quant-lab"/STUDY/"live"
ARMS = ("direct", "inspection", "execution", "combined")


def require(value, code):
    if not value:
        raise ValueError("stopped_receipt/"+code)


def unique(pairs):
    value = {}
    for key, item in pairs:
        require(key not in value, "duplicate_field")
        value[key] = item
    return value


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                       allow_nan=False)+"\n").encode()


def digest(raw):
    return sha256(raw).hexdigest()


def read(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= 2_000_000,
            "bounded_file")
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def references(public_path, root):
    here = root/"experiments"/STUDY
    manifest, prices, public = (read(p) for p in (here/"manifest.json", here/"prices.json", public_path))
    mh = digest((here/"manifest.json").read_bytes())
    require(digest((here/"prices.json").read_bytes()) == manifest["price_sha256"], "price_identity")
    require(public["report_kind"] == "stopped_campaign" and public["study_id"] == STUDY
            and public["manifest_sha256"] == mh and public["mode"] == "live"
            and public["primary_benefit_supported"] is False, "public_scope")
    require(all(public["arms"][a]["completed"] == 0 and public["arms"][a]["assigned"] == 48
                and public["arms"][a]["repairs"] == 0 for a in ARMS), "public_outcomes")
    return manifest, prices, public, dict(public_sha256=digest(Path(public_path).read_bytes()),
        manifest_sha256=mh, prices_sha256=manifest["price_sha256"])


def price_usage(usage, prices):
    require(isinstance(usage, dict) and set(usage) == {"input_tokens", "output_tokens",
            "total_tokens", "input_tokens_details", "output_tokens_details"}
            and isinstance(usage["output_tokens_details"], dict)
            and set(usage["output_tokens_details"]) == {"reasoning_tokens"}, "usage")
    inp, out = usage["input_tokens"], usage["output_tokens"]
    detail = usage["input_tokens_details"]
    require(set(detail) == {"cached_tokens", "cache_write_tokens", "cache_write_tokens_details"},
            "usage_components")
    ttl = detail["cache_write_tokens_details"]
    require(set(ttl) == {"ttl_30m_tokens", "ttl_12h_tokens"}, "ttl_components")
    cached, written = detail["cached_tokens"], detail["cache_write_tokens"]
    short, long = ttl["ttl_30m_tokens"], ttl["ttl_12h_tokens"]
    reason = usage["output_tokens_details"]["reasoning_tokens"]
    values = (inp, out, cached, written, short, long, reason, usage["total_tokens"])
    require(all(type(v) is int and v >= 0 for v in values) and 0 < inp <= 3000 and out <= 256,
            "usage_bounds")
    require(short+long == written and cached+written <= inp and reason <= out
            and inp+out == usage["total_tokens"], "disjoint_tokens")
    ordinary = inp-cached-written
    amount = (ordinary*prices["ordinary_input_nanousd_per_token"]
              + cached*prices["cached_input_nanousd_per_token"]
              + short*prices["short_cache_write_nanousd_per_token"]
              + long*prices["long_cache_write_nanousd_per_token"]
              + out*prices["output_nanousd_per_token"])
    return dict(input_tokens=inp, ordinary_input_tokens=ordinary, cached_input_tokens=cached,
        short_cache_write_tokens=short, long_cache_write_tokens=long, output_tokens=out,
        reasoning_tokens=reason, total_tokens=inp+out), amount


def capture(folder, public_path, root=ROOT):
    """Authenticate this single stopped attempt without opening a dispatch adapter."""
    folder, root = Path(folder), Path(root)
    manifest, prices, public, binding = references(public_path, root)
    require(all(digest((root/p).read_bytes()) == h
                for p, h in manifest["implementation_sha256"].items()), "registered_source")
    from matched_lab import matched_transport as frozen
    from scripts import run_feedback_comparison as original
    launch, access = read(folder/"launch.json"), read(folder/"model-access.json")
    require(launch["manifest_sha256"] == binding["manifest_sha256"] and launch["mode"] == "live"
            and access["matched_manifest_sha256"] == binding["manifest_sha256"]
            and access["status"] == "passed" and access["method"] == "GET"
            and access["request_attempts"] == 1 and access["model_calls"] == 0
            and access["http_status"] == 200 and access["model"] == manifest["model"], "access")
    sessions = sorted((folder/"sessions").glob("[0-9][0-9][0-9].json"))
    operations = list((folder/"provider-dispatch/operations").iterdir())
    require([p.name for p in sessions] == ["000.json"] and len(operations) == 1, "single_attempt")
    session, op = read(sessions[0]), operations[0]
    require(digest(canonical([session])) == public["records_sha256"], "public_session_commitment")
    require(session["arm"] == "direct" and session["status"] == "unknown"
            and session["stop_dispatch"] is True and session["final_action"] is None
            and session["final_edit"] is None, "stopped_session")
    turns = session["turns"]
    require(len(turns) == 3 and turns[0]["status"] == "unknown"
            and all(t["status"] == "not_run" and t["request"] is None for t in turns[1:]), "turns")
    require(session["stage_delivery"]["status"] == "not_reached"
            and session["execution_delivery"]["status"] == "not_reached", "no_treatment")
    request = read(op/"request.json")
    request_hash = digest((op/"request.json").read_bytes())
    require(request == turns[0]["request"] and request_hash == turns[0]["request_sha256"]
            and request_hash == read(op/"intent.json")["request_sha256"], "request_join")
    require(request["model"] == manifest["model"] and request["max_output_tokens"] == 256
            and request["service_tier"] == "default" and request["tools"] == [], "request_scope")
    raw = (op/"response.bin").read_bytes()
    transport = read(op/"transport.json")
    require(0 < len(raw) <= 131072 and base64.b64decode(transport["raw"], validate=True) == raw
            and transport["status"] == 200 and transport["fault"] is None
            and isinstance(transport["request_id"], str), "response_transport")
    response = json.loads(raw, object_pairs_hook=unique)
    require(response["status"] == "completed" and response["model"] == manifest["model"]
            and isinstance(response["id"], str), "response_identity")
    frozen.semantic_valid(response, request)
    key = next(iter(request["text"]["format"]["schema"]["properties"]))
    require(key == "stage" and request["text"]["format"]["schema"]["properties"]["stage"]["enum"] == ["NOOP"], "first_turn_class")
    try:
        original.priced_response(raw, 200, manifest["model"])
    except ValueError as error:
        require(str(error) == "launch/unpriced_cache_write", "stop_cause")
    else:
        raise ValueError("stopped_receipt/expected_frozen_rejection")
    # Validate all other priced-envelope restrictions with writes removed only
    # from a private in-memory copy. This never changes retained bytes.
    cleaned = json.loads(raw, object_pairs_hook=unique)
    cleaned["usage"]["input_tokens_details"] = {"cached_tokens": response["usage"]["input_tokens_details"]["cached_tokens"]}
    original.priced_response(canonical(cleaned), 200, manifest["model"])
    usage, amount = price_usage(response["usage"], prices)
    count, ct = read(op/"count.json"), read(op/"count-transport.json")
    require(count["object"] == "response.input_tokens" and count["input_tokens"] == usage["input_tokens"]
            and ct["status"] == 200 and ct["fault"] is None, "count_join")
    require(json.loads(base64.b64decode(ct["raw"], validate=True), object_pairs_hook=unique) == count,
            "count_transport")
    unknown = read(op/"unknown.json")
    require(unknown["status"] == "unknown" and unknown["raw_response_sha256"] == digest(raw)
            and unknown["request_sha256"] == request_hash and unknown["usage"] is None,
            "unknown_join")
    dbpath = folder/"provider-dispatch/reservations.sqlite"
    require(dbpath.is_file() and not dbpath.is_symlink(), "ledger_file")
    connection = sqlite3.connect(dbpath.as_uri()+"?mode=ro", uri=True)
    try:
        rows = list(connection.execute("SELECT id,model,reserved,counted_input,settled,status FROM calls"))
        ops = list(connection.execute("SELECT id,sequence,request_sha,state FROM operations"))
    finally:
        connection.close()
    require(len(rows) == len(ops) == 1 and rows[0][0] == ops[0][0] == turns[0]["operation_id"]
            and rows[0][1] == manifest["model"] and rows[0][3] == usage["input_tokens"]
            and rows[0][4] is None and rows[0][5] == "reserved"
            and ops[0][1:] == (0, request_hash, "unknown"), "ledger_join")
    held = rows[0][2]
    require(held == usage["input_tokens"]*prices["reservation_input_nanousd_per_token"]
            + 256*prices["output_nanousd_per_token"] and amount <= held
            and unknown["reserved_nanousd"] == held and unknown["settled_nanousd"] is None,
            "reservation")
    report = dict(schema_version=1, study_id=STUDY, report_kind="stopped_receipt_supplement",
        binding=binding, model=manifest["model"], stop_cause="unpriced_cache_write",
        counts=dict(metadata_requests=1, input_count_requests=1, generation_requests=1,
                    final_answers=0, scored_final_answers=0, treatment_deliveries=0),
        usage=usage, observed_latency_seconds=dict(input_count=ct["latency_seconds"],
            generation=transport["latency_seconds"], session=session["elapsed_seconds"]),
        evidence=dict(raw_response_sha256=digest(raw), request_sha256=request_hash,
            response_bytes=len(raw), provider_request_id_sha256=digest(transport["request_id"].encode()),
            provider_response_id_sha256=digest(response["id"].encode()),
            original_ledger="read_only_and_unchanged", frozen_gate_reproduced=True,
            first_response="valid_completed_stage_choice", later_turns="not_dispatched"),
        cost=dict(original_settled_nanousd=0, original_held_nanousd=held,
            independently_priced_recorded_usage_nanousd=amount, invoice_usd=None,
            interpretation="Supplemental list-price calculation; original reservation remains held.",
            no_additional_exposure_added=True),
        conclusion="No final answers or treatment comparisons were observed.")
    verify_public(report, public_path, root)
    return report


def verify_public(report, public_path, root=ROOT):
    """Check public commitments and arithmetic; private authentication is separate."""
    manifest, prices, public, binding = references(public_path, Path(root))
    require(report["binding"] == binding and report["study_id"] == STUDY
            and report["schema_version"] == 1 and report["report_kind"] == "stopped_receipt_supplement"
            and report["stop_cause"] == "unpriced_cache_write"
            and report["model"] == manifest["model"], "supplement_identity")
    require(report["counts"] == dict(metadata_requests=1,input_count_requests=1,generation_requests=1,
            final_answers=0,scored_final_answers=0,treatment_deliveries=0), "counts")
    u = report["usage"]
    input_detail = dict(cached_tokens=u["cached_input_tokens"],
        cache_write_tokens=u["short_cache_write_tokens"]+u["long_cache_write_tokens"],
        cache_write_tokens_details=dict(ttl_30m_tokens=u["short_cache_write_tokens"],ttl_12h_tokens=u["long_cache_write_tokens"]))
    normalized, amount = price_usage(dict(input_tokens=u["input_tokens"],output_tokens=u["output_tokens"],
        total_tokens=u["total_tokens"],input_tokens_details=input_detail,
        output_tokens_details=dict(reasoning_tokens=u["reasoning_tokens"])), prices)
    require(normalized == u and u["short_cache_write_tokens"]+u["long_cache_write_tokens"] > 0, "usage_arithmetic")
    c = report["cost"]
    reserve = u["input_tokens"]*prices["reservation_input_nanousd_per_token"]+256*prices["output_nanousd_per_token"]
    require(c["independently_priced_recorded_usage_nanousd"] == amount <= reserve
            and c["original_held_nanousd"] == reserve and c["original_settled_nanousd"] == 0
            and c["invoice_usd"] is None and c["no_additional_exposure_added"] is True,
            "cost_arithmetic")
    require(public["exposure"]["held_nanousd"] == reserve and public["exposure"]["settled_nanousd"] == 0,
            "original_public_exposure")
    require(set(report["observed_latency_seconds"]) == {"input_count", "generation", "session"}
            and all(type(v) in (int,float) and isfinite(v) and 0 <= v <= 90
                for v in report["observed_latency_seconds"].values()), "latency")
    require(report["evidence"]["frozen_gate_reproduced"] is True
            and report["evidence"]["original_ledger"] == "read_only_and_unchanged"
            and report["evidence"]["first_response"] == "valid_completed_stage_choice"
            and report["evidence"]["later_turns"] == "not_dispatched", "evidence_scope")
    for key in ("raw_response_sha256","request_sha256","provider_request_id_sha256","provider_response_id_sha256"):
        value = report["evidence"][key]
        require(isinstance(value,str) and len(value)==64 and len(bytes.fromhex(value))==32,"evidence_digest")
    return dict(status="passed", scope="Public commitments and supplemental usage arithmetic; private readback required for authentication.",
                supplement_sha256=digest(canonical(report)), provider_requests=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    first = commands.add_parser("capture")
    first.add_argument("--out", type=Path, required=True)
    for name in ("check-private", "verify-public"):
        commands.add_parser(name).add_argument("supplement", type=Path)
    for command in commands.choices.values():
        command.add_argument("--public", type=Path, required=True)
        command.add_argument("--private", type=Path, default=PRIVATE)
    args = parser.parse_args()
    if args.command == "capture":
        require(not args.out.resolve().is_relative_to(args.private.resolve()), "output_in_evidence")
        result = capture(args.private, args.public)
        with args.out.open("xb") as stream:
            stream.write(canonical(result))
        result = dict(status="passed", supplement_sha256=digest(canonical(result)), provider_requests=0)
    elif args.command == "check-private":
        old = read(args.supplement)
        require(capture(args.private, args.public) == old, "private_readback_difference")
        result = dict(status="passed", scope="Private retained receipts and frozen source", provider_requests=0)
    else:
        result = verify_public(read(args.supplement), args.public)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, OSError, TypeError) as error:
        raise SystemExit("Stopped: "+str(error)) from None
