"""Publish deterministic financial demonstration records after trusted scoring.

Rendering reads sealed observations and independently produced scores. It performs
no task execution, repair, grading, model call or inference. Runtime measurements
have a separate artifact so a deterministic replay keeps its scientific records.
"""
from html import escape
from pathlib import Path

from src.agenthon_quant.records import write_json

METHODS = ("direct", "masked", "verifier")
LABELS = {"direct": "Direct scripted emission", "masked": "Masked revision", "verifier": "Verifier-guided revision"}
STAGES = ("fill", "gross_cash", "cash", "holdings", "equity")
STUDY = "agent-workflow-lab-v1"
LIMITATIONS = [
    "Twelve designed public cases in two financial families form an exhaustive demonstration, with no random task sampling.",
    "Scripted controllers execute declared rules. Their scores measure this implementation and these cases, with no estimate of model effectiveness.",
    "A whole task requires all visible and independent transfer checks. Visible final-output correctness is a separate measure.",
    "The typed interpreter supports two fixed operations on a single feasible spot trade. It executes no generated Python or shell program.",
    "A public wealth invariant can miss cancelling financial defects. Independent transfer inputs and intermediate states test that limitation.",
    "Local elapsed times describe deterministic function execution on one machine. Provider latency and billed costs are unavailable because no provider was invoked.",
    "The original 72-case model study remains paused pending its human-adjudication gate. This demonstration uses its own authored scope.",
]


def _require(value, message):
    if not value:
        raise ValueError(message)


def _rate(numerator, denominator):
    return {"numerator": numerator, "denominator": denominator,
            "rate": numerator / denominator if denominator else None}


def _ready(row, method):
    return row["conditions"][method].get("status") == "complete"


def _changed(row, method):
    condition = row["conditions"][method]
    program = condition.get("program")
    return sum(row["provisional"].get(key) != value for key, value in program.items()) if isinstance(program, dict) else 0


def _first_divergence(row, reference):
    initial = row.get("initial")
    if not isinstance(initial, dict) or not isinstance(initial.get("trace"), list):
        return "execution_or_schema"
    expected, actual = reference["trace"], initial["trace"]
    if len(actual) != len(expected):
        return "execution_or_schema"
    for observed, trusted in zip(actual, expected, strict=True):
        if not isinstance(observed, dict) or set(observed) != {"stage", "value"} or observed["stage"] != trusted["stage"]:
            return "execution_or_schema"
        if observed != trusted:
            return trusted["stage"]
    return "clean"


def _condition(rows, scores, method):
    n = len(rows)
    complete = sum(_ready(row, method) for row in rows)
    truth = [bool(scores[row["id"]]["grades"]["direct"]["whole"]) for row in rows]
    correct = [bool(_ready(row, method) and scores[row["id"]]["grades"][method]["whole"]) for row in rows]
    changed = [_changed(row, method) for row in rows]
    defects = sum(not value for value in truth)
    controls = n - defects
    restored = sum(not initial and final for initial, final in zip(truth, correct, strict=True))
    damage = sum(initial and not final for initial, final in zip(truth, correct, strict=True))
    result = {
        "assigned": n, "completed": complete, "whole": sum(correct),
        "visible_output_correct": sum(_ready(row, method) and scores[row["id"]]["grades"][method]["visible_output_correct"] for row in rows),
        "transfer_correct": sum(_ready(row, method) and scores[row["id"]]["grades"][method]["transfer_correct"] for row in rows),
        "checks_passed": sum(scores[row["id"]]["grades"][method]["checks_passed"] if _ready(row, method) else 0 for row in rows),
        "checks_total": sum(scores[row["id"]]["grades"][method]["checks_total"] for row in rows),
        "initial_defects": defects, "exact_repairs": restored,
        "changed_yet_incorrect": sum(not initial and not final and fields > 0 for initial, final, fields in zip(truth, correct, changed, strict=True)),
        "initial_controls": controls, "damage_on_controls": damage,
        "unnecessary_changes_on_controls": sum(initial and fields > 0 for initial, fields in zip(truth, changed, strict=True)),
        "changed_fields": sum(changed),
        "noops": sum(_ready(row, method) and fields == 0 for row, fields in zip(rows, changed, strict=True)),
        "abstentions": sum(bool(row["conditions"][method].get("abstained", False)) for row in rows),
        "failed_or_unrun": n - complete,
        "status_counts": {status: sum(row["conditions"][method].get("status", "unknown") == status for row in rows)
                          for status in sorted({row["conditions"][method].get("status", "unknown") for row in rows})},
        "public_feedback_observations": sum(row["conditions"][method].get("feedback") is not None for row in rows),
        "model_calls": 0, "input_tokens": 0, "output_tokens": 0, "paid_usd": 0,
        "provider_invoice_usd": None, "verified_correct_per_dollar": None,
    }
    result["rates"] = {"whole": _rate(sum(correct), n), "repair_on_initial_defects": _rate(restored, defects),
                       "control_preservation": _rate(controls - damage, controls)}
    return result


def _paired(rows, scores):
    pair = dict(assigned=len(rows), complete_pairs=0, both_correct=0, verifier_only=0,
                masked_only=0, both_incorrect=0)
    for row in rows:
        pair["complete_pairs"] += int(_ready(row, "masked") and _ready(row, "verifier"))
        b = bool(_ready(row, "masked") and scores[row["id"]]["grades"]["masked"]["whole"])
        c = bool(_ready(row, "verifier") and scores[row["id"]]["grades"]["verifier"]["whole"])
        outcome = "both_correct" if b and c else "verifier_only" if c else "masked_only" if b else "both_incorrect"
        pair[outcome] += 1
    pair["difference_pp"] = 100 * (pair["verifier_only"] - pair["masked_only"]) / len(rows) if rows else None
    pair["uncertainty"] = "Descriptive paired counts on the complete designed roster. No population confidence interval."
    return pair


def _diagnostics(rows, scores):
    result = {}
    for mode in ("final", "intermediate"):
        exact = ambiguous = incorrect = missing = 0
        categories = {}
        for row in rows:
            expected = _first_divergence(row, scores[row["id"]]["reference"])
            observed = row.get("diagnostics", {}).get(mode, {}).get("diagnosis")
            categories[observed or "missing"] = categories.get(observed or "missing", 0) + 1
            exact += int(observed == expected)
            ambiguous += int(observed == "ambiguous")
            missing += int(observed in (None, "not_run"))
            incorrect += int(observed not in (None, "not_run", "ambiguous") and observed != expected)
        result[mode] = {"assigned": len(rows), "exact": exact, "ambiguous": ambiguous,
                        "incorrect": incorrect, "missing": missing, "categories": categories,
                        "rate": _rate(exact, len(rows))}
    return result


def _matrix_svg(rows, scores):
    width, header, row_height = 760, 86, 30
    height = header + row_height * len(rows) + 88
    xs = [260, 400, 540, 680]
    colors = {True: ("#edf0df", "#3d4e23", "Pass"), False: ("#f6e9e0", "#7b3e2b", "Fail")}
    lines = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title description">',
             '<title id="title">Whole-task correctness on authored synthetic financial cases</title>',
             '<desc id="description">Each cell records exact financial correctness on the visible input and five independent transfer fixtures. The rows form a fixed demonstration. No model was called.</desc>',
             f'<rect width="{width}" height="{height}" fill="#fffdf8"/>',
             '<g font-family="sans-serif" fill="#24271f" font-size="13">',
             '<text x="20" y="26" font-size="17">Financial correctness after scripted operations</text>',
             '<text x="20" y="48">Synthetic offline demonstration · whole task requires all 72 checks</text>']
    for x, label in zip(xs, ["Initial", "Direct", "Masked", "Verifier"], strict=True):
        lines.append(f'<text x="{x}" y="74" text-anchor="middle">{label}</text>')
    for i, row in enumerate(rows):
        y = header + i * row_height
        lines.append(f'<text x="20" y="{y+19}">{escape(row["id"])} · {escape(row["family"])}</text>')
        for x, method in zip(xs, ["direct", *METHODS], strict=True):
            passed = bool(_ready(row, method) and scores[row["id"]]["grades"][method]["whole"])
            fill, ink, label = colors[passed]
            if not _ready(row, method):
                label = row["conditions"][method].get("status", "unknown")
            lines.append(f'<rect x="{x-56}" y="{y}" width="112" height="25" rx="2" fill="{fill}"/>')
            lines.append(f'<text x="{x}" y="{y+17}" fill="{ink}" text-anchor="middle">{escape(label)}</text>')
    bottom = header + row_height * len(rows)
    lines.extend([f'<text x="20" y="{bottom+28}">Pass includes final values, intermediate values and conservation on every probe.</text>',
                  f'<text x="20" y="{bottom+49}">Per-task inputs, trajectory and independent scoring are available in public.json.</text>',
                  f'<text x="20" y="{bottom+70}">Counts describe the authored cases; they do not estimate model effectiveness.</text>',
                  '</g></svg>'])
    return "\n".join(lines) + "\n"


def _report(summary, public, trajectory):
    conditions, diagnostics = summary["conditions"], summary["diagnostics"]
    paired = summary["paired"]["verifier_vs_masked"]
    direct, masked, verifier = (conditions[method] for method in METHODS)
    lines = [
        "# When a financial program runs, what has it proved?", "",
        f"The initial declarations completed in {direct['completed']}/{summary['assigned']} authored financial cases. Independent grading accepted {direct['whole']}/{direct['assigned']} whole initial programs. This demonstrates why successful execution alone leaves the financial answer unresolved.", "",
        f"A fixed scripted revision restored {verifier['exact_repairs']}/{verifier['initial_defects']} initially defective programs when given the public wealth check. Masked revision restored {masked['exact_repairs']}/{masked['initial_defects']}. These are outcomes of declared deterministic rules on the same provisional programs. They qualify the repair and scoring pipeline. Model effectiveness remains unmeasured.", "",
        "The typed program performs one spot purchase or sale. It chooses adverse or midpoint execution and charges the stated flat USD fee once, zero times or twice. Inputs are decimal strings, quantities are fractional, slippage is an absolute adverse USD amount per unit, and all traces have five ordered stages. There is no borrowing, shorting, interest, rounding or second trade.", "",
        "[Frozen protocol](../../experiments/workflow-lab-v1/protocol.json) · [Research programme](../../research/workflow-lab/README.md) · [Machine-readable summary](summary.json) · [Task records and trajectory](public.json)", "",
        "## A · Execution and independent financial correctness", "",
        "The trusted scorer derives the adverse fill, cash flow, fee, quantity and closing wealth using a separate Decimal calculation. It also evaluates each final declaration on five evaluator-only transfer fixtures. Those probes never enter the controller's feedback. A whole task requires all 72 checks across the visible input and transfers. An exact final result on the visible input has a separate count.", "",
        "| Method | Completed / assigned | Visible output correct | Whole tasks | Checks passed / total | Exact repairs / initial defects | Damaged / initial controls | Changed but still wrong |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for method in METHODS:
        r = conditions[method]
        lines.append(f"| {LABELS[method]} | {r['completed']}/{r['assigned']} | {r['visible_output_correct']}/{r['assigned']} | {r['whole']}/{r['assigned']} | {r['checks_passed']}/{r['checks_total']} | {r['exact_repairs']}/{r['initial_defects']} | {r['damage_on_controls']}/{r['initial_controls']} | {r['changed_yet_incorrect']} |")
    lines.extend(["", "| Method | Changed fields | Completed no-ops | Abstentions | Unnecessary changes to initial controls |",
                  "|---|---:|---:|---:|---:|"])
    for method in METHODS:
        r = conditions[method]
        lines.append(f"| {LABELS[method]} | {r['changed_fields']} | {r['noops']} | {r['abstentions']} | {r['unnecessary_changes_on_controls']} |")
    lines.extend(["", "Initial first-divergence categories across the visible trace and independent transfers are retained below.", "",
                  "| Initial category | Cases |", "|---|---:|"])
    for category, count in sorted(summary["initial_failure_categories"].items()):
        lines.append(f"| {category} | {count} |")
    lines.extend(["", "![Whole-task pass/fail for each financial case and scripted method.](matrix.svg)", "",
                  "Component checks and whole tasks answer different questions. Several correct fields do not rescue a program that violates another financial relation or fails a transfer case. Missing, failed or unrun slots remain in assigned denominators. A declared no-op is a completed decision.", "",
                  "## B · One bounded revision and the feedback treatment", "",
                  "Direct emission preserves the supplied provisional declaration. Masked revision has one fixed edit opportunity to set execution to adverse. Verifier revision sees only the public total-wealth conservation check on the original declaration and applies one declared edit rule. Both revision branches start from identical inputs and program and may change at most one field. The verifier policy gives adverse-price residual matching precedence over fee matching. A matching residual can be ambiguous, and two errors can cancel in final wealth.", "",
                  f"The paired whole-task table has {paired['verifier_only']} verifier-only successes, {paired['masked_only']} masked-only successes, {paired['both_correct']} pairs where both pass and {paired['both_incorrect']} where both fail. Verifier minus masked correctness is {paired['difference_pp']:+.2f} percentage points across {paired['assigned']} assigned cases. This is an exhaustive descriptive contrast on the fixed roster. The constructed cases support no population confidence interval.", "",
                  "| Family | Cases | Direct whole | Masked whole | Verifier whole | Verifier-only / masked-only pairs |",
                  "|---|---:|---:|---:|---:|---:|"])
    for family, group in summary["by_family"].items():
        c, p = group["conditions"], group["paired"]["verifier_vs_masked"]
        lines.append(f"| {family} | {group['assigned']} | {c['direct']['whole']} | {c['masked']['whole']} | {c['verifier']['whole']} | {p['verifier_only']} / {p['masked_only']} |")
    lines.extend(["", "## Inspect the predeclared WF05 trajectory", "",
                  "The following values are the actual saved execution and the independent post-run reference for WF05. The reference is a reporting and scoring output. It was unavailable to the controller during revision.", "",
                  "| Input | Value |", "|---|---:|"])
    for key, value in sorted(trajectory["inputs"].items()):
        lines.append(f"| {key} | {value} |")
    if isinstance(trajectory.get("initial"), dict) and isinstance(trajectory["initial"].get("trace"), list):
        actual = {r["stage"]: r["value"] for r in trajectory["initial"]["trace"]}
        expected = {r["stage"]: r["value"] for r in trajectory["reference"]["trace"]}
        lines.extend(["", "| Stage | Initial program | Independently expected |", "|---|---:|---:|"])
        for stage in STAGES:
            lines.append(f"| {stage} | {actual.get(stage, 'Unavailable')} | {expected[stage]} |")
    else:
        lines.extend(["", "The initial execution failed, so no trace or final balances were available. "
                      "The record retains the execution error and all three unrun condition slots in the assigned denominators. "
                      "The independent expected result remains available in public.json for post-run inspection."])
    feedback = trajectory["conditions"]["verifier"].get("feedback")
    if feedback:
        lines.extend(["", f"The public {feedback['check']} verdict was **{feedback['status']}**, with a residual of **{feedback['residual']} {feedback['units']}**. This predicate judges final wealth under the visible financial contract. Intermediate states and transfer fixtures can reveal defects that it leaves unresolved."])
    lines.extend(["", "## C · Where did the calculation first diverge?", "",
                  "Final-only diagnosis sees the terminal wealth residual and applies its declared residual rules. Intermediate diagnosis compares five ordered maintained-program checkpoints with the public financial contract. Both diagnose the original program without seeing its operation declaration or the trusted scoring result. The reporting layer independently establishes the first material divergence from the trusted reference trace.", "",
                  "| Diagnostics | Exact first stage / assigned | Ambiguous | Incorrect | Missing |", "|---|---:|---:|---:|---:|"])
    for mode in ("final", "intermediate"):
        d = diagnostics[mode]
        lines.append(f"| {mode} | {d['exact']}/{d['assigned']} | {d['ambiguous']} | {d['incorrect']} | {d['missing']} |")
    lines.extend(["", "Intermediate state supplies more financial information. This comparison demonstrates which seeded discrepancies the two authored policies distinguish. It does not measure an LLM debugger. The first-divergence verdict is bounded to the five stages and tested path. A clean visible trace can still describe a declaration that fails the independent transfer probes.", "",
                  "## Resources, timing and reproducibility", "",
                  "The run makes zero model calls, consumes zero model tokens and incurs zero provider charges. There is no provider invoice or dollar-efficiency ratio. Local elapsed nanoseconds are saved separately in [timing-public.json](timing-public.json), with per-case and total method measurements. They time deterministic function execution and local validation. They establish neither a provider latency comparison nor a model speed advantage.", "",
                  "From a clean checkout of the reviewed research commit with Python 3.12 or later, run:", "", "```sh", "python3 -m workflow_lab run --out runs/workflow-lab", "```", "",
                  "Choose a new output directory. The run writes observations before trusted scoring and saves its protocol, source and roster hashes. Compare the deterministic records separately from the new runtime and timing receipt. The source digest identifies the financial implementation used by these artifacts. Detailed qualification and the exact reviewed Git revision are recorded by the release lead.", "",
                  "## Limits and next controlled question", ""])
    lines.extend("- " + limit for limit in LIMITATIONS)
    lines.extend(["", "A subsequent live comparison could ask whether valid informative feedback improves exact financial repair over masked feedback on a common provisional draft with equal remaining budgets. It requires independently justified tasks, clean controls, family-aware paired analysis, a frozen model/tool/prompt configuration and separate resource authorization. The original human-reviewed study retains its existing eligibility requirements.", ""])
    return "\n".join(lines)


def render(out: Path, observations: list, scores: list, timings: dict, identity: dict):
    """Write reports from a complete sealed roster and separate trusted score rows."""
    out = Path(out)
    _require(out.is_dir(), "Output directory must already exist")
    _require(observations and len({r["id"] for r in observations}) == len(observations), "Expected unique assigned cases")
    indexed = {row["id"]: row for row in scores}
    _require(len(indexed) == len(scores) and set(indexed) == {r["id"] for r in observations}, "Scoring roster differs")
    for row in observations:
        _require(set(row["conditions"]) == set(METHODS) and set(indexed[row["id"]]["grades"]) == set(METHODS), "Method roster differs")
    stable_identity = {key: identity[key] for key in ("protocol_sha256", "source_sha256", "roster_sha256")}
    conditions = {method: _condition(observations, indexed, method) for method in METHODS}
    failure_categories = {}
    for row in observations:
        initial_grade = indexed[row["id"]]["grades"]["direct"]
        category = _first_divergence(row, indexed[row["id"]]["reference"])
        if category == "clean" and not initial_grade["whole"]:
            category = "visible_clean_transfer_failure"
        failure_categories[category] = failure_categories.get(category, 0) + 1
    families = {}
    for family in sorted({row["family"] for row in observations}):
        rows = [row for row in observations if row["family"] == family]
        families[family] = {"assigned": len(rows), "conditions": {method: _condition(rows, indexed, method) for method in METHODS},
                            "diagnostics": _diagnostics(rows, indexed), "paired": {"verifier_vs_masked": _paired(rows, indexed)}}
    summary = {"schema_version": 1, "study_id": STUDY, "mode": "scripted_offline", "identity": stable_identity,
               "assigned": len(observations), "initial_failure_categories": failure_categories, "conditions": conditions, "diagnostics": _diagnostics(observations, indexed),
               "paired": {"verifier_vs_masked": _paired(observations, indexed)}, "by_family": families,
               "cost_scope": "No provider invoked. Zero model calls, model tokens and paid USD. Dollar-efficiency ratios are undefined.",
               "inference_scope": "Exhaustive descriptive results on fixed authored synthetic cases. No model efficacy inference or population confidence interval."}
    tasks = []
    for row in observations:
        score = indexed[row["id"]]
        methods = {}
        for method in METHODS:
            result = row["conditions"][method]
            grade = score["grades"][method]
            methods[method] = {key: grade[key] for key in ("whole", "visible_output_correct", "transfer_correct", "exact_program", "checks_passed", "checks_total")}
            if not _ready(row, method):
                for flag in ("whole", "visible_output_correct", "transfer_correct", "exact_program"):
                    methods[method][flag] = False
                methods[method]["checks_passed"] = 0
            methods[method].update({key: result.get(key) for key in ("status", "actions", "program", "feedback")})
        tasks.append({"id": row["id"], "family": row["family"],
                      "initial": {"whole": score["grades"]["direct"]["whole"],
                                  "visible_output_correct": score["grades"]["direct"]["visible_output_correct"],
                                  "first_material_divergence": _first_divergence(row, score["reference"])},
                      "methods": methods, "diagnostics": {"expected": _first_divergence(row, score["reference"]), **row["diagnostics"]}})
    case = next((row for row in observations if row["id"] == "WF05"), None)
    _require(case is not None, "Predeclared WF05 trajectory is absent")
    trajectory = {key: case[key] for key in ("id", "inputs", "provisional", "initial", "conditions", "diagnostics")}
    if "initial_error" in case:
        trajectory["initial_error"] = case["initial_error"]
    trajectory["reference"] = indexed[case["id"]]["reference"]
    public = {"schema_version": 1, "study_id": STUDY, "mode": "scripted_offline", "identity": stable_identity,
              "units": {"money": "USD decimal strings", "qty": "fractional authored spot units",
                        "fee": "flat USD per single nonzero fill", "slip": "adverse USD per unit", "difference": "percentage points"},
              "methods": list(METHODS), "summary": summary, "tasks": tasks, "trajectory": trajectory, "limitations": LIMITATIONS}
    timed_rows = []
    for row in observations:
        samples = timings[row["id"]]
        _require(set(samples) == set(METHODS) and all(type(v) is int and v >= 0 for v in samples.values()), "Invalid local elapsed measurement")
        timed_rows.append({"id": row["id"], "elapsed_ns": samples})
    timing = {"schema_version": 1, "study_id": STUDY, "mode": "scripted_offline", "unit": "nanoseconds",
              "measurement": "Local deterministic condition execution, including its maintained interpreter and public check. Excludes trusted post-run scoring, source preparation and report rendering.",
              "inference_scope": "One measurement per authored case and method on one machine. No provider latency or method speed advantage is inferred.",
              "identity": stable_identity, "tasks": timed_rows,
              "method_total_ns": {method: sum(row["elapsed_ns"][method] for row in timed_rows) for method in METHODS}}
    for filename, value in (("summary.json", summary), ("public.json", public), ("timing-public.json", timing)):
        write_json(out / filename, value)
    (out / "README.md").write_text(_report(summary, public, trajectory))
    (out / "matrix.svg").write_text(_matrix_svg(observations, indexed))
