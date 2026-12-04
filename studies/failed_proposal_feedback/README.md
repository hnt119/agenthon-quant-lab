# Can execution feedback rescue a failed financial repair?

The [previous pilot](../../reports/financial-source-workflows-v3/README.md) tested whole workflows. Both models passed the public checks on all 24 first proposals in the Self-Debugging condition. This follow-up asks what happens **after a first proposal produces a numerical discrepancy**.

Each model gets one opportunity to propose a repair on each of twelve scored projects. The projects cover partial fills and refunds, portfolio flows, contingent claims, bond settlement, portfolio risk and loan accounting. Two separate development projects check the workflow first. The starts contain authored defects. A model that fixes a project on its first attempt contributes to the initial results and never enters the revision comparison. [Fixed roster](tasks/roster.json) · [Registered analysis and stopping rules](protocol.json)

When an eligible initial fails, the runner saves its exact source. Both revisions receive the identical failed source, financial contract, public example inputs and expected answers, and a failure notice. The branch labelled “Failure notice + execution results” also sees the actual failing outputs and up to two identified mismatches. Each gets the same single source-edit opportunity. The independent grader checks the complete result and counts previously passing probes that broke. Hidden probes, financial references and the sibling revision stay outside both model contexts. Comparing the branches estimates the effect of supplying those particular numbers on the eligible proposals in this authored corpus. It cannot rank complete agents on arbitrary debugging tasks.

## Qualification and status

The qualified Python interface lists the permitted imports, attributes and names in the prompt. Candidate programs execute only in the pinned, network-disabled container. All fourteen original projects failed at least one public financial check and retained at least one passing hidden check. Fourteen authored corrections passed the protected tests and every one of their six numerical probes. A scripted development fork also demonstrated both feedback paths and independently reconciled the mock usage. These are engineering checks. [Qualification receipt](qualification.json) · [Enforced interface](tasks/permitted-interface.json) · [Accounting and request limits](provider/README.md)

The campaign closed after all 28 registered first proposals and the two eligible revision calls. On the scored projects, 23 of 24 first proposals passed. Both revisions repaired the single remaining program. [Findings and public reproduction commands](../../reports/failed-proposal-feedback-v1/README.md) · [Frozen registration](registration.json) · [Previous exposure](provider/prior-v3-readonly.json)

## Custodial verification

The public replay uses the disclosed closed observations and the pinned, network-disabled Python image. Repricing the original provider envelopes requires the custodian's existing private vault and sealed evaluation files. The following commands read the closed campaign and write fresh local receipts. The [original operator guide](https://github.com/hnt119/agenthon-quant-lab/blob/7ee082049d9babf7c75e47d1c15a3c13203fc143/studies/failed_proposal_feedback/README.md) records the launch procedure.

```sh
study=studies/failed_proposal_feedback
vault="$HOME/.local/share/agenthon-quant-lab/failed-proposal-feedback-v1"
out=$(mktemp -d)
python3.12 -B -m studies.failed_proposal_feedback.analysis.billing "$vault" --out "$out/billing-audit.json"
cmp reports/failed-proposal-feedback-v1/billing-audit.json "$out/billing-audit.json"
python3.12 -B "$study/analysis/replay.py" capture --vault "$vault" --output "$out/closed.json"
python3.12 -B "$study/analysis/replay.py" replay --projection "$out/closed.json" --output "$out/verification.json"
```

On complete runs the frozen billing auditor reused the raw-record counter's name for a private lookup table. Its direct JSON exporter could not serialize that field. The post-close billing wrapper validates the lookup against the read-only ledger, recomputes the integer count from the original responses, and exports only the aggregate. The [billing receipt](../../reports/failed-proposal-feedback-v1/billing-audit.json) records this correction alongside the reconciled totals.
