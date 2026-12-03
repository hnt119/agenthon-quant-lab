"""Independent arithmetic, private-fixture admission and matched-study scoring.

Only aggregate family statistics leave the private evaluation boundary. Candidate
execution uses a separate exact-rational expression interpreter. The financial
reference is derived directly from the written settlement convention.
"""
import ast
from collections import Counter, defaultdict
from copy import deepcopy
from fractions import Fraction
from hashlib import sha256
import json
from math import isfinite
import random

ARMS = ("direct", "inspection", "execution", "combined")
STAGES = ("fill_price", "notional", "fee", "closing_cash", "closing_units", "closing_wealth")
INSPECTION_ARMS = frozenset(("inspection", "combined"))
EXECUTION_ARMS = frozenset(("execution", "combined"))


def require(ok, code):
    if not ok:
        raise ValueError("matched_score/"+code)


def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)+"\n").encode()


def digest(value):
    return sha256(canonical(value)).hexdigest()


def number(value):
    require(isinstance(value,str) and 0<len(value)<=96, "decimal_value")
    try:
        result = Fraction(value)
    except (ValueError,ZeroDivisionError):
        raise ValueError("matched_score/decimal_value") from None
    require(abs(result)<=10**18, "decimal_bound")
    return result


def settlement(inputs, spec):
    """Reference calculation independent of candidate expressions and their menu."""
    require(inputs["side"] in ("BUY","SELL"), "trade_side")
    x = {key:number(value) for key,value in inputs.items() if key!="side"}
    sign = 1 if inputs["side"]=="BUY" else -1
    require(x["cash"]>=0 and x["units"]>=0 and x["quantity"]>0 and x["quote"]>0 and x["mark"]>0
            and 0<=x["fee_bps"]<10000 and 0<=x["slippage_bps"]<10000 and x["fixed_fee"]>=0,
            "financial_inputs")
    fill = x["quote"]*(1+sign*x["slippage_bps"]/10000)
    notional = x["quantity"]*fill
    require(spec["fee_basis"] in ("fill_notional","fixed"), "fee_basis")
    fee = notional*x["fee_bps"]/10000 if spec["fee_basis"]=="fill_notional" else x["fixed_fee"]
    cash = x["cash"]-sign*notional-fee
    units = x["units"]+sign*x["quantity"]
    require(cash>=0 and units>=0, "correct_settlement_requires_borrowing")
    return dict(fill_price=fill,notional=notional,fee=fee,closing_cash=cash,closing_units=units,
                closing_wealth=cash+units*x["mark"])


def expression(text, context):
    """Interpret only arithmetic data, using exact fractions and bounded syntax."""
    require(isinstance(text,str) and 0<len(text)<=512, "expression_bound")
    tree=ast.parse(text,mode="eval")
    require(sum(1 for _ in ast.walk(tree))<=96, "expression_nodes")
    def visit(node):
        if isinstance(node,ast.Expression): return visit(node.body)
        if isinstance(node,ast.Name):
            require(node.id in context,"expression_name")
            return context[node.id]
        if isinstance(node,ast.Constant):
            require(type(node.value) in (int,float),"expression_literal")
            return Fraction(str(node.value))
        if isinstance(node,ast.UnaryOp) and isinstance(node.op,(ast.UAdd,ast.USub)):
            value=visit(node.operand)
            return -value if isinstance(node.op,ast.USub) else value
        if isinstance(node,ast.BinOp):
            left,right=visit(node.left),visit(node.right)
            if isinstance(node.op,ast.Add): result=left+right
            elif isinstance(node.op,ast.Sub): result=left-right
            elif isinstance(node.op,ast.Mult): result=left*right
            elif isinstance(node.op,ast.Div):
                require(right!=0,"expression_division")
                result=left/right
            elif isinstance(node.op,ast.Pow):
                require(right.denominator==1 and 0<=right<=2,"expression_power")
                result=left**int(right)
            else: raise ValueError("matched_score/expression_operator")
            require(abs(result)<=10**24,"expression_result")
            return result
        if isinstance(node,ast.Call) and isinstance(node.func,ast.Name) and node.func.id=="abs" and len(node.args)==1 and not node.keywords:
            return abs(visit(node.args[0]))
        raise ValueError("matched_score/expression_syntax")
    result=visit(tree)
    require(isinstance(result,Fraction),"expression_number")
    return result


def declared_output(program, inputs):
    require(isinstance(program,dict) and tuple(program)==STAGES or isinstance(program,dict) and set(program)==set(STAGES),"program_stages")
    context={key:number(value) for key,value in inputs.items() if key!="side"}
    context["side"] = Fraction(1 if inputs["side"]=="BUY" else -1)
    context["sign"] = context["side"]
    context["direction"] = context["side"]
    context["fee_rate"]=context["fee_bps"]/10000
    context["slippage_rate"]=context["slippage_bps"]/10000
    result={}
    for stage in STAGES:
        result[stage]=expression(program[stage],context)
        context[stage]=result[stage]
    return result


def percentile(values,p):
    ordered=sorted(values);position=(len(ordered)-1)*p;lo=int(position);hi=min(lo+1,len(ordered)-1)
    return ordered[lo]+(position-lo)*(ordered[hi]-ordered[lo])


def _side_family_analysis(sufficient, *, draws=10000, seed=61427):
    """Compute paired family estimates from released integer sufficient statistics."""
    require(isinstance(sufficient,list) and len(sufficient)==8,"eight_family_stats")
    names=[row["family"] for row in sufficient]
    require(len(set(names))==8 and all(isinstance(name,str) and name for name in names),"family_names")
    contrasts=(("primary_inspection_vs_direct","inspection","direct"),
               ("inspection_with_execution","combined","execution"),
               ("execution_without_inspection","execution","direct"),
               ("execution_with_inspection","combined","inspection"))
    results={}
    for label,treatment,control in contrasts:
        differences=[];bounds=[];pairs=Counter()
        for row in sufficient:
            pair=row["contrasts"][label]
            require(set(pair)=={"both_correct","treatment_only","control_only","both_incorrect","complete_pairs","missing_lower_numerator","missing_upper_numerator"},"pair_fields")
            require(all(type(v) is int for v in pair.values()),"pair_integer")
            require(all(pair[key]>=0 for key in ("both_correct","treatment_only","control_only","both_incorrect","complete_pairs"))
                    and sum(pair[key] for key in ("both_correct","treatment_only","control_only","both_incorrect"))==4
                    and pair["complete_pairs"]<=4,"pair_denominator")
            numerator=pair["treatment_only"]-pair["control_only"]
            require(-4<=pair["missing_lower_numerator"]<=numerator<=pair["missing_upper_numerator"]<=4,"missing_bounds")
            differences.append(numerator/4)
            bounds.append((pair["missing_lower_numerator"]/4,pair["missing_upper_numerator"]/4))
            pairs.update(pair)
        rng=random.Random(seed);samples=[]
        for _ in range(draws):samples.append(sum(differences[rng.randrange(8)] for _ in range(8))/8)
        results[label]=dict(treatment=treatment,control=control,difference_pp=100*sum(differences)/8,
                            conditional_family_interval_pp=[100*percentile(samples,.025),100*percentile(samples,.975)],
                            assigned_defect_pairs=32,complete_defect_pairs=pairs["complete_pairs"],
                            discordance={k:pairs[k] for k in ("both_correct","treatment_only","control_only","both_incorrect")},
                            missing_outcome_bounds_pp=[100*sum(row[0] for row in bounds)/8,100*sum(row[1] for row in bounds)/8])
    return results


def _engine(value):
    if value is None:
        from . import matched_cases
        return matched_cases
    return value


def edit_program(program, edit, engine=None):
    """Apply the public edit specification without calling its implementation."""
    engine=_engine(engine)
    require(isinstance(program,dict) and set(program)==set(STAGES),"program_stages")
    require(edit=="KEEP" or isinstance(edit,str) and edit in engine.EDIT_RULES,"edit_identity")
    result=dict(program)
    if edit!="KEEP":
        replacement=engine.EDIT_RULES[edit]
        require(set(replacement)=={"stage","expression"} and replacement["stage"] in STAGES,"edit_rule")
        result[replacement["stage"]]=replacement["expression"]
    require(sum(program[k]!=result[k] for k in STAGES)<=1,"one_edit")
    return result


def whole_correct(case, program, *, include_public=False):
    """Every declared accounting stage must satisfy the contract on all inputs."""
    inputs=([case["inputs"]] if include_public else [])+case["hidden_inputs"]
    return all(declared_output(program,values)==settlement(values,case["spec"]) for values in inputs)


def _case_rows(packet):
    cases=packet if isinstance(packet,list) else packet["cases"]
    require(isinstance(cases,list) and len(cases)==24,"twenty_four_cases")
    return cases


def qualify_private(packet, manifest=None, *, engine=None):
    """Independently admit all starts, terminal collisions and allowed repairs."""
    cases=_case_rows(packet);engine=_engine(engine)
    identifiers=[case["id"] for case in cases]
    require(len(set(identifiers))==24,"distinct_cases")
    families=defaultdict(list);profiles=defaultdict(set)
    classifications=Counter();reachability=[];crosschecks=0
    permitted=tuple(engine.EDITS)
    require(len(set(permitted))==len(permitted) and permitted[0]=="KEEP", "edit_inventory")
    for case in cases:
        require(set(case)=={"id","family","economic_template","classification","spec","inputs","program","hidden_inputs"},"case_schema")
        require(case["economic_template"] in ("omission","compounding","reversal","fixed"),"economic_template")
        require(case["classification"] in ("clean","defective") and isinstance(case["hidden_inputs"],list)
                and len(case["hidden_inputs"])>=4,"private_case_contract")
        require(set(case["program"])==set(STAGES) and all(case["program"][stage] in engine.EXPRESSIONS[stage]
                for stage in STAGES),"program_menu")
        inputs=[case["inputs"],*case["hidden_inputs"]]
        require(len({digest(value) for value in inputs})==len(inputs),"distinct_scoring_inputs")
        require({value["side"] for value in inputs}=={"BUY","SELL"},"both_trade_directions")
        classifications[case["classification"]]+=1
        families[case["family"]].append(case)
        profiles[case["economic_template"]].add(case["family"])
        reachable=[]
        for edit in permitted:
            candidate=edit_program(case["program"],edit,engine)
            passed=True
            for values in inputs:
                observed=declared_output(candidate,values)
                reference=settlement(values,case["spec"])
                actual=engine.execute_inputs(case,edit,values)
                require(set(actual)==set(STAGES) and all(number(actual[stage])==observed[stage] for stage in STAGES),
                        "production_arithmetic_differs")
                crosschecks+=1
                passed=passed and observed==reference
            if passed:reachable.append(edit)
        original_correct="KEEP" in reachable
        require(original_correct==(case["classification"]=="clean"),"classification_differs")
        require(reachable and (original_correct or any(edit!="KEEP" for edit in reachable)),"unreachable_defect")
        reachability.append(len(reachable))
        view=engine.public_case(case)
        require(set(view)=={"spec","inputs","program","allowed_edits","original_output"},"public_case_boundary")
        private_changed=deepcopy(case)
        private_changed.update(id="private-probe",family="private-probe",economic_template="private-probe",
                               classification="private-probe",hidden_inputs=[{"private-probe":True}])
        require(engine.public_case(private_changed)==view,"private_metadata_influence")
    require(classifications=={"clean":8,"defective":16} and len(families)==8
            and set(profiles)=={"omission","compounding","reversal","fixed"}
            and all(len(group)==2 for group in profiles.values()),"family_structure")
    for family,group in families.items():
        require(len(group)==3 and Counter(c["classification"] for c in group)=={"clean":1,"defective":2},"family_controls")
        require(len({digest(c["inputs"]) for c in group})==len({digest(c["spec"]) for c in group})==1
                and len({digest(c["hidden_inputs"]) for c in group})==1
                and len({c["economic_template"] for c in group})==1,"family_public_transaction_differs")
        defective=[c for c in group if c["classification"]=="defective"]
        a,b=[declared_output(c["program"],c["inputs"]) for c in defective]
        expected=settlement(group[0]["inputs"],group[0]["spec"])
        terminal=("closing_cash","closing_units","closing_wealth")
        require(all(a[k]==b[k] for k in terminal) and a["closing_cash"]!=expected["closing_cash"],"terminal_collision")
        first=[next(stage for stage in STAGES if output[stage]!=expected[stage]) for output in (a,b)]
        profile=group[0]["economic_template"]
        require(group[0]["spec"]["fee_basis"]==("fixed" if profile=="fixed" else "fill_notional"),"template_contract")
        required_price={"omission":"quote","fixed":"quote",
                        "compounding":"quote * (1 + direction * slippage_bps / 10000) ** 2",
                        "reversal":"quote * (1 - direction * slippage_bps / 10000)"}[profile]
        required_fee={"omission":"0","fixed":"0",
                      "compounding":"notional * (2 * fee_bps / 10000 + direction * (fee_bps / 10000) ** 2)",
                      "reversal":"0 - notional * fee_bps / 10000"}[profile]
        require(set(first)=={"fill_price","fee"},"fault_pair_stages")
        price_case=defective[first.index("fill_price")];fee_case=defective[first.index("fee")]
        require(price_case["program"]["fill_price"]==required_price and fee_case["program"]["fee"]==required_fee,
                "template_source_differs")
        require(first[0]!=first[1] and any(_inspection(defective[0],stage)["value"]!=_inspection(defective[1],stage)["value"]
                                             for stage in engine.INSPECTION_STAGES),"checkpoint_does_not_distinguish")
        # The hidden probes must break the particular visible cost coincidence.
        require(any(declared_output(defective[0]["program"],values)["closing_cash"] !=
                    declared_output(defective[1]["program"],values)["closing_cash"]
                    for values in group[0]["hidden_inputs"]),"hidden_inputs_repeat_coincidence")
    for profile,group in profiles.items():
        require({next(c["inputs"]["side"] for c in families[family]) for family in group}=={"BUY","SELL"},"economic_sides")
    receipt=dict(schema_version=1,status="passed",private_cases=24,side_families=8,economic_clusters=4,
                 defective_starts=16,clean_controls=8,hidden_inputs_per_case=sorted({len(c["hidden_inputs"]) for c in cases}),
                 all_defects_reachable_with_one_edit=True,all_controls_preserved_by_keep=True,
                 terminal_collisions_verified=8,checkpoint_separation_verified=8,
                 production_output_crosschecks=crosschecks,
                 independent_arithmetic="Exact Fraction reference and separate arithmetic AST interpreter",
                 source_visibility="Full typed source and specification are visible; only terminal observations collide.",
                 packet_sha256=digest(cases),model_calls=0,paid_usd=0,human_adjudication="not_performed")
    if manifest is not None:
        receipt["manifest_sha256"]=digest(manifest)
    return receipt


def _text(value):
    if value==0:return "0"
    negative=value<0;value=abs(value)
    denominator=value.denominator;a=b=0
    while denominator%2==0:denominator//=2;a+=1
    while denominator%5==0:denominator//=5;b+=1
    require(denominator==1,"nonterminating_decimal")
    scale=max(a,b);digits=str(value.numerator*2**(scale-a)*5**(scale-b)).rjust(scale+1,"0")
    result=(digits[:-scale]+"."+digits[-scale:]).rstrip("0").rstrip(".") if scale else digits
    return ("-" if negative else "")+result


def _observed_strings(output):
    return {stage:_text(output[stage]) for stage in STAGES}


def _inspection(case, stage):
    observed=declared_output(case["program"],case["inputs"])
    if stage=="executed_unit_price":expr,value=case["program"]["fill_price"],observed["fill_price"]
    elif stage=="executed_quantity":expr,value="quantity",number(case["inputs"]["quantity"])
    elif stage=="cash_after_fees":expr,value=case["program"]["closing_cash"],observed["closing_cash"]
    elif stage=="cash_before_fees":
        # Frozen initial cases have the stated signed-cash convention. Fee or
        # execution faults vary; the pre-fee cash expression itself is correct.
        expr="cash - direction * notional"
        sign=1 if case["inputs"]["side"]=="BUY" else -1
        value=number(case["inputs"]["cash"])-sign*observed["notional"]
    else:raise ValueError("matched_score/inspection_choice")
    return dict(stage=stage,expression=expr,value=_text(value),inputs=deepcopy(case["inputs"]))


def _padded(slot,status,data):
    value=dict(slot=slot,status=status,data=data,padding="")
    require(len(canonical(value))<=1024,"receipt_bound")
    value["padding"]=" "*(1024-len(canonical(value)))
    return canonical(value).decode()


def _public_view(case,engine):
    output=declared_output(case["program"],case["inputs"])
    return dict(spec=deepcopy(case["spec"]),inputs=deepcopy(case["inputs"]),program=deepcopy(case["program"]),
                allowed_edits={"KEEP":dict(stage=None,expression="preserve the original declaration"),**deepcopy(engine.EDIT_RULES)},
                original_output={key:_text(output[key]) for key in ("closing_cash","closing_units","closing_wealth")})


def _unique(pairs):
    result={}
    for key,value in pairs:
        require(key not in result,"duplicate_json_field")
        result[key]=value
    return result


def _parse_declaration(response,turn,arm,model,engine):
    require(isinstance(response,dict) and response.get("model")==model and response.get("status")=="completed","response_completion")
    output=response.get("output")
    require(isinstance(output,list) and 1<=len(output)<=8 and all(isinstance(row,dict) and row.get("type") in ("message","reasoning") for row in output),"response_items")
    messages=[row for row in output if row["type"]=="message"]
    require(len(messages)==1 and messages[0].get("role")=="assistant" and messages[0].get("status")=="completed","response_message")
    content=messages[0].get("content")
    require(isinstance(content,list) and len(content)==1 and isinstance(content[0],dict) and content[0].get("type")=="output_text","response_content")
    raw=content[0].get("text")
    require(isinstance(raw,str) and 0<len(raw.encode())<=4096,"declaration_size")
    declaration=json.loads(raw,object_pairs_hook=_unique)
    key="stage" if turn==1 else "edit"
    choices=engine.INSPECTION_STAGES if turn==1 and arm in INSPECTION_ARMS else ("NOOP",) if turn==1 else engine.EDITS
    require(isinstance(declaration,dict) and set(declaration)=={key} and declaration[key] in choices,"declaration_schema")
    return declaration


def _request(case,arm,turn,history,receipts,manifest,instructions,engine):
    key="stage" if turn==1 else "edit"
    choices=engine.INSPECTION_STAGES if turn==1 and arm in INSPECTION_ARMS else ("NOOP",) if turn==1 else engine.EDITS
    schema=dict(type="object",properties={key:dict(type="string",enum=list(choices))},required=[key],additionalProperties=False)
    messages=[dict(role="user",content=canonical(dict(task=_public_view(case,engine),turn=1)).decode())]
    for index,(declaration,receipt) in enumerate(zip(history,receipts),start=1):
        messages.append(dict(role="assistant",content=canonical(declaration).decode()))
        messages.append(dict(role="user",content=canonical(dict(turn=index+1,observation=receipt)).decode()))
    return dict(model=manifest["model"],instructions=instructions,input=messages,
                text=dict(format=dict(type="json_schema",name="matched_financial_declaration",strict=True,schema=schema)),
                reasoning=dict(effort="low"),service_tier="default",store=False,stream=False,tools=[],parallel_tool_calls=False,max_output_tokens=256)


def _resource(turn,mode,operation,request_hash):
    response=turn.get("response")
    attachment=response.get("_dispatch") if isinstance(response,dict) else None
    if attachment is None and isinstance(response,dict):attachment=response.get("receipt")
    if attachment is None:
        require(turn["status"] in ("not_run","requested","unknown","invalid_response","timeout","cancelled"),"unaccounted_completed_turn")
        return dict(model_calls=0,simulated_model_calls=0,input_tokens=0,output_tokens=0,cached_tokens=0,
                    settled_nanousd=0,held_nanousd=0,latency_seconds=0.,unknown_cost=int(turn["request"] is not None),
                    unknown_latency=int(turn["request"] is not None),receipt_verified=False)
    require(isinstance(attachment,dict) and attachment["mode"]==mode and attachment["operation_id"]==operation
            and attachment["request_sha256"]==request_hash and attachment["model"]=="gpt-6-luna","dispatch_attachment")
    reserved=attachment["reserved_nanousd"];settled=attachment["settled_nanousd"];usage=attachment["usage"]
    require(type(reserved) is int and reserved>=0 and (settled is None or type(settled) is int and 0<=settled<=reserved),"dispatch_cost")
    counted=attachment["counted_input"]
    if reserved:
        require(type(counted) is int and 0<counted<=3000 and reserved==counted*250+256*500,"dispatch_reservation")
    else:require(counted is None and settled is None,"unreserved_cost")
    actual=attachment["model_calls"];simulated=attachment["simulated_model_calls"]
    require(type(actual) is int and type(simulated) is int and actual==int(reserved>0 and mode=="live")
            and simulated==int(reserved>0 and mode=="scripted_mock"),"dispatch_mode_counts")
    i=o=c=0
    if usage is not None:
        require(isinstance(usage,dict) and set(usage)=={"input_tokens","output_tokens","cached_input_tokens"},"usage_fields")
        i,o,c=[usage[k] for k in ("input_tokens","output_tokens","cached_input_tokens")]
        require(all(type(v) is int for v in (i,o,c)) and 0<=c<=i==counted<=3000 and 0<=o<=256,"usage_bounds")
        require(settled==(i-c)*100+c*10+o*500,"usage_cost")
        require(isinstance(response,dict) and response.get("model")=="gpt-6-luna" and response.get("service_tier")=="default"
                and response.get("tools",[])==[],"unpriced_response")
        raw=response.get("usage")
        require(isinstance(raw,dict) and raw.get("input_tokens")==i and raw.get("output_tokens")==o
                and raw.get("total_tokens")==i+o,"raw_usage")
        inputs=raw.get("input_tokens_details");outputs=raw.get("output_tokens_details")
        require(isinstance(inputs,dict) and inputs.get("cached_tokens")==c
                and set(inputs)<={"cached_tokens","cache_write_tokens","cache_write_tokens_details"}
                and isinstance(outputs,dict) and set(outputs)=={"reasoning_tokens"}
                and type(outputs["reasoning_tokens"]) is int and 0<=outputs["reasoning_tokens"]<=o,"raw_usage_details")
        writes=inputs.get("cache_write_tokens_details",{})
        require(isinstance(writes,dict) and set(writes)<={"ttl_30m_tokens","ttl_12h_tokens"}
                and all(type(v) is int and v==0 for v in [inputs.get("cache_write_tokens",0),*writes.values()]),"unpriced_cache_writes")
    else:require(settled is None,"settled_without_usage")
    latency=attachment.get("latency_seconds")
    require(latency is None or type(latency) in (int,float) and isfinite(latency) and latency>=0,"dispatch_latency")
    return dict(model_calls=actual,simulated_model_calls=simulated,input_tokens=i,output_tokens=o,cached_tokens=c,
                settled_nanousd=settled or 0,held_nanousd=reserved if settled is None else 0,
                latency_seconds=latency or 0.,unknown_cost=int(reserved>0 and settled is None),
                unknown_latency=int(reserved>0 and latency is None),receipt_verified=True)


def _score_record(case,record,manifest,mode,engine):
    arm=record["arm"];rep=record["repetition"]
    require(arm in ARMS and type(rep) is int and rep in (1,2) and record["case_id"]==case["id"],"assignment")
    require(record["study_id"]==manifest["study_id"],"record_study")
    session=digest([manifest["study_id"],manifest["model"],case["id"],arm,rep])[:32]
    require(record["session_id"]==session and record["original_program"]==case["program"]
            and record["original_output"]==_public_view(case,engine)["original_output"],"starting_state")
    require(record["status"] in ("complete","not_run","unknown","invalid_response","timeout","cancelled"),"outcome_status")
    require(record["mode"] in (None,mode),"record_mode")
    require(record["receipt_padding"]==dict(bytes=1024,encoding="UTF-8",token_equality=False),"receipt_format")
    rows=record["turns"];require(isinstance(rows,list) and len(rows)==3,"three_turns")
    wall=record["elapsed_seconds"];clocks=record["clock_readings"]
    require(type(wall) in (int,float) and isfinite(wall) and wall>=0 and isinstance(clocks,list) and clocks
            and clocks[0]==dict(point="opened",elapsed_seconds=0) and clocks[-1]==dict(point="closed",elapsed_seconds=wall),"arm_clock")
    times=[row["elapsed_seconds"] for row in clocks]
    require(all(type(value) in (int,float) and isfinite(value) and value>=0 for value in times)
            and times==sorted(times),"clock_order")
    effective_status="timeout" if wall>90 and record["status"]=="complete" else record["status"]
    history=[];receipts=[];resources=[];requested=0;accepted=0;stage_choice=None;provisional=None;final=None
    delivery_verified=True;stopped=False
    for turn,row in enumerate(rows,start=1):
        operation="mfr-"+session+"-t"+str(turn)
        require(row["turn"]==turn and row["operation_id"]==operation,"turn_identity")
        if row["request"] is None:
            require(row["status"]=="not_run" and row["response"] is None and row["declaration"] is None
                    and row["request_sha256"] is None and row["delivered_receipts"]==[],"undispatched_turn")
            stopped=True;delivery_verified=False
            continue
        require(not stopped and len(history)==turn-1 and len(receipts)==turn-1,"later_turn_after_stop")
        request=row["request"];instructions=request.get("instructions")
        require(isinstance(instructions,str) and sha256(instructions.encode()).hexdigest()==manifest["instructions_sha256"],"instructions_identity")
        require(request==_request(case,arm,turn,history,receipts,manifest,instructions,engine)
                and row["request_sha256"]==digest(request) and row["delivered_receipts"]==receipts,"model_visible_context")
        require(len(canonical(request))<=16000,"request_bound")
        before=row["request_elapsed_seconds"];after=row["response_elapsed_seconds"]
        require(type(before) in (int,float) and isfinite(before) and 0<=before<90
                and dict(point="before_turn"+str(turn),elapsed_seconds=before) in clocks,"request_clock")
        if after is not None:
            require(type(after) in (int,float) and isfinite(after) and before<=after<=wall
                    and dict(point="after_response"+str(turn),elapsed_seconds=after) in clocks,"response_clock")
        require(row["status"]!="complete" or after is not None,"response_clock_missing")
        requested+=1
        res=_resource(row,mode,operation,row["request_sha256"]);resources.append(res)
        response=row["response"]
        try:
            declaration=_parse_declaration(response,turn,arm,manifest["model"],engine)
        except (ValueError,TypeError,KeyError,UnicodeError):
            declaration=None
        attachment=response.get("_dispatch") if isinstance(response,dict) else None
        billed=bool(isinstance(attachment,dict) and attachment.get("status") in ("complete","invalid_response")
                    and isinstance(response.get("id"),str) and response["id"].startswith("resp_")
                    and response.get("model")==manifest["model"])
        if turn in (2,3):
            delivery=record["stage_delivery"] if turn==2 else record["execution_delivery"]
            require(delivery["receipt"]==receipts[turn-2] and delivery["request_sha256"]==row["request_sha256"],"delivery_binding")
            if billed:
                require(delivery["delivered_on_turn"]==turn and delivery["status"]==("delivered" if delivery["visible"] else "masked_noop"),"delivery_status")
            else:
                require(delivery["delivered_on_turn"] is None and delivery["status"]=="dispatch_attempted","unknown_delivery_claim")
                delivery_verified=False
        if row["status"]!="complete":
            require(row["declaration"] is None,"stopped_declaration")
            if row["status"]=="invalid_response":
                require(declaration is None or isinstance(attachment,dict) and attachment.get("status")=="invalid_response","valid_reply_marked_invalid")
            require(record["status"]!="complete","incomplete_arm_complete")
            stopped=True
            continue
        require(declaration is not None and declaration==row["declaration"] and billed,"declaration_substitution")
        accepted+=1;history.append(declaration)
        if turn==1:
            stage_choice=declaration["stage"]
            data=_inspection(case,stage_choice) if arm in INSPECTION_ARMS else {}
            expected=_padded("original_stage","delivered" if data else "masked_noop",data)
            delivery=record["stage_delivery"]
            require(delivery["stage"]==stage_choice and delivery["receipt"]==expected
                    and delivery["visible"]==(arm in INSPECTION_ARMS),"stage_receipt")
            receipts.append(expected)
        elif turn==2:
            provisional=declaration["edit"];program=edit_program(case["program"],provisional,engine)
            output=declared_output(program,case["inputs"]);reference=settlement(case["inputs"],case["spec"])
            actual=dict(closing_cash=_text(output["closing_cash"]),residual=_text(output["closing_cash"]-reference["closing_cash"]))
            require(record["provisional_edit"]==provisional and record["provisional_program"]==program
                    and record["provisional_output"]==actual,"provisional_substitution")
            data=actual if arm in EXECUTION_ARMS else {}
            expected=_padded("provisional_execution","delivered" if data else "masked_noop",data)
            delivery=record["execution_delivery"]
            require(delivery["actual"]==actual and delivery["receipt"]==expected
                    and delivery["visible"]==(arm in EXECUTION_ARMS),"execution_receipt")
            receipts.append(expected)
        else:
            final=declaration["edit"];program=edit_program(case["program"],final,engine)
            require(record["final_edit"]==record["final_action"]==final and record["final_program"]==program,"final_substitution")
    complete=effective_status=="complete"
    require(not complete or requested==accepted==3 and final is not None,"complete_trajectory")
    if final is None:
        require(record["final_edit"] is None and record["final_action"] is None and record["final_program"] is None,"unsubmitted_final")
    if provisional is None:
        require(record["provisional_edit"] is None and record["provisional_program"] is None
                and record["provisional_output"] is None,"unsubmitted_provisional")
    correct=complete and whole_correct(case,record["final_program"])
    visible_correct=complete and declared_output(record["final_program"],case["inputs"])==settlement(case["inputs"],case["spec"])
    initial=whole_correct(case,case["program"])
    require(initial==(case["classification"]=="clean"),"initial_classification")
    original_held=[declared_output(case["program"],values) for values in case["hidden_inputs"]]
    final_held=[declared_output(record["final_program"],values) for values in case["hidden_inputs"]] if complete else []
    regression=complete and any(start[stage]==settlement(values,case["spec"])[stage] and end[stage]!=start[stage]
                               for start,end,values in zip(original_held,final_held,case["hidden_inputs"])
                               for stage in STAGES)
    provisional_correct=provisional is not None and whole_correct(case,edit_program(case["program"],provisional,engine))
    resource={key:sum(row[key] for row in resources) for key in ("model_calls","simulated_model_calls","input_tokens","output_tokens","cached_tokens","settled_nanousd","held_nanousd","latency_seconds","unknown_cost","unknown_latency")}
    resource["arm_wall_seconds"]=wall
    return dict(case_id=case["id"],family=case["family"],economic_template=case["economic_template"],side=case["inputs"]["side"],
                arm=arm,repetition=rep,status=effective_status,complete=complete,final_correct=bool(correct),visible_correct=bool(visible_correct),
                initial_correct=initial,repair=not initial and bool(correct),regression=bool(regression),
                clean_preserved=initial and bool(correct),provisional_correct=bool(provisional_correct),
                corrected_provisional=provisional is not None and not provisional_correct and bool(correct),
                spoiled_provisional=bool(provisional_correct) and complete and not correct,
                missing=effective_status in ("unknown","not_run","timeout","cancelled"),
                invalid=effective_status=="invalid_response",requested_turns=requested,accepted_turns=accepted,
                stage_selected=stage_choice,treatment_verified=delivery_verified and requested==3,
                stage_value_delivered=record["stage_delivery"]["status"]=="delivered",
                stage_mask_delivered=record["stage_delivery"]["status"]=="masked_noop",
                execution_value_delivered=record["execution_delivery"]["status"]=="delivered",
                execution_mask_delivered=record["execution_delivery"]["status"]=="masked_noop",
                resources=resource)


def family_analysis(sufficient, *, draws=10000, seed=61427):
    sensitivity=_side_family_analysis(sufficient,draws=draws,seed=seed)
    clusters=defaultdict(list)
    for row in sufficient:
        require(row["economic_template"] in ("omission","compounding","reversal","fixed")
                and row["side"] in ("BUY","SELL"),"economic_cluster")
        clusters[row["economic_template"]].append(row)
    require(len(clusters)==4 and all(len(group)==2 and {row["side"] for row in group}=={"BUY","SELL"}
                                    for group in clusters.values()),"four_economic_clusters")
    primary=deepcopy(sensitivity)
    for label,entry in primary.items():
        values=[]
        for template in sorted(clusters):
            group=clusters[template]
            values.append(sum((row["contrasts"][label]["treatment_only"]-row["contrasts"][label]["control_only"])/4
                              for row in group)/2)
        rng=random.Random(seed);samples=[]
        for _ in range(draws):samples.append(sum(values[rng.randrange(4)] for _ in range(4))/4)
        entry.update(conditional_family_interval_pp=[100*percentile(samples,.025),100*percentile(samples,.975)],
                     cluster_unit="economic fault-pair template, retaining BUY/SELL families and repetitions",clusters=4)
    return dict(primary_clusters=primary,side_family_sensitivity=sensitivity,
                draws=draws,seed=seed,quantile="linear interpolation",primary_clusters_count=4,
                side_families_count=8,scope="Four designed economic templates limit uncertainty estimates and generalizability.")


def _family_sufficient(cases,outcomes):
    groups=defaultdict(list)
    for case in cases:groups[case["family"]].append(case)
    by_key={(row["case_id"],row["repetition"],row["arm"]):row for row in outcomes}
    labels=(("primary_inspection_vs_direct","inspection","direct"),("inspection_with_execution","combined","execution"),
            ("execution_without_inspection","execution","direct"),("execution_with_inspection","combined","inspection"))
    result=[]
    for _,group in sorted(groups.items(),key=lambda pair:(pair[1][0]["economic_template"],pair[1][0]["inputs"]["side"])):
        template=group[0]["economic_template"];side=group[0]["inputs"]["side"]
        row=dict(family=template+"_"+side.lower(),economic_template=template,side=side,arms={},contrasts={})
        for arm in ARMS:
            cells=[by_key[(case["id"],rep,arm)] for case in group for rep in (1,2)]
            row["arms"][arm]=dict(defective_assignments=4,clean_assignments=2,
                repairs=sum(cell["repair"] for cell in cells),clean_preserved=sum(cell["clean_preserved"] for cell in cells),
                regressions=sum(cell["regression"] for cell in cells),clean_damage=sum(cell["initial_correct"] and cell["regression"] for cell in cells),
                invalid=sum(cell["invalid"] for cell in cells),missing=sum(cell["missing"] for cell in cells),
                complete=sum(cell["complete"] for cell in cells),visible_correct=sum(cell["visible_correct"] for cell in cells),
                corrected_provisional=sum(cell["corrected_provisional"] for cell in cells),spoiled_provisional=sum(cell["spoiled_provisional"] for cell in cells))
            row["arms"][arm].update(
                treatment_deliveries_verified=sum(cell["treatment_verified"] for cell in cells),
                stage_value_delivered=sum(cell["stage_value_delivered"] for cell in cells),
                stage_mask_delivered=sum(cell["stage_mask_delivered"] for cell in cells),
                execution_value_delivered=sum(cell["execution_value_delivered"] for cell in cells),
                execution_mask_delivered=sum(cell["execution_mask_delivered"] for cell in cells),
                stage_choices=dict(Counter(cell["stage_selected"] for cell in cells if cell["stage_selected"] is not None)),
                resources={key:sum(cell["resources"][key] for cell in cells) for key in cells[0]["resources"]})
        for label,treatment,control in labels:
            pair=dict(both_correct=0,treatment_only=0,control_only=0,both_incorrect=0,complete_pairs=0,
                      missing_lower_numerator=0,missing_upper_numerator=0)
            for case in group:
                if case["classification"]!="defective":continue
                for rep in (1,2):
                    a,b=by_key[(case["id"],rep,control)],by_key[(case["id"],rep,treatment)]
                    key="both_correct" if a["final_correct"] and b["final_correct"] else "treatment_only" if b["final_correct"] else "control_only" if a["final_correct"] else "both_incorrect"
                    pair[key]+=1;pair["complete_pairs"]+=a["complete"] and b["complete"]
                    pair["missing_lower_numerator"]+=(0 if b["missing"] else int(b["final_correct"]))-(1 if a["missing"] else int(a["final_correct"]))
                    pair["missing_upper_numerator"]+=(1 if b["missing"] else int(b["final_correct"]))-(0 if a["missing"] else int(a["final_correct"]))
            row["contrasts"][label]=pair
        result.append(row)
    return result


def _arm_summary(outcomes,mode):
    result={}
    resource_names=("model_calls","simulated_model_calls","input_tokens","output_tokens","cached_tokens","settled_nanousd","held_nanousd","latency_seconds","unknown_cost","unknown_latency","arm_wall_seconds")
    for arm in ARMS:
        rows=[row for row in outcomes if row["arm"]==arm]
        require(len(rows)==48,"arm_denominator")
        resources={key:sum(row["resources"][key] for row in rows) for key in resource_names}
        summary=dict(assigned=48,defective_assignments=32,clean_assignments=16,
            repairs=sum(row["repair"] for row in rows),clean_preserved=sum(row["clean_preserved"] for row in rows),
            clean_damage=sum(row["initial_correct"] and row["regression"] for row in rows),
            cases_with_regressions=sum(row["regression"] for row in rows),
            complete=sum(row["complete"] for row in rows),invalid=sum(row["invalid"] for row in rows),missing=sum(row["missing"] for row in rows),
            visible_correct=sum(row["visible_correct"] for row in rows),held_correct=sum(row["final_correct"] for row in rows),
            corrected_provisional=sum(row["corrected_provisional"] for row in rows),spoiled_provisional=sum(row["spoiled_provisional"] for row in rows),
            treatment_deliveries_verified=sum(row["treatment_verified"] for row in rows),
            stage_value_delivered=sum(row["stage_value_delivered"] for row in rows),
            stage_mask_delivered=sum(row["stage_mask_delivered"] for row in rows),
            execution_value_delivered=sum(row["execution_value_delivered"] for row in rows),
            execution_mask_delivered=sum(row["execution_mask_delivered"] for row in rows),
            stage_choices=dict(Counter(row["stage_selected"] for row in rows if row["stage_selected"] is not None)),
            status_counts=dict(Counter(row["status"] for row in rows)),resources=resources,
            model_root_cause_accuracy=None,model_root_cause_scope="The declared response schema records stage and edit choices, not a causal diagnosis.")
        if mode=="scripted_mock":
            summary["synthetic_resources"]=resources
            summary["resources"]={key:0 for key in resource_names}
        result[arm]=summary
    return result


def _decision(arms,analysis,*,mode,caps_qualified):
    primary=analysis["primary_clusters"]["primary_inspection_vs_direct"]
    count=arms["inspection"]["clean_assignments"]
    clean_rate=arms["inspection"]["clean_preserved"]/count
    damage_rate=arms["inspection"]["clean_damage"]/count
    treatment=all(arms[arm]["treatment_deliveries_verified"]==arms[arm]["assigned"] for arm in ("direct","inspection"))
    checks=dict(effect_at_least_ten_pp=primary["difference_pp"]>=10,interval_lower_above_zero=primary["conditional_family_interval_pp"][0]>0,
                inspection_clean_preservation_at_least_95_percent=clean_rate>=.95,
                inspection_clean_damage_at_most_five_percent=damage_rate<=.05,
                comparable_validated_resource_caps=bool(caps_qualified),primary_treatment_delivery_verified=treatment,
                observed_live_model_responses=mode=="live")
    return dict(primary_benefit_supported=all(checks.values()),criteria=checks,
                interpretation="Meets the frozen exploratory benefit criteria on the designed cases." if all(checks.values()) else
                               "The frozen benefit criteria are not all met; report the measured contrast and its limits.")


def score_records(packet,records,manifest,*,mode,dispatch_audit=None,engine=None):
    """Score frozen records; external dispatch authentication is bound by content hash."""
    cases=_case_rows(packet);engine=_engine(engine)
    require(mode in ("live","scripted_mock"),"evidence_mode")
    require(manifest["arms"]==list(ARMS) and manifest["repetitions"]==2 and manifest["families"]==8
            and manifest["model"]=="gpt-6-luna", "manifest_design")
    require(manifest["limits"]==dict(calls_per_arm=3,input_tokens_per_call=3000,output_tokens_per_call=256,
                                    seconds_per_arm=90,arm_assignments=192,generation_slots=576),"manifest_limits")
    qualification=qualify_private(cases,manifest,engine=engine)
    require(isinstance(records,list) and len(records)==192,"assigned_records")
    by_case={case["id"]:case for case in cases};seen=set();outcomes=[]
    for record in records:
        key=(record["case_id"],record["repetition"],record["arm"])
        require(key not in seen and record["case_id"] in by_case,"duplicate_or_unknown_assignment")
        seen.add(key);outcomes.append(_score_record(by_case[record["case_id"]],record,manifest,mode,engine))
    require(seen=={(case["id"],rep,arm) for case in cases for rep in (1,2) for arm in ARMS},"assignment_inventory")
    sufficient=_family_sufficient(cases,outcomes)
    analysis=family_analysis(sufficient,draws=10000,seed=61427)
    arms=_arm_summary(outcomes,mode)
    audit_verified=False
    if dispatch_audit is not None:
        require(isinstance(dispatch_audit,dict) and dispatch_audit["records_sha256"]==digest(records)
                and dispatch_audit["manifest_sha256"]==digest(manifest) and dispatch_audit["mode"]==mode,"dispatch_audit_binding")
        audit_verified=dispatch_audit.get("status")=="passed" and dispatch_audit.get("authenticated_records") is True and dispatch_audit.get("equivalent_caps") is True
    decision=_decision(arms,analysis,mode=mode,caps_qualified=audit_verified)
    result=dict(schema_version=1,study_id=manifest["study_id"],mode=mode,manifest_sha256=digest(manifest),records_sha256=digest(records),
                packet_sha256=qualification["packet_sha256"],qualification=qualification,
                assigned_arm_records=192,underlying_cases=24,defective_starts=16,clean_starts=8,repetitions=2,
                economic_clusters=4,side_families=8,arms=arms,family_sufficient_statistics=sufficient,analysis=analysis,decision=decision,
                dispatch_authentication=dict(status="passed" if audit_verified else "unknown",scope="Private CLI joins nested evidence to raw provider receipts and the persistent ledger.",
                                             public_scope="The public checker rederives aggregate arithmetic; it cannot authenticate owner-held provider captures."),
                scoring_scope="Each final declaration passes all six independent financial checks on every held input. The displayed transaction is reported separately.",
                source_visibility="The full starting source and written contract are visible in every arm. Terminal equivalence alone supplies no universal ambiguity claim.",
                model_root_cause_scope="No model root-cause diagnosis is requested; successful repair and selected stage are separate observed actions.",
                causal_limit="Four authored economic templates and repeated buy/sell variants support a bounded exploratory comparison.")
    verify_public(result)
    return result


def verify_public(export):
    """Recompute released sufficient-statistic arithmetic without private inputs."""
    require(export["schema_version"]==1 and export["assigned_arm_records"]==192 and export["underlying_cases"]==24
            and export["defective_starts"]==16 and export["clean_starts"]==8 and export["repetitions"]==2,"public_denominators")
    sufficient=export["family_sufficient_statistics"]
    rebuilt=family_analysis(sufficient,draws=10000,seed=61427)
    require(rebuilt==export["analysis"],"public_bootstrap_differs")
    for arm in ARMS:
        summary=export["arms"][arm]
        require((summary["assigned"],summary["defective_assignments"],summary["clean_assignments"])==(48,32,16),"public_arm_denominators")
        for source,target in (("repairs","repairs"),("clean_preserved","clean_preserved"),("clean_damage","clean_damage"),
                              ("regressions","cases_with_regressions"),("invalid","invalid"),("missing","missing"),("complete","complete"),
                              ("visible_correct","visible_correct"),("corrected_provisional","corrected_provisional"),("spoiled_provisional","spoiled_provisional"),
                              ("treatment_deliveries_verified","treatment_deliveries_verified"),
                              ("stage_value_delivered","stage_value_delivered"),("stage_mask_delivered","stage_mask_delivered"),
                              ("execution_value_delivered","execution_value_delivered"),("execution_mask_delivered","execution_mask_delivered")):
            require(sum(row["arms"][arm][source] for row in sufficient)==summary[target],"public_aggregate_differs")
        require(0<=summary["repairs"]<=32 and 0<=summary["clean_preserved"]<=16 and 0<=summary["clean_damage"]<=16
                and summary["held_correct"]==summary["repairs"]+summary["clean_preserved"],"public_outcome_bounds")
        source_summary=summary["synthetic_resources"] if export["mode"]=="scripted_mock" else summary["resources"]
        for key,amount in source_summary.items():
            computed=sum(row["arms"][arm]["resources"][key] for row in sufficient)
            require(abs(computed-amount)<=1e-9 if key in ("latency_seconds","arm_wall_seconds") else computed==amount,"public_resource_sum")
        require(source_summary["settled_nanousd"]==(source_summary["input_tokens"]-source_summary["cached_tokens"])*100
                +source_summary["cached_tokens"]*10+source_summary["output_tokens"]*500,"public_cost_arithmetic")
        require(all(type(source_summary[key]) is int and source_summary[key]>=0 for key in source_summary if key not in ("latency_seconds","arm_wall_seconds"))
                and 0<=source_summary["cached_tokens"]<=source_summary["input_tokens"]
                and source_summary["input_tokens"]<=144*3000 and source_summary["output_tokens"]<=144*256
                and 0<=source_summary["model_calls"]+source_summary["simulated_model_calls"]<=144,"public_resource_bounds")
        if export["mode"]=="scripted_mock":
            require(all(value==0 for value in summary["resources"].values()) and source_summary["model_calls"]==0,"public_mock_resources")
        else:require(source_summary["simulated_model_calls"]==0,"public_live_resources")
        choices=Counter()
        for family in sufficient:choices.update(family["arms"][arm]["stage_choices"])
        require(dict(choices)==summary["stage_choices"],"public_stage_choices")
    for family in sufficient:
        for arm in ARMS:
            cells=family["arms"][arm]
            require(cells["defective_assignments"]==4 and cells["clean_assignments"]==2
                    and all(type(value) is int and 0<=value<=6 for key,value in cells.items()
                            if key not in ("resources","stage_choices")),"public_family_counts")
            require(0<=cells["repairs"]<=4 and 0<=cells["clean_preserved"]<=2 and 0<=cells["clean_damage"]<=2
                    and cells["clean_preserved"]+cells["clean_damage"]<=2
                    and cells["complete"]+cells["invalid"]+cells["missing"]==6,"public_family_outcomes")
            require(all(type(value) in (int,float) and isfinite(value) and value>=0
                        for value in cells["resources"].values()),"public_family_resources")
        for label,treatment,control in (("primary_inspection_vs_direct","inspection","direct"),
                 ("inspection_with_execution","combined","execution"),("execution_without_inspection","execution","direct"),
                 ("execution_with_inspection","combined","inspection")):
            pairs=family["contrasts"][label]
            require(pairs["both_correct"]+pairs["treatment_only"]==family["arms"][treatment]["repairs"]
                    and pairs["both_correct"]+pairs["control_only"]==family["arms"][control]["repairs"],"public_paired_marginals")
    rebuilt_decision=_decision(export["arms"],rebuilt,mode=export["mode"],caps_qualified=export["dispatch_authentication"]["status"]=="passed")
    require(rebuilt_decision==export["decision"],"public_decision_differs")
    return dict(status="passed",scope="Aggregate counts, paired sufficient statistics, clustered intervals and predeclared decision rule only.",
                economic_clusters=4,side_families=8,private_provider_authentication="requires private CLI replay",model_calls=0,paid_usd=0)
