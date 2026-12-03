"""Render a verified closed live successor comparison without provider access."""
import argparse
from copy import deepcopy
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from matched_v2 import analysis, audit, reference

MAX_PHASE_BYTES = 64 * 1024 * 1024
MAX_INPUT_BYTES = 32 * 1024 * 1024
METHODS = dict(direct="Direct repair", inspection="Inspect a calculation",
               execution="Test a repair", combined="Inspect and test")
SELECTION_RULE = ("First registered defective case with discordant inspection/direct final correctness "
                  "in the primary model; otherwise the first registered defective case. "
                  "The same case is displayed for every method and both models.")


def require(ok, code):
    if not ok:
        raise ValueError("successor_report/" + code)


def raw_file(path, bound=MAX_INPUT_BYTES):
    path = Path(path)
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= bound, "input_file")
    return path.read_bytes()


def decode(raw, compressed=False):
    if compressed:
        import io
        with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:
            decoded = stream.read(MAX_PHASE_BYTES + 1)
        require(len(decoded) <= MAX_PHASE_BYTES, "decoded_bound")
    else:
        decoded = raw
    return json.loads(decoded, object_pairs_hook=audit.unique)


def read(path):
    return decode(raw_file(path), Path(path).suffix == ".gz")


def phase_file(package, phase):
    choices = [package/(phase+".json"), package/(phase+".json.gz")]
    found = [path for path in choices if path.exists()]
    require(len(found) == 1, "unique_phase_file")
    return found[0]


def _same_configuration(report, manifest):
    require(report["manifest_sha256"] == audit.digest(manifest), "manifest_commitment")
    config = report["configuration"]
    for name in ("study_id", "models", "arms", "repetitions", "limits", "analysis"):
        require(config[name] == manifest[name], "registered_configuration")


def verified_package(package, manifest):
    package = Path(package)
    paths = {phase:phase_file(package, phase) for phase in ("smoke", "evaluation")}
    reports = {phase:read(path) for phase,path in paths.items()}
    closure = read(package/"closure.json")
    require(closure["status"] == "closed" and closure["mode"] == "live", "closed_live_required")
    for phase, report in reports.items():
        require(report["phase"] == phase and report["mode"] == "live", "phase_or_mode")
        analysis.verify_public(report)
        _same_configuration(report, manifest)
        require(audit.digest(report["cases"]) == manifest["packet_sha256"][phase], "packet_commitment")
        order = [(case["id"],model,arm,rep) for case,model,arm,rep
                 in audit.assignment_order(report["cases"],manifest,phase)]
        require(audit.digest(order) == manifest["order_sha256"][phase], "order_commitment")
        require(closure["phase_scores"][phase] == audit.digest(report), "closed_phase_identity")
        private = report["private_audit"]
        require(private["status"] == "passed" and private["mode"] == "live"
                and private["authenticated_records"] is True and private["held_nanousd"] == 0,
                "private_authentication_claim")
        require(len(report["methods"]) == 8 and len(report["assignments"]) == len(order)
                and len(report["records"]) == len(order), "complete_inventory")
    require(len(reports["smoke"]["cases"]) == 2 and len(reports["evaluation"]["cases"]) == 36
            and len({case["family"] for case in reports["evaluation"]["cases"]}) == 12,
            "registered_roster")
    require(not ({case["id"] for case in reports["smoke"]["cases"]}
                 & {case["id"] for case in reports["evaluation"]["cases"]}), "separate_smoke")
    require(all(row["complete"] and row["delivery_verified"] for row in reports["smoke"]["assignments"]),
            "smoke_admission")
    totals = closure["totals"]
    settled = sum(row["resources"]["settled_nanousd"]
                  for report in reports.values() for row in report["methods"])
    generations = sum(row["resources"]["model_calls"]
                      for report in reports.values() for row in report["methods"])
    require(totals["mode"] == "live" and totals["settled_nanousd"] == settled
            and totals["actual_model_calls"] == generations and totals["held_nanousd"] == 0
            and totals["prior_exposure_nanousd"] == manifest["prior_exposure_nanousd"]
            and totals["total_exposure_nanousd"] == settled+manifest["prior_exposure_nanousd"]
            and totals["total_exposure_nanousd"] <= manifest["allocation_nanousd"], "closed_costs")
    return reports, paths, closure


def worked_example(report):
    """Apply the declared selection without ranking repair gains or case narratives."""
    model = report["primary_model"]
    mapping = {(row["model"],row["case_id"],row["arm"]):row for row in report["assignments"]}
    defective = [case for case in report["cases"] if case["defective"]]
    require(defective, "defective_case")
    discordant = [case for case in defective
                  if mapping[(model,case["id"],"inspection")]["final_correct"]
                  != mapping[(model,case["id"],"direct")]["final_correct"]]
    case = (discordant or defective)[0]
    required = reference.expected(case, case["inputs"])
    original = reference.actual(case, "KEEP", case["inputs"])
    differing_stages = [stage for stage in required if original[stage] != required[stage]]
    records = {(row["model"],row["case_id"],row["arm"]):row for row in report["records"]}
    traces = []
    for name in report["configuration"]["models"]:
        for arm in audit.ARMS:
            score = mapping[(name,case["id"],arm)]
            record = records[(name,case["id"],arm)]
            observations = {}
            for slot,key in (("inspection","stage_delivery"),("execution","execution_delivery")):
                delivery = record[key]
                receipt = json.loads(delivery["receipt"], object_pairs_hook=audit.unique) if delivery["receipt"] else None
                observations[slot] = dict(status=delivery["status"],
                    received_on_turn=delivery["delivered_on_turn"],
                    data=receipt["data"] if receipt and delivery["status"] == "delivered" else None)
            grade = score["grade"]
            checks = grade["checks"] if grade else []
            edit = record["final_edit"]
            traces.append(dict(model=name,arm=arm,status=record["status"],observations=observations,
                provisional_edit=record["provisional_edit"],final_edit=edit,
                final_replacement=deepcopy(case["allowed_edits"][edit]) if edit else None,
                final_visible=reference.actual(case,edit,case["inputs"]) if grade and grade["valid"] else None,
                passed_all_held_checks=score["final_correct"],checks_passed=sum(c["passed"] for c in checks),
                checks_total=len(checks),failed_checks=[c for c in checks if not c["passed"]]))
    return dict(selection_rule=SELECTION_RULE,case_id=case["id"],family=case["family"],
        scope="One descriptive case; chosen by a declared rule, not a representative success estimate.",
        contract=deepcopy(case["spec"]),inputs=deepcopy(case["inputs"]),
        original_program=deepcopy(case["program"]),original_visible=original,required_visible=required,
        first_displayed_discrepancy=differing_stages[0] if differing_stages else None,methods=traces)


def projection(report, smoke, closure, manifest, evidence):
    primary = next(row for row in report["contrasts"] if row["model"] == report["primary_model"]
                   and row["left"] == "inspection" and row["right"] == "direct")
    rows = []
    for row in report["methods"]:
        result = deepcopy(row)
        result["label"] = METHODS[row["arm"]]
        result["resources"]["settled_usd"] = row["resources"]["settled_nanousd"]/1e9
        result["resources"]["held_usd"] = row["resources"]["held_nanousd"]/1e9
        timed = row["resources"]["timed_generation_calls"]
        result["resources"]["mean_known_generation_seconds"] = (
            row["resources"]["known_generation_seconds"]/timed if timed else None)
        rows.append(result)
    return dict(schema_version=1,study_id=report["study_id"],mode="live",phase="evaluation",
        scope="Controlled authored synthetic transactions; inspection and execution under a typed one-edit menu.",
        units=dict(rates="fraction",differences="percentage points",cost="USD at recorded list tariffs",
                   latency="generation seconds, with timed-call denominator"),
        manifest_sha256=audit.digest(manifest),evaluation_sha256=audit.digest(report),smoke_sha256=audit.digest(smoke),
        economic_families=12,repetitions=manifest["repetitions"],rows=rows,primary=deepcopy(primary),
        secondary=[deepcopy(row) for row in report["contrasts"] if row != primary],decision=deepcopy(report["decision"]),
        smoke=dict(assigned=len(smoke["assignments"]),completed=sum(row["complete"] for row in smoke["assignments"]),
                   performance_scope="Development gate; excluded from evaluation rates."),
        campaign_cost=deepcopy(closure["totals"]),invoice_usd=None,worked_example=worked_example(report),
        evidence=evidence,limitations=["Twelve authored economic families, one response per starting program and method.",
            "Family bootstrap uncertainty is conditional on these authored tasks.",
            "All four methods receive the same source and edit rights. The study measures their financial outputs.",
            "Provider traffic authenticity requires the retained private captures; public records support full numerical regrading."])


def number(value, places=2):
    return "unmeasured" if value is None else f"{value:.{places}f}"


def markdown(public):
    primary = public["primary"]
    lower, upper = primary["interval_95_pp"]
    supported = public["decision"]["benefit_supported"]
    finding = ("The primary comparison met all registered benefit criteria." if supported else
               "The primary comparison did not meet every registered benefit criterion.")
    lines = ["# Does inspecting a financial calculation help a model repair it?", "",
        f"**{finding}** In {primary['model']}, inspection changed exact repair by "
        f"{number(primary['repair_difference_pp'])} percentage points versus direct repair "
        f"(paired 95% interval {number(lower)} to {number(upper)} points).", "",
        "The study assigned twelve financial error families to four methods within GPT-6 Luna and GPT-6.2 Sol. "
        "Every method saw the same source, written contract and typed edit menu. A repair passed only when all "
        "intermediate identities and balances agreed with independent calculations on the displayed transaction and four hidden transactions.", "",
        "| Model / method | Defects repaired | Correct starts preserved | New errors | Invalid / missing | Calls | Input / output tokens | List cost | Generation seconds (timed calls) |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for row in public["rows"]:
        r = row["resources"]
        lines.append(f"| {row['model']} · {row['label']} | {row['repair']}/{row['defective_assignments']} | "
            f"{row['clean_preserved']}/{row['clean_assignments']} | {row['regression']} | {row['invalid']} / {row['missing']} | "
            f"{r['model_calls']} | {r['input_tokens']} / {r['output_tokens']} | ${r['settled_usd']:.9f} | "
            f"{number(r['known_generation_seconds'],3)} ({r['timed_generation_calls']}) |")
    by_arm = {r["arm"]: r for r in public["rows"] if r["model"] == primary["model"]}
    direct, tested = by_arm["direct"], by_arm["execution"]
    lines += ["", f"Inspection alone succeeded on {primary['left_only']} defects that direct repair missed. "
        f"Direct repair alone succeeded on {primary['right_only']} that inspection missed. "
        f"Testing an edit on {primary['model']} preserved {tested['clean_preserved']}/{tested['clean_assignments']} "
        f"correct programs and repaired {tested['repair']}/{tested['defective_assignments']} defects. "
        f"Direct repair preserved {direct['clean_preserved']}/{direct['clean_assignments']} and repaired "
        f"{direct['repair']}/{direct['defective_assignments']}, respectively."]
    for model in sorted({r["model"] for r in public["rows"]}):
        group = [r for r in public["rows"] if r["model"] == model]
        if all(r["final_correct"] == r["assigned"] for r in group):
            lines += ["", f"{model} got every final program right under all four methods. Direct repair was "
                "already at the ceiling, so this benchmark left no room to measure an improvement for that model."]
    lines += ["", "The primary decision required at least a 10-point repair gain, a positive lower interval endpoint, "
        "at least 95% clean preservation, at most 5% damage, delivered treatments and resource compliance. "
        "Missing and invalid answers remain in their assignment denominators. Equal scores alone do not establish equivalence.", "",
        "## Secondary comparisons", "", "| Model | Comparison | Repair difference, points | Paired 95% interval |",
        "| --- | --- | ---: | ---: |"]
    for contrast in public["secondary"]:
        lo, hi = contrast["interval_95_pp"]
        lines.append(f"| {contrast['model']} | {METHODS[contrast['left']]} − {METHODS[contrast['right']]} | "
            f"{number(contrast['repair_difference_pp'])} | {number(lo)} to {number(hi)} |")
    example = public["worked_example"]
    lines += ["", "## Follow one starting program", "", example["selection_rule"], "",
        f"Case `{example['case_id']}` concerns **{example['contract']['family']}**. "
        "Its full inputs, original declaration, received observations and failed checks are in [the public exhibit](public.json)."]
    stage = example["first_displayed_discrepancy"]
    if stage:
        lines += ["", f"The original reported **{stage} = {example['original_visible'][stage]}**. "
            f"The contract required **{example['required_visible'][stage]}**. "
            f"That left displayed wealth at {example['original_visible']['closing_wealth']} "
            f"against the required {example['required_visible']['closing_wealth']}."]
    lines += ["", f"| Model / method | Inspected value | Tested wealth difference | Final {stage or 'wealth'} | Checks passed |",
        "| --- | --- | ---: | ---: | ---: |"]
    for trace in example["methods"]:
        observation = trace["observations"]["inspection"]["data"]
        inspected = f"{observation['stage']} = {observation['value']}" if observation else trace["observations"]["inspection"]["status"]
        execution = trace["observations"]["execution"]["data"]
        residual = execution["residual"] if execution else trace["observations"]["execution"]["status"]
        visible = trace["final_visible"]
        final_value = visible[stage or "closing_wealth"] if visible else "missing"
        lines.append(f"| {trace['model']} · {METHODS[trace['arm']]} | {inspected} | {residual} | "
                     f"{final_value} | {trace['checks_passed']}/{trace['checks_total']} |")
    for trace in example["methods"]:
        tested_result = trace["observations"]["execution"]["data"]
        if (tested_result and tested_result["residual"] == "0" and trace["final_edit"]
                and trace["provisional_edit"] != trace["final_edit"] and not trace["passed_all_held_checks"]):
            lines += ["", f"{trace['model']} ({METHODS[trace['arm']]}) received a zero wealth difference "
                "for its provisional edit on the displayed transaction. It then chose a different final edit "
                "that failed financial checks. The saved choices show what changed. They do not establish why."]
    cost = public["campaign_cost"]
    lines += ["", "## Cost, limits and reproduction", "",
        f"Smoke and evaluation settled ${cost['settled_nanousd']/1e9:.9f} at recorded list prices, with "
        f"${cost['held_nanousd']/1e9:.9f} held. The carried prior exposure was "
        f"${cost['prior_exposure_nanousd']/1e9:.9f} and combined recorded exposure was "
        f"${cost['total_exposure_nanousd']/1e9:.9f}. Invoice charges remain unknown. "
        "Reasoning tokens are included in output and are charged once. The sixteen smoke assignments are excluded from evaluation rates.", "",
        "This controlled study adapts inspection and feedback mechanisms inspired by ReAct and Self-Debugging. "
        "It evaluates a restricted one-edit interface on authored financial declarations. The intervals resample whole "
        "economic families and describe this task sample. No narrative diagnosis was scored.", "",
        "The released synthetic inputs, held transactions, model declarations and observations permit independent "
        "case-level regrading. Authenticating provider traffic additionally requires the retained private captures.", "",
        f"[Evaluation package]({public['evidence']['evaluation']}) · [Development smoke]({public['evidence']['smoke']}) · "
        "[Registered manifest](manifest.json) · [Closure](closure.json)", "",
        (f"[Protocol]({public['evidence']['protocol']}) · [Scoring source]({public['evidence']['scoring']})"
         if 'protocol' in public['evidence'] else "The registered manifest binds the protocol and scoring source."),
        "", "From the root of a checkout containing this report, use Python 3.12 and a fresh output directory. "
        "This command regrades both phases from the public case records and rebuilds the exhibit offline.", "",
        "```sh",
        "python3.12 -B scripts/report_successor_repair.py \\",
        "  --package reports/matched-financial-repair-v2 \\",
        "  --out runs/successor-report" + (" \\" if public.get("source_revision") else ""),
    ]
    if public.get("source_revision"):
        lines.append("  --source-revision " + public["source_revision"])
    lines += ["cmp reports/matched-financial-repair-v2/public.json runs/successor-report/public.json",
              "```", "", "The [public exhibit](public.json) and [verification receipt](verification.json) link the result to the released records."]
    return "\n".join(lines)+"\n"


def render(package, out, manifest_path, source_revision=None):
    package, out = Path(package), Path(out)
    require(not out.exists(), "new_output_required")
    require(source_revision is None or re.fullmatch(r"[a-f0-9]{40}",source_revision), "source_revision")
    manifest = read(manifest_path)
    reports, paths, closure = verified_package(package, manifest)
    evidence = {phase:path.name for phase,path in paths.items()}
    public = projection(reports["evaluation"],reports["smoke"],closure,manifest,evidence)
    public["source_revision"] = source_revision
    if source_revision:
        base = "https://github.com/hnt119/agenthon-quant-lab/blob/"+source_revision+"/"
        public["evidence"].update(protocol=base+"experiments/matched-financial-repair-v2/protocol.md",
                                  scoring=base+"matched_v2/analysis.py")
    # Copy only bytes whose decoded identity was checked against this report.
    # Source files changing during rendering cannot replace the verified record.
    copies = {}
    for phase,path in paths.items():
        content = raw_file(path)
        require(decode(content,path.suffix == ".gz") == reports[phase], "source_changed")
        copies[path.name] = content
    for name,expected,path in (("closure.json",closure,package/"closure.json"),
                               ("manifest.json",manifest,manifest_path)):
        content = raw_file(path)
        require(decode(content) == expected, "source_changed")
        copies[name] = content
    out.mkdir(parents=True)
    for name,content in copies.items():
        (out/name).write_bytes(content)
    (out/"public.json").write_bytes(audit.canonical(public))
    (out/"README.md").write_text(markdown(public))
    receipt = dict(status="passed",phase="evaluation",mode="live",provider_requests=0,
        manifest_sha256=audit.digest(manifest),evaluation_sha256=audit.digest(reports["evaluation"]),
        smoke_sha256=audit.digest(reports["smoke"]),public_sha256=audit.digest(public),
        released_numerical_regrading="passed",provider_authenticity="retained private audit claim",
        output_sha256={path.name:sha256(path.read_bytes()).hexdigest() for path in sorted(out.iterdir()) if path.is_file()})
    (out/"verification.json").write_bytes(audit.canonical(receipt))
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--manifest",type=Path,default=ROOT/"experiments/matched-financial-repair-v2/manifest.json")
    parser.add_argument("--source-revision")
    args = parser.parse_args()
    print(json.dumps(render(args.package,args.out,args.manifest,args.source_revision),indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ValueError,KeyError,OSError,TypeError) as error:
        raise SystemExit("Stopped: "+str(error)) from None
