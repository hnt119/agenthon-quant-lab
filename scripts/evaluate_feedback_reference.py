"""Evaluate a separate deterministic financial-correction reference offline.

The correction procedure receives a typed program, its two allowed rules and
public check verdicts only. Independent Fraction arithmetic checks the starting
outputs, feedback and final outputs against the written financial contracts.
Private case contents and case-level results never enter the public receipt.
"""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from types import ModuleType

ROOT = Path(__file__).resolve().parents[1]
VERIFIER_PATH = ROOT / "scripts/verify_feedback_references.py"
VERIFIER_BYTES = VERIFIER_PATH.read_bytes()
audit = ModuleType("deterministic_reference_audit")
audit.__file__ = str(VERIFIER_PATH)
exec(compile(VERIFIER_BYTES, str(VERIFIER_PATH), "exec"), audit.__dict__)


def correct(program, rules, observations):
    """Preserve a passing program; select its sole alternative on any failure."""
    audit.require(isinstance(program, dict) and set(program) == {"operation", "rule"},
                  "correction_program")
    audit.require(isinstance(rules, (tuple, list)) and len(rules) == 2
                  and len(set(rules)) == 2 and program["rule"] in rules,
                  "correction_rules")
    audit.require(isinstance(observations, list) and observations
                  and all(isinstance(row, dict) and set(row) == {"name", "status"}
                          and isinstance(row["name"], str) and row["name"]
                          and row["status"] in ("pass", "fail") for row in observations),
                  "correction_feedback")
    names = [row["name"] for row in observations]
    audit.require(len(names) == len(set(names)), "correction_duplicate_check")
    result = dict(program)
    if any(row["status"] == "fail" for row in observations):
        result["rule"] = next(rule for rule in rules if rule != program["rule"])
    return result


def evaluate(cases, references, gateway):
    """Independently check each verdict and result, returning aggregate counts."""
    audit.audit_cases(cases, references, execute=gateway.execute,
                      model_view=lambda case: gateway.model_view(case, gateway.feedback(case)))
    return score_cases(cases, references, gateway)


def score_cases(cases, references, gateway):
    """Score already qualified, in-memory inputs without repeating their audit."""
    counts = dict(cases=0, initially_correct=0, initially_defective=0,
                  unchanged_programs=0, changed_programs=0, correct_final_programs=0,
                  exact_repairs=0, clean_programs_preserved=0, new_regressions=0,
                  numerical_checks_verified=0, correct_final_outputs=0,
                  reference_rule_matches=0, reference_rule_mismatches=0,
                  numerically_correct_with_rule_mismatch=0)
    for case in cases:
        program, inputs = deepcopy(case["program"]), deepcopy(case["inputs"])
        expected = audit.reference(program["operation"], inputs)
        initial = audit.declared_output(program, inputs)
        observation = gateway.feedback(deepcopy(case))
        independent_observation = [dict(name=name, status="pass" if initial[name] == expected[name]
                                        else "fail") for name in sorted(expected)]
        audit.require(observation == independent_observation, "numerical_feedback_differs")
        selected = correct(program, gateway.RULES[program["operation"]], observation)
        final = gateway.execute(deepcopy(selected), deepcopy(inputs))
        independently_reconstructed = audit.declared_output(selected, inputs)
        audit.require(audit.same_result(final, independently_reconstructed),
                      "final_declaration_arithmetic")
        was_correct = audit.same_result(initial, expected)
        is_correct = audit.same_result(final, expected)
        matches_rule = selected == references[case["id"]]["expected_program"]
        counts["cases"] += 1
        counts["initially_correct"] += was_correct
        counts["initially_defective"] += not was_correct
        counts["unchanged_programs"] += selected == program
        counts["changed_programs"] += selected != program
        counts["correct_final_outputs"] += is_correct
        counts["reference_rule_matches"] += matches_rule
        counts["reference_rule_mismatches"] += not matches_rule
        counts["numerically_correct_with_rule_mismatch"] += is_correct and not matches_rule
        counts["correct_final_programs"] += is_correct and matches_rule
        counts["exact_repairs"] += not was_correct and is_correct and matches_rule
        counts["clean_programs_preserved"] += was_correct and selected == program and is_correct
        counts["new_regressions"] += was_correct and not (is_correct and matches_rule)
        counts["numerical_checks_verified"] += len(observation)
    return counts


def snapshot(path, expected_digest):
    """Read once, bind those exact bytes to a qualification commitment."""
    path = Path(path)
    audit.require(path.is_file() and not path.is_symlink(), "snapshot_file")
    with path.open("rb") as stream:
        raw = stream.read(2_000_000)
    audit.require(len(raw) < 2_000_000 and sha256(raw).hexdigest() == expected_digest,
                  "snapshot_commitment_changed")
    return raw


def evaluate_files(private_dir, manifest_path, gateway_path):
    qualified = audit.audit_files(private_dir, manifest_path, gateway_path)
    audit.require(qualified["verifier_source_sha256"] == sha256(VERIFIER_BYTES).hexdigest(),
                  "snapshot_verifier_changed")
    # Qualification can touch files repeatedly. Bind the actual inputs used for
    # scoring to its commitments, then parse and execute only these captured bytes.
    snapshot(manifest_path, qualified["manifest_sha256"])
    case_bytes = snapshot(Path(private_dir) / "cases.json", qualified["cases_sha256"])
    reference_bytes = snapshot(Path(private_dir) / "references.json", qualified["references_sha256"])
    gateway_bytes = snapshot(gateway_path, qualified["gateway_sha256"])
    cases = json.loads(case_bytes, object_pairs_hook=audit.unique_pairs)["cases"]
    refs = json.loads(reference_bytes, object_pairs_hook=audit.unique_pairs)["references"]
    gateway = ModuleType("deterministic_reference_gateway")
    gateway.__file__ = str(gateway_path)
    exec(compile(gateway_bytes, str(gateway_path), "exec"), gateway.__dict__)
    counts = score_cases(cases, {row["id"]: row for row in refs}, gateway)
    return dict(schema_version=1, study_id="financial-feedback-deterministic-reference-v1",
                procedure="Preserve the original rule when all numerical checks pass; select its sole alternative when any check fails.",
                evaluation="All twenty frozen private starting programs, evaluated once without model calls.",
                independent_verification="Separate exact Fraction calculations verify starting outputs, each feedback status, final declaration arithmetic and selected rule against the private reference.",
                snapshot_binding="Scored case, reference and gateway bytes match qualification commitments; all scoring uses their in-memory snapshots.",
                scope="The binary-rule pilot measures use of highly informative financial feedback; this reference does not measure general autonomous debugging.",
                counts=counts, status="passed", model_calls=0, paid_usd=0,
                private_material_emitted=False, human_adjudication="not_performed",
                manifest_sha256=qualified["manifest_sha256"],
                cases_sha256=qualified["cases_sha256"],
                references_sha256=qualified["references_sha256"],
                gateway_sha256=qualified["gateway_sha256"],
                independent_verifier_sha256=qualified["verifier_source_sha256"],
                correction_evaluator_sha256=sha256(Path(__file__).read_bytes()).hexdigest())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private-dir", type=Path, required=True)
    parser.add_argument("--manifest", type=Path,
                        default=ROOT / "experiments/feedback-pilot-v1/manifest.json")
    parser.add_argument("--gateway", type=Path,
                        default=ROOT / "experiments/feedback-pilot-v1/gateway.py")
    parser.add_argument("--out", type=Path, help="New sanitized receipt; existing evidence is never overwritten")
    args = parser.parse_args()
    try:
        receipt = evaluate_files(args.private_dir, args.manifest, args.gateway)
        if args.out:
            with args.out.open("xb") as stream:
                stream.write(audit.canonical(receipt))
    except (ValueError, KeyError, TypeError, OSError, ArithmeticError):
        parser.exit(1, "Deterministic reference failed; no private details emitted\n")
    print(json.dumps(receipt, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
