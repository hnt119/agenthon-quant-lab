"""Case-level public regrading and family-paired analysis of the successor study."""
from collections import defaultdict
from copy import deepcopy
from math import isfinite
import random

from . import audit

ARMS = audit.ARMS


def require(ok,code):
    if not ok:raise ValueError("successor_analysis/"+code)


def _rate(a,b):
    return a/b if b else None


def _percentile(values,q):
    values=sorted(values)
    at=(len(values)-1)*q
    lo=int(at);hi=min(lo+1,len(values)-1)
    return values[lo]+(at-lo)*(values[hi]-values[lo])


def _paired(rows,left,right,draws,seed):
    by_family=defaultdict(dict)
    for row in rows:
        if row["defective"] and row["arm"] in (left,right):
            by_family[row["family"]].setdefault(row["arm"],[]).append(row["repair"])
    families=[]
    for _,arm in sorted(by_family.items()):
        require(left in arm and right in arm and len(arm[left])==len(arm[right]),"paired_families")
        families.append((sum(arm[left]),sum(arm[right]),len(arm[left])))
    n=sum(v[2] for v in families)
    require(n>0 and families,"paired_inventory")
    observed=(sum(v[0]-v[1] for v in families))/n*100
    rng=random.Random(seed)
    values=[]
    for _ in range(draws):
        sampled=[families[rng.randrange(len(families))] for __ in families]
        values.append(sum(v[0]-v[1] for v in sampled)/sum(v[2] for v in sampled)*100)
    keys=defaultdict(dict)
    for row in rows:
        if row["defective"] and row["arm"] in (left,right):
            keys[(row["case_id"],row["repetition"])][row["arm"]]=row["repair"]
    require(all(set(v)=={left,right} for v in keys.values()),"paired_starts")
    return dict(left=left,right=right,repair_difference_pp=observed,
        interval_95_pp=[_percentile(values,.025),_percentile(values,.975)],
        independent_families=len(families),defective_assignments_per_arm=n,
        left_only=sum(v[left] and not v[right] for v in keys.values()),
        right_only=sum(v[right] and not v[left] for v in keys.values()),
        method="paired percentile bootstrap of economic families",draws=draws,seed=seed)


def _resource(record,manifest):
    total=dict(model_calls=0,simulated_model_calls=0,input_tokens=0,ordinary_input_tokens=0,cached_input_tokens=0,
        short_cache_write_tokens=0,long_cache_write_tokens=0,output_tokens=0,reasoning_tokens=0,
        settled_nanousd=0,held_nanousd=0,known_generation_seconds=0.,timed_generation_calls=0,unknown_usage_calls=0)
    for turn in record["turns"]:
        if turn["request"] is None:continue
        body=turn["response"]
        receipt=body.get("_dispatch") if isinstance(body,dict) else None
        if receipt is None and isinstance(body,dict):receipt=body.get("receipt")
        require(isinstance(receipt,dict),"resource_attachment")
        config=manifest["models"][record["model"]]
        reserve,settled=receipt["reserved_nanousd"],receipt["settled_nanousd"]
        require(type(reserve) is int and reserve>=0 and (settled is None or type(settled) is int and 0<=settled<=reserve),"resource_cost")
        for key in ("model_calls","simulated_model_calls"):
            require(type(receipt[key]) is int and receipt[key] in (0,1),"resource_calls")
            total[key]+=receipt[key]
        require(receipt["mode"] in ("live","scripted_mock") and receipt["model_calls"]+receipt["simulated_model_calls"]<=1
                and (receipt["mode"]!="live" or receipt["simulated_model_calls"]==0)
                and (receipt["mode"]!="scripted_mock" or receipt["model_calls"]==0),"resource_mode")
        usage=receipt["usage"]
        if usage is not None:
            _,expected,cost=audit.billed(audit.canonical({k:v for k,v in body.items() if k!="_dispatch"}),200,
                record["model"],config,receipt["counted_input"])
            require(usage==expected and settled==cost+config["prices"]["input_count_nanousd_per_request"],"resource_usage_cost")
            for key in ("input_tokens","ordinary_input_tokens","cached_input_tokens","short_cache_write_tokens",
                        "long_cache_write_tokens","output_tokens","reasoning_tokens"):
                total[key]+=usage[key]
        else:
            require(settled is None,"resource_missing_usage")
            total["unknown_usage_calls"]+=receipt["model_calls"]+receipt["simulated_model_calls"]
        total["settled_nanousd"]+=settled or 0
        total["held_nanousd"]+=reserve if settled is None else 0
        seconds=receipt.get("latency_seconds")
        if seconds is not None:
            require(type(seconds) in (int,float) and isfinite(seconds) and seconds>=0,"resource_latency")
            total["known_generation_seconds"]+=seconds
            total["timed_generation_calls"]+=receipt["model_calls"]+receipt["simulated_model_calls"]
    return total


def _summary(cases,records,manifest,phase):
    from . import reference
    by_id={case["id"]:case for case in cases}
    require(len(by_id)==len(cases),"case_inventory")
    mapping={}
    for record in records:
        key=(record["model"],record["case_id"],record["arm"],record["repetition"])
        require(key not in mapping and record["phase"]==phase,"duplicate_assignment")
        mapping[key]=record
    rows=[];model_rows=[];contrasts=[]
    for model in manifest["models"]:
        for case in cases:
            original=reference.grade(case,"KEEP")
            require(original["correct"] is (not case["defective"]),"independent_classification")
            for arm in ARMS:
                for rep in range(1,manifest["repetitions"]+1):
                    record=mapping.pop((model,case["id"],arm,rep),None)
                    result=audit.verify_record(case,record,manifest) if record else None
                    complete=bool(result and result["complete"])
                    correct=bool(result and result["final_correct"])
                    rows.append(dict(model=model,case_id=case["id"],family=case["family"],arm=arm,repetition=rep,
                        defective=case["defective"],started=record is not None,complete=complete,
                        repair=bool(case["defective"] and correct),clean_preserved=bool(not case["defective"] and correct),
                        regression=bool(not case["defective"] and complete and not correct),
                        invalid=bool(result and result["invalid"]),missing=bool(record is None or result["missing"]),
                        final_correct=correct,delivery_verified=bool(result and result["delivery_verified"]),
                        final_edit=record["final_edit"] if complete else None,
                        grade=result["grade"] if result else None))
        for arm in ARMS:
            group=[r for r in rows if r["model"]==model and r["arm"]==arm]
            resources={}
            for record in records:
                if record["model"]==model and record["arm"]==arm:
                    for key,value in _resource(record,manifest).items():resources[key]=resources.get(key,0)+value
            counts={key:sum(r[key] for r in group) for key in ("started","complete","repair","clean_preserved","regression","invalid","missing","final_correct","delivery_verified")}
            defects=sum(r["defective"] for r in group);clean=len(group)-defects
            model_rows.append(dict(model=model,arm=arm,assigned=len(group),defective_assignments=defects,clean_assignments=clean,
                **counts,repair_rate=_rate(counts["repair"],defects),preservation_rate=_rate(counts["clean_preserved"],clean),
                regression_rate=_rate(counts["regression"],clean),resources=resources))
        config=manifest.get("analysis",{})
        draws=config.get("draws",10000);seed=config.get("seed",61427)
        require(type(draws) is int and 100<=draws<=100000 and type(seed) is int,"bootstrap_settings")
        model_cases=[r for r in rows if r["model"]==model]
        for left,right in (("inspection","direct"),("execution","direct"),("combined","execution"),("combined","inspection")):
            contrasts.append(dict(model=model,**_paired(model_cases,left,right,draws,seed)))
    require(not mapping,"unassigned_record")
    primary_model=manifest.get("analysis",{}).get("primary_model","gpt-6-luna")
    primary=next(v for v in contrasts if v["model"]==primary_model and v["left"]=="inspection" and v["right"]=="direct")
    inspection=next(v for v in model_rows if v["model"]==primary_model and v["arm"]=="inspection")
    thresholds=manifest.get("analysis",{})
    gates=dict(practical_gain=primary["repair_difference_pp"]>=thresholds.get("minimum_gain_pp",10),
        positive_interval=primary["interval_95_pp"][0]>0,
        preservation=(inspection["preservation_rate"] is not None and inspection["preservation_rate"]>=thresholds.get("minimum_preservation",.95)),
        regression=(inspection["regression_rate"] is not None and inspection["regression_rate"]<=thresholds.get("maximum_regression",.05)),
        treatment_delivery=all(r["delivery_verified"] for r in rows),
        all_assignments_complete=all(r["complete"] for r in rows))
    return dict(assignments=rows,methods=model_rows,contrasts=contrasts,primary_model=primary_model,
        decision=dict(gates=gates,benefit_supported=all(gates.values()),
                      meaning="A supported benefit requires the registered gain, paired interval, preservation, delivery and resource gates."))


def _attachment(value):
    if value is None:return None
    keys=("mode","operation_id","phase","status","request_sha256","model","usage","latency_seconds",
          "reserved_nanousd","counted_input","settled_nanousd","model_calls","simulated_model_calls",
          "actual_paid_usd","raw_response_sha256")
    return {key:deepcopy(value[key]) for key in keys if key in value}


def _envelope(value,choice):
    if value is None:return None
    if "dispatch_stop" in value:
        return dict(dispatch_stop=str(value["dispatch_stop"])[:120],receipt=_attachment(value.get("receipt")))
    # Releasing the parsed typed answer is sufficient for complete case-level
    # regrading. Malformed free text and raw reasoning receive no public copy.
    text=audit.canonical(choice).decode() if isinstance(choice,dict) else None
    output=[dict(type="message",role="assistant",status="completed",
                 content=[dict(type="output_text",text=text)])]
    return dict(id="resp_public_"+audit.digest(value.get("id"))[:20],model=value.get("model"),
        status=value.get("status"),service_tier=value.get("service_tier"),tools=[],output=output,
        usage=deepcopy(value.get("usage")),_dispatch=_attachment(value.get("_dispatch")))


def _sanitize_record(value):
    # Only authored task fields, typed choices and measurement fields are public.
    # Model envelopes, reasoning blobs and provider metadata are never copied.
    keys=("clock_readings","elapsed_seconds","schema_version","study_id","phase","model","case_id","arm",
          "repetition","session_id","mode","status","stop_dispatch","original_program","original_output",
          "provisional_edit","provisional_program","provisional_output","final_edit","final_action","final_program",
          "stage_delivery","execution_delivery","receipt_padding")
    result={key:deepcopy(value[key]) for key in keys if key in value}
    result["turns"]=[]
    for turn in value["turns"]:
        row={key:deepcopy(turn[key]) for key in ("turn","operation_id","status","request","request_sha256",
            "declaration","delivered_receipts","request_elapsed_seconds","response_elapsed_seconds")}
        row["response"]=_envelope(turn["response"],turn["declaration"])
        result["turns"].append(row)
    return result


def score(cases,records,manifest,*,audit_result,phase="evaluation"):
    require(audit_result["status"]=="passed" and audit_result["authenticated_records"] is True
            and audit_result["records_sha256"]==audit.digest(records)
            and audit_result["manifest_sha256"]==audit.digest(manifest),"authenticated_capture_required")
    public_records=[_sanitize_record(record) for record in records]
    summary=_summary(cases,public_records,manifest,phase)
    config=dict(study_id=manifest["study_id"],models=deepcopy(manifest["models"]),arms=list(ARMS),
                repetitions=manifest["repetitions"],limits=deepcopy(manifest["limits"]),analysis=deepcopy(manifest.get("analysis",{})))
    # Public data contain the authored synthetic inputs and held transactions only
    # after the phase has closed. Provider identifiers and credential paths leave
    # no role in offline arithmetic regrading.
    result=dict(schema_version=1,study_id=manifest["study_id"],phase=phase,mode=audit_result["mode"],
        manifest_sha256=audit.digest(manifest),configuration=config,cases=deepcopy(cases),records=public_records,
        sanitized_records_sha256=audit.digest(public_records),private_audit=deepcopy(audit_result),**summary)
    result["decision"]["gates"]["resource_reconciliation"]=audit_result["held_nanousd"]==0
    result["decision"]["gates"]["live_evaluation"]=phase=="evaluation" and audit_result["mode"]=="live"
    result["decision"]["benefit_supported"]=all(result["decision"]["gates"].values())
    verify_public(result)
    return result


def verify_public(report):
    require(report["schema_version"]==1 and report["mode"] in ("live","scripted_mock")
            and report["sanitized_records_sha256"]==audit.digest(report["records"]),"public_identity")
    summary=_summary(report["cases"],report["records"],report["configuration"],report["phase"])
    summary["decision"]["gates"]["resource_reconciliation"]=report["private_audit"]["held_nanousd"]==0
    summary["decision"]["gates"]["live_evaluation"]=report["phase"]=="evaluation" and report["mode"]=="live"
    summary["decision"]["benefit_supported"]=all(summary["decision"]["gates"].values())
    require(all(report[key]==value for key,value in summary.items()),"public_regrading_difference")
    return dict(status="passed",scope="Every released synthetic case, held transaction, declaration, delivered observation, outcome and cost arithmetic; provider authenticity remains a private capture claim.",
        public_sha256=audit.digest(report),provider_requests=0)
