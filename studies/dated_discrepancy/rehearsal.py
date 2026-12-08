"""Public deterministic demonstration; these fixtures are ineligible for either live stage."""
import argparse
from pathlib import Path
from . import corpus, finance, provider, registry, scoring


def demonstration():
    cases = []
    for index, fault in enumerate(("none", "slippage", "mark", "return_origin")):
        path = corpus.make_path("public-illustration-no-model", f"shown-{index}", 3+index, .5)
        held = corpus.make_path("public-illustration-no-model", f"replay-{index}", 3+index, .5)
        for key in path.keys() - {"bars","id"}:
            held[key] = path[key]
        program = finance.clean_program(path)
        if fault != "none":
            program[fault] = {"slippage":"favorable", "mark":"open", "return_origin":"first_close"}[fault]
        reference = finance.independent(path)
        issue = finance.discrepancy(finance.simulate(program,path), reference)
        cases.append(dict(id=f"demo{index}", scope="rehearsal", family=fault,
                          starting_program=program, public_path=path, withheld_paths=[held],
                          first_discrepancy=issue))
    return cases


def rehearse():
    cases = demonstration()
    submissions = []
    for index, case in enumerate(cases):
        path = case["public_path"]
        expected = finance.independent_winners(finance.independent(path))
        texts = registry.packets(case)
        import json
        original, feedback = (json.loads(texts[arm].split("\n",1)[1]) for arm in provider.ARMS)
        # On a passing public path, both arms receive the same evidence.
        discrepancy = feedback.pop("first_dated_discrepancy", None)
        registry.check(original == feedback and discrepancy == case["first_discrepancy"], "Arm masking failed")
        for arm in provider.ARMS:
            provider.request(texts[arm])
            answer = {"action":"unchanged", "program":None, "conclusions":expected}
            if index == 0 and arm == "dated":  # Damage a valid book.
                answer.update(action="replace", program=dict(case["starting_program"], mark="open"))
            if index == 1 and arm == "dated":
                answer.update(action="replace",program=finance.clean_program(path))
            if index == 2 and arm == "verdict":
                answer["action"] = "abstain"
            if index == 2 and arm == "dated":
                answer = {}
            if index == 3 and arm == "verdict":
                continue
            if index == 3 and arm == "dated":
                answer["conclusions"] = {"sharpe":"undefined","wealth":"undefined"}
            submissions.append(dict(case_id=case["id"],arm=arm,answer=answer))
    scored = scoring.score(cases, submissions)
    return dict(evidence_kind="scripted offline rehearsal using disposable public paths", model_calls=0,
                paid_nanousd=0, assigned=len(cases)*2, arms=scored["arms"], paired_counts=scored["paired"]["counts"],
                distinct_states=sorted({r["kind"] for r in scored["cases"]}),
                interpretation="Exercise the scorer and treatment boundary. No model comparison has been observed.")


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args=parser.parse_args()
    registry.write_new(args.out, rehearse())
