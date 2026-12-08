"""Register once before inference, or audit public commitments without private inputs."""
import argparse
from collections import Counter
import json
from pathlib import Path

from studies.dated_discrepancy import finance
from . import campaign, provider, registry

REPORT = registry.ROOT / "reports/dated-discrepancy-v2"
QUALIFICATION = REPORT / "registration-check.json"


def audit_commitments(reg):
    """A public-only inventory. Raw programs, response secrets and labels are unnecessary."""
    check = registry.check
    check(reg["study"] == registry.STUDY and reg["scheme"] == 2, "Study identity")
    check(reg["implementation"] == registry.implementation(), "Changed registered inputs")
    cases = reg["corpus"]["cases"]
    prior = registry.load(registry.ROOT / "studies/dated_discrepancy/registration.json")["corpus"]["cases"]
    def values(rows, field):
        return {r[field] for r in rows}

    def inputs(rows):
        return {h for r in rows for h in (r["public_path_sha256"], *r["withheld_path_sha256"])}

    check(len(inputs(cases)) == 120 and inputs(cases).isdisjoint(inputs(prior)), "Path freshness")
    check(len(values(cases, "id")) == len(values(cases, "case_sha256")) == 30, "Case identities")
    programs = values(cases, "starting_program_sha256")
    check(len(programs) == 30 and programs.isdisjoint(values(prior, "starting_program_sha256")), "Program freshness")
    check(all(len(c["withheld_path_sha256"]) == 3 for c in cases), "Four probes per case")
    for scope, count in (("development", 6), ("scored", 24)):
        selected = {c["id"] for c in cases if c["scope"] == scope}
        assignments = [a for a in reg["assignments"] if a["scope"] == scope]
        check(len(selected) == count and len(assignments) == 2*count, "Assigned roster size")
        check(Counter((a["case_id"], a["arm"]) for a in assignments) ==
              Counter((case, arm) for case in selected for arm in provider.ARMS), "Paired assignments")
        first_arms = []
        for first, second in zip(assignments[::2], assignments[1::2], strict=True):
            check(first["case_id"] == second["case_id"], "Paired execution order")
            first_arms.append(first["arm"])
        check(Counter(first_arms) == Counter({arm: count//2 for arm in provider.ARMS}), "First-arm balance")
    check(len(reg["assignments"]) == len(values(reg["assignments"], "slot")) == 60, "Slot identity")


def verify_packets(directory, reg):
    """Pre-registration read only. Check the wire contrast and references before sealing."""
    check = registry.check
    sizes, observations = [], Counter()
    for scope in registry.SCOPES:
        cases = registry.load(directory / scope / "corpus.json")["cases"]
        for case in cases:
            public = case["public_path"]
            expected = finance.independent(public)
            first = finance.discrepancy(finance.simulate(case["starting_program"], public), expected)
            texts = registry.packets(case)
            instruction, payload = texts["verdict"].split("\n", 1)
            dated_instruction, dated_payload = texts["dated"].split("\n", 1)
            verdict, dated = json.loads(payload), json.loads(dated_payload)
            treatment = dated.pop("first_dated_discrepancy", None)
            check(instruction == dated_instruction and verdict == dated, "Unequal shared information")
            check(set(verdict) == provider.SHARED_KEYS and treatment == first, "Incorrect treatment")
            check(verdict["financial_verdict"] == ("failed" if first else "passed"), "Incorrect common verdict")
            check((texts["verdict"] == texts["dated"]) == (first is None), "Clean treatment differs")
            for arm, text in texts.items():
                body = provider.request(text)
                raw = provider.canonical(body)
                check(body["model"] == "gpt-6-luna" and body["tools"] == [] and
                      body["max_output_tokens"] == 4096 and provider.MAX_INPUT == 8192, "Model resources")
                expect = next(a for a in reg["assignments"] if a["case_id"] == case["id"] and a["arm"] == arm)
                check(provider.digest(raw) == expect["request_sha256"], "Request bytes")
                sizes.append(len(raw))
            observations["feedback_pairs" if first else "identical_clean_pairs"] += 1
    check(max(sizes) <= 21000, "Local request byte ceiling")
    return dict(observations, request_bodies_checked=len(sizes), maximum_request_bytes=max(sizes))


def freeze():
    campaign.before_cutoff()
    for path in (registry.REGISTER, QUALIFICATION, registry.VAULT / "live"):
        if path.exists():
            raise FileExistsError("Registration requires an unused successor identity")
    prior = registry.load(registry.CUSTODY / "prior-risk.json")
    risk = campaign.spending("development", prior["project_id"])
    reg = registry.freeze(registry.CUSTODY)
    audit_commitments(reg)
    packet_checks = verify_packets(registry.CUSTODY, reg)
    registry.write_new(registry.REGISTER, reg)
    summary = dict(study=reg["study"], evidence="pre-call offline registration", passed=True,
                   frozen_utc=provider.utc().isoformat(), registration_sha256=registry.file_hash(registry.REGISTER),
                   protocol_sha256=registry.file_hash(registry.HERE/"protocol.json"),
                   fresh_programs=30, fresh_input_paths=120, families=6, development_pairs=6,
                   scored_pairs_reserved=24, family_and_category_counts_checked=True,
                   correct_leaders_balanced_by_stage=True, both_directions_of_metric_disagreement_checked=True,
                   request_checks=packet_checks, prior_exposure_nanousd=risk["total_exposure_nanousd"],
                   official_count="Required before each individual generation", generation_calls=0,
                   held_and_withheld_inputs_exposed_to_model=0)
    registry.write_new(QUALIFICATION, summary)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("register", "check-public"))
    args = parser.parse_args()
    if args.action == "register":
        print(json.dumps(freeze(), indent=2))
    else:
        audit_commitments(registry.load(registry.REGISTER))
        expected = registry.load(QUALIFICATION)
        registry.check(registry.file_hash(registry.REGISTER) == expected["registration_sha256"], "Registration digest")
        print("Public commitments match: 30 fresh programs, 120 fresh paths and 60 paired assignments.")
