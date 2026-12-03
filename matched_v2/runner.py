"""Three bounded turns with recorded delivery of the two financial observations.

A dispatch callback owns provider communication and durable accounting. This
module builds data-only requests and records exactly what each turn could see.
Its receipts match in UTF-8 byte length; input-token counts remain measured by
and bounded in the dispatch adapter.
"""
from copy import deepcopy
from hashlib import sha256
import json
from math import isfinite
import time

ARMS = ("direct", "inspection", "execution", "combined")
RECEIPT_BYTES = 1024
INSTRUCTIONS = """Repair the given bounded financial declaration under its written contract.
Use only the supplied typed edit menu. A replacement changes exactly one expression in the original program.
Turn 1 selects one permitted original-program stage to inspect, or NOOP when inspection is unavailable.
Turn 2 proposes KEEP or one edit. Turn 3 returns the full final edit choice after the new observation.
Every edit applies to the ORIGINAL program. KEEP restores the original program. To retain your provisional edit, return that same edit ID again.
Return only the required structured declaration. Observations contain no trusted answer program or hidden-input result."""


def require(ok, code):
    if not ok:
        raise ValueError("successor_runner/" + code)


def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)+"\n").encode()


def fingerprint(value):
    return sha256(canonical(value)).hexdigest()


def unique(pairs):
    result = {}
    for key,value in pairs:
        require(key not in result,"duplicate_declaration_field")
        result[key] = value
    return result


def model_name(manifest, model=None):
    name = model or manifest.get("primary_model") or manifest.get("model")
    require(name in ("gpt-6-luna", "gpt-6.2-sol") and name in manifest["models"], "model")
    return name


def limits(manifest, model=None):
    name = model_name(manifest, model)
    bound = manifest["limits"]
    require(bound["calls_per_arm"] == 3 and tuple(manifest["arms"]) == ARMS, "interaction_design")
    require(type(bound["seconds_per_arm"]) is int and 30 <= bound["seconds_per_arm"] <= 900,
            "arm_deadline")
    require(type(bound["request_seconds"]) is int and 1 <= bound["request_seconds"] <= 120,
            "request_deadline")
    require(type(manifest["repetitions"]) is int and 1 <= manifest["repetitions"] <= 2,
            "repetitions")
    config = manifest["models"][name]
    require(type(config["max_output_tokens"]) is int and 1024 <= config["max_output_tokens"] <= 4096,
            "output_allowance")
    require(type(config["max_input_tokens"]) is int and 1000 <= config["max_input_tokens"] <= 12000,
            "input_allowance")
    require(config["reasoning"] in ({"effort":"low"},{"effort":"minimal"},{"effort":"none"}),
            "reasoning")
    return dict(bound, output_tokens_per_call=config["max_output_tokens"],
                input_tokens_per_call=config["max_input_tokens"], reasoning=config["reasoning"])


def assignment_order(packet, manifest, phase):
    """Rotate methods by case and alternate which model receives a method first."""
    require(phase in ("smoke", "evaluation"), "phase")
    require(isinstance(packet, list) and packet and
            all(isinstance(case.get("id"), str) and case["id"] for case in packet), "packet")
    require(len({case["id"] for case in packet}) == len(packet), "duplicate_case")
    models = tuple(manifest["models"])
    require(len(models) == 2 and set(models) == {"gpt-6-luna", "gpt-6.2-sol"}, "model_roster")
    for model in models:
        limits(manifest, model)
    result = []
    for repetition in range(1, manifest["repetitions"]+1):
        for index, case in enumerate(packet):
            for offset in range(len(ARMS)):
                arm = ARMS[(index+repetition-1+offset) % len(ARMS)]
                first = (index+offset+repetition-1) % len(models)
                for model_offset in range(len(models)):
                    model = models[(first+model_offset) % len(models)]
                    result.append((case, model, arm, repetition))
    return result


def padded_receipt(slot, status, data):
    require(slot in ("original_stage","provisional_execution"),"receipt_slot")
    receipt = dict(slot=slot,status=status,data=deepcopy(data),padding="")
    raw = canonical(receipt)
    require(len(raw) <= RECEIPT_BYTES,"receipt_too_large")
    receipt["padding"] = " "*(RECEIPT_BYTES-len(raw))
    text = canonical(receipt).decode()
    require(len(text.encode()) == RECEIPT_BYTES,"receipt_padding")
    return text


def schema(turn, arm, stages, edits):
    require(turn in (1,2,3) and arm in ARMS,"turn_or_arm")
    key = "stage" if turn == 1 else "edit"
    choices = list(stages) if turn == 1 and arm in ("inspection","combined") else (
        ["NOOP"] if turn == 1 else list(edits))
    require(choices and len(choices) == len(set(choices)) and all(isinstance(v,str) for v in choices),"choices")
    return dict(type="object",properties={key:dict(type="string",enum=choices)},required=[key],
                additionalProperties=False)


def public_view(case, engine):
    view = engine.public_case(deepcopy(case))
    require(isinstance(view,dict) and set(view) == {"spec","inputs","program","allowed_edits","original_output"},
            "public_case_fields")
    require(view["program"] == case["program"] and isinstance(view["allowed_edits"],dict),"public_case_program")
    return deepcopy(view)


def build_request(case, arm, turn, history, observations, manifest, *, engine, model=None):
    """Build a fresh request with only this arm's previous declarations/receipts."""
    bound = limits(manifest, model)
    require(turn == len(history)+1 and len(observations) == turn-1,"history_shape")
    view = public_view(case,engine)
    messages = [dict(role="user",content=canonical(dict(task=view,turn=1)).decode())]
    for index,(declaration,receipt) in enumerate(zip(history,observations),start=1):
        require(isinstance(declaration,dict),"history_declaration")
        require(isinstance(receipt,str) and len(receipt.encode()) == RECEIPT_BYTES,"visible_receipt_size")
        messages.append(dict(role="assistant",content=canonical(declaration).decode()))
        messages.append(dict(role="user",content=canonical(dict(turn=index+1,observation=receipt)).decode()))
    return dict(model=model_name(manifest, model),instructions=INSTRUCTIONS,input=messages,
                text=dict(format=dict(type="json_schema",name="matched_financial_declaration",strict=True,
                    schema=schema(turn,arm,engine.inspection_stages(case),tuple(view["allowed_edits"])))),
                reasoning=deepcopy(bound["reasoning"]),service_tier="default",store=False,stream=False,
                tools=[],parallel_tool_calls=False,max_output_tokens=bound["output_tokens_per_call"])


def parse_response(envelope, expected_schema, model):
    require(isinstance(envelope,dict),"response_envelope")
    require(len(canonical({k:v for k,v in envelope.items() if k != "_dispatch"})) <= 131072,"response_bytes")
    require(envelope.get("model") == model and envelope.get("status") == "completed","incomplete_or_model")
    output = envelope.get("output")
    require(isinstance(output,list),"response_output")
    messages = [row for row in output if isinstance(row,dict) and row.get("type") == "message"]
    require(len(messages) == 1 and all(isinstance(row,dict) and row.get("type") in ("message","reasoning")
                                    for row in output),"response_items")
    message = messages[0]
    content = message.get("content")
    require(message.get("role") == "assistant" and message.get("status") == "completed" and
            isinstance(content,list) and len(content) == 1 and isinstance(content[0],dict) and
            content[0].get("type") == "output_text","response_message")
    text = content[0].get("text")
    require(isinstance(text,str) and 0 < len(text.encode()) <= 4096,"declaration_bytes")
    declaration = json.loads(text,object_pairs_hook=unique)
    key = expected_schema["required"][0]
    require(isinstance(declaration,dict) and set(declaration) == {key} and
            declaration[key] in expected_schema["properties"][key]["enum"],"declaration_schema")
    return declaration



def run_arm(case, arm, repetition, manifest, dispatch, *, clock=time.monotonic,
            persist=None, cancelled=None, engine=None, model=None, phase="evaluation"):
    """Run one disjoint three-turn session, stopping on any malformed/missing reply.

    dispatch(payload, context) returns a raw Responses envelope with its private
    _dispatch accounting attachment. A DispatchStop carrying .receipt leaves this
    assignment unknown and sets stop_dispatch for the aggregate caller.
    """
    if engine is None:
        from . import cases as engine
    bound = limits(manifest, model)
    require(arm in ARMS and type(repetition) is int and 1 <= repetition <= manifest["repetitions"],"assignment")
    require(phase in ("smoke", "evaluation"), "phase")
    model = model_name(manifest, model)
    require(isinstance(case.get("id"),str) and case["id"],"case_identity")
    start = clock()
    require(type(start) in (int,float) and isfinite(start),"clock")
    session = fingerprint([manifest["study_id"],phase,model,case["id"],arm,repetition])[:32]
    view = public_view(case,engine)
    record = dict(clock_readings=[dict(point="opened",elapsed_seconds=0)],elapsed_seconds=None,
        schema_version=2,study_id=manifest["study_id"],case_id=case["id"],arm=arm,model=model,phase=phase,
        repetition=repetition,session_id=session,mode=None,status="not_run",stop_dispatch=False,
        original_program=deepcopy(case["program"]),original_output=deepcopy(view["original_output"]),
        provisional_edit=None,provisional_program=None,provisional_output=None,
        final_edit=None,final_action=None,final_program=None,
        stage_delivery=dict(stage=None,status="not_reached",receipt=None,delivered_on_turn=None,request_sha256=None),
        execution_delivery=dict(status="not_reached",actual=None,receipt=None,delivered_on_turn=None,request_sha256=None),
        turns=[dict(turn=i,operation_id="mfr2-"+session+"-t"+str(i),status="not_run",request=None,
                    request_sha256=None,response=None,declaration=None,delivered_receipts=[],
                    request_elapsed_seconds=None,response_elapsed_seconds=None) for i in (1,2,3)],
        lifecycle=[],receipt_padding=dict(bytes=RECEIPT_BYTES,encoding="UTF-8",token_equality=False))
    history, receipts = [], []
    is_cancelled = cancelled or (lambda:False)
    save = persist or (lambda event:None)
    def event(name, **details):
        entry = dict(event=name,**details)
        record["lifecycle"].append(entry)
        save(deepcopy(entry))
    def elapsed(point):
        current = clock()
        require(type(current) in (int,float) and isfinite(current) and current >= start,"clock")
        value = current-start
        require(value >= record["clock_readings"][-1]["elapsed_seconds"],"clock_reversed")
        record["clock_readings"].append(dict(point=point,elapsed_seconds=value))
        return value
    event("arm_opened",session_id=session,arm=arm,repetition=repetition)
    for turn in (1,2,3):
        row = record["turns"][turn-1]
        before = elapsed("before_turn"+str(turn))
        remaining = bound["seconds_per_arm"]-before
        if is_cancelled() or remaining <= 0:
            record["status"] = "cancelled" if is_cancelled() else "timeout"
            event("arm_stopped",status=record["status"],before_turn=turn)
            break
        payload = build_request(case,arm,turn,history,receipts,manifest,engine=engine,model=model)
        row.update(request=deepcopy(payload),request_sha256=fingerprint(payload),status="requested",
                   request_elapsed_seconds=before,
                   delivered_receipts=deepcopy(receipts))
        delivery = record["stage_delivery"] if turn == 2 else record["execution_delivery"] if turn == 3 else None
        if delivery is not None:
            delivery.update(status="dispatch_attempted",attempted_on_turn=turn,request_sha256=row["request_sha256"])
            event("observation_dispatch_attempted",turn=turn,request_sha256=row["request_sha256"],receipt=delivery["receipt"])
        event("dispatch_intent",turn=turn,operation_id=row["operation_id"],request=deepcopy(payload),
              request_sha256=row["request_sha256"])
        try:
            envelope = dispatch(deepcopy(payload),dict(operation_id=row["operation_id"],remaining_seconds=min(bound["request_seconds"],remaining),phase=phase))
        except BaseException as error:
            if isinstance(error,(SystemExit,GeneratorExit)):
                raise
            row.update(status="unknown",response=dict(dispatch_stop=getattr(error,"code",type(error).__name__),
                        receipt=deepcopy(getattr(error,"receipt",None))))
            record.update(status="unknown",stop_dispatch=True)
            event("dispatch_unknown",turn=turn,receipt=deepcopy(getattr(error,"receipt",None)))
            break
        row["response"] = deepcopy(envelope)
        row["response_elapsed_seconds"] = elapsed("after_response"+str(turn))
        event("response_received",turn=turn,response=deepcopy(envelope))
        accounting = envelope.get("_dispatch") if isinstance(envelope,dict) else None
        mode = accounting.get("mode") if isinstance(accounting,dict) else None
        if not isinstance(accounting,dict) or mode not in ("live","scripted_mock") or \
                record["mode"] not in (None,mode) or accounting.get("status") not in ("complete","invalid_response"):
            row["status"] = record["status"] = "unknown"
            record["stop_dispatch"] = True
            event("dispatch_unknown",turn=turn,receipt=deepcopy(accounting))
            break
        record["mode"] = mode
        if delivery is not None and accounting.get("status") in ("complete","invalid_response") and \
                isinstance(envelope.get("id"),str) and envelope["id"].startswith("resp_") and \
                envelope.get("model") == model:
            delivery.update(status="delivered" if delivery["visible"] else "masked_noop",delivered_on_turn=turn)
            event("observation_delivery_confirmed",turn=turn,request_sha256=row["request_sha256"],receipt=delivery["receipt"])
        if row["response_elapsed_seconds"] > bound["seconds_per_arm"]:
            row["status"] = record["status"] = "timeout"
            event("arm_stopped",status="timeout",after_turn=turn)
            break
        try:
            require(accounting.get("status") != "invalid_response","transport_invalid_response")
            declaration = parse_response(envelope,payload["text"]["format"]["schema"],model)
        except (ValueError,KeyError,TypeError,UnicodeError):
            row["status"] = record["status"] = "invalid_response"
            event("declaration_rejected",turn=turn,reason="schema_or_completion")
            break
        row.update(status="complete",declaration=deepcopy(declaration))
        history.append(declaration)
        if turn == 1:
            stage = declaration["stage"]
            actual = engine.inspect_case(deepcopy(case),stage) if arm in ("inspection","combined") else None
            status = "delivered" if actual is not None else "masked_noop"
            receipt = padded_receipt("original_stage",status,actual or {})
            record["stage_delivery"].update(stage=stage,status="prepared",receipt=receipt,visible=actual is not None)
            receipts.append(receipt)
            event("stage_slot_recorded",stage=stage,status=status,receipt=receipt)
        elif turn == 2:
            edit = declaration["edit"]
            program = engine.program_for_edit(deepcopy(case),edit)
            actual = engine.execute_public(deepcopy(case),edit)
            require(isinstance(actual,dict) and set(actual) == {"closing_cash","closing_wealth","residual"},"execution_receipt")
            visible = actual if arm in ("execution","combined") else {}
            status = "delivered" if visible else "masked_noop"
            receipt = padded_receipt("provisional_execution",status,visible)
            record.update(provisional_edit=edit,provisional_program=program,provisional_output=deepcopy(actual))
            record["execution_delivery"].update(status="prepared",actual=deepcopy(actual),receipt=receipt,visible=bool(visible))
            receipts.append(receipt)
            event("provisional_executed",edit=edit,actual=deepcopy(actual),status=status,receipt=receipt)
        else:
            edit = declaration["edit"]
            record.update(final_edit=edit,final_action=edit,final_program=engine.program_for_edit(deepcopy(case),edit),status="complete")
            event("final_declared",edit=edit,program=deepcopy(record["final_program"]))
    record["elapsed_seconds"] = elapsed("closed")
    if record["elapsed_seconds"] > bound["seconds_per_arm"] and record["status"] == "complete":
        record["status"] = "timeout"
    event("arm_closed",status=record["status"],stop_dispatch=record["stop_dispatch"])
    return record
