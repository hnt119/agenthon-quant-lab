"""Render verified live matched-repair aggregates without accessing private inputs."""
import argparse
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from workflow_lab import matched_score

LABELS = {"direct":"Direct revision", "inspection":"Inspect one stage",
          "execution":"Execute provisional", "combined":"Inspect and execute"}
CONTRASTS = (("primary_inspection_vs_direct","Inspect one stage versus direct revision"),
             ("inspection_with_execution","Inspection added to provisional execution"),
             ("execution_without_inspection","Provisional execution added to direct revision"),
             ("execution_with_inspection","Provisional execution added to inspection"))


def money(nanousd):
    return format(Decimal(nanousd)/1_000_000_000,".8f").rstrip("0").rstrip(".") or "0"


def contrast_sentence(entry):
    low,high = entry["conditional_family_interval_pp"]
    return (f"{entry['difference_pp']:+.2f} percentage points "
            f"(conditional 95% interval {low:+.2f} to {high:+.2f})")


def cost_per_additional_repair(report,treatment,control):
    one,two = (report["arms"][arm] for arm in (treatment,control))
    resources = (one["resources"],two["resources"])
    if any(r["held_nanousd"] or r["unknown_cost"] for r in resources):
        return "Unresolved provider exposure prevents a settled cost-per-additional-repair estimate."
    repairs = one["repairs"]-two["repairs"]
    additional_cost = resources[0]["settled_nanousd"]-resources[1]["settled_nanousd"]
    if repairs <= 0:
        return "There were no additional correct repairs for a cost-per-additional-repair estimate."
    if additional_cost <= 0:
        return (f"There were {repairs} additional correct repairs with no positive recorded list-cost premium. "
                "A positive incremental cost per repair is therefore not reported.")
    cost = Decimal(additional_cost)/1_000_000_000/repairs
    return (f"The observed list-cost premium was US${money(additional_cost)} for {repairs} additional correct repairs, "
            f"or US${cost:.8f} per additional repair. This is a descriptive ratio for the fixed assignments.")


def render(report,source_revision=None):
    """Require public arithmetic verification before producing report prose."""
    verified = matched_score.verify_public(report)
    if report["mode"] != "live":
        raise ValueError("matched_report/live_results_required")
    if source_revision is not None and not re.fullmatch(r"[a-f0-9]{40}",source_revision):
        raise ValueError("matched_report/source_revision")
    primary = report["analysis"]["primary_clusters"]["primary_inspection_vs_direct"]
    arms = report["arms"]
    effect = primary["difference_pp"]
    direction = "increased" if effect>0 else "reduced"
    comparison = (f"{direction} the final repair rate by {abs(effect):.2f} percentage points against direct revision"
                  if effect else "produced the same final repair rate as direct revision")
    conclusion = (f"Inspecting one original calculation {comparison}. The conditional interval is "
                  f"{primary['conditional_family_interval_pp'][0]:+.2f} to "
                  f"{primary['conditional_family_interval_pp'][1]:+.2f} points across four authored economic templates.")
    totals = {key:sum(arms[arm]["resources"][key] for arm in matched_score.ARMS)
              for key in ("model_calls","input_tokens","output_tokens","cached_tokens","settled_nanousd",
                          "held_nanousd","latency_seconds","unknown_cost","unknown_latency")}
    finding = ("The predeclared exploratory benefit criteria were met." if
               report["decision"]["primary_benefit_supported"] else
               "The predeclared exploratory benefit criteria were not all met.")
    base = ("https://github.com/hnt119/agenthon-quant-lab/blob/"+source_revision+"/"
            if source_revision else "../../")
    lines = ["# Can inspecting a calculation improve financial repair?", "",conclusion+" "+finding,"",
        "The model received the full typed starting program and written financial contract. Two defective starts in each family "
        "shared the displayed final balance but arose from different causes. Each arm had 24 starting programs, two repetitions "
        "and three bounded model turns. The 32 defective assignments and 16 clean-control assignments per arm are repeated "
        "responses to 16 defective and eight clean starting programs.","",
        "| Method | Correct repairs / 32 | Clean programs preserved / 16 | New errors on clean controls / 16 | Invalid | Missing | Timeouts |",
        "|---|---:|---:|---:|---:|---:|---:|"]
    for arm in matched_score.ARMS:
        row = arms[arm]
        lines.append(f"| {LABELS[arm]} | {row['repairs']} | {row['clean_preserved']} | {row['clean_damage']} | "
                     f"{row['invalid']} | {row['missing']} | {row['status_counts'].get('timeout',0)} |")
    lines += ["","A correct repair satisfies every declared financial stage on the private additional inputs. "
              "Correctness on the displayed transaction is a separate measurement. The response schema records a stage choice "
              "and an edit, so it supplies no direct root-cause diagnosis score.","",
              "| Paired comparison | Repair-rate change | Conditional 95% interval | Complete defect pairs / 32 |",
              "|---|---:|---:|---:|"]
    for key,label in CONTRASTS:
        result = report["analysis"]["primary_clusters"][key]
        low,high = result["conditional_family_interval_pp"]
        lines.append(f"| {label} | {result['difference_pp']:+.2f} pp | {low:+.2f} to {high:+.2f} pp | "
                     f"{result['complete_defect_pairs']} |")
    lines += ["","Inspection versus direct revision is the primary contrast. The remaining three contrasts are secondary. "
              "Intervals resample four economic templates, retaining their BUY/SELL variants and paired repetitions. "
              "They are conditional on the designed cases. The eight side-family sensitivity calculations are included in the public JSON.","",
              cost_per_additional_repair(report,"inspection","direct"),"",
              "| Method | Actual model calls | Input tokens | Output tokens including reasoning | Known request latency, s | Settled list cost, USD | Unresolved exposure, USD |",
              "|---|---:|---:|---:|---:|---:|---:|"]
    for arm in matched_score.ARMS:
        r = arms[arm]["resources"]
        lines.append(f"| {LABELS[arm]} | {r['model_calls']} | {r['input_tokens']} | {r['output_tokens']} | "
                     f"{r['latency_seconds']:.3f} | {money(r['settled_nanousd'])} | {money(r['held_nanousd'])} |")
    lines += ["",f"Total recorded exposure is US${money(totals['settled_nanousd']+totals['held_nanousd'])}: "
              f"US${money(totals['settled_nanousd'])} in settled list-price usage and US${money(totals['held_nanousd'])} "
              f"in unresolved reservations. The records contain {totals['model_calls']} actual model calls, "
              f"{totals['input_tokens']} input tokens, {totals['output_tokens']} output tokens and "
              f"{totals['cached_tokens']} cached input tokens. Provider invoice reconciliation remains separate.","",
              f"There are {totals['unknown_cost']} request records with uncertain cost and {totals['unknown_latency']} with unknown latency. "
              "Reported latency sums measured request times for this run. It excludes unknown intervals and does not include "
              "all orchestration overhead. Timeouts remain in their assigned denominators and may also contribute to missing outcomes.","",
              "Every method had at most three model calls, 3,000 input tokens and 256 output tokens per call, "
              "and 90 seconds per assignment. Every valid provisional program was executed once. One original-stage receipt "
              "was visible only to the inspection methods; the provisional cash residual was visible only to the execution methods. "
              "Neutral receipts occupy the other slots. Receipts have matched UTF-8 byte lengths; token counts are measured separately.","",
              "| Method | All prescribed deliveries verified / 48 | Stage value delivered / 48 | Execution residual delivered / 48 |",
              "|---|---:|---:|---:|"]
    for arm in matched_score.ARMS:
        row=arms[arm]
        lines.append(f"| {LABELS[arm]} | {row['treatment_deliveries_verified']} | {row['stage_value_delivered']} | {row['execution_value_delivered']} |")
    failed = [name.replace("_"," ") for name,value in report["decision"]["criteria"].items() if not value]
    lines += ["",f"Inspection preserved {arms['inspection']['clean_preserved']}/16 clean controls and introduced "
              f"{arms['inspection']['clean_damage']}/16 new errors on those controls. The predeclared criteria require a repair "
              "gain of at least ten percentage points, an interval lower bound above zero, at least 95% clean preservation, "
              "at most 5% clean damage, verified comparable resource caps and verified primary-treatment delivery.","",
              ("Criteria not met: "+", ".join(failed)+"." if failed else "All predeclared benefit criteria were met."),"",
              "The visible source and contract may themselves reveal the repair. Equal terminal balances do not establish "
              "that the causes are inaccessible from the source. The study tests the incremental value of the delivered "
              "calculation or residual under these fixed budgets. Four authored templates, one model configuration and repeated "
              "responses limit generalization. The declared edits are bounded data; no generated code is executed.","",
              "The family sufficient statistics, arm resource totals and decision rule can be recomputed from the public JSON "
              "without the private packet. Reproducing individual financial grades and authenticating provider usage require "
              "the owner-held inputs, additional probes and original response captures. A fresh model rerun can produce different responses.","",
              "[Checked public data](public.json) · [Public arithmetic receipt](public-check.json) · "
              "[Protocol]("+base+"experiments/matched-financial-repair-v1/protocol.md) · "
              "[Registered configuration]("+base+"experiments/matched-financial-repair-v1/manifest.json)","",
              "~~~sh","python3 scripts/matched_financial_repair.py verify-public reports/matched-financial-repair-v1/public.json","~~~","",
              "Public aggregate-check command availability is documented with the registered source. "
              "The report writer itself uses only the verified public export and performs no model calls.","",
              "Manifest SHA-256: `"+report["manifest_sha256"]+"`. Scored-record commitment: `"+report["records_sha256"]+"`.",""]
    return "\n".join(lines),verified


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--public",dest="public_path",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True,help="New output directory with an existing parent")
    parser.add_argument("--source-revision",help="Optional immutable registered Git revision for evidence links")
    args=parser.parse_args()
    try:
        raw=args.public_path.read_bytes()
        if len(raw)>2_000_000:raise ValueError("matched_report/input_size")
        report=json.loads(raw,object_pairs_hook=matched_score._unique)
        markdown,verified=render(report,args.source_revision)
        args.out.mkdir(parents=False,exist_ok=False)
        (args.out/"public.json").write_bytes(raw)
        (args.out/"README.md").write_text(markdown)
        receipt=dict(verified,public_sha256=sha256(raw).hexdigest(),report_sha256=sha256(markdown.encode()).hexdigest(),
                     renderer_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),mode=report["mode"])
        (args.out/"public-check.json").write_bytes(matched_score.canonical(receipt))
    except (ValueError,KeyError,TypeError,OSError,ArithmeticError):
        parser.exit(1,"Matched report rendering failed\n")
    print(json.dumps(dict(status="passed",out=str(args.out),public_sha256=sha256(raw).hexdigest(),model_calls=0,paid_usd=0)))


if __name__=="__main__":main()
