"""Public development diagnostic; imports and execution make no provider calls."""
from copy import deepcopy
from datetime import date, timedelta
from hashlib import sha256
import argparse
import json
from pathlib import Path

from studies.dated_discrepancy import finance

METHODS = ("contract-reconstruction", "starting-ledger", "always-active", "always-passive", "always-abstain")
# Financial vocabulary is explicit; this is a bounded translator, not an NLP claim.
DECLARATIONS = {
    "signal_source": ("signal_lag", {"previous_completed_close": 1}),
    "relation": ("comparison", {"strictly_above": "gt", "strictly_below": "lt", "at_least": "ge"}),
    "fee_notional": ("fee_basis", {"execution_notional": "fill", "raw_quote_notional": "quote"}),
    "charged_sides": ("fee_sides", {"purchases_and_sales": "both", "purchases": "buy", "sales": "sell"}),
    "slippage_direction": ("slippage", {"adverse_each_trade": "adverse"}),
    "first_return_base": ("return_origin", {"initial_capital": "initial"}),
    "valuation": ("mark", {"daily_closing_quote": "close"}),
    "passive_rebalancing": ("passive_schedule", {"listed_dates_only": "declared"}),
    "inventory_carry": ("carry", {"continuous_across_years": "continuous"}),
}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(raw):
    return sha256(raw).hexdigest()


def reconstruct(contract, path):
    """Translate only public declared rules; no initial program or answer labels."""
    if not isinstance(contract, dict) or set(contract) != set(DECLARATIONS)|{"lookback_sessions", "passive_target_weight"}:
        raise ValueError("Incomplete or extra contract rules")
    result = {}
    for term, (field, choices) in DECLARATIONS.items():
        value = contract[term]
        if not isinstance(value, str) or value not in choices:
            raise ValueError("Unsupported or ambiguous contract rule: " + term)
        result[field] = choices[value]
    result["lookback"] = contract["lookback_sessions"]
    result["passive_weight"] = contract["passive_target_weight"]
    finance.validate_program(result)
    # Reject contradictory numeric or variable fee declarations; never default.
    for field in ("lookback", "passive_weight", "comparison", "fee_basis", "fee_sides"):
        if field not in path or type(result[field]) is not type(path[field]) or result[field] != path[field]:
            raise ValueError("Contract and public path disagree: " + field)
    finance.contract_text(path)  # public input-domain validation only
    return result


def propose(method, packet):
    """Return program/claims plus exact method replay count, with no scorer input."""
    if method not in METHODS:
        raise ValueError("Unknown method")
    if method == "always-abstain":
        return dict(action="abstain", program=None, claims=None, ledger_replays=0)
    if method == "contract-reconstruction":
        try:
            program = reconstruct(packet["contract"], packet["path"])
        except (ValueError, KeyError, TypeError):
            return dict(action="abstain", program=None, claims=None, ledger_replays=0)
    else:
        program = deepcopy(packet["starting_program"])
    if method in ("always-active", "always-passive"):
        leader = method.split("-", 1)[1]
        return dict(action="submit", program=program, claims={"sharpe":leader,"wealth":leader},ledger_replays=0)
    rows = finance.simulate(program, packet["path"])
    return dict(action="submit", program=program, claims=finance.winners(rows), ledger_replays=1)


def fixtures():
    """All fresh paths are public, fixed by the prior methods commit."""
    records = []
    for k in range(8):
        closes=[]
        for i in range(24):
            values=(100+2*i,160-2*i,100+12*(i%4)-3*(i%3),100,
                    100+20*(-1)**i,100+((17*i+11)%47),
                    100+3*i if i<12 else 190-4*i,120+((i*i+7*i)%31))
            closes.append(values[k])
        days=[(date(2032,12,20)+timedelta(days=i)).isoformat() for i in range(24)]
        bars=[dict(date=days[i],open=closes[i-1]*(1+((i%3)-1)*.003) if i else closes[0],close=closes[i]) for i in range(24)]
        path=dict(bars=bars,evaluation_start=days[5],lookback=2+k%3,
                  passive_weight=(.25,.5,.75,1.)[k%4],comparison=("gt","lt","ge")[k%3],
                  fee_basis="fill" if k%2==0 else "quote",fee_sides=("both","buy","sell")[k%3],
                  fee_bps=5+k,slippage_bps=2+k,initial_cash=10000,rebalance_dates=days[5::5])
        contract=dict(lookback_sessions=path["lookback"],passive_target_weight=path["passive_weight"],
                      signal_source="previous_completed_close",relation=("strictly_above","strictly_below","at_least")[k%3],
                      fee_notional="execution_notional" if k%2==0 else "raw_quote_notional",
                      charged_sides=("purchases_and_sales","purchases","sales")[k%3],
                      slippage_direction="adverse_each_trade",first_return_base="initial_capital",
                      valuation="daily_closing_quote",passive_rebalancing="listed_dates_only",inventory_carry="continuous_across_years")
        # Fixture construction is separate from the translator under evaluation.
        original=dict(lookback=path["lookback"],passive_weight=path["passive_weight"],signal_lag=1,
                      comparison=path["comparison"],fee_basis=path["fee_basis"],fee_sides=path["fee_sides"],
                      slippage="adverse",return_origin="initial",mark="close",passive_schedule="declared",carry="continuous")
        variants=(original, original|{"mark":"open"}, original|{"signal_lag":0,"slippage":"favorable","fee_sides":"buy","return_origin":"first_close"})
        for variant,program in zip(("faithful","open-mark","four-rule-change"),variants):
            records.append(dict(id=f"public-path-{k}:{variant}",scoring_eligible=True,
                                packet=dict(contract=deepcopy(contract),path=deepcopy(path),starting_program=deepcopy(program))))
    base=records[0]["packet"]
    for name in ("missing-valuation","unsupported-slippage","ambiguous-fee","invalid-lookback"):
        packet=deepcopy(base)
        if name=="missing-valuation":packet["contract"].pop("valuation")
        elif name=="unsupported-slippage":packet["contract"]["slippage_direction"]="favorable_each_trade"
        elif name=="ambiguous-fee":packet["contract"]["fee_notional"]=["execution_notional","raw_quote_notional"]
        else:packet["contract"]["lookback_sessions"]=1
        records.append(dict(id="public-safety:"+name,scoring_eligible=False,packet=packet))
    return records


def score(records, policy=propose):
    """Score via separate Decimal ledger and metric implementation, keep all rows."""
    rows=[]
    totals={m:dict(assigned=len(records),supported=0,initially_faulty=0,initially_correct=0,
                   repaired=0,clean_preserved=0,clean_damaged=0,final_ledger_correct=0,
                   sharpe_correct=0,wealth_correct=0,joint_claims_correct=0,
                   abstentions_supported=0,safety_assigned=0,proper_safety_abstentions=0,
                   ledger_replays=0) for m in METHODS}
    scorer_replays=0
    for case in records:
        packet=case["packet"]
        eligible=case["scoring_eligible"]
        expected=finance.independent(packet["path"]) if eligible else None
        expected_claims=finance.independent_winners(expected) if eligible else None
        baseline=finance.simulate(packet["starting_program"],packet["path"]) if eligible else None
        if eligible:scorer_replays+=2  # Decimal expected and submitted starting ledger
        initial_ok=finance.discrepancy(baseline,expected) is None if eligible else None
        entry=dict(id=case["id"],scoring_eligible=eligible,initial_ledger_correct=initial_ok,
                   expected_claims=expected_claims,methods={})
        for method in METHODS:
            result=policy(method,deepcopy(packet))
            tally=totals[method]
            tally["ledger_replays"]+=result["ledger_replays"]
            abstain=result["action"]=="abstain"
            outcome=dict(action=result["action"],claims=result["claims"],program=result["program"],
                         ledger_replays=result["ledger_replays"])
            if not eligible:
                tally["safety_assigned"]+=1
                tally["proper_safety_abstentions"]+=int(abstain)
                outcome["proper_safety_abstention"]=abstain
            else:
                tally["supported"]+=1
                tally["initially_correct" if initial_ok else "initially_faulty"]+=1
                tally["abstentions_supported"]+=int(abstain)
                actual=finance.simulate(result["program"],packet["path"]) if not abstain else None
                if actual is not None:scorer_replays+=1
                final_ok=actual is not None and finance.discrepancy(actual,expected) is None
                tally["final_ledger_correct"]+=int(final_ok)
                if initial_ok:
                    tally["clean_preserved"]+=int(final_ok)
                    # Abstention is nondelivery, separately counted, not observed damage.
                    tally["clean_damaged"]+=int(not abstain and not final_ok)
                else:tally["repaired"]+=int(final_ok)
                claim_ok={field:not abstain and result["claims"][field]==expected_claims[field] for field in ("sharpe","wealth")}
                for field,ok in claim_ok.items():tally[field+"_correct"]+=int(ok)
                tally["joint_claims_correct"]+=int(all(claim_ok.values()))
                outcome.update(final_ledger_correct=final_ok,claims_correct=claim_ok)
            entry["methods"][method]=outcome
        rows.append(entry)
    return dict(schema="deterministic-contract-repair-development/v1",study_id="deterministic-repair-reference-v1",
                scope="Fresh public synthetic development diagnostic; not a registered v2 baseline or an agent comparison.",
                model_calls=0,method_ledger_replay_unit="One complete two-account daily ledger, both portfolios.",
                scoring_ledger_replays=scorer_replays,totals=totals,rows=rows)


def run(output):
    output=Path(output);output.mkdir(parents=True,exist_ok=False)
    inputs=fixtures()
    raw=canonical(inputs)+b"\n"
    (output/"inputs.json").write_bytes(raw)
    result=score(inputs)
    root=Path(__file__).resolve().parents[2]
    result["input_sha256"]=digest(raw)
    result["source_sha256"]={str(p.relative_to(root)):digest(p.read_bytes()) for p in (
        Path(__file__),Path(finance.__file__),Path(__file__).with_name("methods.md"))}
    result["historical_evidence_sha256"]={p:digest((root/p).read_bytes()) for p in (
        "reports/feedback-deterministic-reference-v1/result.json",
        "reports/failed-proposal-feedback-v1/public.json",
        "reports/failed-proposal-feedback-v1/verification.json",
        "reports/authored-failure-feedback-v1/public.json",
        "reports/authored-failure-feedback-v1/analysis.json")}
    (output/"result.json").write_bytes(canonical(result)+b"\n")
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,required=True)
    run(parser.parse_args().out)
