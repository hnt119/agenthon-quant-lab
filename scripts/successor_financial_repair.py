"""Register, qualify, run once, or replay the successor financial repair comparison."""
import argparse
import base64
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import secrets
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import run_feedback_pilot as primitives
from scripts.run_feedback_comparison import ModelTransport
from matched_v2 import cases, runner, transport, reference, analysis, audit

STUDY = "matched-financial-repair-v2"
HERE = ROOT / "experiments" / STUDY
STORE = Path.home() / ".local/share/agenthon-quant-lab" / STUDY
MODELS = ("gpt-6-luna", "gpt-6.2-sol")
PHASES = ("smoke", "evaluation")
MANIFEST = HERE / "manifest.json"
QUALIFICATION = HERE / "offline.json"
CAP = 20_000_000_000
REGISTERED_FILES = (
    "scripts/successor_financial_repair.py",
    *(f"matched_v2/{name}.py" for name in ("__init__", "cases", "reference", "runner", "transport", "audit", "analysis")),
    "scripts/run_feedback_pilot.py", "scripts/run_feedback_comparison.py", "scripts/prepare_feedback_comparison.py",
    "scripts/score_feedback_pilot.py", "experiments/feedback-pilot-v1/pilot.py",
    "experiments/feedback-pilot-v1/gateway.py", "experiments/feedback-pilot-v1/manifest.json",
)
atomic = primitives.atomic


def require(condition, detail):
    if not condition:
        raise ValueError("successor/" + detail)


def read(path):
    return json.loads(Path(path).read_bytes(), object_pairs_hook=runner.unique)


def hfile(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def now():
    return datetime.now(timezone.utc)


def binding(manifest):
    return runner.fingerprint(manifest)


def schedule_hash(packet, manifest, phase):
    rows = [(case["id"], model, arm, rep) for case, model, arm, rep
            in runner.assignment_order(packet, manifest, phase)]
    require(len(rows) == len(set(rows)) == len(packet)*8, "balanced_assignment")
    return runner.fingerprint(rows)


def carry():
    history = read(HERE/"prior-exposure.json")
    records = history["records"]
    require(len({r["id"] for r in records}) == len(records), "duplicate_prior_campaign")
    binary = read(ROOT/records[0]["source"])
    stopped = read(ROOT/records[1]["source"])["exposure"]
    for item, evidence in ((records[0], binary), (records[1], stopped)):
        require(item["settled"] == evidence["settled_nanousd"] and item["held"] == evidence["held_nanousd"],
                "prior_receipt_changed")
    total = sum(r["settled"] + r["held"] for r in records)
    require(total == history["carried_nanousd"] == 156_238_950, "prior_exposure")
    return total


def manifest_for(packets):
    tariff = read(HERE/"tariff.json")
    models = {name:dict(max_input_tokens=3584, max_output_tokens=2048, reasoning={"effort":"low"},
                        prices=tariff["model_tariffs"][name]) for name in MODELS}
    limits = {phase:{m:n for m in MODELS} for phase,n in (("smoke",24),("evaluation",432))}
    reserve = {}
    for name, cfg in models.items():
        transport.validate_config(cfg)
        prices = cfg["prices"]
        worst = (cfg["max_input_tokens"]*transport.input_reservation_price(prices)
                 + cfg["max_output_tokens"]*prices["output_nanousd_per_token"]
                 + prices["input_count_nanousd_per_request"])
        reserve[name] = sum(limits[phase][name] for phase in PHASES)*worst
    prior = carry()
    require(sum(reserve.values()) == 18_385_920_000 and prior+sum(reserve.values()) <= CAP,
            "worst_case_over_cap_or_tariff_changed")
    manifest = dict(study_id=STUDY, version=2, models=models, model_order=list(MODELS), primary_model=MODELS[0],
        arms=list(runner.ARMS), repetitions=1, limits=dict(calls_per_arm=3, seconds_per_arm=120, request_seconds=60),
        phase_limits=limits, campaign_seconds=21600, allocation_nanousd=CAP, prior_exposure_nanousd=prior,
        maximum_new_by_model_nanousd=reserve, expires_utc=tariff["expires_utc"], economic_families=12,
        analysis=dict(primary_model=MODELS[0], primary="inspection_minus_direct", minimum_gain_pp=10,
            minimum_preservation=.95, maximum_regression=.05, draws=10000, seed=61427),
        sources={f:hfile(ROOT/f) for f in REGISTERED_FILES}, protocol_sha256=hfile(HERE/"protocol.md"),
        prices_sha256=hfile(HERE/"tariff.json"), carried_costs_sha256=hfile(HERE/"prior-exposure.json"),
        packet_sha256={p:runner.fingerprint(packets[p]) for p in PHASES})
    manifest["order_sha256"] = {p:schedule_hash(packets[p],manifest,p) for p in PHASES}
    return manifest


def private_packets():
    file = STORE/"evaluation.json"
    require(STORE.is_dir() and not STORE.is_symlink() and not STORE.stat().st_mode & 0o077
            and file.is_file() and not file.is_symlink() and not file.stat().st_mode & 0o077, "private_store")
    return {"evaluation":read(file), "smoke":cases.smoke_packet()}


def register():
    require(not MANIFEST.exists(), "already_registered")
    STORE.mkdir(mode=0o700, parents=True, exist_ok=True)
    require(not STORE.is_symlink() and not STORE.stat().st_mode & 0o077 and not (STORE/"live").exists(),
            "private_store")
    if not (STORE/"evaluation.json").exists():
        atomic(STORE/"evaluation.json",runner.canonical(cases.make_packet(secrets.token_bytes(32))))
    packets = private_packets()
    manifest = manifest_for(packets)
    admission = {p:reference.qualify_packet(packets[p]) for p in PHASES}
    atomic(HERE/"case-qualification.json", runner.canonical(admission))
    atomic(HERE/"smoke-cases.json",runner.canonical(packets["smoke"]))
    atomic(MANIFEST,runner.canonical(manifest))
    return dict(status="registered",manifest_sha256=binding(manifest))


def check_public():
    manifest=read(MANIFEST)
    placeholder = {"smoke":cases.smoke_packet(), "evaluation":cases.make_packet(bytes(32))}
    check = manifest_for(placeholder)
    for field in ("packet_sha256","order_sha256"):
        expected=manifest[field]["evaluation"]
        require(re.fullmatch("[0-9a-f]{64}",expected) and expected != "0"*64, "private_commitment")
        check[field]["evaluation"]=expected
    require(check == manifest and hfile(MANIFEST) == binding(manifest)
            and read(HERE/"smoke-cases.json") == placeholder["smoke"], "public_registration")
    return manifest


def check_private():
    manifest=check_public()
    packets=private_packets()
    require(manifest_for(packets)==manifest, "private_registration")
    require({p:reference.qualify_packet(packets[p]) for p in PHASES} == read(HERE/"case-qualification.json"),
            "independent_case_qualification")
    return packets, manifest


class FixtureProvider:
    """Offline-only captures: prior observed TTL shape and a mixed disjoint usage shape."""
    def __init__(self):
        self.seq = 0

    def __call__(self,operation,body,timeout,cancelled):
        self.seq += 1
        if operation=="count":
            data=dict(object="response.input_tokens",input_tokens=1107)
        else:
            require(operation=="generate","fixture_route")
            field,spec=next(iter(body["text"]["format"]["schema"]["properties"].items()))
            answer="KEEP" if field=="edit" else spec["enum"][0]
            cached,short,long=(0,1104,0) if self.seq%4==2 else (150,360,210)
            data=dict(id=f"resp_fixture_{self.seq}",model=body["model"],service_tier="default",status="completed",
                output=[dict(type="message",role="assistant",status="completed",content=[dict(type="output_text",
                text=json.dumps({field:answer}))])],usage=dict(input_tokens=1107,output_tokens=145,total_tokens=1252,
                input_tokens_details=dict(cached_tokens=cached,cache_write_tokens=short+long,
                    cache_write_tokens_details=dict(ttl_30m_tokens=short,ttl_12h_tokens=long)),
                output_tokens_details=dict(reasoning_tokens=126)))
        return dict(status=200,request_id=f"req_fixture_{self.seq}",fault=None,latency_seconds=0.01,
            raw=base64.b64encode(runner.canonical(data)).decode())


def project_access():
    project=os.environ.get("OPENAI_PROJECT_ID","")
    require(re.fullmatch(r"proj_[A-Za-z0-9_-]{1,100}",project) and os.environ.get("OPENAI_API_KEY"),
            "export_OPENAI_PROJECT_ID_and_OPENAI_API_KEY_in_the_owner_terminal")
    receipts={}
    for model in MODELS:
        metadata,raw=primitives.invoke(ModelTransport(model,project,"OPENAI_API_KEY"),"access",None,20,lambda:False)
        require(metadata["status"]==200 and metadata["fault"] is None, f"project_metadata_access_failed_{model}")
        identity=json.loads(raw,object_pairs_hook=runner.unique)
        require(identity.get("id")==model and identity.get("object")=="model" and type(identity.get("created")) is int,
                "metadata_identity")
        receipts[model]=dict(model=model,http_status=200,body_sha256=sha256(raw).hexdigest(),received_at=now().isoformat())
    return project,receipts


def collect_phase(folder,phase,packet,manifest,dispatch):
    output=folder/phase/"sessions"
    output.mkdir(mode=0o700,parents=True)
    rows=[]
    for index,(case,model,arm,rep) in enumerate(runner.assignment_order(packet,manifest,phase)):
        identity=runner.fingerprint([manifest["study_id"],phase,model,case["id"],arm,rep])[:32]
        atomic(output/f"{index:03}.opened.json",dict(case_id=case["id"],model=model,arm=arm,repetition=rep,
             phase=phase,session_id=identity,manifest_sha256=binding(manifest)))
        row=runner.run_arm(case,arm,rep,manifest,dispatch,phase=phase,model=model)
        atomic(output/f"{index:03}.json",runner.canonical(row))
        rows.append(row)
        if dispatch.mode=="live" and (phase=="smoke" or len(rows)%16==0 or row["stop_dispatch"]):
            print(f'{phase}: {len(rows)}/{len(packet)*8}, {row["status"]}, '
                  f'{dispatch.totals()["settled_nanousd"]/1e9:.8f} USD settled.',file=sys.stderr,flush=True)
        if row["stop_dispatch"] or row["status"]=="cancelled":
            break
    return rows


def phase_score(folder,phase,packet,manifest,rows):
    verification=audit.audit(folder,rows,manifest,cases=packet,phase=phase)
    public=analysis.score(packet,rows,manifest,audit_result=verification,phase=phase)
    analysis.verify_public(public)
    return public,verification


def qualify_smoke(rows,audited,summary,manifest):
    require(len(rows)==16 and all(r["status"]=="complete" for r in rows), "development_final_answer_gate")
    for row in rows:
        for field,enabled in (("stage_delivery",("inspection","combined")),("execution_delivery",("execution","combined"))):
            delivery=row[field]
            wanted="delivered" if row["arm"] in enabled else "masked_noop"
            require(delivery["status"]==wanted,"actual_development_delivery")
    require(audited["status"]=="passed" and audited["held_nanousd"]==0, "smoke_usage_audit")
    return dict(status="passed",manifest_sha256=binding(manifest),smoke_score_sha256=runner.fingerprint(summary),
                recorded_final_answers=16,model_choice_correctness_required=False)


def run_campaign(folder,packets,manifest,project,*,mock=False):
    folder.mkdir(mode=0o700,exist_ok=False)
    opened=now()
    deadline=opened+timedelta(seconds=manifest["campaign_seconds"])
    if not mock:
        deadline=min(deadline,primitives.instant(manifest["expires_utc"]))
        require(deadline>opened,"tariff_expired")
    header=dict(manifest_sha256=binding(manifest),mode="scripted_mock" if mock else "live",
        opened_utc=opened.isoformat(),deadline_utc=deadline.isoformat(),project_sha256=sha256(project.encode()).hexdigest())
    atomic(folder/"launch.json",header)
    opts=dict(project_id=project, allocation_nanousd=CAP, prior_exposure_nanousd=manifest["prior_exposure_nanousd"],
        deadline_utc=deadline.isoformat(),manifest_sha256=binding(manifest), price_receipt_sha256=manifest["prices_sha256"],
        models=manifest["models"],phase_limits=manifest["phase_limits"])
    dispatch=(transport.make_mock_dispatch(folder,FixtureProvider(),**opts) if mock else transport.make_live_dispatch(folder,**opts))
    try:
        scores={}
        for phase in PHASES:
            if phase=="evaluation":
                require((folder/"smoke-admission.json").is_file(),"development_gate")
            rows=collect_phase(folder,phase,packets[phase],manifest,dispatch)
            score,checked=phase_score(folder,phase,packets[phase],manifest,rows)
            atomic(folder/phase/"audited.json",runner.canonical(score))
            scores[phase]=score
            if phase=="smoke":
                admission=qualify_smoke(rows,checked,score,manifest)
                atomic(folder/"smoke-admission.json",admission)
            else:
                require(len(rows)==288 and not any(r["stop_dispatch"] or r["status"]=="cancelled" for r in rows)
                        and checked["status"]=="passed" and checked["held_nanousd"]==0,"evaluation_stopped")
        result=dict(status="closed",mode=header["mode"],totals=dispatch.totals(),
                    phase_scores={p:runner.fingerprint(scores[p]) for p in PHASES})
        atomic(folder/"closure.json",result)
        return result
    except (ValueError, OSError, TypeError, KeyError, KeyboardInterrupt) as exc:
        # No reconciliation writes to the original control records. A hard kill can
        # leave an orphaned dispatch; inspect-stopped reads the ledger in that case.
        code=str(exc)
        if not re.fullmatch(r"[a-zA-Z_]+/[a-zA-Z_0-9]+",code):
            code=type(exc).__name__
        atomic(folder/"stopped.json", dict(status="stopped", reason=code, mode=header["mode"],
            at_utc=now().isoformat(), manifest_sha256=binding(manifest), totals=dispatch.totals()))
        raise
    finally:
        dispatch.close()


def prior_response_check(manifest):
    """Check the retained cache-write failure without invoking the dispatch path."""
    supplement=read(ROOT/"reports/matched-financial-repair-v1/billing-audit.json")
    loc=STORE.parent/"matched-financial-repair-v1/live/provider-dispatch/operations"
    files=list(loc.glob("*/response.bin"))
    require(len(files)==1 and hfile(files[0])==supplement["evidence"]["raw_response_sha256"], "prior_response_identity")
    raw=files[0].read_bytes()
    config=manifest["models"]["gpt-6-luna"]
    _,first,a=transport.priced_response(raw,200,"gpt-6-luna",config,1107)
    _,second,b=audit.billed(raw,200,"gpt-6-luna",config,1107)
    require(first==second and a==b==supplement["cost"]["independently_priced_recorded_usage_nanousd"]==210800,
            "prior_price_replay")
    return dict(raw_response_sha256=hfile(files[0]),settlement_replay_nanousd=a,
                original_held_nanousd=supplement["cost"]["original_held_nanousd"], provider_requests=0)


def offline(manifest):
    # Full schedule runs on separate numbers. No evaluation cases are used in rehearsal.
    packets={"smoke":cases.smoke_packet(),"evaluation":cases.make_packet(b"open-fixture-v2".ljust(32,b"."))}
    rehearsal=manifest_for(packets)
    with TemporaryDirectory(prefix="aq-successor-rehearsal-") as temp:
        result=run_campaign(Path(temp)/"mock",packets,rehearsal,"proj_fixture",mock=True)
        replay_to(Path(temp)/"public-replay",Path(temp)/"mock",packets,rehearsal,"scripted_mock")
    require(result["totals"]["simulated_model_calls"]==912 and result["totals"]["actual_model_calls"]==0,
            "all_offline_slots")
    return dict(status="passed",manifest_sha256=binding(manifest),prior_response=prior_response_check(manifest),mock_generations=912,model_calls=0,
                phase_assignments={"smoke":16,"evaluation":288},previous_cache_shape=True,mixed_cache_categories=True,
                independent_phase_audits=2,mode="offline",paid_usd=0)


def launch(expected):
    packets,manifest=check_private()
    require(binding(manifest)==expected, "expected_manifest")
    receipt=read(QUALIFICATION)
    require(receipt.get("manifest_sha256")==expected and receipt.get("status")=="passed"
            and receipt.get("mock_generations")==912 and receipt.get("independent_phase_audits")==2
            and receipt.get("model_calls")==0, "offline_qualification")
    require(not (STORE/"live").exists(), "campaign_already_opened_do_not_repeat")
    require(now()<primitives.instant(manifest["expires_utc"]), "price_qualification_expired")
    project,access=project_access()
    # Access uses metadata only. Never open a second campaign after any reservation.
    atomic(STORE/"metadata-access.json",access)
    return run_campaign(STORE/"live",packets,manifest,project)


def replay_to(out,folder,packets,manifest,mode):
    closure=read(folder/"closure.json")
    require(closure["status"]=="closed" and closure["mode"]==mode,"consistent_closure_required")
    require(not out.exists(),"new_output_required")
    exports={}
    for phase in PHASES:
        files=sorted((folder/phase/"sessions").glob("[0-9][0-9][0-9].json"))
        require([f.name for f in files]==[f"{i:03}.json" for i in range(len(packets[phase])*8)],"session_inventory")
        rows=[read(f) for f in files]
        public,_=phase_score(folder,phase,packets[phase],manifest,rows)
        require(runner.fingerprint(public)==closure["phase_scores"][phase],"replay_mismatch")
        exports[phase]=public
    out.mkdir(parents=True)
    for phase,public in exports.items():
        saved=out/f"{phase}.json"
        atomic(saved,runner.canonical(public))
        analysis.verify_public(read(saved))
    atomic(out/"closure.json", runner.canonical(closure))
    return dict(status="verified",phase_scores=closure["phase_scores"],provider_requests=0)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    actions=parser.add_subparsers(dest="action",required=True)
    for name in ("register","check","check-private","inspect-stopped"):
        actions.add_parser(name)
    p=actions.add_parser("qualify")
    p.add_argument("--out",required=True,type=Path)
    p=actions.add_parser("run")
    p.add_argument("--manifest-sha256",required=True)
    p=actions.add_parser("replay")
    p.add_argument("--out",required=True,type=Path)
    p=actions.add_parser("verify-public")
    p.add_argument("export",type=Path)
    args=parser.parse_args()
    os.umask(0o077)
    if args.action=="register":
        result=register()
    elif args.action=="check":
        result=dict(status="passed",manifest_sha256=binding(check_public()))
    elif args.action=="check-private":
        result=dict(status="passed",manifest_sha256=binding(check_private()[1]))
    elif args.action=="qualify":
        require(not args.out.exists(),"new_qualification_required")
        result=offline(check_private()[1])
        atomic(args.out,runner.canonical(result))
    elif args.action=="run":
        result=launch(args.manifest_sha256)
    elif args.action=="inspect-stopped":
        from matched_v2.stopped import inspect_stopped
        packets,manifest=check_private()
        result=inspect_stopped(STORE/"live",packets,manifest)
    elif args.action=="replay":
        packets,manifest=check_private()
        result=replay_to(args.out,STORE/"live",packets,manifest,"live")
    else:
        export=read(args.export)
        registered=check_public()
        require(export["manifest_sha256"]==binding(registered) and export["phase"] in PHASES, "public_manifest")
        require(export["mode"]=="live" and all(export["configuration"].get(k)==registered[k]
                for k in ("study_id","models","arms","repetitions","limits","analysis")), "released_configuration")
        require(runner.fingerprint(export["cases"])==registered["packet_sha256"][export["phase"]], "released_cases")
        result=analysis.verify_public(export)
    print(json.dumps(result,indent=2))


if __name__=="__main__":
    try:
        main()
    except (OSError,ValueError,TypeError,KeyError) as error:
        raise SystemExit("Stopped: "+str(error)) from None
