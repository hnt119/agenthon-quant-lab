# Does showing execution results improve the next financial repair?

**Execution results did not establish a meaningful repair advantage on these short financial programs.** GPT-6 Luna delivered 35/36 correct programs with a failure notice and 36/36 with a failure notice plus execution results. The difference was one edit that could not be applied. Both repairs passed every financial check on all 35 pairs where both edits could be graded. The registered meaningful-benefit criterion was not met. [Checked results](public.json) · [Registered comparison](../../studies/authored_failure_feedback/protocol.json)

## How the question narrowed

**1. Can a complete workflow deliver correct financial Python?** On the same twelve starting projects, direct repair had one proposal. The ReAct adaptation could inspect files, edit and test. Self-Debugging ran public checks after a proposal, and constrained official SWE-agent used its native editing and submission loop. Applying the written eligibility rule gave Luna direct 12/12 accepted deliveries and constrained official SWE-agent 11/12, with one absent final. All 24 Self-Debugging assignments across both models passed on the first proposal. The methods had different call budgets, so those scores alone cannot identify the effect of feedback. A separate diagnostic tested four unchanged programs that the original interface rejected. The registered scores remain available with the eligibility correction. [Corrected eligibility and original scores](../financial-source-workflows-v3/README.md) · [Separate standard-library diagnostic](../financial-source-workflows-v3/stdlib-feasibility-v1.json)

**2. What happened after a model’s own proposal failed?** Twenty-three of 24 first proposals passed. On Luna’s one failure, both revisions saw the code, contract, public inputs, expected answers and a failure notice. Only one also saw the actual failing values. Both fixed the double fee deduction in the refund example. One pair was too little to estimate a general benefit, and Sol had no eligible revision. [Failed-proposal pilot and worked refund](../failed-proposal-feedback-v1/README.md)

**3. Would explicit execution results help on a collection of known failures?** We froze 36 distinct authored failures across twelve financial families, then gave Luna one revision in each condition on every program. This stage isolates the extra execution information. Because the failures were supplied, it measures repair conditional on a known error. [Collection and eligibility](collection-scored.json) · [Registered assignments](../../studies/authored_failure_feedback/assignments.json)

## What changed between the two attempts?

Both conditions received the same failed code, financial contract, public inputs and expected answers, and a failure notice. Each ran in a fresh context with the same model and budget. Only the execution-results condition also saw the actual failing public outputs and which fields disagreed. The final programs were graded on two public inputs and four withheld inputs per project.

## Repairs and preservation

| On the 36 authored failures | Failure notice | Failure notice + execution results |
| --- | ---: | ---: |
| Correct programs delivered | 35/36 | 36/36 |
| Edits that could not be applied | 1 | 0 |
| Correct on pairs where both edits ran | 35/35 | 35/35 |

**The merchant-fee edit.** The notice-only patch asked to replace a block beginning with `processing = 0.0`. The file initialized three totals together with `gross = discount = processing = 0.0`. The requested block had no exact match, so the submission produced no final program and counted as an unsuccessful delivery. The execution-results submission passed. This one pair cannot tell us whether seeing the failing output prevented an editing error. [Submitted edit](inapplicable-edit.json) · [Paired interval, preservation denominators and family results](analysis.json)

## Worked example: a foreign-currency commission

A customer sells 1,200 foreign units at 1.5 foreign units per base unit. The 2% commission is 24 **foreign** units. The starting program converted 1,200 to 800 base units and subtracted 24, reporting **776**. Deducting the commission in its own currency gives 1,176 foreign units, or **784 base units**.

Both revisions saw the expected 784. Only one was shown the actual 776. Both changed the inverse-quote calculation to divide the net foreign amount by the rate, and both passed all six inputs. The registered selection rule chose this first gradable pair because there was no pair with two gradable programs and different financial verdicts. [Starting program and examples](../../studies/authored_failure_feedback/public-corpus.json) · [Verified worked result](public.json)

## What the comparison establishes

A visible discrepancy can help a person understand an error while adding little to a model that already has the code and expected answers. With 35 correct notice-only deliveries, there was room for just one additional success on this run. The evidence comes from one model run per condition on short programs with explicit contracts and synthetic inputs. Performance on unfamiliar software remains open.

**Roadmap.** A future study could ask whether inspecting intermediate balances helps locate an error that produces the same final discrepancy at two different accounting steps. Before evaluating that question, demonstrate on separate development tasks that the simpler method leaves meaningful room for improvement.

## Evidence and offline reproduction

Visitors can reconstruct the grades from the saved observations, independently calculate the expected financial values, rebuild the paired comparison and article exhibit, and replay the disclosed edits in an isolated grader. The original provider envelopes stay private. [Sanitized programs and observations](closed.json.gz) · [Independent financial checks](independent.json) · [Source replay](replay.json) · [Billing reconciliation](independent-billing.json)

<details>
<summary>Reproduce the public calculations and source replay</summary>

From a checkout containing this report, use Python 3.12 and a fresh output directory. The arithmetic, statistical analysis and exhibit use Python’s standard library. For the final source replay, start Docker with the [registered image](../../studies/authored_failure_feedback/registration.json) available locally. These commands read the closed study and send no model requests.

```sh
report=reports/authored-failure-feedback-v1
out=$(mktemp -d)
python3.12 -B scripts/check_authored_feedback.py "$report/closed.json.gz" --output "$out/independent.json"
cmp "$out/independent.json" "$report/independent.json"
python3.12 -B -m studies.authored_failure_feedback.analysis "$report/closed.json.gz" --output "$out/analysis.json"
cmp "$out/analysis.json" "$report/analysis.json"
python3.12 -B scripts/authored_feedback_exhibit.py "$report" --output "$out/public.json"
cmp "$out/public.json" "$report/public.json"
gzip -dc "$report/closed.json.gz" > "$out/closed.json"
python3.12 -B -m studies.authored_failure_feedback.replay replay --input "$out/closed.json" --output "$out/replay.json"
cmp "$out/replay.json" "$report/replay.json"
```

</details>
