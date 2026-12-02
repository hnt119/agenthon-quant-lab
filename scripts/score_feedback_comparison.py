"""Independently reconstruct the financial outcomes and costs of the two-model pilot.

Private tasks, reference answers, replies and case identifiers stay in the capture.
The public export contains aggregate and financial-family results only.
"""
import argparse
import base64
from collections import Counter
from copy import deepcopy
from datetime import datetime
from decimal import Decimal
from hashlib import sha256
import importlib.util
import json
from math import isfinite
from pathlib import Path
import random
import re
import sqlite3
from types import ModuleType
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
V1 = ROOT / "experiments/feedback-pilot-v1"
_SPEC = importlib.util.spec_from_file_location("comparison_independent_pilot_score", ROOT / "scripts/score_feedback_pilot.py")
score = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(score)
audit = score._REFERENCE
canonical = audit.canonical
MODELS = ("gpt-6-luna", "gpt-6.2-sol")
VERIFIED_RATES = {"gpt-6-luna": (100,10,500,250), "gpt-6.2-sol": (2000,100,10000,5000)}


def require(ok, code):
    if not ok:
        raise ValueError("comparison_scoring/" + code)


def snapshot(path, limit=2_000_000):
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), "record_file")
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    require(len(raw) <= limit, "record_size")
    return raw


def read(path, limit=2_000_000):
    return json.loads(snapshot(path, limit), object_pairs_hook=audit.unique_pairs)


def model_view(manifest, model):
    matches = [row for row in manifest["models"] if row["id"] == model]
    require(len(matches) == 1, "model_configuration")
    view = deepcopy(manifest)
    view.update(model={"id": model}, prices=matches[0]["prices"], max_requests=120)
    return view


def validate_manifest(manifest):
    require(manifest["study_id"] == "financial-feedback-comparison-v2", "study_identity")
    require(tuple(row["id"] for row in manifest["models"]) == MODELS, "two_models")
    require(manifest["repetitions"] == 3 and manifest["conditions"] == ["masked", "verifier"]
            and manifest["max_requests"] == 240 and manifest["per_model_requests"] == 120
            and manifest["max_input_tokens"] == 10000 and manifest["max_output_tokens"] == 512
            and manifest["max_response_bytes"] == 131072, "resource_contract")
    require(manifest["parameters"] == {"reasoning": {"effort": "low"}, "service_tier": "default",
            "store": False, "stream": False, "parallel_tool_calls": False, "tools": []}, "shared_parameters")
    for model in MODELS:
        prices = model_view(manifest, model)["prices"]
        for key in ("ordinary_input_nanousd_per_token", "cached_input_nanousd_per_token",
                    "output_nanousd_per_token", "reservation_input_nanousd_per_token"):
            require(type(prices[key]) is int and prices[key] >= 0, "price")
        require(tuple(prices[key] for key in ("ordinary_input_nanousd_per_token", "cached_input_nanousd_per_token",
                                             "output_nanousd_per_token", "reservation_input_nanousd_per_token"))
                == VERIFIED_RATES[model], "frozen_tariff")
        require(prices["reservation_input_nanousd_per_token"] >= prices["ordinary_input_nanousd_per_token"]
                and prices["ordinary_input_nanousd_per_token"] >= prices["cached_input_nanousd_per_token"], "reservation_price")


def load_private(private_dir, manifest):
    """Bind actual scored bytes to both versions' unchanged private commitments."""
    old_raw = snapshot(V1 / "manifest.json")
    require(sha256(old_raw).hexdigest() == manifest["previous_manifest_sha256"], "original_manifest")
    old = json.loads(old_raw, object_pairs_hook=audit.unique_pairs)
    for key in ("private_commitments", "prompt_sha256", "contracts_sha256"):
        require(manifest[key] == old[key], "frozen_material_changed")
    qualified = audit.audit_files(Path(private_dir), V1 / "manifest.json", V1 / "gateway.py")
    commitments = manifest["private_commitments"]
    case_raw, ref_raw, gateway_raw, prompt_raw = [snapshot(path) for path in (
        Path(private_dir) / "cases.json", Path(private_dir) / "references.json",
        V1 / "gateway.py", V1 / "prompt.txt")]
    for raw, expected in ((case_raw, commitments["cases_sha256"]),
                          (ref_raw, commitments["references_sha256"]),
                          (gateway_raw, manifest["contracts_sha256"]),
                          (prompt_raw, manifest["prompt_sha256"])):
        require(sha256(raw).hexdigest() == expected, "qualified_input_changed")
    cases = json.loads(case_raw, object_pairs_hook=audit.unique_pairs)["cases"]
    references = {row["id"]: row for row in json.loads(ref_raw, object_pairs_hook=audit.unique_pairs)["references"]}
    gateway = ModuleType("comparison_scoring_frozen_gateway")
    gateway.__file__ = str(V1 / "gateway.py")
    exec(compile(gateway_raw, str(V1 / "gateway.py"), "exec"), gateway.__dict__)
    return cases, references, qualified, gateway


def expected_inventory(cases):
    """Reconstruct the declared order independently of the request renderer."""
    result = []
    counts = dict.fromkeys(MODELS, 0)
    for repetition in range(3):
        for case_index, case in enumerate(cases):
            conditions = score.CONDITIONS if (repetition+case_index)%2 == 0 else score.CONDITIONS[::-1]
            for condition_index, condition in enumerate(conditions):
                models = MODELS if (repetition+case_index+condition_index)%2 == 0 else MODELS[::-1]
                for model in models:
                    identity = sha256(canonical([model,case["id"],repetition,condition])).hexdigest()[:24]
                    result.append(dict(index=len(result),model_index=counts[model],model=model,
                                       request_id=identity,case_id=case["id"],repetition=repetition,
                                       condition=condition,filename=identity+".json"))
                    counts[model] += 1
    return result


def normalize_model_records(cases, records, model):
    local = {(row["case_id"], row["repetition"], row["condition"]): row for row in score.assignment(cases)}
    chosen = [row for row in records if row["model"] == model]
    require(len(chosen) == 120, "per_model_assignments")
    normalized = []
    seen = set()
    for row in chosen:
        key = (row["case_id"], row["repetition"], row["condition"])
        require(key in local and key not in seen, "per_model_slot")
        seen.add(key)
        normalized.append({**row, "index": local[key]["index"], "request_id": local[key]["request_id"]})
    return normalized


def analyze(cases, references, records, manifest, *, mode):
    """Reuse independently derived financial scoring, preserving paired families."""
    validate_manifest(manifest)
    require(mode in ("live", "scripted_mock") and len(records) == 240, "evidence_mode_or_inventory")
    results = {}
    normalized = {}
    for model in MODELS:
        normalized[model] = normalize_model_records(cases, records, model)
        results[model] = score.analyze(cases, references, normalized[model], model_view(manifest, model), mode=mode)
    families = {row["family"] for row in cases}
    require(len(families) == 10, "family_count")
    second = []
    for family in sorted(families):
        one, two = [next(row for row in results[model]["family_results"] if row["family"] == family) for model in MODELS]
        second.append(dict(family=family, feedback_effect_difference_pp=two["defect_repair_difference_pp"]-one["defect_repair_difference_pp"]))
    rng = random.Random(manifest["analysis"]["seed"])
    contrasts = []
    for _ in range(manifest["analysis"]["draws"]):
        sample = [rng.randrange(10) for _ in range(10)]
        contrasts.append(sum(second[i]["feedback_effect_difference_pp"] for i in sample)/10)
    table = []
    for model in MODELS:
        for condition in score.CONDITIONS:
            arm = results[model]["conditions"][condition]
            latencies = [row["latency_seconds"] for row in normalized[model]
                         if row["condition"] == condition and row["latency_seconds"] is not None]
            table.append(dict(model=model, condition=condition, defective_assignments=30, correct_control_assignments=30,
                              successful_repairs=arm["repair"], correct_controls_preserved=arm["clean_correct"],
                              new_errors=arm["regression"], invalid_outcomes=arm["status_counts"].get("invalid_response", 0),
                              missing_outcomes=arm["missing"], known_list_cost_usd=arm["settled_list_nanousd"]/1e9,
                              unresolved_exposure_usd=arm["held_nanousd"]/1e9,
                              known_generation_latency_seconds=arm["known_latency_seconds"],
                              mean_known_generation_latency_seconds=sum(latencies)/len(latencies) if mode == "live" and latencies else None,
                              median_known_generation_latency_seconds=score.percentile(latencies, .5) if mode == "live" and latencies else None,
                              latency_observations=len(latencies) if mode == "live" else 0,
                              unknown_latency_slots=arm["unknown_latency_slots"], model_calls=arm["model_calls"],
                              count_requests=arm["count_requests"]))
    settled_nano = sum(arm["settled_list_nanousd"] for result in results.values() for arm in result["conditions"].values())
    held_nano = sum(arm["held_nanousd"] for result in results.values() for arm in result["conditions"].values())
    settled, held = settled_nano/1e9, held_nano/1e9
    return dict(schema_version=1, study_id=manifest["study_id"], mode=mode, models=results, comparison_table=table,
                actual_model_calls=sum(row["model_calls"] for row in table),
                settled_list_cost_usd=settled, unresolved_exposure_usd=held,
                unused_authorization_usd=(20_000_000_000-settled_nano-held_nano)/1e9,
                invoice_cost_usd=None if mode == "live" else 0,
                actual_paid_usd=None if mode == "live" else 0,
                assignments=dict(models=2, cases_per_model=20, defective_cases_per_model=10,
                                 correct_cases_per_model=10, repetitions=3, condition_defective_assignments=30,
                                 condition_correct_control_assignments=30, generation_slots=240),
                deterministic_reference=dict(exact_repairs=10,defective_cases=10,correct_preserved=10,correct_cases=10,
                                             repetitions=1,model_calls=0,scope="Separate single-pass deterministic reference."),
                secondary_model_comparison=dict(
                    estimand="gpt-6.2-sol minus gpt-6-luna within-model feedback effects on exact numerical repair",
                    difference_pp=sum(row["feedback_effect_difference_pp"] for row in second)/10,
                    conditional_family_interval_pp=[score.percentile(contrasts,.025),score.percentile(contrasts,.975)],
                    family_results=second,
                    scope="Exploratory comparison of ten designed financial families, retaining both controls and all repetitions."),
                interpretation="These binary-rule tasks test use of highly informative feedback. Equal low reasoning settings do not establish equal internal computation.",
                inference_scope="No provider efficacy or spend measured in mocked capture." if mode == "scripted_mock" else
                                "Exploratory repeated responses on twenty fixed programs from ten known financial mechanisms.",
                human_adjudication="not_performed")


def validate_row(root, row, slot, case, manifest, gateway, identities, mode):
    model_manifest = model_view(manifest, slot["model"])
    for key in ("case_id", "repetition", "condition", "index", "request_sha256", "model", "request_id"):
        require(row[key] == slot[key], "slot_substitution")
    folder = root / "slots" / (f'{slot["index"]:03d}-' + slot["request_id"])
    final = folder / "final.json"
    if final.exists():
        require(read(final) == row, "final_substitution")
    else:
        require(row["status"] in ("not_run", "unknown"), "missing_final")
    require(row.get("billing_tier") == ("default" if row["settled_nanousd"] is not None else None), "billing_tier")
    require(row.get("mode") == mode, "row_evidence_mode")
    require(row["count_requests"] == int((folder / "count-intent.json").exists()), "count_attempts")
    if (folder / "count-intent.json").exists():
        require(read(folder / "count-intent.json") == dict(request_sha256=slot["request_sha256"]), "count_intent")
    if row["counted_input"] is not None:
        require(read(folder / "count.json") == {"object": "response.input_tokens", "input_tokens": row["counted_input"]}, "count_substitution")
        meta = read(folder / "count-transport.json")
        raw_count = base64.b64decode(meta["raw"],validate=True)
        require(meta["status"] == 200 and meta["fault"] is None and len(raw_count) <= 8192
                and json.loads(raw_count,object_pairs_hook=audit.unique_pairs) == read(folder / "count.json"), "count_transport")
    intent = folder / "dispatch-intent.json"
    if intent.exists():
        require(read(intent) == dict(request_sha256=slot["request_sha256"],maximum_output_tokens=512), "dispatch_intent")
    require(not intent.exists() or row["reserved_nanousd"] > 0, "dispatch_without_reservation")
    response = folder / "response.bin"
    if response.exists():
        raw = snapshot(response, manifest["max_response_bytes"]+1)
        require(sha256(raw).hexdigest() == row["response_sha256"], "response_commitment")
        meta = read(folder / "transport.json")
        require(set(meta) == {"status", "request_id", "raw", "fault", "latency_seconds"}, "transport_fields")
        require(base64.b64decode(meta["raw"], validate=True) == raw and meta["latency_seconds"] == row["latency_seconds"]
                and meta["request_id"] == row.get("provider_request_id"), "transport_substitution")
        if len(raw) > manifest["max_response_bytes"]:
            require(row["status"] == "unknown" and row["usage"] is None and row["settled_nanousd"] is None
                    and meta["fault"] == "response_too_large", "oversize_settlement")
        else:
            score.response_decision(raw, row, case, model_manifest, mode=mode)
        if row["settled_nanousd"] is not None:
            require(meta["status"] == 200 and meta["fault"] is None, "failed_transport_settled")
        try:
            envelope = json.loads(raw, object_pairs_hook=audit.unique_pairs)
            response_id = envelope.get("id") if isinstance(envelope, dict) else None
        except (ValueError, UnicodeError):
            response_id = None
        for kind, identity, prefix in (("response", response_id, "resp_"), ("request", meta["request_id"], "req_")):
            if identity is None:
                continue
            valid = isinstance(identity, str) and re.fullmatch(prefix+r"[A-Za-z0-9_-]{1,120}", identity)
            prior = identities[kind].get(identity) if valid else None
            if not valid or prior is not None and prior != row["request_id"]:
                require(row["status"] == "unknown" and row["settled_nanousd"] is None, "identity_conflict_settled")
            else:
                identities[kind][identity] = row["request_id"]
    else:
        require(row["response_sha256"] is None and row["decision"] is None and row["usage"] is None
                and row["status"] != "complete", "response_missing")
    request_path = root / "requests" / slot["filename"]
    require(len(snapshot(request_path,manifest["max_request_bytes"])) == slot["request_bytes"], "request_byte_count")
    score.check_request(request_path, slot, case, model_manifest, gateway)


def score_files(private_dir, capture_dir, manifest_path):
    root, manifest_path = Path(capture_dir), Path(manifest_path)
    require(root.is_dir() and not root.is_symlink() and root.stat().st_mode & 0o077 == 0, "capture_permissions")
    raw_manifest = snapshot(manifest_path)
    manifest = json.loads(raw_manifest, object_pairs_hook=audit.unique_pairs)
    validate_manifest(manifest)
    cases, references, reference_receipt, gateway = load_private(private_dir, manifest)
    header, captured = read(root / "campaign.json"), read(root / "records.json")
    mh = sha256(raw_manifest).hexdigest()
    mode = header["mode"]
    require(header["manifest_sha256"] == captured["manifest_sha256"] == mh
            and captured["mode"] == mode, "campaign_manifest")
    require(snapshot(root / "gates/manifest.json") == raw_manifest, "captured_manifest")
    require(mode in ("live", "scripted_mock"), "capture_mode")
    require(captured["ledger_kind"] == ("provider_list_price" if mode == "live" else "simulated"), "ledger_provenance")
    for name,digest in header["gates"].items():
        require(name in ("manifest","authorization","qualification","references","prices","overlap")
                and sha256(snapshot(root / "gates" / (name+".json"))).hexdigest() == digest, "captured_gate")
    require(set(header["gates"]) == {"manifest","authorization","qualification","references","prices","overlap"}, "gate_inventory")
    authorization = read(root / "gates/authorization.json")
    require(authorization["manifest_sha256"] == mh and authorization["authorized_by"] == "hnt119"
            and authorization["project_id"] == header["project_id"]
            and authorization["accept_model_alias_limitation"] is True, "owner_authorization")
    require(Decimal(authorization["maximum_usd"])*1_000_000_000 == header["allocation_nanousd"], "authorized_cap")
    for key,name in (("qualification_sha256","qualification"),("reference_sha256","references"),("price_sha256","prices"),("overlap_sha256","overlap")):
        require(authorization[key] == header["gates"][name], "authorized_gate")
    overlap = read(root / "gates/overlap.json")
    require(overlap["status"] == "passed" and overlap["generation_dispatches"] == 0
            and overlap["settled_nanousd"] == overlap["held_nanousd"] == 0
            and overlap["previous_manifest_sha256"] == manifest["previous_manifest_sha256"], "prior_exposure")
    implementation = header["implementation"]
    required_sources = {"scripts/run_feedback_comparison.py", "scripts/prepare_feedback_comparison.py",
                        "scripts/run_feedback_pilot.py", "scripts/score_feedback_pilot.py",
                        "experiments/feedback-pilot-v1/pilot.py", "experiments/feedback-pilot-v1/gateway.py",
                        "experiments/feedback-pilot-v1/prompt.txt"}
    require(set(implementation["files"]) == required_sources, "implementation_inventory")
    for name,digest in implementation["files"].items():
        require(sha256(snapshot(ROOT / name)).hexdigest() == digest, "implementation_changed")
    require(sha256(canonical(implementation["files"])).hexdigest() == implementation["sha256"]
            and authorization["implementation_sha256"] == implementation["sha256"], "authorized_implementation")
    require(read(root / "gates/prices.json")["models"] == manifest["models"], "captured_prices")
    opened = datetime.fromisoformat(header["opened_utc"].replace("Z","+00:00"))
    deadline = datetime.fromisoformat(header["deadline_utc"].replace("Z","+00:00"))
    require(opened.utcoffset().total_seconds() == deadline.utcoffset().total_seconds() == 0
            and 0 < (deadline-opened).total_seconds() <= 3600, "campaign_deadline")
    require(len(header["slots"]) == len(captured["records"]) == 240, "complete_inventory")
    expected = expected_inventory(cases)
    require([{key:slot[key] for key in expected[0]} for slot in header["slots"]] == expected, "frozen_inventory")
    slots = {slot["request_id"]:slot for slot in header["slots"]}
    require(len(slots) == 240, "duplicate_slot")
    rows = captured["records"]
    require(len({row["request_id"] for row in rows}) == 240 and set(slots) == {row["request_id"] for row in rows}, "record_inventory")
    identities = {"response":{}, "request":{}}
    by_case = {case["id"]:case for case in cases}
    metadata_attempts = {}
    access_hashes = {}
    for model in MODELS:
        folder = root / "access" / model
        metadata_attempts[model] = int((folder / "intent.json").exists())
        if metadata_attempts[model]:
            require(read(folder / "intent.json") == dict(model=model), "access_intent")
        if (folder / "access.json").exists():
            value = read(folder / "access.json")
            require(value.get("id") == model and value.get("object") == "model"
                    and type(value.get("created")) is int and value["created"] > 0
                    and isinstance(value.get("owned_by"), str), "metadata_identity")
            meta = read(folder / "transport.json")
            raw = base64.b64decode(meta["raw"],validate=True)
            require(meta["status"] == 200 and meta["fault"] is None
                    and json.loads(raw,object_pairs_hook=audit.unique_pairs) == value
                    and len(raw) <= 8192, "metadata_transport")
            access_hashes[model] = sha256(snapshot(folder / "access.json")).hexdigest()
    if (root / "go.json").exists():
        go = read(root / "go.json")
        require(set(access_hashes) == set(MODELS) and go["access_sha256"] == access_hashes
                and go["manifest_sha256"] == mh and go["implementation"] == implementation
                and go["qualification_sha256"] == header["gates"]["qualification"]
                and go["price_sha256"] == header["gates"]["prices"] and go["generation_slots"] == 240
                and go["allocation_nanousd"] == header["allocation_nanousd"] and go["mode"] == mode
                and go["maximum_reservation_nanousd"] == manifest["maximum_reservation_nanousd"], "go_identity")
    else:
        require(not any(row["reserved_nanousd"] > 0 or row["count_requests"] for row in rows), "dispatch_without_go")
    for row in rows:
        validate_row(root,row,slots[row["request_id"]],by_case[row["case_id"]],manifest,gateway,identities,mode)
    settled = sum(row["settled_nanousd"] or 0 for row in rows)
    held = sum(row["reserved_nanousd"] for row in rows if row["settled_nanousd"] is None)
    reservations = sum(row["reserved_nanousd"] > 0 for row in rows)
    ledger = captured["ledger"]
    require((ledger["settled_nanousd"],ledger["held_nanousd"],ledger["requests_reserved"]) == (settled,held,reservations), "snapshot_ledger")
    require(type(header["allocation_nanousd"]) is int and header["allocation_nanousd"] == 20_000_000_000
            and settled+held <= header["allocation_nanousd"], "aggregate_cap")
    database = root / "reservations.sqlite"
    require(database.is_file() and not database.is_symlink(), "database_file")
    with sqlite3.connect("file:"+quote(database.resolve().as_posix())+"?mode=ro",uri=True) as db:
        ledger_rows = {row[0]:row[1:] for row in db.execute("SELECT id,model,reserved,counted_input,settled FROM calls")}
        meta = dict(db.execute("SELECT k,v FROM meta"))
        status_rows = dict(db.execute("SELECT id,status FROM calls"))
    require(meta.get("allocation") == str(header["allocation_nanousd"])
            and meta.get("manifest") == sha256(canonical(manifest)).hexdigest(), "database_identity")
    require(status_rows == {row["request_id"]:"reserved" if row["settled_nanousd"] is None else "settled"
                            for row in rows if row["reserved_nanousd"] > 0}, "database_status")
    expected_rows = {row["request_id"]:(row["model"],row["reserved_nanousd"],row["counted_input"],row["settled_nanousd"])
                     for row in rows if row["reserved_nanousd"] > 0}
    require(ledger_rows == expected_rows, "persistent_ledger_substitution")
    report = analyze(cases,references,rows,manifest,mode=mode)
    require(report["actual_model_calls"] == (sum(row["model_calls"] for row in rows) if mode == "live" else 0), "actual_calls")
    if mode == "scripted_mock":
        require(captured["actual_paid_usd"] == captured["actual_model_calls"] == 0, "mock_claims_spend")
    require(captured["outcome_counts"] == {status:sum(row["status"] == status for row in rows)
                                             for status in score.STATUSES}, "outcome_counts")
    report["metadata_lookup_attempts"] = metadata_attempts if mode == "live" else dict.fromkeys(MODELS,0)
    report["simulated_metadata_lookup_attempts"] = metadata_attempts if mode == "scripted_mock" else dict.fromkeys(MODELS,0)
    report.update(manifest_sha256=mh,capture_sha256=sha256(snapshot(root / "records.json")).hexdigest(),
                  reference_qualification=reference_receipt["status"],scorer_sha256=sha256(Path(__file__).read_bytes()).hexdigest())
    return report


def markdown(report):
    lines = ["# Can numerical feedback improve financial repairs?", "",
             "This exploratory comparison uses twenty fixed financial programs from ten families, with one correct and one defective program per family. Each condition has three responses per program. The thirty defective assignments and thirty controls per condition are repeated responses to ten underlying cases of each type.", "",
             "| Model | Condition | Repairs / 30 | Correct preserved / 30 | New errors / 30 | Invalid | Missing | List cost USD | Known latency s |",
             "|---|---|---:|---:|---:|---:|---:|---:|---:|"]
    for row in report["comparison_table"]:
        lines.append("| {model} | {condition} | {successful_repairs} | {correct_controls_preserved} | {new_errors} | {invalid_outcomes} | {missing_outcomes} | {known_list_cost_usd:.8f} | {known_generation_latency_seconds:.3f} |".format(**row))
    lines += ["", "Each starting program has two permitted rules. A separate deterministic reference followed the verdict, repaired ten of ten defects and preserved ten of ten correct originals. These counts come from one pass through the twenty programs. The model comparison measures use of highly informative feedback.", ""]
    if report["mode"] == "scripted_mock":
        lines += ["**Offline qualification.** All outcomes and timing in this record come from mocked responses. Actual model calls and spend are zero.", ""]
    else:
        for model in MODELS:
            primary = report["models"][model]["primary"]
            lo,hi = primary["conditional_family_interval_pp"]
            lines.append(f"For {model}, feedback changed the repair rate by {primary['difference_pp']:.2f} percentage points, with a conditional family bootstrap interval of {lo:.2f} to {hi:.2f} points. The ten designed families limit inference.")
        lines += ["", f"Settled list-price cost was US${report['settled_list_cost_usd']:.8f}; unresolved exposure was US${report['unresolved_exposure_usd']:.8f}; unused authorization was US${report['unused_authorization_usd']:.8f}. Invoice reconciliation is separate.", ""]
    lines += ["The primary comparisons are within each model. The difference between model feedback effects is exploratory. Equal reasoning-setting names do not imply equal internal computation. The financial tasks offer a binary repair choice; conclusions about broader debugging require tasks with competing causes and several plausible repairs.", "",
              "The complete public JSON contains per-family effects, paired conditional intervals, failure counts and resource summaries. Input commitments and scoring identities permit a steward with the private packet and original capture to regenerate the analysis. Private values and model replies are excluded from this projection.", ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private-dir",type=Path,required=True)
    parser.add_argument("--capture-dir",type=Path,required=True)
    parser.add_argument("--manifest",type=Path,default=ROOT / "experiments/feedback-comparison-v2/manifest.json")
    parser.add_argument("--out",type=Path,help="New public-safe output directory")
    args = parser.parse_args()
    try:
        report = score_files(args.private_dir,args.capture_dir,args.manifest)
        if args.out:
            args.out.mkdir(parents=False,exist_ok=False)
            (args.out / "public.json").write_bytes(canonical(report))
            (args.out / "README.md").write_text(markdown(report))
    except (ValueError,KeyError,TypeError,OSError,ArithmeticError):
        parser.exit(1,"Comparison scoring failed; no private details emitted\n")
    print(json.dumps(report,indent=2,sort_keys=True))


if __name__ == "__main__":
    main()
