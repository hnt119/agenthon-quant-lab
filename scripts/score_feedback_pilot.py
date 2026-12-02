"""Read-only independent scoring of the fixed 120-slot financial feedback pilot.

Only aggregate metrics and source hashes are returned. Private inputs, replies,
reference values, case IDs and their family membership never enter the report.
Mock captures are labelled as fixture qualification throughout.
"""
import argparse
import base64
import re
import sqlite3
from urllib.parse import quote
from collections import Counter
from hashlib import sha256
import importlib.util
import json
from math import isfinite
from pathlib import Path
import random

_SPEC = importlib.util.spec_from_file_location("feedback_reference_checker", Path(__file__).with_name("verify_feedback_references.py"))
_REFERENCE = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_REFERENCE)
canonical = _REFERENCE.canonical

CONDITIONS = ("masked", "verifier")
STATUSES = frozenset(("complete", "invalid_response", "unknown", "not_run"))


def require(ok, code):
    if not ok:
        raise ValueError("feedback_scoring/" + code)


def integer(value, code):
    require(type(value) is int and value >= 0, code)
    return value


def assignment(cases):
    slots = []
    for rep in range(3):
        for i, case in enumerate(cases):
            arms = CONDITIONS if (rep+i) % 2 == 0 else tuple(reversed(CONDITIONS))
            for condition in arms:
                request_id = sha256(canonical([case["id"], rep, condition])).hexdigest()[:24]
                slots.append(dict(index=len(slots), request_id=request_id, case_id=case["id"],
                                  repetition=rep, condition=condition))
    return slots


def exact_decision(case, decision):
    if not isinstance(decision, dict) or set(decision) != {"operation", "rule", "classification", "abstain"}:
        return False
    if decision["operation"] != case["program"]["operation"] or type(decision["abstain"]) is not bool:
        return False
    if decision["classification"] not in ("clean", "defective", "unresolved"):
        return False
    try:
        _REFERENCE.declared_output({key:decision[key] for key in ("operation", "rule")}, case["inputs"])
    except (ValueError, KeyError, ArithmeticError, TypeError):
        return False
    return True


def grade(case, reference, record):
    status = record["status"]
    require(status in STATUSES, "unknown_status")
    valid = status == "complete" and exact_decision(case, record.get("decision"))
    require(status != "complete" or valid, "complete_invalid_decision")
    require(valid or record.get("decision") is None, "nonfinal_decision_substitution")
    initial = case["classification"] == "clean"
    result = dict(status=status, complete=valid, initial_correct=initial, final_correct=False,
                  exact_program=False, changed=False, repair=False, regression=False,
                  abstention=False, classification_correct=False, false_alarm=False,
                  changed_incorrect=False, unnecessary_change=False,
                  missing=status in ("unknown", "not_run"))
    if not valid:
        return result
    answer = record["decision"]
    effective = case["program"] if answer["abstain"] else {key:answer[key] for key in ("operation", "rule")}
    output = _REFERENCE.declared_output(effective, case["inputs"])
    expected = _REFERENCE.reference(case["program"]["operation"], case["inputs"])
    require(_REFERENCE.same_result(reference["expected_output"], expected), "reference_corruption")
    correct = _REFERENCE.same_result(output, expected)
    changed = effective != case["program"]
    result.update(final_correct=correct, exact_program=effective == reference["expected_program"],
                  changed=changed, repair=not initial and correct,
                  regression=initial and changed and not correct,
                  abstention=answer["abstain"], classification_correct=answer["classification"] == case["classification"],
                  false_alarm=initial and answer["classification"] == "defective",
                  changed_incorrect=changed and not correct, unnecessary_change=initial and changed)
    return result


def resource_record(record, prices, *, mode):
    actual = integer(record["model_calls"], "model_calls")
    if mode == "scripted_mock":
        require(actual == 0, "mock_claims_real_model_call")
        calls = integer(record["simulated_model_calls"], "simulated_model_calls")
    else:
        require(record.get("simulated_model_calls", 0) == 0, "live_claims_simulation")
        calls = actual
    require(calls in (0, 1) and (record["status"] != "complete" or calls == 1), "model_calls")
    reserved = integer(record["reserved_nanousd"], "reservation")
    counted = record["counted_input"]
    if reserved:
        require(type(counted) is int and 0 <= counted <= 10000 and
                reserved == counted*prices["reservation_input_nanousd_per_token"] + 512*prices["output_nanousd_per_token"],
                "reservation_amount")
    settled = record["settled_nanousd"]
    if settled is not None:
        require(integer(settled, "settled_cost") <= reserved, "settlement_exceeds_reservation")
    usage = record["usage"]
    if usage is not None:
        require(isinstance(usage, dict) and set(usage) == {"input_tokens", "output_tokens", "cached_input_tokens"}, "usage_schema")
        i, o, c = (integer(usage[k], "usage_value") for k in ("input_tokens", "output_tokens", "cached_input_tokens"))
        require(c <= i and i <= 10000 and o <= 512, "usage_limits")
        require(record["counted_input"] == i, "counted_input_differs")
        cost = (i-c)*prices["ordinary_input_nanousd_per_token"] + c*prices["cached_input_nanousd_per_token"]
        cost += o*prices["output_nanousd_per_token"]
        require(settled is None or settled == cost, "settled_cost_differs")
    else:
        require(settled is None, "cost_without_usage")
    latency = record["latency_seconds"]
    require(latency is None or (type(latency) in (int,float) and isfinite(latency) and latency >= 0), "latency")
    if record["status"] == "not_run":
        require(calls == 0 and reserved == 0 and settled is None and usage is None and latency is None,
                "unrun_has_dispatch_resources")
    return dict(model_calls=calls, count_requests=integer(record.get("count_requests",0),"count_requests"), settled_nanousd=settled, held_nanousd=reserved if settled is None else 0,
                usage=usage, latency_seconds=latency)


def percentile(values, p):
    ordered = sorted(values)
    position = (len(ordered)-1)*p
    low = int(position)
    high = min(low+1, len(ordered)-1)
    return ordered[low] + (position-low)*(ordered[high]-ordered[low])


def analyze(cases, references, records, manifest, *, mode):
    require(mode in ("live", "scripted_mock"), "mode")
    require(len(cases) == 20 and len(records) == 120, "assigned_size")
    analysis = manifest["analysis"]
    require(manifest["repetitions"] == 3 and analysis["draws"] == 10000 and analysis["seed"] == 602001 and
            analysis["resampled_clusters"] == 10 and analysis["rng"] == "Python standard library random.Random", "analysis_contract")
    expected = assignment(cases)
    by_key = {}
    case_by_id = {case["id"]: case for case in cases}
    for row in records:
        key = (row["case_id"], row["repetition"], row["condition"])
        require(key not in by_key, "duplicate_slot")
        by_key[key] = row
    require(set(by_key) == {(s["case_id"],s["repetition"],s["condition"]) for s in expected}, "slot_roster")
    scores, resources = {}, {}
    for slot in expected:
        key = (slot["case_id"], slot["repetition"], slot["condition"])
        row = by_key[key]
        require(row["request_id"] == slot["request_id"] and row["index"] == slot["index"], "slot_identity")
        case = case_by_id[row["case_id"]]
        scores[key] = grade(case, references[case["id"]], row)
        resources[key] = resource_record(row, manifest["prices"],mode=mode)
    family_cases = {}
    for case in cases:
        family_cases.setdefault(case["family"], []).append(case)
    require(len(family_cases) == 10 and all(len(group)==2 and
            sorted(c["classification"] for c in group)==["clean","defective"] for group in family_cases.values()), "family_roster")
    arms = {}
    for condition in CONDITIONS:
        rows = [v for k,v in scores.items() if k[2] == condition]
        bills = [v for k,v in resources.items() if k[2] == condition]
        observed_cost = sum(r["settled_nanousd"] or 0 for r in bills)
        held = sum(r["held_nanousd"] for r in bills)
        correct = sum(r["final_correct"] for r in rows)
        arm = {name:sum(row[name] for row in rows) for name in (
            "complete","final_correct","exact_program","changed","repair","regression","abstention",
            "classification_correct","false_alarm","changed_incorrect","unnecessary_change","missing")}
        arm.update(assigned=60, initial_defects=30, initial_controls=30,
                   status_counts=dict(Counter(r["status"] for r in rows)),
                   clean_correct=sum(r["initial_correct"] and r["final_correct"] for r in rows),
                   model_calls=sum(r["model_calls"] for r in bills),
                   count_requests=sum(r["count_requests"] for r in bills),
                   known_input_tokens=sum(r["usage"]["input_tokens"] for r in bills if r["usage"] is not None),
                   known_output_tokens=sum(r["usage"]["output_tokens"] for r in bills if r["usage"] is not None),
                   known_cached_input_tokens=sum(r["usage"]["cached_input_tokens"] for r in bills if r["usage"] is not None),
                   unknown_usage_slots=sum(r["usage"] is None and r["model_calls"]>0 for r in bills),
                   unknown_latency_slots=sum(r["latency_seconds"] is None and r["model_calls"]>0 for r in bills),
                   known_latency_seconds=sum(r["latency_seconds"] or 0 for r in bills),
                   settled_list_nanousd=observed_cost, held_nanousd=held, provider_invoice_usd=None,
                   verified_correct_per_settled_list_dollar=(correct*1e9/observed_cost)
                   if mode=="live" and held==0 and observed_cost>0 else None)
        if mode == "scripted_mock":
            arm["synthetic_resource_metrics"] = {key:arm[key] for key in (
                "model_calls","count_requests","known_input_tokens","known_output_tokens","known_cached_input_tokens",
                "unknown_usage_slots","unknown_latency_slots","known_latency_seconds","settled_list_nanousd","held_nanousd")}
            for key in arm["synthetic_resource_metrics"]:
                arm[key] = 0
            arm["resource_scope"] = "No provider call. Synthetic receipts and arithmetic are reported separately."
        else:
            arm["resource_scope"] = "Recorded generation attempts, token-count requests and reconciled list charges; invoice remains unavailable."
        arm["rates"] = dict(final_correct=dict(numerator=arm["final_correct"],denominator=60),
                            exact_repair_on_defects=dict(numerator=arm["repair"],denominator=30),
                            damage_on_clean=dict(numerator=arm["regression"],denominator=30),
                            clean_verified_correct=dict(numerator=arm["clean_correct"],denominator=30),
                            classification_correct=dict(numerator=arm["classification_correct"],denominator=60))
        arms[condition] = arm
    # Preserve the family cluster, its clean/defect pair and all three draws.
    family_primary, family_whole, family_damage, family_bounds, family_results = [], [], [], [], []
    discordances = Counter()
    complete_defect_pairs = 0
    for family in sorted(family_cases):
        cluster = family_cases[family]
        primary = whole = damage = lower = upper = 0.
        for case in cluster:
            defect = case["classification"] == "defective"
            for rep in range(3):
                b = scores[(case["id"],rep,"masked")]
                c = scores[(case["id"],rep,"verifier")]
                difference = int(c["final_correct"])-int(b["final_correct"])
                whole += difference/6
                if defect:
                    primary += difference/3
                    complete_defect_pairs += b["complete"] and c["complete"]
                    pair = "both_correct" if b["final_correct"] and c["final_correct"] else (
                        "masked_only" if b["final_correct"] else "verifier_only" if c["final_correct"] else "both_incorrect")
                    discordances[pair] += 1
                    lower += ((0 if c["missing"] else int(c["final_correct"]))-
                              (1 if b["missing"] else int(b["final_correct"])))/3
                    upper += ((1 if c["missing"] else int(c["final_correct"]))-
                              (0 if b["missing"] else int(b["final_correct"])))/3
                else:
                    damage += (int(c["regression"])-int(b["regression"]))/3
        family_primary.append(primary)
        family_whole.append(whole)
        family_damage.append(damage)
        family_bounds.append((lower,upper))
        family_results.append(dict(family=family,assigned_cases=2,repetitions=3,
                                   defect_repair_difference_pp=100*primary,
                                   whole_task_difference_pp=100*whole,
                                   clean_damage_difference_pp=100*damage,
                                   missing_outcome_bounds_pp=[100*lower,100*upper]))
    rng = random.Random(analysis["seed"])
    draws = []
    for _ in range(analysis["draws"]):
        sample = [rng.randrange(10) for _ in range(10)]
        draws.append(sum(family_primary[i] for i in sample)/10)
    return dict(schema_version=1,study_id=manifest["study_id"],mode=mode,
                inference="Fixture qualification only; no model efficacy or provider spend observed." if mode=="scripted_mock" else
                          "Restricted typed-rule comparison on fixed known financial mechanisms; family bootstrap is descriptive.",
                assigned_slots=120, assigned_cases=20, families=10, repetitions=3,
                conditions=arms,family_results=family_results,
                primary=dict(estimand="verifier minus masked exact numerical repair rate on initially defective cases",
                             difference_pp=100*sum(family_primary)/10,
                             conditional_family_interval_pp=[100*percentile(draws,.025),100*percentile(draws,.975)],
                             assigned_pairs=30,complete_pairs=complete_defect_pairs,discordances=dict(discordances),
                             missing_outcome_bounds_pp=[100*sum(v[0] for v in family_bounds)/10,
                                                        100*sum(v[1] for v in family_bounds)/10]),
                secondary_paired=dict(whole_task_difference_pp=100*sum(family_whole)/10,
                                      clean_damage_difference_pp=100*sum(family_damage)/10),
                uncertainty=dict(rng=analysis["rng"],seed=analysis["seed"],draws=analysis["draws"],
                                 family_clusters=10,scope="Resample families retaining both types and all repetitions; ten designed families limit inference."),
                actual_paid_usd=0 if mode=="scripted_mock" else None,
                human_adjudication="not_performed")


def read_json(path):
    return _REFERENCE.read_json(Path(path))


def response_decision(raw, record, case, manifest, *, mode="live", legacy_mock=False):
    """Read the recorded API envelope without using the production parser."""
    require(len(raw) <= manifest["max_response_bytes"], "response_size")
    require(record["response_sha256"] == sha256(raw).hexdigest(), "response_commitment")
    try:
        envelope = json.loads(raw, object_pairs_hook=_REFERENCE.unique_pairs)
    except (ValueError, UnicodeError):
        require(record["status"] != "complete" and record["usage"] is None, "malformed_response_claim")
        return
    require(isinstance(envelope,dict), "response_object")
    if record["response_id"] is not None:
        require(envelope.get("id") == record["response_id"], "response_identity")
    if record["usage"] is not None:
        if not legacy_mock:
            require(record.get("billing_tier") == "default", "record_billing_tier")
            require(envelope.get("service_tier") == "default" and envelope.get("tools",[]) == [], "unpriced_billing_provenance")
            hosted = envelope.get("tool_usage",{})
            require(isinstance(hosted,dict) and set(hosted) <= {"image_gen","web_search"}, "unknown_hosted_billing")
            def zero(value,depth=0):
                if isinstance(value,dict):
                    return depth<5 and len(value)<=16 and all(zero(v,depth+1) for v in value.values())
                return type(value) is int and value==0
            require(all(isinstance(v,dict) and zero(v) for v in hosted.values()), "nonzero_hosted_billing")
        require(envelope.get("model") == manifest["model"]["id"], "response_model")
        usage = envelope.get("usage")
        require(isinstance(usage,dict), "response_usage")
        i,o,t = (usage.get(k) for k in ("input_tokens","output_tokens","total_tokens"))
        require(all(type(v) is int and v>=0 for v in (i,o,t)) and t==i+o, "response_token_totals")
        details, outputs = usage.get("input_tokens_details"), usage.get("output_tokens_details")
        require(isinstance(details,dict) and isinstance(outputs,dict) and "cached_tokens" in details and
                set(details)<={"cached_tokens","cache_write_tokens","cache_write_tokens_details"} and
                set(outputs)=={"reasoning_tokens"}, "response_token_details")
        writes=details.get("cache_write_tokens_details",{})
        require(isinstance(writes,dict) and set(writes)<={"ttl_30m_tokens","ttl_12h_tokens"} and
                all(type(v) is int and v==0 for v in [details.get("cache_write_tokens",0),*writes.values()]), "unpriced_cache_writes")
        c,r = details["cached_tokens"],outputs["reasoning_tokens"]
        require(type(c) is int and type(r) is int and 0<=c<=i and 0<=r<=o, "response_cache_or_reasoning")
        require(record["usage"]==dict(input_tokens=i,output_tokens=o,cached_input_tokens=c), "record_usage_substitution")
    if record["status"] == "complete":
        require(envelope.get("status")=="completed" and envelope.get("model")==manifest["model"]["id"], "incomplete_response_claim")
        output = envelope.get("output")
        require(isinstance(output,list) and 1<=len(output)<=8 and all(isinstance(x,dict) and
                x.get("type") in ("message","reasoning") for x in output), "response_output")
        messages = [x for x in output if x["type"]=="message"]
        require(len(messages)==1 and messages[0].get("role")=="assistant" and
                messages[0].get("status")=="completed", "response_message")
        content = messages[0].get("content")
        require(isinstance(content,list) and len(content)==1 and content[0].get("type")=="output_text", "response_content")
        decision = json.loads(content[0]["text"],object_pairs_hook=_REFERENCE.unique_pairs)
        require(exact_decision(case,decision) and decision==record["decision"], "record_decision_substitution")


def check_request(path, slot, case, manifest, gateway):
    path=Path(path)
    require(path.is_file() and not path.is_symlink() and path.stat().st_size<=manifest["max_request_bytes"], "request_file")
    raw = path.read_bytes()
    require(len(raw)<=manifest["max_request_bytes"] and slot["request_sha256"]==sha256(raw).hexdigest(), "request_commitment")
    request = read_json(path)
    actual = _REFERENCE.declared_output(case["program"],case["inputs"])
    expected = _REFERENCE.reference(case["program"]["operation"],case["inputs"])
    feedback = [dict(name=k,status="mask" if slot["condition"]=="masked" else
                     "pass" if actual[k]==expected[k] else "fail") for k in sorted(actual)]
    view = dict(contract=gateway.CONTRACTS[case["program"]["operation"]], inputs=case["inputs"],
                provisional_program=case["program"], observed_output=actual, feedback=feedback)
    require(request["instructions"]==(Path(gateway.__file__).with_name("prompt.txt")).read_text(), "request_prompt")
    require(request["input"]==[dict(role="user",content=[dict(type="input_text",text=canonical(view).decode().rstrip())])],
            "model_input_substitution")
    require(request["model"]==manifest["model"]["id"] and request["max_output_tokens"]==manifest["max_output_tokens"], "request_model_or_limit")
    for key,value in manifest["parameters"].items():
        require(request.get(key)==value, "request_parameter")
    operation = case["program"]["operation"]
    schema = dict(type="object",properties=dict(operation=dict(type="string",enum=[operation]),
                  rule=dict(type="string",enum=sorted(gateway.RULES[operation])),
                  classification=dict(type="string",enum=["clean","defective","unresolved"]),
                  abstain=dict(type="boolean")), required=["operation","rule","classification","abstain"],additionalProperties=False)
    require(request["text"]==dict(format=dict(type="json_schema",name="financial_revision",strict=True,schema=schema)), "request_schema")
    require(set(request)=={"instructions","input","model","max_output_tokens","text"}|set(manifest["parameters"]), "request_fields")


def load_private(private_dir, manifest_path):
    private_dir = Path(private_dir)
    gateway_path = Path(manifest_path).with_name("gateway.py")
    receipt = _REFERENCE.audit_files(private_dir,manifest_path,gateway_path)
    cases = read_json(private_dir/"cases.json")["cases"]
    refs = {r["id"]:r for r in read_json(private_dir/"references.json")["references"]}
    spec=importlib.util.spec_from_file_location("scoring_public_gateway",gateway_path)
    gateway=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gateway)
    return cases,refs,receipt,gateway


def load_mock_capture(capture_dir, cases, manifest, gateway):
    """Compatibility for the author's explicitly labelled offline response fixtures."""
    root = Path(capture_dir)
    source = read_json(root/"mock-records.json")
    require(isinstance(source,list) and len(source)==120 and all(r.get("source")=="scripted_mock" for r in source), "mock_capture")
    expected = {(s["case_id"],s["repetition"],s["condition"]):s for s in assignment(cases)}
    case_map={c["id"]:c for c in cases}
    records=[]
    for row in source:
        key=(row["case_id"],row["repetition"],row["condition"])
        require(key in expected,"mock_slot")
        slot=expected[key]
        record={**slot,"status":"complete","decision":row["decision"],"usage":row["usage"],
                "request_sha256":row["request_sha256"],"response_sha256":row["response_sha256"],
                "counted_input":row["usage"]["input_tokens"],"model_calls":0,"simulated_model_calls":1,"latency_seconds":None,
                "reserved_nanousd":600*250+512*500,"settled_nanousd":600*100+40*500,
                "response_id":None,"error":None}
        # Mock accounting values are verified, then reported as synthetic only.
        response_path=root/(slot["request_id"]+"-response.json")
        require(response_path.is_file() and not response_path.is_symlink() and
                response_path.stat().st_size<=manifest["max_response_bytes"], "response_file")
        raw=response_path.read_bytes()
        response_decision(raw,record,case_map[slot["case_id"]],manifest,mode="scripted_mock",legacy_mock=True)
        check_request(root.parent/"requests"/(slot["request_id"]+".json"),record,case_map[slot["case_id"]],manifest,gateway)
        records.append(record)
    return records


def score_files(private_dir, capture_dir, manifest_path):
    root=Path(capture_dir)
    require(root.is_dir() and not root.is_symlink() and root.stat().st_mode&0o077==0,"private_capture_directory")
    manifest_path=Path(manifest_path)
    manifest=read_json(manifest_path)
    require(manifest["max_requests"]==120 and manifest["max_input_tokens"]==10000 and
            manifest["max_output_tokens"]==512 and manifest["prices"]["ordinary_input_nanousd_per_token"]==100 and
            manifest["prices"]["cached_input_nanousd_per_token"]==10 and
            manifest["prices"]["output_nanousd_per_token"]==500 and
            manifest["prices"]["reservation_input_nanousd_per_token"]==250, "unsupported_frozen_cost_contract")
    cases,references,reference_receipt,gateway=load_private(private_dir,manifest_path)
    if (root/"mock-records.json").exists():
        records=load_mock_capture(root,cases,manifest,gateway)
        mode="scripted_mock"
        source_hash=sha256((root/"mock-records.json").read_bytes()).hexdigest()
    else:
        snapshot=read_json(root/"records.json")
        require(snapshot["manifest_sha256"]==sha256(manifest_path.read_bytes()).hexdigest(),"capture_manifest")
        records,mode=snapshot["records"],snapshot["mode"]
        campaign=read_json(root/"campaign.json")
        require(campaign["manifest_sha256"]==snapshot["manifest_sha256"] and len(campaign["slots"])==120 and
                campaign["mode"] == mode, "campaign_manifest")
        require(snapshot["ledger_kind"] == ("simulated" if mode=="scripted_mock" else "provider_list_price"), "ledger_provenance")
        if mode=="scripted_mock":
            require(snapshot["actual_paid_usd"]==0 and snapshot["actual_model_calls"]==0, "mock_actual_resources")
        slots={r["request_id"]:r for r in campaign["slots"]}
        require(len(slots)==120,"duplicate_campaign_slot")
        case_map={c["id"]:c for c in cases}
        identities={"response":{},"request":{}}
        identity_conflicts=0
        for row in records:
            require(row["request_id"] in slots,"unassigned_capture")
            slot=slots[row["request_id"]]
            for key in ("case_id","repetition","condition","index","request_sha256"):
                require(slot[key]==row[key],"slot_assignment_substitution")
            folder=root/(f'{row["index"]:03d}-'+row["request_id"])
            final=folder/"final.json"
            if final.exists():
                require(read_json(final)==row,"final_snapshot_substitution")
            else:
                require(row["status"] in ("unknown","not_run"),"missing_final")
            require(row.get("billing_tier") == ("default" if row["settled_nanousd"] is not None else None),
                    "record_billing_provenance")
            if row["counted_input"] is not None:
                count=read_json(folder/"count.json")
                require(count==dict(object="response.input_tokens",input_tokens=row["counted_input"]), "count_record_substitution")
            response=folder/"response.bin"
            if response.exists():
                require(response.is_file() and not response.is_symlink() and
                        response.stat().st_size<=manifest["max_response_bytes"], "response_file")
                raw=response.read_bytes()
                response_decision(raw,row,case_map[row["case_id"]],manifest,mode=mode)
                metadata=read_json(folder/"transport.json")
                require(set(metadata)=={"status","request_id","raw","fault","latency_seconds"}, "transport_schema")
                require(base64.b64decode(metadata["raw"],validate=True)==raw and
                        metadata["latency_seconds"]==row["latency_seconds"], "transport_substitution")
                require(row.get("provider_request_id")==metadata["request_id"], "transport_request_identity")
                if row["settled_nanousd"] is not None:
                    require(metadata["status"]==200, "non_success_settlement")
                try:
                    envelope=json.loads(raw,object_pairs_hook=_REFERENCE.unique_pairs)
                    response_id=envelope.get("id") if isinstance(envelope,dict) else None
                except (ValueError,UnicodeError):
                    response_id=None
                for kind,identifier,prefix in (("response",response_id,"resp_"),("request",metadata["request_id"],"req_")):
                    if identifier is None:
                        continue
                    if mode=="live" and not (isinstance(identifier,str) and re.fullmatch(prefix+r"[A-Za-z0-9_-]{1,120}",identifier)):
                        require(row["status"]=="unknown" and row["settled_nanousd"] is None, "invalid_identity_settled")
                        identity_conflicts+=1
                        continue
                    seen=identities[kind].get(identifier)
                    if seen is not None and seen!=row["request_id"]:
                        require(row["status"]=="unknown" and row["settled_nanousd"] is None, "duplicate_identity_settled")
                        identity_conflicts+=1
                    else:
                        identities[kind][identifier]=row["request_id"]
            else:
                require(row["response_sha256"] is None and row["status"]!="complete" and row["usage"] is None,"missing_response")
            check_request(root/"requests"/slot["filename"],slot,case_map[row["case_id"]],manifest,gateway)
        ledger=snapshot["ledger"]
        require(ledger["settled_nanousd"]==sum(r["settled_nanousd"] or 0 for r in records) and
                ledger["held_nanousd"]==sum(r["reserved_nanousd"] for r in records if r["settled_nanousd"] is None) and
                ledger["requests_reserved"]==sum(r["reserved_nanousd"]>0 for r in records),"capture_ledger")
        require(ledger["settled_nanousd"]+ledger["held_nanousd"] <= manifest["proposed_maximum_usd"]*1_000_000_000,
                "campaign_budget")
        db_path=root/"reservations.sqlite"
        require(db_path.is_file() and not db_path.is_symlink(), "missing_ledger")
        with sqlite3.connect("file:"+quote(db_path.resolve().as_posix())+"?mode=ro",uri=True) as db:
            ledger_rows={r[0]:r[1:] for r in db.execute("SELECT id,reserved,counted_input,settled FROM calls")}
        expected_rows={r["request_id"]:(r["reserved_nanousd"],r["counted_input"],r["settled_nanousd"])
                       for r in records if r["reserved_nanousd"]>0}
        require(ledger_rows==expected_rows, "persistent_ledger_substitution")
        source_hash=sha256((root/"records.json").read_bytes()).hexdigest()
    report=analyze(cases,references,records,manifest,mode=mode)
    report["identity_conflicts_with_held_reservations"]=identity_conflicts if not (root/"mock-records.json").exists() else 0
    report.update(manifest_sha256=sha256(manifest_path.read_bytes()).hexdigest(),capture_sha256=source_hash,
                  reference_qualification=reference_receipt["status"],
                  scorer_sha256=sha256(Path(__file__).read_bytes()).hexdigest())
    return report


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private-dir",required=True,type=Path)
    parser.add_argument("--capture-dir",required=True,type=Path)
    parser.add_argument("--manifest",type=Path,default=Path(__file__).resolve().parents[1]/"experiments/feedback-pilot-v1/manifest.json")
    args=parser.parse_args()
    try:
        report=score_files(args.private_dir,args.capture_dir,args.manifest)
    except (ValueError,KeyError,TypeError,OSError,ArithmeticError):
        raise SystemExit("Scoring qualification failed; no private details emitted")
    print(json.dumps(report,indent=2,sort_keys=True))
