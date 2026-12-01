"""Read saved offline captures and independently reconcile their arithmetic.

The checker imports trusted grading and never imports the scripted controller.
It interprets only the two-field data declaration. It does not execute Python,
shell, a model, or an evaluation roster. Expected answers remain trusted data.
"""
from argparse import ArgumentParser
from decimal import Decimal, localcontext
from hashlib import sha256
import json
from pathlib import Path
import re
from xml.etree import ElementTree

if __package__:
    from .grading import grade, reference
else:
    from grading import grade, reference

METHODS = ("direct", "masked", "verifier")
STAGES = ("fill", "gross_cash", "cash", "holdings", "equity")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def _text(value):
    if value == 0:
        return "0"
    text = format(value, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def independent_execute(inputs, program):
    """Separate cash-flow reconstruction of a recorded data-only declaration."""
    # Validating a reference also validates feasible inputs before replay.
    reference(inputs)
    require(isinstance(program, dict) and set(program) == {"execution", "charge"}, "Unknown declaration")
    require(program["execution"] in ("adverse", "mid") and program["charge"] in ("once", "omit", "twice"),
            "Unsupported declaration operation")
    with localcontext() as ctx:
        ctx.prec = 120
        x = {key: Decimal(value) for key, value in inputs.items()}
        quantity = x["qty"]
        unit_slip = x["slip"] if quantity > 0 else -x["slip"]
        price = x["quote"] + (unit_slip if program["execution"] == "adverse" else Decimal(0))
        gross = x["cash"] - quantity * price
        charge = {"once": x["fee"], "omit": Decimal(0), "twice": 2*x["fee"]}[program["charge"]]
        cash = gross - charge
        position = x["holdings"] + quantity
        wealth = cash + position * x["mark"]
        numbers = (price, gross, cash, position, wealth)
    return dict(trace=[dict(stage=stage, value=_text(value)) for stage, value in zip(STAGES, numbers, strict=True)],
                output=dict(cash=_text(cash), holdings=_text(position), equity=_text(wealth)))


def _feedback(inputs, observed):
    expected = reference(inputs)
    with localcontext() as ctx:
        ctx.prec = 120
        actual = Decimal(observed["output"]["equity"])
        correct = Decimal(expected["output"]["equity"])
        residual = actual-correct
    return dict(check="post-trade total-wealth conservation", status="passed" if residual == 0 else "failed",
                observed_equity=_text(actual), expected_equity=_text(correct), residual=_text(residual), units="USD")


def _diagnostics(inputs, observed, mode):
    expected = reference(inputs)
    matches = [actual == correct for actual, correct in zip(observed["trace"], expected["trace"], strict=True)]
    feedback = _feedback(inputs, observed)
    if mode == "intermediate":
        first = next((stage for stage, passed in zip(STAGES, matches, strict=True) if not passed), "clean")
        return dict(diagnosis=first, checks=[dict(stage=stage, passed=passed)
                    for stage, passed in zip(STAGES, matches, strict=True)], feedback=feedback)
    with localcontext() as ctx:
        ctx.prec = 120
        x = {key: Decimal(value) for key, value in inputs.items()}
        difference = Decimal(feedback["residual"])
        slip_error = x["slip"] > 0 and difference == abs(x["qty"]) * x["slip"]
        fee_error = x["fee"] > 0 and difference in (x["fee"], -x["fee"])
    if difference == 0:
        diagnosis = "clean"
    elif slip_error != fee_error:
        diagnosis = "fill" if slip_error else "cash"
    else:
        diagnosis = "ambiguous"
    return dict(diagnosis=diagnosis, checks=[dict(stage="equity", passed=difference == 0)], feedback=feedback)


def verify_observations(observations, scores, *, direct_program=None):
    """Audit data already captured; do not invoke a repair policy or executor."""
    require(isinstance(observations, list) and isinstance(scores, list) and len(observations) == len(scores) > 0,
            "Capture and score roster differ")
    require(len({row["id"] for row in observations}) == len(observations), "Duplicate capture identifier")
    totals = {method: dict(assigned=0, whole=0, output_correct=0, checks_passed=0, checks_total=0,
                          regressions=0, repairs=0, actions=0) for method in METHODS}
    counts = dict(cases=len(observations), initial_defective=0, initial_correct=0,
                  final_diagnoses_correct=0, intermediate_diagnoses_correct=0)
    for row, scoring in zip(observations, scores, strict=True):
        label = row["id"]
        require(scoring["id"] == label and isinstance(row["family"], str) and row["family"],
                "Score identity or task family differs")
        inputs, provisional = row["inputs"], row["provisional"]
        initial = independent_execute(inputs, provisional)
        expected = reference(inputs)
        execution_failed = row["initial"] is None
        if execution_failed:
            require(isinstance(row.get("initial_error"),str) and row["initial_error"], f"{label}: missing initial error")
        else:
            require(row["initial"] == initial, f"{label}: original capture arithmetic differs")
        require(scoring["reference"] == expected, f"{label}: trusted reference differs")
        require(set(row["conditions"]) == set(METHODS) and set(scoring["grades"]) == set(METHODS),
                f"{label}: condition names differ")
        clean = grade(None if execution_failed else provisional, inputs, independent_execute)["whole"]
        counts["initial_correct" if clean else "initial_defective"] += 1
        correct_diagnosis = "execution_or_schema" if execution_failed else next((stage for stage, a, b in
                                  zip(STAGES, initial["trace"], expected["trace"], strict=True) if a != b), "clean")
        require(set(row["diagnostics"]) == {"final", "intermediate"}, f"{label}: diagnostic conditions differ")
        for mode in ("final", "intermediate"):
            diagnosis = dict(diagnosis="not_run",checks=[],feedback=None) if execution_failed else _diagnostics(inputs,initial,mode)
            require(row["diagnostics"][mode] == diagnosis, f"{label}: {mode} diagnostic differs")
            counts[mode + "_diagnoses_correct"] += int(diagnosis["diagnosis"] == correct_diagnosis)
        for method in METHODS:
            condition = row["conditions"][method]
            require(condition["status"] in ("complete","timeout","invalid_output","not_run"),
                    f"{label}: unknown scripted outcome")
            complete = condition["status"] == "complete"
            require(not execution_failed or (condition["status"] == "not_run" and
                    condition.get("reason") == "initial execution failed"), f"{label}: executed after original failure")
            result = grade(condition.get("program") if complete else None, inputs, independent_execute)
            require(scoring["grades"][method] == result, f"{label}: {method} trusted grade differs")
            if not complete:
                require(set(condition) == {"status","reason"} and isinstance(condition["reason"],str) and condition["reason"],
                        f"{label}: invalid retained failure")
                totals[method]["assigned"] += 1
                totals[method]["checks_total"] += result["checks_total"]
                totals[method]["regressions"] += int(clean)
                continue
            require(condition["observed"] == initial, f"{label}: {method} provisional artifact differs")
            require(condition["final"] == independent_execute(inputs, condition["program"]),
                    f"{label}: {method} final capture differs")
            actions = condition.get("actions", [])
            require(isinstance(actions, list) and len(actions) <= 1, f"{label}: {method} revision budget differs")
            if method == "direct":
                require(not actions, f"{label}: direct condition received a revision")
                require(condition["program"] == provisional and condition["feedback"] is None,
                        f"{label}: frozen direct control differs")
            else:
                feedback = dict(check="masked", status="unavailable") if method == "masked" else _feedback(inputs, initial)
                require(condition["feedback"] == feedback, f"{label}: {method} feedback differs or leaked")
                if method == "masked":
                    require(actions == [dict(field="execution", value="adverse", changed=provisional["execution"] != "adverse")],
                            f"{label}: masked scripted edit differs")
                if method == "verifier":
                    with localcontext() as ctx:
                        ctx.prec = 120
                        residual = Decimal(feedback["residual"])
                        slip_drag = abs(Decimal(inputs["qty"])) * Decimal(inputs["slip"])
                        fee = Decimal(inputs["fee"])
                        field, value = None, None
                        if residual != 0:
                            if slip_drag > 0 and residual == slip_drag:
                                field, value = "execution", "adverse"
                            elif fee > 0 and residual in (fee,-fee):
                                field, value = "charge", "once"
                        expected_actions = [] if field is None else [dict(field=field,value=value,
                                                   changed=provisional[field] != value)]
                    require(actions == expected_actions, f"{label}: verifier residual rule or precedence differs")
                applied = dict(provisional)
                for action in actions:
                    require(set(action) == {"field", "value", "changed"} and action["field"] in applied,
                            f"{label}: invalid typed action")
                    require(action["changed"] is (action["value"] != applied[action["field"]]),
                            f"{label}: action change flag differs")
                    applied[action["field"]] = action["value"]
                require(applied == condition["program"], f"{label}: repair differs from recorded action")
            item = totals[method]
            item["assigned"] += 1
            item["whole"] += int(result["whole"])
            item["output_correct"] += int(result["visible_output_correct"])
            item["checks_passed"] += result["checks_passed"]
            item["checks_total"] += result["checks_total"]
            item["regressions"] += int(clean and not result["whole"])
            item["repairs"] += int(not clean and result["whole"])
            item["actions"] += len(actions)
    return dict(schema_version=1, counts=counts, methods=totals)



def _rate(numerator, denominator):
    return dict(numerator=numerator, denominator=denominator,
                rate=numerator / denominator if denominator else None)


def _first(row, score):
    if not isinstance(row["initial"],dict) or not isinstance(row["initial"].get("trace"),list) or len(row["initial"]["trace"]) != 5:
        return "execution_or_schema"
    return next((stage for stage, actual, expected in zip(STAGES, row["initial"]["trace"],
                score["reference"]["trace"], strict=True) if actual != expected), "clean")


def _method_totals(rows, indexed, method):
    total = dict(assigned=len(rows), completed=0, whole=0, visible_output_correct=0, transfer_correct=0,
                 checks_passed=0, checks_total=0, initial_defects=0, exact_repairs=0,
                 changed_yet_incorrect=0, initial_controls=0, damage_on_controls=0,
                 unnecessary_changes_on_controls=0, changed_fields=0, noops=0, abstentions=0,
                 failed_or_unrun=0, status_counts={}, public_feedback_observations=0,
                 model_calls=0, input_tokens=0, output_tokens=0, paid_usd=0,
                 provider_invoice_usd=None, verified_correct_per_dollar=None)
    for row in rows:
        condition = row["conditions"][method]
        scored = indexed[row["id"]]["grades"][method]
        clean = indexed[row["id"]]["grades"]["direct"]["whole"]
        ready = condition["status"] == "complete"
        final = ready and scored["whole"]
        changed = sum(value != row["provisional"].get(key) for key, value in condition.get("program", {}).items())
        total["completed"] += int(ready)
        total["whole"] += int(final)
        for key in ("visible_output_correct", "transfer_correct"):
            total[key] += int(ready and scored[key])
        total["checks_passed"] += scored["checks_passed"] if ready else 0
        total["checks_total"] += scored["checks_total"]
        total["initial_defects"] += int(not clean)
        total["initial_controls"] += int(clean)
        total["exact_repairs"] += int(not clean and final)
        total["damage_on_controls"] += int(clean and not final)
        total["changed_yet_incorrect"] += int(not clean and not final and changed > 0)
        total["unnecessary_changes_on_controls"] += int(clean and changed > 0)
        total["changed_fields"] += changed
        total["noops"] += int(ready and changed == 0)
        total["abstentions"] += int(bool(condition.get("abstained", False)))
        total["failed_or_unrun"] += int(not ready)
        status = condition.get("status", "unknown")
        total["status_counts"][status] = total["status_counts"].get(status, 0) + 1
        total["public_feedback_observations"] += int(condition.get("feedback") is not None)
    total["rates"] = dict(whole=_rate(total["whole"], total["assigned"]),
                         repair_on_initial_defects=_rate(total["exact_repairs"], total["initial_defects"]),
                         control_preservation=_rate(total["initial_controls"]-total["damage_on_controls"],
                                                    total["initial_controls"]))
    return total


def _diagnostic_totals(rows, indexed, mode):
    total = dict(assigned=len(rows), exact=0, ambiguous=0, incorrect=0, missing=0, categories={})
    for row in rows:
        expected = _first(row, indexed[row["id"]])
        actual = row.get("diagnostics", {}).get(mode, {}).get("diagnosis")
        category = actual or "missing"
        total["categories"][category] = total["categories"].get(category, 0)+1
        total["exact"] += int(actual == expected)
        total["ambiguous"] += int(actual == "ambiguous")
        total["missing"] += int(actual is None or actual == "not_run")
        total["incorrect"] += int(actual is not None and actual not in (expected,"ambiguous","not_run"))
    total["rate"] = _rate(total["exact"], total["assigned"])
    return total


def _pair_totals(rows, indexed):
    total = dict(assigned=len(rows), complete_pairs=0, both_correct=0, verifier_only=0,
                 masked_only=0, both_incorrect=0)
    for row in rows:
        values = []
        for method in ("masked", "verifier"):
            values.append(row["conditions"][method]["status"] == "complete" and
                          indexed[row["id"]]["grades"][method]["whole"])
        total["complete_pairs"] += int(all(row["conditions"][method]["status"] == "complete"
                                           for method in ("masked", "verifier")))
        name = {(True, True): "both_correct", (False, True): "verifier_only",
                (True, False): "masked_only", (False, False): "both_incorrect"}[tuple(values)]
        total[name] += 1
    total["difference_pp"] = 100*(total["verifier_only"]-total["masked_only"])/len(rows) if rows else None
    total["uncertainty"] = "Descriptive paired counts on the complete designed roster. No population confidence interval."
    return total


def _summary_components(rows, indexed):
    return dict(assigned=len(rows), conditions={method:_method_totals(rows,indexed,method) for method in METHODS},
                diagnostics={mode:_diagnostic_totals(rows,indexed,mode) for mode in ("final", "intermediate")},
                paired=dict(verifier_vs_masked=_pair_totals(rows,indexed)))


def verify_public(observations, scores, summary, public, timings, timing_public, identity):
    """Recount the complete exhibit from the sealed capture and trusted grades."""
    indexed = {item["id"]:item for item in scores}
    stable_identity = {key:identity[key] for key in ("protocol_sha256", "source_sha256", "roster_sha256")}
    for record in (summary, public, timing_public):
        require(record["schema_version"] == 1 and record["study_id"] == "agent-workflow-lab-v1" and
                record["mode"] == "scripted_offline" and record["identity"] == stable_identity,
                "Public artifact identity or evidence mode differs")
    components = _summary_components(observations,indexed)
    for key,value in components.items():
        require(summary[key] == value, f"Public {key} summary differs from raw records")
    families = {}
    for family in sorted({row["family"] for row in observations}):
        families[family] = _summary_components([row for row in observations if row["family"] == family],indexed)
    require(summary["by_family"] == families, "Family summary differs")
    categories = {}
    for row in observations:
        initial_grade = indexed[row["id"]]["grades"]["direct"]
        first = _first(row,indexed[row["id"]])
        category = "clean" if initial_grade["whole"] else first if first != "clean" else "visible_clean_transfer_failure"
        categories[category] = categories.get(category,0)+1
    require(summary["initial_failure_categories"] == categories, "Failure categories differ")
    require(summary["cost_scope"] == "No provider invoked. Zero model calls, model tokens and paid USD. Dollar-efficiency ratios are undefined.",
            "Public cost interpretation differs")
    require(summary["inference_scope"] == "Exhaustive descriptive results on fixed authored synthetic cases. No model efficacy inference or population confidence interval.",
            "Public inference scope differs")
    require(public["summary"] == summary and public["methods"] == list(METHODS), "Public method or summary substitution")
    require(public["units"] == {"money":"USD decimal strings",
            "qty":"fractional authored spot units",
            "fee":"flat USD per single nonzero fill", "slip":"adverse USD per unit", "difference":"percentage points"},
            "Public units differ")
    tasks = []
    for row in observations:
        scoring = indexed[row["id"]]
        methods = {}
        for method in METHODS:
            methods[method] = {key:scoring["grades"][method][key] for key in
                              ("whole", "visible_output_correct", "transfer_correct", "exact_program", "checks_passed", "checks_total")}
            if row["conditions"][method]["status"] != "complete":
                for flag in ("whole","visible_output_correct","transfer_correct","exact_program"):
                    methods[method][flag] = False
                methods[method]["checks_passed"] = 0
            methods[method].update({key:row["conditions"][method].get(key) for key in ("status","actions","program","feedback")})
        tasks.append(dict(id=row["id"],family=row["family"],
                          initial=dict(whole=scoring["grades"]["direct"]["whole"],
                                       visible_output_correct=scoring["grades"]["direct"]["visible_output_correct"],
                                       first_material_divergence=_first(row,scoring)), methods=methods,
                          diagnostics=dict(expected=_first(row,scoring), **row["diagnostics"])))
    require(public["tasks"] == tasks, "Public task matrix differs")
    trajectory_row = next(row for row in observations if row["id"] == "WF05")
    trajectory = {key:trajectory_row[key] for key in ("id","inputs","provisional","initial","conditions","diagnostics")}
    trajectory["reference"] = indexed["WF05"]["reference"]
    if "initial_error" in trajectory_row:
        trajectory["initial_error"] = trajectory_row["initial_error"]
    require(public["trajectory"] == trajectory, "Public inspectable trajectory differs")
    require(set(timings) == {row["id"] for row in observations}, "Raw timing roster differs")
    timing_rows = []
    for row in observations:
        values = timings[row["id"]]
        require(set(values) == set(METHODS) and all(type(value) is int and value >= 0 for value in values.values()),
                "Invalid local timing sample")
        timing_rows.append(dict(id=row["id"],elapsed_ns=values))
    require(timing_public["unit"] == "nanoseconds" and timing_public["tasks"] == timing_rows and
            timing_public["method_total_ns"] == {method:sum(row["elapsed_ns"][method] for row in timing_rows)
                                                 for method in METHODS}, "Public timing unit or totals differ")
    return dict(tasks=len(tasks),families=len(families),methods=len(METHODS),timing_samples=len(tasks)*len(METHODS))

def _pairs(pairs):
    value = {}
    for key, item in pairs:
        require(key not in value, "Duplicate JSON key")
        value[key] = item
    return value


def _read(path):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= 16_000_000,
            "Missing, linked or oversized record")
    return json.loads(path.read_text(), object_pairs_hook=_pairs)


def check(directory, *, source_root=None):
    directory = Path(directory)
    source_root = Path(source_root) if source_root else Path(__file__).resolve().parents[1]
    names = ("observations.json", "scores.json", "summary.json", "public.json", "timings.json",
             "timing-public.json", "capture-receipt.json", "run.json")
    records = {name:_read(directory/name) for name in names}
    observed, scored = records["observations.json"], records["scores.json"]
    receipt = records["capture-receipt.json"]
    require(receipt["mode"] == "scripted_offline", "Capture evidence mode differs")
    require(re.fullmatch(r"[a-f0-9]{40}", receipt["identity"]["protocol_commit"]) and
            (receipt["identity"]["implementation_commit"] is None or
             re.fullmatch(r"[a-f0-9]{40}",receipt["identity"]["implementation_commit"])), "Invalid source revision")
    fixture_root = source_root/"experiments/workflow-lab-v1"
    protocol_raw, roster_raw = [(fixture_root/name).read_bytes() for name in ("protocol.json","cases.json")]
    protocol, cases = [json.loads(raw,object_pairs_hook=_pairs) for raw in (protocol_raw,roster_raw)]
    expected_files = sorted((source_root/"workflow_lab").glob("*.py"))
    expected_files += [source_root/"src/agenthon_quant"/name for name in ("__init__.py","resources.py","records.py")]
    files = {path.relative_to(source_root).as_posix():sha256(path.read_bytes()).hexdigest() for path in expected_files}
    identity = receipt["identity"]
    require(receipt["files_sha256"] == files and
            identity["source_sha256"] == sha256(json.dumps(files,sort_keys=True).encode()).hexdigest(),
            "Captured implementation identity differs")
    require(identity["protocol_sha256"] == sha256(protocol_raw).hexdigest() and
            identity["roster_sha256"] == sha256(roster_raw).hexdigest() == protocol["roster_sha256"] and
            protocol["roster"] == [case["id"] for case in cases], "Frozen protocol or roster differs")
    require(len(cases) == len(observed) and all({key:row[key] for key in case} == case
            for row,case in zip(observed,cases,strict=True)), "Captured task assignment differs")
    require(receipt["sealed"] == {name:sha256((directory/name).read_bytes()).hexdigest()
                                   for name in ("observations.json","timings.json")}, "Sealed capture differs")
    totals = verify_observations(observed,scored)
    exhibit = verify_public(observed,scored,records["summary.json"],records["public.json"],
                            records["timings.json"],records["timing-public.json"],identity)
    run = records["run.json"]
    require(run["status"] == "complete" and run["mode"] in ("run","replay") and
            run["identity"] == identity and run["model_calls"] == run["input_tokens"] == run["output_tokens"] == run["paid_usd"] == 0
            and run["provider_invoice"] is None, "Resource receipt differs")
    require(set(run["artifacts_sha256"]) == {"observations.json","timings.json","capture-receipt.json","scores.json",
            "summary.json","public.json","matrix.svg","README.md","timing-public.json"}, "Run artifact set differs")
    require(all(sha256((directory/name).read_bytes()).hexdigest() == value
                for name,value in run["artifacts_sha256"].items()), "Run output digest differs")
    svg = ElementTree.fromstring((directory/"matrix.svg").read_bytes())
    text_nodes = {(node.attrib.get("x"),node.attrib.get("y")):node.text for node in svg.iter() if node.tag.endswith("}text")}
    for i,row in enumerate(observed):
        for x,method in zip((260,400,540,680),("direct",*METHODS),strict=True):
            condition = row["conditions"][method]
            label = "Pass" if records["public.json"]["tasks"][i]["methods"][method]["whole"] else "Fail"
            if condition["status"] != "complete":
                label = condition["status"]
            require(text_nodes[(str(x),str(86+30*i+17))] == label, "SVG matrix cell differs")
    return dict(status="passed", verifier="independent decimal replay of saved data", totals=totals,
                public=exhibit, evidence_sha256={name:sha256((directory/name).read_bytes()).hexdigest() for name in names})


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    print(json.dumps(check(parser.parse_args().directory), indent=2))
