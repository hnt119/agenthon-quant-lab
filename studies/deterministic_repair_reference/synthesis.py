"""Extract completed public counts without generating or evaluating new answers."""
import argparse
import json
from pathlib import Path
from .benchmark import canonical, digest

SOURCES = {
    "matched":("reports/matched-financial-repair-v2/public.json","1b67298425e42962232d19d964c32d70134c6452"),
    "authored":("reports/authored-failure-feedback-v1/public.json","5faa945f8df3f47f9e6210d095a77969860739f6"),
    "reference":("reports/feedback-deterministic-reference-v1/result.json","df22afc62df845a5a7608e90ed2b2f2195868203"),
    "own_failure":("reports/failed-proposal-feedback-v1/public.json","45109c18fc0a0a858dc6da33335cba826bdd6d93"),
    "binary_models":("reports/feedback-comparison-v2/public.json","ce19f8fad480640d4754be89ea9b8a70fe691c17"),
}


def build(root):
    evidence={}
    data={}
    for key,(path,revision) in SOURCES.items():
        raw=(root/path).read_bytes()
        data[key]=json.loads(raw)
        evidence[key]=dict(path=path,sha256=digest(raw),revision=revision,
                           immutable_url=f"https://github.com/hnt119/agenthon-quant-lab/blob/{revision}/{path}")
    matched=data["matched"]
    rows=[]
    for row in matched["rows"]:
        rows.append({k:row[k] for k in ("model","arm","assigned","defective_assignments","repair","clean_assignments","clean_preserved","regression","final_correct","invalid","missing")})
    authored=data["authored"]
    own=data["own_failure"]
    binary=data["binary_models"]
    return dict(schema="deterministic-agent-value-synthesis/v1",evidence=evidence,
        verification_scope="Completed public counts and independent numerical regrading; no new model calls, no private successor packets.",
        matched_PR18=dict(study_id=matched["study_id"],rows=rows,primary=matched["primary"],benefit_supported=matched["decision"]["benefit_supported"],
                         campaign_list_cost_nanousd=matched["campaign_cost"]["settled_nanousd"],campaign_calls=matched["campaign_cost"]["actual_model_calls"]),
        authored_PR20=dict(study_id=authored["study_id"],arms=authored["arms"],comparison=authored["comparison"],billing=authored["billing"]),
        own_failure_PR19=dict(study_id=own["study_id"],rows=own["rows"],primary=own["primary"]),
        deterministic_binary_reference=dict(study_id=data["reference"]["study_id"],counts=data["reference"]["counts"],model_calls=data["reference"]["model_calls"]),
        binary_models=dict(study_id=binary.get("study_id"),data=binary),
        conclusions=[
            "The matched four-method study did not meet its registered benefit criteria. Luna traded repair against preservation, while Sol direct repair already reached its ceiling.",
            "The authored-failure comparison's one delivered-success difference was an inapplicable edit: all 35 mutually evaluable pairs passed both ways, not36 observed financial comparisons.",
            "The binary deterministic reference solved 10 defects and preserved 10 correct programs because a failed verdict selected the sole alternative.",
            "Explicit structured contracts make the new public development repair directly computable by a bounded translator and the existing ledger engine; no model contribution is needed for that supported class.",
            "The new diagnostic is not matched to those agents and cannot establish general deterministic superiority, arbitrary Python repair, free-form contract interpretation or performance on registered v2 cases."])


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    with args.out.open("xb") as f:f.write(canonical(build(Path(__file__).resolve().parents[2]))+b"\n")
