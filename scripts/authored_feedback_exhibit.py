"""Deterministic small public exhibit from closed, independently replayed records.

No model, candidate code execution, private vault, external access or inference.
"""

from __future__ import annotations
import argparse
import gzip
import hashlib
import json
import math
import importlib
import sys
from pathlib import Path

STUDY = "authored-failure-feedback-v1"
MODEL = "gpt-6-luna"
ARMS = ("notice", "execution")
SCORED = tuple((f"{prefix}{n:02}" for prefix in "ab" for n in range(1, 19)))
INVALID = {
    "invalid_provider_answer",
    "invalid_action",
    "inapplicable_edit",
    "source_interface_rejected",
    "execution_or_shape_failure",
}


class ExhibitError(ValueError):
    pass


def require(ok, code):
    if not ok:
        raise ExhibitError(code)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def unique(pairs):
    out = {}
    for key, value in pairs:
        require(key not in out, "duplicate_json_key")
        out[key] = value
    return out


def read(path):
    raw = (
        gzip.decompress(path.read_bytes())
        if path.suffix == ".gz"
        else path.read_bytes()
    )
    return json.loads(
        raw,
        object_pairs_hook=unique,
        parse_constant=lambda _: (_ for _ in ()).throw(ExhibitError("nonfinite_json")),
    )


def finite(value):
    try:
        return type(value) in (int, float) and math.isfinite(value)
    except OverflowError:
        return False


def numeric_output(actual, expected):
    return (
        isinstance(actual, dict)
        and set(actual) == set(expected)
        and all((finite(v) for v in actual.values()))
    )


def verdict(grade, baseline=None):
    if grade is None:
        return ("missing", False)
    if grade.get("status") in INVALID:
        return ("invalid", False)
    require(grade.get("status") == "graded", "unexpected_grade_status")
    rows = grade.get("rows")
    require(isinstance(rows, list) and len(rows) == 6, "probe_roster")
    require(len({row["id"] for row in rows}) == 6, "duplicate_probe")
    require(
        sum((row["group"] == "public" for row in rows)) == 2
        and sum((row["group"] == "withheld" for row in rows)) == 4,
        "probe_groups",
    )
    references = {row["id"]: row for row in (baseline or grade)["rows"]}
    passed = []
    for row in rows:
        require(row["id"] in references, "probe_identity")
        ref = references[row["id"]]
        require(
            row["group"] == ref["group"]
            and row["inputs"] == ref["inputs"]
            and (row["expected"] == ref["expected"]),
            "reference_changed",
        )
        expected = row["expected"]
        require(
            isinstance(expected, dict)
            and expected
            and all((finite(v) for v in expected.values())),
            "reference_not_numeric",
        )
        valid = numeric_output(row.get("observed"), expected)
        errors = (
            [
                key
                for key in sorted(expected)
                if not math.isclose(
                    row["observed"][key], expected[key], rel_tol=1e-08, abs_tol=1e-08
                )
            ]
            if valid
            else []
        )
        ok = valid and (not errors)
        require(
            row.get("valid") is valid
            and row.get("passed") is ok
            and (row.get("errors") == errors),
            "row_verdict_changed",
        )
        passed.append(ok)
    require(grade.get("whole_correct") is all(passed), "whole_verdict_changed")
    return ("graded", all(passed))


def mismatch_packet(baseline):
    groups = [
        [
            dict(
                example=row["id"],
                field=field,
                expected=row["expected"][field],
                observed=row["observed"][field],
            )
            for field in row["errors"]
        ]
        for row in baseline["rows"]
        if row["group"] == "public" and row["errors"]
    ]
    require(groups, "missing_public_failure")
    return [
        items[i]
        for i in range(max(map(len, groups)))
        for items in groups
        if i < len(items)
    ][:2]


def verify_registered(study, closed, analysis):
    study = Path(study).resolve()
    repo = study.parents[1]
    registration = read(study / "registration.json")
    require(
        sha((study / "registration.json").read_bytes())
        == closed["registration_sha256"],
        "registered_bytes_binding",
    )
    require(
        registration["study_id"] == STUDY
        and registration["image"] == closed["image"]
        and (registration["corpus_sha256"] == closed["corpus_sha256"]),
        "registered_manifest_binding",
    )
    require(
        registration["files"] == closed["registration_files"],
        "registered_file_inventory",
    )
    for name, pin in registration["files"].items():
        path = Path(name)
        require(
            not path.is_absolute()
            and ".." not in path.parts
            and (not (repo / path).is_symlink()),
            "registered_path",
        )
        require(sha((repo / path).read_bytes()) == pin, "registered_source_changed")
    sys.path[:0] = [str(repo), str(repo / "studies/financial_source_workflows")]
    core = importlib.import_module("studies.authored_failure_feedback.core")
    analytic = importlib.import_module("studies.authored_failure_feedback.analysis")
    require(
        Path(core.__file__).resolve() == study / "core.py"
        and Path(analytic.__file__).resolve() == study / "analysis.py",
        "registered_module_identity",
    )
    require(analytic.analyze(closed) == analysis, "frozen_analysis_reproduction")
    assignments = {row["id"]: row for row in read(study / "assignments.json")["cases"]}
    cases = {row["id"]: row for row in closed["cases"]}
    for item in closed["evidence"]:
        case_id = item["id"]
        assignment = assignments[case_id]
        baseline = cases[case_id]["baseline"]
        require(
            assignment["attempted_source_hash"]
            == core.previous.identity(item["source_files"])
            == item["source_sha256"],
            "registered_source_map",
        )
        require(
            assignment["baseline_hash"] == core.previous.identity(baseline),
            "registered_baseline_hash",
        )
        case = dict(
            id=case_id,
            title=item["title"],
            contract=item["contract"],
            source=item["source_files"]["finproj/core.py"],
            public=[
                dict(input=r["inputs"], expected=r["expected"])
                for r in baseline["rows"]
                if r["group"] == "public"
            ],
        )
        prompts = core.paired_prompts(case, baseline)
        for arm in ARMS:
            require(
                core.previous.identity(prompts[arm])
                == assignment["prompt_hashes"][arm]
                == item["arms"][arm]["prompt_sha256"],
                "registered_prompt_hash",
            )
    return dict(
        registration=sha((study / "registration.json").read_bytes()),
        assignments=sha((study / "assignments.json").read_bytes()),
        analysis_program=sha((study / "analysis.py").read_bytes()),
    )


def choose_example(outcomes):
    evaluable = [
        case_id
        for case_id in SCORED
        if all(outcomes[case_id][arm][0] == "graded" for arm in ARMS)
    ]
    require(evaluable, "no_evaluable_example")
    for case_id in evaluable:
        if outcomes[case_id]["notice"][1] != outcomes[case_id]["execution"][1]:
            return case_id, True
    return evaluable[0], False


def build(report, study=None):
    report = Path(report)
    source = next(
        (
            report / name
            for name in ("closed.json.gz", "capture.json", "closed.json")
            if (report / name).is_file()
        ),
        None,
    )
    require(source is not None, "missing_closed_capture")
    paths = {
        "closed": source,
        **{
            name: report / (name + ".json")
            for name in ("analysis", "billing", "replay")
        },
    }
    paths["inapplicable_edit"] = report / "inapplicable-edit.json"
    values = {name: read(path) for name, path in paths.items()}
    closed, analysis, billing, replay = (
        values[name] for name in ("closed", "analysis", "billing", "replay")
    )
    require(
        closed.get("schema") == "authored-failure-public-replay/v1"
        and closed.get("study_id") == STUDY,
        "capture_identity",
    )
    require(
        closed.get("data_kind") == "saved_measurements"
        and closed.get("closed_complete") is True
        and (closed.get("audit_passed") is True)
        and (not closed.get("audit_issues")),
        "capture_not_verified_closed",
    )
    require(closed.get("generation_count") == 76, "generation_roster")
    require(
        analysis.get("schema") == "authored-failure-feedback-analysis/v1"
        and analysis.get("study_id") == STUDY
        and (analysis.get("model") == MODEL),
        "analysis_identity",
    )
    require(
        analysis.get("source_input_sha256") == sha(canonical(closed)),
        "analysis_capture_binding",
    )
    require(
        analysis.get("data_kind") == "saved_measurements"
        and analysis.get("verification_passed") is True
        and (not analysis.get("judgement_discrepancies")),
        "analysis_unverified",
    )
    require(
        analysis.get("primary", {}).get("status") == "CLOSED"
        and analysis.get("generation_count") == 76,
        "analysis_incomplete",
    )
    require(
        replay.get("schema") == "authored-failure-replay-check/v1"
        and replay.get("passed") is True
        and (replay.get("generation_count") == 76)
        and (replay.get("cases") == 38)
        and (replay.get("data_kind") == "saved_measurements")
        and (replay.get("provider_calls") == 0),
        "replay_unverified",
    )
    require(
        billing.get("passed") is True
        and billing.get("closure_status") == "complete"
        and (billing.get("mode") == "live")
        and (not billing.get("discrepancies")),
        "billing_unverified",
    )
    require(
        billing.get("registration_sha256") == closed.get("registration_sha256"),
        "billing_registration_binding",
    )
    require(
        billing.get("totals", {}).get("generation_dispatched") == 76
        and billing["totals"].get("raw_usage_recomputed") == 76,
        "billing_generation_inventory",
    )
    cases = closed["cases"]
    require(
        len(cases) == 38 and len({row["id"] for row in cases}) == 38, "capture_roster"
    )
    indexed = {row["id"]: row for row in cases}
    require(set(indexed) == set(SCORED) | {"dev-a", "dev-b"}, "case_roster")
    evidence = {item["id"]: item for item in closed["evidence"]}
    require(
        set(evidence) == set(indexed) and len(evidence) == len(closed["evidence"]),
        "evidence_roster",
    )
    totals = {
        arm: dict(
            assigned=36,
            fully_correct=0,
            evaluable=0,
            invalid=0,
            missing=0,
            observed_incorrect=0,
        )
        for arm in ARMS
    }
    outcomes = {}
    for case_id, row in indexed.items():
        require(
            row["scope"] == ("scored" if case_id in SCORED else "development"),
            "scope_changed",
        )
        require(verdict(row["baseline"]) == ("graded", False), "baseline_not_failed")
        outcomes[case_id] = {}
        for arm in ARMS:
            kind, success = verdict(row[arm], row["baseline"])
            outcomes[case_id][arm] = (kind, success)
            if case_id in SCORED:
                total = totals[arm]
                total["fully_correct"] += success
                total[
                    {"graded": "evaluable", "invalid": "invalid", "missing": "missing"}[
                        kind
                    ]
                ] += 1
                total["observed_incorrect"] += kind == "graded" and (not success)
    for arm, total in totals.items():
        given = analysis["arms"][arm]
        for key, source_key in [
            ("assigned", "assigned"),
            ("fully_correct", "delivered_fully_correct"),
            ("evaluable", "graded_evaluable"),
            ("invalid", "invalid"),
            ("missing", "missing"),
            ("observed_incorrect", "observed_numerical_failures"),
        ]:
            require(total[key] == given[source_key], "arm_count_mismatch")
        require(
            total["evaluable"] + total["invalid"] + total["missing"] == 36,
            "arm_coverage",
        )
        total["fully_correct_percent"] = 100 * total["fully_correct"] / 36
        total["observed_damaged_programs"] = given["observed_numerical_program_damage"]
        total["damage_evaluable_programs"] = given[
            "observed_numerical_program_denominator"
        ]
        total["conservative_preservation_losses"] = given["conservative_program_damage"]
        total["preservation"] = dict(
            confirmed_preserved_withheld_inputs=given[
                "baseline_passing_withheld_input_denominator"
            ]
            - given["conservative_withheld_input_losses"],
            baseline_passing_withheld_inputs=given[
                "baseline_passing_withheld_input_denominator"
            ],
            observed_withheld_inputs=given[
                "observed_numerical_withheld_input_denominator"
            ],
            observed_regressed_inputs=given[
                "observed_numerical_withheld_input_regressions"
            ],
            unobserved_withheld_inputs=given["unknown_withheld_input_opportunities"],
        )
    primary = analysis["primary"]
    difference = (
        100
        * (totals["execution"]["fully_correct"] - totals["notice"]["fully_correct"])
        / 36
    )
    require(
        primary["assigned_denominator"] == 36
        and math.isclose(primary["registered_point_pp"], difference, abs_tol=1e-12),
        "primary_mismatch",
    )
    interval = analysis["family_cluster_bootstrap"]
    require(
        interval["method"] == "paired whole-family percentile bootstrap"
        and interval["clusters"] == 12
        and (interval["cluster_size"] == 3)
        and (interval["draws"] == 20000)
        and (interval["seed"] == 20261204)
        and (interval["confidence_level"] == 0.95),
        "interval_method",
    )
    require(
        all((finite(interval[key]) for key in ("lower_pp", "upper_pp")))
        and -100 <= interval["lower_pp"] <= interval["upper_pp"] <= 100,
        "interval_bounds",
    )
    selected, has_discordance = choose_example(outcomes)
    a01 = indexed["a01"]
    trace = []
    for ref in a01["baseline"]["rows"]:
        if ref["group"] != "public":
            continue
        row = dict(
            example=ref["id"],
            input=ref["inputs"],
            expected=ref["expected"],
            initial_output=ref["observed"],
        )
        for arm in ARMS:
            grade = a01[arm]
            matched = next(
                (r for r in (grade or {}).get("rows", []) if r["id"] == ref["id"]), None
            )
            row[arm + "_output"] = matched["observed"] if matched is not None else None
        trace.append(row)
    b13 = []
    for arm in ARMS:
        grade = indexed["b13"][arm]
        if (grade or {}).get("status") == "inapplicable_edit":
            item = evidence["b13"]["arms"][arm]
            require(item["files"] is None, "inapplicable_edit_has_files")
            b13.append(
                dict(
                    case_id="b13",
                    arm=arm,
                    status="inapplicable_edit",
                    delivered_program=False,
                    explanation="The source action did not apply. This is an unsuccessful delivery, not an observed incorrect financial program.",
                )
            )
    require(len(b13) == 1 and b13[0]["arm"] == "notice", "missing_b13_delivery_detail")
    supplement = values["inapplicable_edit"]
    supplied = json.dumps(supplement, separators=(",", ":")).encode()
    invalid_item = evidence["b13"]["arms"]["notice"]
    require(
        sha(supplied) == invalid_item["raw_text_sha256"], "inapplicable_answer_binding"
    )
    require(
        set(supplement) == {"step"}
        and set(supplement["step"]) == {"action", "edits"}
        and (supplement["step"]["action"] == "patch"),
        "inapplicable_action_shape",
    )
    edits = supplement["step"]["edits"]
    require(isinstance(edits, list) and len(edits) == 1, "inapplicable_edit_roster")
    edit = edits[0]
    require(
        set(edit) == {"path", "old", "new"}
        and edit["path"] in evidence["b13"]["source_files"]
        and isinstance(edit["old"], str)
        and edit["old"]
        and isinstance(edit["new"], str),
        "inapplicable_edit_shape",
    )
    occurrences = evidence["b13"]["source_files"][edit["path"]].count(edit["old"])
    require(
        occurrences == 0
        and invalid_item["files"] is None
        and (indexed["b13"]["notice"]["rows"] == [])
        and (indexed["b13"]["notice"]["whole_correct"] is None),
        "inapplicable_edit_not_executed",
    )
    b13[0].update(
        edit_path=edit["path"],
        requested_old_text_occurrences=occurrences,
        requested_old_text_sha256=sha(edit["old"].encode()),
        raw_answer_sha256=invalid_item["raw_text_sha256"],
        financial_grade=None,
    )
    registered = verify_registered(
        study
        or Path(__file__).resolve().parents[1] / "studies/authored_failure_feedback",
        closed,
        analysis,
    )
    cost_rows = [
        row for row in billing["by_scope_model_phase"] if row["scope"] == "scored"
    ]
    require(
        len(cost_rows) == 2
        and {row["phase"] for row in cost_rows} == set(ARMS)
        and all(
            (
                row["model"] == MODEL and row["generation_dispatched"] == 36
                for row in cost_rows
            )
        ),
        "billing_scored_coverage",
    )
    return dict(
        schema="authored-failure-feedback-exhibit/v1",
        study_id=STUDY,
        model=MODEL,
        evidence_sha256={key: sha(path.read_bytes()) for key, path in paths.items()},
        evidence_files={key: path.name for key, path in paths.items()},
        registration_sha256=closed["registration_sha256"],
        registered_source_sha256=registered,
        design=dict(
            scored_programs=36,
            authored_families=12,
            programs_per_family=3,
            development_programs=2,
            development_excluded=True,
            question="Does observed execution feedback improve one repair of a known-failed financial program?",
            interpretation="One model run on a purposive authored corpus; not failures generated by the model itself.",
        ),
        arms=totals,
        comparison=dict(
            execution_minus_notice_pp=difference,
            conditional_95_percent_interval_pp=[
                interval["lower_pp"],
                interval["upper_pp"],
            ],
            interval_method=interval["method"],
            clusters=12,
            bootstrap_draws=20000,
            bootstrap_seed=20261204,
            caveat="Conditional descriptive interval for twelve authored families; not a population guarantee.",
            preregistered_benefit_criteria_met=analysis["decision"]["all_criteria_met"],
            registered_target_pp=analysis["decision"]["target_pp"],
            minimum_net_extra_deliveries=analysis["decision"][
                "minimum_net_extra_deliveries"
            ],
            evaluable_pairs=primary["evaluable_pairs"],
            evaluable_pair_difference_pp=primary["evaluable_pair_difference_pp"],
            difference_explanation="The sole delivered-success difference is an inapplicable notice edit; no evaluable financial final was numerically wrong.",
        ),
        selected_example=dict(
            case_id=selected,
            rule="First scored evaluable discordance in frozen roster order; otherwise first pair with two evaluable programs.",
            evaluable_discordance=has_discordance,
            notice_fully_correct=outcomes[selected]["notice"][1],
            execution_fully_correct=outcomes[selected]["execution"][1],
        ),
        a01_trace=dict(
            case_id="a01",
            title=evidence["a01"]["title"],
            contract=evidence["a01"]["contract"],
            examples=trace,
            notice_whole_correct=outcomes["a01"]["notice"][1],
            execution_whole_correct=outcomes["a01"]["execution"][1],
            final_sources_identical=evidence["a01"]["arms"]["notice"]["files"]
            == evidence["a01"]["arms"]["execution"]["files"],
            worked_calculation=dict(
                net_foreign=trace[0]["expected"]["net_foreign"],
                foreign_units_per_base=trace[0]["input"]["rate"],
                operation="net foreign amount / foreign units per base",
                expected_base_units=trace[0]["expected"]["base_received"],
                initial_base_units=trace[0]["initial_output"]["base_received"],
                notice_base_units=trace[0]["notice_output"]["base_received"],
                execution_base_units=trace[0]["execution_output"]["base_received"],
            ),
        ),
        information=dict(
            shared=[
                "Same failed source and financial contract",
                "Same public inputs and expected answers",
                "Same failure notice, restricted Python interface and one-turn source-action schema",
                "Independent stateless contexts, same model and resource ceilings",
            ],
            execution_additional=mismatch_packet(a01["baseline"]),
            additional_scope="Up to two observed failing public fields; no withheld inputs, diagnosis, intermediate trace or correct patch.",
        ),
        delivery_details=b13,
        billing=dict(
            basis="Known tariff/list cost; not provider invoice confirmation.",
            unit="nanoUSD",
            scored_by_arm={
                row["phase"]: dict(
                    known_list_cost=row["settled_nanousd"],
                    held=row["held_nanousd"],
                    requests=row["generation_dispatched"],
                )
                for row in cost_rows
            },
            all_76_requests_known_list_cost=billing["totals"]["settled_nanousd"],
            new_hold=billing["totals"]["held_nanousd"],
        ),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report")
    parser.add_argument("--output", required=True)
    parser.add_argument("--study")
    args = parser.parse_args()
    result = build(args.report, args.study)
    with Path(args.output).open("x") as output:
        output.write(
            json.dumps(
                result,
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
                allow_nan=False,
            )
            + "\n"
        )
    print(
        json.dumps(
            {
                "schema": result["schema"],
                "output_bytes": Path(args.output).stat().st_size,
                "sha256": sha(Path(args.output).read_bytes()),
            }
        )
    )


if __name__ == "__main__":
    main()
