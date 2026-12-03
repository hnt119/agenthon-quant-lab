"""Independent read-only reconstruction of successor financial evidence and charges."""
import base64
from copy import deepcopy
from datetime import datetime, timezone
from fractions import Fraction
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
import re
import sqlite3

ARMS = ("direct", "inspection", "execution", "combined")
PRICE_KEYS = ("ordinary_input_nanousd_per_token", "cached_input_nanousd_per_token",
              "short_cache_write_nanousd_per_token", "long_cache_write_nanousd_per_token",
              "output_nanousd_per_token", "input_count_nanousd_per_request")


def require(ok, code):
    if not ok:
        raise ValueError("successor_audit/"+code)


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate_field")
        result[key] = value
    return result


def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)+"\n").encode()


def digest(value):
    return sha256(canonical(value)).hexdigest()


def read(path, bound=400000):
    path = Path(path)
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= bound, "bounded_file")
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def numeric(value):
    require(isinstance(value,str) and len(value) <= 512, "numeric_text")
    return Fraction(value)


def billed(raw, status, model, config, counted_input=None):
    """Price disjoint token buckets independently from the dispatch implementation."""
    require(status == 200 and isinstance(raw,bytes) and 0 < len(raw) <= 131072, "priced_http_bound")
    body = json.loads(raw, object_pairs_hook=unique)
    require(isinstance(body,dict) and body.get("model") == model and
            isinstance(body.get("id"),str) and body["id"].startswith("resp_"), "priced_identity")
    require(body.get("service_tier") == "default" and body.get("tools",[]) == [], "priced_service")
    items = body.get("output")
    require(isinstance(items,list) and len(items) <= 8 and all(isinstance(row,dict) and
            row.get("type") in ("message","reasoning") for row in items), "priced_output")
    def zero(value,depth=0):
        if isinstance(value,dict):
            return depth < 6 and len(value) <= 16 and all(zero(v,depth+1) for v in value.values())
        return type(value) is int and value == 0
    tools = body.get("tool_usage",{})
    require(isinstance(tools,dict) and set(tools) <= {"image_gen","web_search"} and
            all(isinstance(v,dict) and zero(v) for v in tools.values()), "unpriced_tools")
    usage = body.get("usage")
    require(isinstance(usage,dict) and set(usage) == {"input_tokens","output_tokens","total_tokens",
            "input_tokens_details","output_tokens_details"}, "usage_schema")
    inside, outside = usage["input_tokens_details"], usage["output_tokens_details"]
    require(isinstance(inside,dict) and "cached_tokens" in inside and set(inside) <= {
            "cached_tokens","cache_write_tokens","cache_write_tokens_details"}, "cache_schema")
    require(isinstance(outside,dict) and set(outside) <= {"reasoning_tokens"}, "reasoning_schema")
    writes = inside.get("cache_write_tokens_details",{})
    require(isinstance(writes,dict) and set(writes) <= {"ttl_30m_tokens","ttl_12h_tokens"}, "write_schema")
    i,o,total = usage["input_tokens"], usage["output_tokens"], usage["total_tokens"]
    cached, written = inside["cached_tokens"], inside.get("cache_write_tokens",0)
    short,long = writes.get("ttl_30m_tokens",0), writes.get("ttl_12h_tokens",0)
    reasoning = outside.get("reasoning_tokens",0)
    require(all(type(v) is int and v >= 0 for v in (i,o,total,cached,written,short,long,reasoning)), "usage_types")
    require(i > 0 and i <= config["max_input_tokens"] and o <= config["max_output_tokens"] and total == i+o
            and cached+written <= i and written == short+long and reasoning <= o, "usage_buckets")
    require(counted_input is None or i == counted_input, "count_identity")
    prices = config["prices"]
    require(set(prices) == set(PRICE_KEYS) and all(type(v) is int and v >= 0 for v in prices.values()), "tariff")
    ordinary = i-cached-written
    amount = (ordinary*prices[PRICE_KEYS[0]]+cached*prices[PRICE_KEYS[1]]+
              short*prices[PRICE_KEYS[2]]+long*prices[PRICE_KEYS[3]]+o*prices[PRICE_KEYS[4]])
    normalized = dict(input_tokens=i,ordinary_input_tokens=ordinary,cached_input_tokens=cached,
        short_cache_write_tokens=short,long_cache_write_tokens=long,output_tokens=o,
        reasoning_tokens=reasoning,total_tokens=total)
    return body, normalized, amount


def declaration(body, key, options, model):
    require(body.get("model") == model and body.get("status") == "completed", "declaration_completion")
    require(isinstance(body.get("output"),list) and all(isinstance(item,dict) for item in body["output"]),"declaration_output")
    messages = [item for item in body["output"] if item.get("type") == "message"]
    require(len(messages) == 1 and messages[0].get("role") == "assistant"
            and messages[0].get("status") == "completed", "declaration_message")
    content = messages[0].get("content")
    require(isinstance(content,list) and len(content) == 1 and isinstance(content[0],dict) and content[0].get("type") == "output_text"
            and isinstance(content[0].get("text"),str) and len(content[0]["text"].encode()) <= 4096,
            "declaration_content")
    value = json.loads(content[0]["text"], object_pairs_hook=unique)
    require(isinstance(value,dict) and set(value) == {key} and value[key] in options, "declaration_choice")
    return value


def _equal_numbers(first, second):
    return set(first) == set(second) and all(numeric(first[k]) == numeric(second[k]) for k in first)


def _public_view(case):
    # The public task fields are constructed explicitly. The private probes and
    # defect labels cannot enter any evaluated model request through this route.
    from . import reference
    actual = reference.actual(case,"KEEP",case["inputs"])
    return dict(spec=deepcopy(case["spec"]), inputs=deepcopy(case["inputs"]),
                program=deepcopy(case["program"]), allowed_edits=deepcopy(case["allowed_edits"]),
                original_output={k:actual[k] for k in actual if k in ("closing_cash","closing_asset","closing_wealth")})


def _request(case,arm,turn,history,observations,manifest,model):
    from . import runner, reference
    view = _public_view(case)
    key = "stage" if turn == 1 else "edit"
    options = [*reference.expected(case,case["inputs"])][:2]+["closing_asset"] if turn == 1 and arm in ("inspection","combined") else (
        ["NOOP"] if turn == 1 else list(case["allowed_edits"]))
    schema = dict(type="object",properties={key:dict(type="string",enum=options)},required=[key],additionalProperties=False)
    messages = [dict(role="user",content=canonical(dict(task=view,turn=1)).decode())]
    for index,(choice,receipt) in enumerate(zip(history,observations),start=1):
        messages.append(dict(role="assistant",content=canonical(choice).decode()))
        messages.append(dict(role="user",content=canonical(dict(turn=index+1,observation=receipt)).decode()))
    config=manifest["models"][model]
    return dict(model=model,instructions=runner.INSTRUCTIONS,input=messages,
        text=dict(format=dict(type="json_schema",name="matched_financial_declaration",strict=True,schema=schema)),
        reasoning=config["reasoning"],service_tier="default",store=False,stream=False,tools=[],
        parallel_tool_calls=False,max_output_tokens=config["max_output_tokens"])


def _receipt(slot,status,data,size):
    value=dict(slot=slot,status=status,data=data,padding="")
    n=len(canonical(value)); require(n<=size,"receipt_bound")
    value["padding"]=" "*(size-n)
    return canonical(value).decode()


def verify_record(case,record,manifest):
    """Reconstruct every visible request, edit and numeric disclosure offline."""
    from . import reference
    model,arm=record["model"],record["arm"]
    require(model in manifest["models"] and arm in ARMS and record["case_id"] == case["id"],"record_assignment")
    require(record["phase"] in ("smoke","evaluation") and record["study_id"] == manifest["study_id"],"record_study")
    require(record["repetition"] == 1,"record_repetition")
    session=digest([manifest["study_id"],record["phase"],model,case["id"],arm,1])[:32]
    require(record["session_id"] == session and record["original_program"] == case["program"]
            and record["original_output"] == _public_view(case)["original_output"],"record_start")
    require(record["status"] in ("complete","not_run","unknown","invalid_response","timeout","cancelled"),"record_status")
    elapsed=record["elapsed_seconds"]
    require(type(elapsed) in (int,float) and isfinite(elapsed) and elapsed>=0,"record_clock")
    clocks=record["clock_readings"]
    require(isinstance(clocks,list) and clocks and clocks[0]==dict(point="opened",elapsed_seconds=0)
            and clocks[-1]==dict(point="closed",elapsed_seconds=elapsed),"clock_endpoints")
    times=[entry["elapsed_seconds"] for entry in clocks]
    require(all(_finite(v) for v in times) and times==sorted(times),"clock_order")
    history,observations=[],[]
    size=record["receipt_padding"]["bytes"]
    require(size == 1024 and len(record["turns"]) == 3,"record_structure")
    stopped=False; resources=[]
    for turn,row in enumerate(record["turns"],start=1):
        operation="mfr2-"+session+"-t"+str(turn)
        require(row["turn"] == turn and row["operation_id"] == operation,"turn_identity")
        if row["request"] is None:
            require(row["status"] == "not_run" and row["response"] is None and row["declaration"] is None,"not_run")
            stopped=True
            continue
        require(not stopped and len(history)==turn-1 and row["delivered_receipts"]==observations,"request_sequence")
        before,after=row["request_elapsed_seconds"],row["response_elapsed_seconds"]
        require(_finite(before) and before<manifest["limits"]["seconds_per_arm"] and
                dict(point="before_turn"+str(turn),elapsed_seconds=before) in clocks,"request_clock")
        require(after is None or _finite(after) and before<=after<=elapsed and
                dict(point="after_response"+str(turn),elapsed_seconds=after) in clocks,"response_clock")
        expected=_request(case,arm,turn,history,observations,manifest,model)
        require(row["request"]==expected and row["request_sha256"]==digest(expected),"request_reconstruction")
        response=row["response"]
        attachment=response.get("_dispatch") if isinstance(response,dict) else None
        if attachment is None and isinstance(response,dict):attachment=response.get("receipt")
        require(isinstance(attachment,dict) and attachment["operation_id"]==operation
                and attachment["model"]==model and attachment["phase"]==record["phase"]
                and attachment["request_sha256"]==row["request_sha256"],"attachment_identity")
        resources.append(attachment)
        options=expected["text"]["format"]["schema"]["properties"]["stage" if turn==1 else "edit"]["enum"]
        try: choice=declaration(response,"stage" if turn==1 else "edit",options,model)
        except (ValueError,TypeError,KeyError):choice=None
        if row["status"] != "complete":
            require(row["declaration"] is None and record["status"] != "complete","stopped_declaration")
            require(row["status"]!="invalid_response" or choice is None,"invalid_answer_actually_valid")
            stopped=True
            continue
        require(choice is not None and row["declaration"]==choice and attachment["status"]=="complete","valid_declaration")
        history.append(choice)
        if turn==1:
            visible=arm in ("inspection","combined")
            data=reference.inspect(case,choice["stage"]) if visible else {}
            receipt=_receipt("original_stage","delivered" if visible else "masked_noop",data,size)
            require(record["stage_delivery"]["receipt"]==receipt and
                    record["stage_delivery"]["stage"]==choice["stage"] and
                    record["stage_delivery"]["visible"]==visible,"inspection_value")
            observations.append(receipt)
        elif turn==2:
            edit=choice["edit"]
            actual=reference.actual(case,edit,case["inputs"])
            expected_result=reference.expected(case,case["inputs"])
            # The execution observation contains only the declared terminal
            # value and discrepancy. Hidden probes and repair labels stay out.
            actual_receipt=reference.execution_observation(case,edit)
            require(record["provisional_edit"]==edit and record["provisional_program"]==reference.edited_program(case,edit)
                    and _equal_numbers(record["provisional_output"],actual_receipt),"provisional_value")
            visible=arm in ("execution","combined")
            receipt=_receipt("provisional_execution","delivered" if visible else "masked_noop",actual_receipt if visible else {},size)
            require(record["execution_delivery"]["receipt"]==receipt and
                    record["execution_delivery"]["visible"]==visible,"execution_value")
            observations.append(receipt)
        else:require(record["final_edit"]==choice["edit"] and record["final_program"]==reference.edited_program(case,choice["edit"])
                     and record["status"]=="complete","final_choice")
    full=record["status"]=="complete" and len(history)==3 and elapsed<=manifest["limits"]["seconds_per_arm"]
    delivery=True
    for name,turn in (("stage_delivery",2),("execution_delivery",3)):
        item=record[name]
        sent=record["turns"][turn-1]["request"] is not None
        if sent and record["turns"][turn-1]["status"] in ("complete","invalid_response"):
            expected_status="delivered" if arm in (("inspection","combined") if turn==2 else ("execution","combined")) else "masked_noop"
            require(item.get("delivered_on_turn")==turn and item.get("status")==expected_status
                    and item.get("request_sha256")==record["turns"][turn-1]["request_sha256"],"delivery_confirmation")
        else:delivery=False
    graded=reference.grade(case,record["final_edit"]) if full else None
    original=reference.grade(case,"KEEP")
    require(original["correct"] is (not case["defective"]),"case_classification")
    return dict(complete=full,final_correct=bool(graded and graded["correct"]),grade=graded,
                defective=case["defective"],invalid=record["status"]=="invalid_response",
                missing=not full and record["status"]!="invalid_response",delivery_verified=delivery,
                resources=resources)


def _finite(value, bound=None):
    return type(value) in (int,float) and isfinite(value) and value >= 0 and (bound is None or value <= bound)


def assignment_order(packet,manifest,phase):
    models=tuple(manifest["models"])
    schedule=[]
    for repetition in range(1,manifest["repetitions"]+1):
        for index,case in enumerate(packet):
            for offset in range(4):
                arm=ARMS[(index+repetition-1+offset)%4]
                first=(index+offset+repetition-1)%len(models)
                for j in range(len(models)):
                    schedule.append((case,models[(first+j)%len(models)],arm,repetition))
    return schedule


def audit(folder,records,manifest,*,cases,phase):
    """Authenticate one phase against the shared reservation ledger and raw bytes.

    Financial grading and message reconstruction use independent arithmetic. All
    shared ledger operations are reconciled, including another completed phase.
    The report exposes hashes and counts rather than private transactions.
    """
    folder=Path(folder).resolve()
    root=folder/"provider-dispatch"
    header=read(root/"header.json")
    require(header["manifest_sha256"]==digest(manifest) and header["models"]==manifest["models"],"header_identity")
    for key in ("phase_limits","allocation_nanousd","prior_exposure_nanousd"):
        require(key not in manifest or header[key]==manifest[key],"registered_"+key)
    require(manifest.get("limits",{}).get("calls_per_arm")==3 and manifest["arms"]==list(ARMS),"registered_interaction")
    opened=datetime.fromisoformat(header["opened_utc"]);deadline=datetime.fromisoformat(header["deadline_utc"])
    require(opened.utcoffset().total_seconds()==0 and deadline.utcoffset().total_seconds()==0 and
            0<(deadline-opened).total_seconds()<=manifest.get("campaign_seconds",21600),"campaign_deadline")
    require(header["mode"] in ("live","scripted_mock") and phase in ("smoke","evaluation"),"audit_phase")
    require("prices_sha256" not in manifest or header["price_receipt_sha256"]==manifest["prices_sha256"],"tariff_commitment")
    if (folder/"launch.json").is_file():
        launch=read(folder/"launch.json")
        require(launch["manifest_sha256"]==header["manifest_sha256"] and launch["mode"]==header["mode"]
                and launch["deadline_utc"]==header["deadline_utc"]
                and launch["project_sha256"]==sha256(header["project_id"].encode()).hexdigest(),"launch_identity")
    mode=header["mode"]
    case_by_id={c["id"]:c for c in cases}
    require(len(case_by_id)==len(cases),"case_ids")
    expected_assignments={(model,c["id"],arm,1) for model in manifest["models"] for c in cases for arm in ARMS}
    require(len(records)<=len(expected_assignments),"record_count")
    schedule=assignment_order(cases,manifest,phase)
    if "packet_sha256" in manifest:
        require(manifest["packet_sha256"][phase]==digest(cases),"registered_packet")
    if "order_sha256" in manifest:
        require(manifest["order_sha256"][phase]==digest([[c["id"],m,a,r] for c,m,a,r in schedule]),"registered_order")
    require([(r["case_id"],r["model"],r["arm"],r["repetition"]) for r in records]==
            [(c["id"],m,a,r) for c,m,a,r in schedule[:len(records)]],"record_order")
    source_records={}
    verified=[]
    for record in records:
        key=(record["model"],record["case_id"],record["arm"],record["repetition"])
        require(key in expected_assignments and key not in source_records and record["phase"]==phase,"assignment_inventory")
        source_records[key]=record
        require(record["mode"] in (None,mode),"record_mode")
        verified.append(verify_record(case_by_id[record["case_id"]],record,manifest))
    dbpath=root/"reservations.sqlite"
    require(dbpath.is_file() and not dbpath.is_symlink(),"ledger_file")
    db=sqlite3.connect(dbpath.as_uri()+"?mode=ro",uri=True)
    try:
        db.row_factory=sqlite3.Row
        all_rows=[dict(r) for r in db.execute("SELECT * FROM operations ORDER BY sequence")]
        registered_ids={(r[0],r[1]):(r[2],r[3]) for r in db.execute("SELECT kind,identity,operation_id,raw_sha FROM provider_ids")}
    finally:db.close()
    require([r["sequence"] for r in all_rows]==list(range(len(all_rows))),"ledger_sequence")
    require(all(r["settled"] is not None for r in all_rows[:-1]),"dispatch_after_uncertain")
    first_evaluation=next((r["sequence"] for r in all_rows if r["phase"]=="evaluation"),len(all_rows))
    require(all(r["phase"]=="evaluation" for r in all_rows[first_evaluation:]),"interleaved_phases")
    # A smoke replay remains bound to its closed prefix after evaluation appends
    # receipts to this ledger. Its hashes, totals and scientific record are stable.
    rows=all_rows[:first_evaluation] if phase=="smoke" else all_rows
    record_turns={}
    for record in records:
        for turn in record["turns"]:
            if turn["request"] is not None:
                require(turn["operation_id"] not in record_turns,"duplicate_turn")
                record_turns[turn["operation_id"]]=turn
    observed=set(); identities={}; settled=held=0; totals={}; bindings=[]
    for row in rows:
        model=row["model"]
        require(model in manifest["models"] and row["phase"] in ("smoke","evaluation"),"ledger_assignment")
        config=manifest["models"][model]; prices=config["prices"]
        require(sum(r["phase"]==row["phase"] and r["model"]==model for r in rows)<=header["phase_limits"][row["phase"]][model],"phase_cap")
        operation=root/"operations"/sha256(row["id"].encode()).hexdigest()
        allowed={"request.json","intent.json","count-transport.json","count.json","dispatch-intent.json",
                 "response.bin","transport.json","receipt.json","unknown.json"}
        require(operation.is_dir() and not operation.is_symlink() and all(p.is_file() and not p.is_symlink()
                and p.name in allowed for p in operation.iterdir()),"operation_files")
        request=read(operation/"request.json")
        request_hash=digest(request)
        require(request["model"]==model and row["request_sha"]==request_hash
                and sha256((operation/"request.json").read_bytes()).hexdigest()==request_hash,"raw_request_identity")
        intent=read(operation/"intent.json")
        require(intent["operation_id"]==row["id"] and intent["request_sha256"]==request_hash
                and intent["phase"]==row["phase"] and intent["model"]==model and intent["mode"]==mode,"intent_identity")
        opened=datetime.fromisoformat(intent["opened_utc"]);deadline=datetime.fromisoformat(intent["deadline_utc"])
        require(opened.utcoffset().total_seconds()==0 and deadline.utcoffset().total_seconds()==0 and
                0<(deadline-opened).total_seconds()<=manifest["limits"]["request_seconds"] and
                deadline<=datetime.fromisoformat(header["deadline_utc"]),"operation_deadline")
        if row["phase"]==phase:
            require(row["id"] in record_turns,"unjoined_phase_operation")
            turn=record_turns[row["id"]]
            require(turn["request"]==request,"record_request_join")
            observed.add(row["id"])
        counted=None
        if (operation/"count.json").exists():
            count=read(operation/"count.json"); meta=read(operation/"count-transport.json")
            raw=base64.b64decode(meta["raw"],validate=True)
            require(meta["status"]==200 and meta["fault"] is None and json.loads(raw,object_pairs_hook=unique)==count
                    and set(count)=={"object","input_tokens"} and count["object"]=="response.input_tokens", "count_receipt")
            if type(count["input_tokens"]) is int and 0<count["input_tokens"]<=config["max_input_tokens"]:
                require(row["counted_input"]==count["input_tokens"],"counted_input_identity")
                counted=count["input_tokens"]
            else:
                require(row["counted_input"] is None and row["generated"]==0 and row["settled"] is None,
                        "invalid_count_dispatched")
            require(_finite(meta["latency_seconds"],manifest["limits"]["request_seconds"]),"count_latency")
            count_id=meta.get("request_id")
            require(isinstance(count_id,str) and registered_ids.get(("count_request",count_id))==
                    (row["id"],sha256(raw).hexdigest()),"count_provider_registry")
        maximum=(config["max_input_tokens"] if counted is None else counted)*max(prices[k] for k in PRICE_KEYS[:4])
        maximum+=config["max_output_tokens"]*prices[PRICE_KEYS[4]]+prices[PRICE_KEYS[5]]
        require(type(row["reserved"]) is int and row["reserved"]==maximum,"reservation_arithmetic")
        usage=None; amount=None; body=None
        rawpath=operation/"response.bin"
        if rawpath.exists():
            raw=rawpath.read_bytes();meta=read(operation/"transport.json")
            require(base64.b64decode(meta["raw"],validate=True)==raw and _finite(meta["latency_seconds"]),"provider_bytes")
            try:body,usage,amount=billed(raw,meta["status"],model,config,counted)
            except (ValueError,TypeError,KeyError):pass
            bindings.append(dict(operation_sha256=sha256(row["id"].encode()).hexdigest(),response_sha256=sha256(raw).hexdigest()))
        if row["settled"] is not None:
            require(amount is not None and row["settled"]==amount+prices[PRICE_KEYS[5]] and row["state"] in ("complete","invalid_response"),"settled_arithmetic")
            require(meta["fault"] is None and _finite(meta["latency_seconds"],manifest["limits"]["request_seconds"]),"generation_metadata")
            receipt=read(operation/"receipt.json")
            require(receipt["usage"]==usage and receipt["settled_nanousd"]==row["settled"]
                    and receipt["request_sha256"]==request_hash and receipt["model"]==model
                    and receipt["operation_id"]==row["id"] and receipt["phase"]==row["phase"]
                    and receipt["mode"]==mode and receipt["reserved_nanousd"]==row["reserved"]
                    and receipt["counted_input"]==counted and receipt["latency_seconds"]==meta["latency_seconds"]
                    and receipt["raw_response_sha256"]==sha256(raw).hexdigest()
                    and receipt["provider_request_id"]==meta.get("request_id") and receipt["response_id"]==body["id"]
                    and receipt["model_calls"]==int(row["generated"] and mode=="live")
                    and receipt["simulated_model_calls"]==int(row["generated"] and mode=="scripted_mock"),"settled_receipt")
            settled+=row["settled"]
            for kind,value in (("request",meta.get("request_id")),("response",body["id"])):
                if value is not None:
                    identity=(kind,value); require(identity not in identities,"duplicate_provider_id")
                    identities[identity]=row["id"]
                    require(registered_ids.get(identity)==(row["id"],sha256(raw).hexdigest()),"generation_provider_registry")
            if row["phase"]==phase:
                response=record_turns[row["id"]]["response"]
                require(isinstance(response,dict) and {k:v for k,v in response.items() if k!="_dispatch"}==body
                        and {k:v for k,v in response.get("_dispatch",{}).items() if k!="receipt_sha256"}==receipt
                        and response["_dispatch"].get("receipt_sha256")==sha256((operation/"receipt.json").read_bytes()).hexdigest(),"record_response_join")
        else:
            require(row["state"] in ("unknown","counting","reserved"),"unsettled_state")
            held+=row["reserved"]
        key=(row["phase"],model)
        item=totals.setdefault(key,dict(operations=0,generations=0,settled_nanousd=0,held_nanousd=0))
        item["operations"]+=1;item["generations"]+=int(row["generated"])
        item["settled_nanousd"]+=row["settled"] or 0
        item["held_nanousd"]+=row["reserved"] if row["settled"] is None else 0
    require(observed==set(record_turns),"unrecorded_dispatch")
    prior=header["prior_exposure_nanousd"]
    require(type(prior) is int and prior>=0 and settled+held+prior<=header["allocation_nanousd"]<=20_000_000_000,"campaign_budget")
    return dict(status="passed",mode=mode,phase=phase,manifest_sha256=digest(manifest),records_sha256=digest(records),
        authenticated_records=True,equivalent_caps=True,phase_records=len(records),assigned=len(expected_assignments),
        shared_operations=len(rows),settled_nanousd=settled,held_nanousd=held,prior_exposure_nanousd=prior,
        total_exposure_nanousd=settled+held+prior,phase_models=[dict(phase=p,model=m,**v) for (p,m),v in sorted(totals.items())],
        provider_bindings_sha256=digest(bindings),financial_checks="independent direct formulas and arithmetic expression interpreter")
