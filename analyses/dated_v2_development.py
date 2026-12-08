"""Read-only v2 DEVELOPMENT audit and public sanitized-evidence arithmetic replay.

No model, networking, credentials, gateway creation or scored-input loader.
"""

from __future__ import annotations
import argparse
import base64
from datetime import datetime
from hashlib import sha256
import json
from math import isclose, isfinite
from pathlib import Path
import sqlite3
from studies.dated_discrepancy import finance
from studies.dated_discrepancy_v2 import receipt

ROOT = Path(__file__).resolve().parents[1]
REGISTER = ROOT / "studies/dated_discrepancy_v2/registration.json"
REGISTRATION = "359612c35a5317644c2a403a2b19ba527b2acd202738473a3d4491e236d0e2af"
ARMS = ("verdict", "dated")
RATES = {
    "ordinary_input_tokens": 100,
    "cached_input_tokens": 10,
    "short_cache_write_tokens": 125,
    "long_cache_write_tokens": 250,
    "output_tokens": 500,
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def canonical(value):
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def load(path):
    return json.loads(Path(path).read_bytes())


def file_hash(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def write_new(path, value):
    with Path(path).open("x") as out:
        out.write(json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n")


def ledger_checks(program, paths):
    """Independently reconstruct every row, then separately aggregate all metrics."""
    finance.validate_program(program)
    checks = []
    for path in paths:
        actual = finance.simulate(program, path)
        expected = finance.independent(path)
        okay = finance.discrepancy(actual, expected) is None
        measured, reference = (
            finance.metrics(actual),
            finance.independent_metrics(expected),
        )
        for arm in finance.ARMS:
            for field, value in reference[arm].items():
                observed = measured[arm][field]
                if type(value) is float:
                    okay &= type(observed) in (float, int) and isclose(
                        observed,
                        value,
                        rel_tol=finance.REL_TOL,
                        abs_tol=finance.ABS_TOL,
                    )
                else:
                    okay &= observed == value and type(observed) is type(value)
        checks.append(bool(okay))
    return checks


def outcome(case, answer):
    paths = [case["public_path"], *case["withheld_paths"]]
    require(len(paths) == 4, "Expected one public plus three private development paths")
    original = ledger_checks(case["starting_program"], paths)
    refs = [finance.independent_winners(finance.independent(p)) for p in paths]
    row = dict(
        originally_correct=all(original),
        original_paths_passed=original,
        delivered=False,
        program_correct=None,
        final_paths_passed=[],
        repair=False,
        damage=False,
        claims_valid=False,
        sharpe_correct=None,
        wealth_correct=None,
        joint_correct=None,
        right_claims_faulty_ledger=False,
        kind="missing",
    )
    if answer is None:
        return row
    if not isinstance(answer, dict):
        return row | {"kind": "invalid"}
    claims = answer.get("conclusions")
    valid_claims = (
        isinstance(claims, dict)
        and set(claims) == {"sharpe", "wealth"}
        and all(
            isinstance(v, str) and v in {"active", "passive", "tie", "undefined"}
            for v in claims.values()
        )
    )
    if valid_claims:
        s, w = (claims[k] == refs[0][k] for k in ("sharpe", "wealth"))
        row.update(
            claims_valid=True, sharpe_correct=s, wealth_correct=w, joint_correct=s and w
        )
    action = answer.get("action")
    canonical_answer = (
        set(answer) == {"action", "program", "conclusions"} and valid_claims
    )
    if action == "abstain" and answer.get("program") is None:
        return row | {"kind": "abstain" if canonical_answer else "invalid"}
    if (
        not isinstance(action, str)
        or action not in {"unchanged", "replace"}
        or action == "unchanged"
        and answer.get("program") is not None
    ):
        return row | {"kind": "invalid"}
    try:
        program = (
            case["starting_program"] if action == "unchanged" else answer.get("program")
        )
        checks = ledger_checks(program, paths)
    except (TypeError, ValueError, KeyError, OverflowError):
        return row | {"kind": "invalid"}
    correct = all(checks)
    return row | dict(
        kind="delivered" if canonical_answer else "invalid",
        delivered=True,
        program_correct=correct,
        final_paths_passed=checks,
        repair=not row["originally_correct"] and correct,
        damage=row["originally_correct"] and not correct,
        right_claims_faulty_ledger=row["joint_correct"] is True and not correct,
    )


def aggregate(rows):
    defective = [r for r in rows if not r["originally_correct"]]
    clean = [r for r in rows if r["originally_correct"]]
    return dict(
        assigned=len(rows),
        defective_assigned=len(defective),
        clean_assigned=len(clean),
        delivered=sum(r["delivered"] for r in rows),
        repairs=sum(r["repair"] for r in rows),
        clean_preserved=sum(r["program_correct"] is True for r in clean),
        clean_damaged=sum(r["damage"] for r in rows),
        clean_nondelivered=sum(not r["delivered"] for r in clean),
        correct_sharpe=sum(r["sharpe_correct"] is True for r in rows),
        wrong_sharpe=sum(r["sharpe_correct"] is False for r in rows),
        correct_wealth=sum(r["wealth_correct"] is True for r in rows),
        wrong_wealth=sum(r["wealth_correct"] is False for r in rows),
        correct_joint=sum(r["joint_correct"] is True for r in rows),
        right_claims_faulty_ledger=sum(r["right_claims_faulty_ledger"] for r in rows),
        missing=sum(r["kind"] == "missing" for r in rows),
        invalid=sum(r["kind"] == "invalid" for r in rows),
        abstentions=sum(r["kind"] == "abstain" for r in rows),
    )


def raw_usage(body):
    """Cost derivation written separately from the operational/receipt code."""
    u = body["usage"]
    d = u["input_tokens_details"]
    w = d.get("cache_write_tokens_details", {})
    short, long = w.get("ttl_30m_tokens", 0), w.get("ttl_12h_tokens", 0)
    cached = d["cached_tokens"]
    written = d.get("cache_write_tokens", 0)
    require(written == short + long, "Cache-write totals disagree")
    values = dict(
        ordinary_input_tokens=u["input_tokens"] - cached - written,
        cached_input_tokens=cached,
        short_cache_write_tokens=short,
        long_cache_write_tokens=long,
        output_tokens=u["output_tokens"],
    )
    require(
        all(type(x) is int and x >= 0 for x in values.values()),
        "Invalid usage category",
    )
    require(
        u["total_tokens"] == u["input_tokens"] + u["output_tokens"],
        "Total token mismatch",
    )
    return values, sum(values[k] * rate for k, rate in RATES.items())


def private_audit(snapshot):
    """Only explicit snapshot files are opened; no custody traversal or v1 inputs."""
    snapshot = Path(snapshot)
    files = {
        key: snapshot / name
        for key, name in {
            "cases": "cases.json",
            "ledger": "ledger.sqlite3",
            "closure": "closure.json",
            "grades": "grades.json",
        }.items()
    }
    before = {k: file_hash(p) for k, p in files.items()}
    reg = load(REGISTER)
    require(file_hash(REGISTER) == REGISTRATION, "Registration differs")
    require(
        before["cases"] == reg["private_scope_sha256"]["development"],
        "Development commitment differs",
    )
    cases = load(files["cases"])["cases"]
    require(
        all(c["scope"] == "development" for c in cases), "Nondevelopment input blocked"
    )
    require(len(cases) == 6, "Development cohort size")
    byid = {c["id"]: c for c in cases}
    assignments = [a for a in reg["assignments"] if a["scope"] == "development"]
    amap = {a["slot"]: a for a in assignments}
    require(len(assignments) == 12, "Development assignment count")
    closure = load(files["closure"])
    require(
        closure["status"] == "stopped"
        and closure["registration_sha256"] == REGISTRATION,
        "Terminal binding",
    )
    db = sqlite3.connect(files["ledger"].resolve().as_uri() + "?mode=ro", uri=True)
    db.execute("PRAGMA query_only=ON")
    db.execute("BEGIN")
    header = json.loads(db.execute("SELECT body FROM header WHERE id=1").fetchone()[0])
    require(
        header["mode"] == "live"
        and header["stage"] == "development"
        and header["manifest_sha256"] == REGISTRATION
        and header["slots"] == list(amap),
        "Ledger header binding",
    )
    require(
        header["allocation_nanousd"] == 49_152_000
        and header["config"]["max_output_tokens"] == 4096,
        "Stage resource identity",
    )
    deadline = datetime.fromisoformat(header["deadline_utc"])
    cutoff = datetime.fromisoformat(header["hard_cutoff_utc"])
    require(deadline <= cutoff, "Deadline beyond cutoff")
    records = {}
    seen = set()
    for slot, reserved, settled, generated, state, raw in db.execute(
        "SELECT slot,reserved,settled,generated,state,record FROM calls ORDER BY rowid"
    ):
        require(slot in amap and slot not in records, "Unexpected slot")
        info = json.loads(raw)
        require(
            datetime.fromisoformat(info["created_utc"]) < deadline,
            "Attempt after stage deadline",
        )
        if generated:
            require(
                datetime.fromisoformat(info["dispatched_utc"]) < deadline,
                "Generation after stage deadline",
            )
        audit = receipt.check_record(
            info, amap[slot], reserved, settled, generated, state
        )
        # Reconstruct the registered request from only this development case.
        from studies.dated_discrepancy_v2 import registry, provider

        case = byid[amap[slot]["case_id"]]
        expected_request = provider.request(registry.packets(case)[amap[slot]["arm"]])
        require(
            canonical(expected_request) == canonical(info["request"]),
            "Actual request differs from development packet",
        )
        for identifier in (
            info.get("response_id"),
            (info.get("transport") or {}).get("request_id"),
            (info.get("count_transport") or {}).get("request_id"),
        ):
            if identifier is not None:
                require(identifier not in seen, "Reused provider identity")
                seen.add(identifier)
        public = dict(
            state=state,
            generation_dispatched=bool(generated),
            settled_nanousd=audit["settled_nanousd"],
            held_nanousd=audit["held_nanousd"],
            request_sha256=info["request_sha256"],
            response_sha256=info.get("response_sha256"),
            count_raw_sha256=info.get("count_raw_sha256"),
            counted_input=info.get("counted_input"),
            usage=None,
            latency_seconds=None,
            count_latency_seconds=(info.get("count_transport") or {}).get(
                "latency_seconds"
            ),
            failure_code=info.get("failure_code"),
        )
        answer = None
        if generated and info.get("response_raw_base64"):
            body = json.loads(
                base64.b64decode(info["response_raw_base64"], validate=True)
            )
            usage, amount = raw_usage(body)
            require(amount == settled, "Independent raw cost differs")
            public["usage"] = usage
            public["reasoning_tokens"] = body["usage"]["output_tokens_details"].get(
                "reasoning_tokens", 0
            )
            public["latency_seconds"] = info["transport"]["latency_seconds"]
            if state == "complete":
                answer = receipt.completed_answer(body)
        if state == "confirmed_unsent":
            require(
                not generated
                and "transport" not in info
                and "dispatched_utc" not in info,
                "Unexpected unsent evidence",
            )
            require(info.get("counted_input") is not None, "Count did not finish")
            public["failure_boundary"] = (
                "successful count; post-count qualification before generation intent/transport"
            )
        public["grade"] = outcome(case, answer)
        records[slot] = public
    db.close()
    require(
        len(records) == closure["costs"]["attempts"], "Closure attempt count differs"
    )
    rows = []
    for a in assignments:
        row = records.get(a["slot"]) or dict(
            state="unrun",
            generation_dispatched=False,
            settled_nanousd=0,
            held_nanousd=0,
            usage=None,
            latency_seconds=None,
            count_latency_seconds=None,
            grade=outcome(byid[a["case_id"]], None),
        )
        rows.append(dict(slot=a["slot"], arm=a["arm"], **row))
    baseline_rows = {}
    for method in ("always_passive", "repeat_starting_book"):
        values = []
        for a in assignments:
            case = byid[a["case_id"]]
            claims = (
                {"sharpe": "passive", "wealth": "passive"}
                if method == "always_passive"
                else finance.winners(
                    finance.simulate(case["starting_program"], case["public_path"])
                )
            )
            values.append(
                dict(
                    slot=a["slot"],
                    arm=a["arm"],
                    **outcome(
                        case, dict(action="unchanged", program=None, conclusions=claims)
                    ),
                )
            )
        baseline_rows[method] = values
    prior = load(ROOT / "reports/dated-discrepancy-v2/prior-exposure.json")
    evidence = dict(
        schema="dated-discrepancy-v2-development-sanitized/v1",
        source_revision="af2c8b6fc12ede72f01b66ad4b8b6751922e6f7f",
        registration_sha256=REGISTRATION,
        source_sha256=before,
        closure_status=closure["status"],
        closure_reason=closure["reason"],
        closure_utc=closure["closed_utc"],
        opened_utc=header["opened_utc"],
        rows=rows,
        no_call_baseline_rows=baseline_rows,
        historical=dict(
            total_exposure_nanousd=prior["total_exposure_nanousd"],
            held_nanousd=prior["prior_held_nanousd"],
            settled_nanousd=prior["total_exposure_nanousd"]
            - prior["prior_held_nanousd"],
        ),
        rates_nanousd_per_token=RATES,
        reported_closure_costs=closure["costs"],
        limitation="Sanitized derived outcomes support arithmetic and count reproduction; the four private development paths and raw model request/response contents are not published. This is not a public hidden-path replay.",
    )
    require(
        header["prior"]["total_exposure_nanousd"]
        == prior["total_exposure_nanousd"]
        == closure["costs"]["prior_exposure_nanousd"],
        "Historical prior binding",
    )
    result = public_replay(evidence)
    require(
        result["new_settled_nanousd"] == closure["costs"]["settled_nanousd"]
        and result["new_held_nanousd"] == closure["costs"]["held_nanousd"],
        "Closure amounts differ",
    )
    require(
        result["cumulative_exposure_nanousd"]
        == closure["costs"]["total_exposure_nanousd"],
        "Closure cumulative differs",
    )
    saved = load(files["grades"])
    require(
        saved["model_dispatches"] == result["generations"]
        and saved["settled_nanousd"] == result["new_settled_nanousd"],
        "Saved grades differ",
    )
    for arm in ARMS:
        require(
            saved["results"]["arms"][arm]["verified_repairs"]
            == result["full_assigned_model_arms"][arm]["repairs"],
            "Saved repair aggregate differs",
        )
    after = {k: file_hash(p) for k, p in files.items()}
    require(before == after, "Source snapshot changed")
    return evidence, result


def registered_development_slots():
    require(file_hash(REGISTER) == REGISTRATION, "Registered assignments changed")
    return {
        item["slot"]: item
        for item in load(REGISTER)["assignments"]
        if item["scope"] == "development"
    }


def public_replay(evidence):
    require(
        evidence["schema"] == "dated-discrepancy-v2-development-sanitized/v1",
        "Evidence schema",
    )
    require(evidence["registration_sha256"] == REGISTRATION, "Registration identity")
    require(evidence["rates_nanousd_per_token"] == RATES, "Unexpected rates")
    rows = evidence["rows"]
    require(
        len(rows) == 12 and len({r["slot"] for r in rows}) == 12,
        "Twelve unique slots required",
    )
    slots = registered_development_slots()
    require(
        [row["slot"] for row in rows] == list(slots), "Registered slot order differs"
    )
    settled = held = 0
    for row in rows:
        assignment = slots[row["slot"]]
        require(row["arm"] == assignment["arm"], "Arm binding")
        if row["state"] != "unrun":
            require(
                row["request_sha256"] == assignment["request_sha256"], "Request binding"
            )
        if row["usage"] is not None:
            amount = sum(row["usage"][k] * v for k, v in RATES.items())
            require(amount == row["settled_nanousd"], "Sanitized cost mismatch")
        require(
            row["state"] != "unrun" or not row["generation_dispatched"],
            "Unrun slot dispatched",
        )
        settled += row["settled_nanousd"] or 0
        held += row["held_nanousd"]
    observed_slots = {
        r["slot"]
        for r in rows
        if r["generation_dispatched"] and r["grade"]["delivered"]
    }
    arms = {
        arm: aggregate([r["grade"] for r in rows if r["arm"] == arm]) for arm in ARMS
    }
    observed = {
        arm: aggregate(
            [
                r["grade"]
                for r in rows
                if r["arm"] == arm and r["slot"] in observed_slots
            ]
        )
        for arm in ARMS
    }
    baselines = {}
    require(
        set(evidence["no_call_baseline_rows"])
        == {"always_passive", "repeat_starting_book"},
        "Baseline methods",
    )
    for method, brows in evidence["no_call_baseline_rows"].items():
        require(
            len(brows) == len(slots)
            and all(r["arm"] == slots.get(r["slot"], {}).get("arm") for r in brows),
            "Baseline arm binding",
        )
        require(
            {r["slot"] for r in brows} == {r["slot"] for r in rows},
            "Unmatched baseline context",
        )
        baselines[method] = dict(
            full_assigned={
                arm: aggregate([r for r in brows if r["arm"] == arm]) for arm in ARMS
            },
            matched_observed={
                arm: aggregate(
                    [
                        r
                        for r in brows
                        if r["arm"] == arm and r["slot"] in observed_slots
                    ]
                )
                for arm in ARMS
            },
        )
    latencies = [
        r["latency_seconds"] for r in rows if r.get("latency_seconds") is not None
    ]
    historical = evidence["historical"]
    require(
        historical["settled_nanousd"] + historical["held_nanousd"]
        == historical["total_exposure_nanousd"],
        "Historical reconciliation",
    )
    return dict(
        schema="dated-discrepancy-v2-development-postmortem/v1",
        registration_sha256=REGISTRATION,
        assigned_slots=12,
        attempted_slots=sum(r["state"] != "unrun" for r in rows),
        generations=sum(r["generation_dispatched"] for r in rows),
        complete_replies=sum(r["state"] == "complete" for r in rows),
        confirmed_unsent=sum(r["state"] == "confirmed_unsent" for r in rows),
        unrun=sum(r["state"] == "unrun" for r in rows),
        invalid=sum(r["state"] == "invalid_response" for r in rows),
        abstentions=sum(r["grade"]["kind"] == "abstain" for r in rows),
        new_settled_nanousd=settled,
        new_held_nanousd=held,
        cumulative_settled_nanousd=historical["settled_nanousd"] + settled,
        cumulative_held_nanousd=historical["held_nanousd"] + held,
        cumulative_exposure_nanousd=historical["total_exposure_nanousd"]
        + settled
        + held,
        latency=dict(
            measured_generation_calls=len(latencies),
            total_seconds=sum(latencies),
            mean_seconds=sum(latencies) / len(latencies) if latencies else None,
        ),
        elapsed_stage_seconds=(
            datetime.fromisoformat(evidence["closure_utc"])
            - datetime.fromisoformat(evidence["opened_utc"])
        ).total_seconds(),
        full_assigned_model_arms=arms,
        observed_deliveries_model_arms=observed,
        no_call_baselines=baselines,
        paired_causal_estimate=None,
        interval=None,
        decision="Development did not qualify; scored remains unopened. No retry or extension.",
        scope="Stopped development evidence only; no treatment-effect or investment-performance estimate; list-price accounting, not invoice payment.",
    )


def completed_reporting_input(snapshot, evidence):
    """Compact numerical reporting inputs derived ONLY from closed development."""
    snapshot = Path(snapshot)
    before = {
        key: file_hash(snapshot / name)
        for key, name in {"cases": "cases.json", "ledger": "ledger.sqlite3"}.items()
    }
    require(
        all(before[k] == evidence["source_sha256"][k] for k in before),
        "Reporting source binding",
    )
    cases = load(snapshot / "cases.json")["cases"]
    require(all(c["scope"] == "development" for c in cases), "Development only")
    byid = {c["id"]: c for c in cases}
    by_slot = {r["slot"]: r for r in evidence["rows"]}
    assignments = {
        a["slot"]: a
        for a in load(REGISTER)["assignments"]
        if a["scope"] == "development"
    }
    db = sqlite3.connect(
        (snapshot / "ledger.sqlite3").resolve().as_uri() + "?mode=ro", uri=True
    )
    db.execute("PRAGMA query_only=ON")
    rows = []
    for slot, raw in db.execute(
        "SELECT slot,record FROM calls WHERE state='complete' ORDER BY rowid"
    ):
        info = json.loads(raw)
        body = json.loads(base64.b64decode(info["response_raw_base64"], validate=True))
        answer = receipt.completed_answer(body)
        case = byid[assignments[slot]["case_id"]]
        program = (
            answer["program"]
            if answer["action"] == "replace"
            else case["starting_program"]
        )
        candidate = finance.metrics(finance.simulate(program, case["public_path"]))
        reference = finance.independent_metrics(
            finance.independent(case["public_path"])
        )
        numerical = lambda values: {
            arm: {field: values[arm][field] for field in ("sharpe", "wealth")}
            for arm in finance.ARMS
        }
        source = by_slot[slot]
        rows.append(
            dict(
                slot=slot,
                arm=assignments[slot]["arm"],
                candidate_public_metrics=numerical(candidate),
                independent_reference_public_metrics=numerical(reference),
                claims_as_submitted=answer["conclusions"],
                paths_passed=source["grade"]["final_paths_passed"],
                path_order=["public", "withheld_1", "withheld_2", "withheld_3"],
                request_sha256=info["request_sha256"],
                response_sha256=info["response_sha256"],
                counted_input_tokens=info["counted_input"],
                usage=body["usage"],
                cost_categories=source["usage"],
                settled_nanousd=source["settled_nanousd"],
                generation_latency_seconds=source["latency_seconds"],
                generation_calls=1,
                completed_submissions=1,
            )
        )
    db.close()
    require(
        before
        == {
            key: file_hash(snapshot / name)
            for key, name in {"cases": "cases.json", "ledger": "ledger.sqlite3"}.items()
        },
        "Reporting source changed",
    )
    return dict(
        schema="closed-development-reporting-input/v1",
        evidence_kind="derived from closed dev only",
        study="dated-discrepancy-v2",
        scope="development",
        registration_sha256=REGISTRATION,
        source_revision=evidence["source_revision"],
        source_sha256=evidence["source_sha256"],
        rows=rows,
        limitation="Two delivered submissions of one authored development case. Public numerical outputs and path pass flags only; no sealed paths, programme source, new model observation or treatment-effect estimate.",
    )


def check_reporting_input(data):
    require(
        data["schema"] == "closed-development-reporting-input/v1"
        and data["scope"] == "development",
        "Reporting input schema",
    )
    require(data["registration_sha256"] == REGISTRATION, "Reporting registration")

    def winner(values, field):
        a, p = (values[arm][field] for arm in finance.ARMS)
        if (
            a is None
            or p is None
            or not all(type(v) in (int, float) and isfinite(v) for v in (a, p))
        ):
            return "undefined"
        tolerance = 1e-10 if field == "sharpe" else 1e-6
        return "tie" if abs(a - p) <= tolerance else "active" if a > p else "passive"

    rows = []
    slots = registered_development_slots()
    received = set()
    for row in data["rows"]:
        slot = row["slot"]
        require(
            slot in slots and slot not in received,
            "Unexpected or repeated reporting slot",
        )
        received.add(slot)
        require(
            row["arm"] == slots[slot]["arm"]
            and row["request_sha256"] == slots[slot]["request_sha256"],
            "Reporting request binding",
        )
        require(
            row["path_order"] == ["public", "withheld_1", "withheld_2", "withheld_3"]
            and len(row["paths_passed"]) == 4
            and all(passed is True for passed in row["paths_passed"]),
            "Four verified paths required for a reporting readback",
        )
        observed = {
            field: winner(row["candidate_public_metrics"], field)
            for field in ("sharpe", "wealth")
        }
        expected = {
            field: winner(row["independent_reference_public_metrics"], field)
            for field in ("sharpe", "wealth")
        }
        reported = row["claims_as_submitted"]
        rows.append(
            dict(
                slot=row["slot"],
                arm=row["arm"],
                mechanical_claims=observed,
                reference_claims=expected,
                submitted_joint_correct=reported == expected,
                mechanical_joint_correct=observed == expected,
                claim_error_avoided=reported != expected and observed == expected,
            )
        )
    return dict(
        observed_submissions=len(rows),
        rows=rows,
        submitted_joint_correct=sum(r["submitted_joint_correct"] for r in rows),
        mechanical_joint_correct=sum(r["mechanical_joint_correct"] for r in rows),
        claim_errors_avoided=sum(r["claim_error_avoided"] for r in rows),
        scope="Offline recomputation on the same two closed-development submissions; no intervention, independent sample or model-call result.",
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("audit-development-snapshot")
    p.add_argument("--snapshot", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    for name in ("replay-public", "replay-reporting"):
        p = sub.add_parser(name)
        p.add_argument("--evidence", required=True, type=Path)
        p.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)
    if args.command == "replay-reporting":
        write_new(args.out, check_reporting_input(load(args.evidence)))
    elif args.command == "replay-public":
        write_new(args.out, public_replay(load(args.evidence)))
    else:
        evidence, result = private_audit(args.snapshot)
        args.out.mkdir(mode=0o700, parents=True, exist_ok=False)
        write_new(args.out / "evidence.json", evidence)
        write_new(args.out / "receipt.json", result)
        reporting = completed_reporting_input(args.snapshot, evidence)
        write_new(args.out / "completed-reporting-input.json", reporting)
        write_new(
            args.out / "mechanical-reporting-check.json",
            check_reporting_input(reporting),
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
