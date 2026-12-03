# Does inspecting a financial calculation help a model repair it?

**The primary comparison did not meet every registered benefit criterion.** In gpt-6-luna, inspection changed exact repair by -12.50 percentage points versus direct repair (paired 95% interval -33.33 to 8.33 points).

The study assigned twelve financial error families to four methods within GPT-6 Luna and GPT-6.2 Sol. Every method saw the same source, written contract and typed edit menu. A repair passed only when all intermediate identities and balances agreed with independent calculations on the displayed transaction and four hidden transactions.

| Model / method | Defects repaired | Correct starts preserved | New errors | Invalid / missing | Calls | Input / output tokens | List cost | Generation seconds (timed calls) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| gpt-6-luna · Direct repair | 22/24 | 8/12 | 4 | 0 / 0 | 108 | 91678 / 8911 | $0.013701025 | 160.621 (108) |
| gpt-6-luna · Inspect a calculation | 19/24 | 6/12 | 6 | 0 / 0 | 108 | 93573 / 8700 | $0.013865750 | 170.951 (108) |
| gpt-6-luna · Test a repair | 18/24 | 12/12 | 0 | 0 / 0 | 108 | 92293 / 10038 | $0.014404875 | 170.479 (108) |
| gpt-6-luna · Inspect and test | 18/24 | 8/12 | 4 | 0 / 0 | 108 | 94238 / 8131 | $0.013650425 | 159.102 (108) |
| gpt-6.2-sol · Direct repair | 24/24 | 12/12 | 0 | 0 / 0 | 108 | 92758 / 2144 | $0.206956000 | 165.249 (108) |
| gpt-6.2-sol · Inspect a calculation | 24/24 | 12/12 | 0 | 0 / 0 | 108 | 94553 / 2150 | $0.210606000 | 160.821 (108) |
| gpt-6.2-sol · Test a repair | 24/24 | 12/12 | 0 | 0 / 0 | 108 | 93367 / 2144 | $0.208174000 | 160.317 (108) |
| gpt-6.2-sol · Inspect and test | 24/24 | 12/12 | 0 | 0 / 0 | 108 | 95176 / 2150 | $0.211852000 | 162.306 (108) |

Inspection alone succeeded on 2 defects that direct repair missed. Direct repair alone succeeded on 5 that inspection missed. Testing an edit on gpt-6-luna preserved 12/12 correct programs and repaired 18/24 defects. Direct repair preserved 8/12 and repaired 22/24, respectively.

gpt-6.2-sol got every final program right under all four methods. Direct repair was already at the ceiling, so this benchmark left no room to measure an improvement for that model.

The primary decision required at least a 10-point repair gain, a positive lower interval endpoint, at least 95% clean preservation, at most 5% damage, delivered treatments and resource compliance. Missing and invalid answers remain in their assignment denominators. Equal scores alone do not establish equivalence.

## Secondary comparisons

| Model | Comparison | Repair difference, points | Paired 95% interval |
| --- | --- | ---: | ---: |
| gpt-6-luna | Test a repair − Direct repair | -16.67 | -33.33 to 0.00 |
| gpt-6-luna | Inspect and test − Test a repair | 0.00 | -25.00 to 20.83 |
| gpt-6-luna | Inspect and test − Inspect a calculation | -4.17 | -20.83 to 12.50 |
| gpt-6.2-sol | Inspect a calculation − Direct repair | 0.00 | 0.00 to 0.00 |
| gpt-6.2-sol | Test a repair − Direct repair | 0.00 | 0.00 to 0.00 |
| gpt-6.2-sol | Inspect and test − Test a repair | 0.00 | 0.00 to 0.00 |
| gpt-6.2-sol | Inspect and test − Inspect a calculation | 0.00 | 0.00 to 0.00 |

## Follow one starting program

First registered defective case with discordant inspection/direct final correctness in the primary model; otherwise the first registered defective case. The same case is displayed for every method and both models.

Case `case_cc2752869775ae44` concerns **Spot purchase execution and commission**. Its full inputs, original declaration, received observations and failed checks are in [the public exhibit](public.json).

The original reported **slippage = 0**. The contract required **4**. That left displayed wealth at 18052 against the required 18048.

| Model / method | Inspected value | Tested wealth difference | Final slippage | Checks passed |
| --- | --- | ---: | ---: | ---: |
| gpt-6-luna · Direct repair | masked_noop | masked_noop | 4 | 25/25 |
| gpt-6-luna · Inspect a calculation | slippage = 0 | masked_noop | -4 | 10/25 |
| gpt-6-luna · Test a repair | masked_noop | 0 | 4 | 25/25 |
| gpt-6-luna · Inspect and test | slippage = 0 | 0 | -4 | 10/25 |
| gpt-6.2-sol · Direct repair | masked_noop | masked_noop | 4 | 25/25 |
| gpt-6.2-sol · Inspect a calculation | slippage = 0 | masked_noop | 4 | 25/25 |
| gpt-6.2-sol · Test a repair | masked_noop | 0 | 4 | 25/25 |
| gpt-6.2-sol · Inspect and test | slippage = 0 | 0 | 4 | 25/25 |

gpt-6-luna (Inspect and test) received a zero wealth difference for its provisional edit on the displayed transaction. It then chose a different final edit that failed financial checks. The saved choices show what changed. They do not establish why.

## Cost, limits and reproduction

Smoke and evaluation settled $0.938186675 at recorded list prices, with $0.000000000 held. The carried prior exposure was $0.156238950 and combined recorded exposure was $1.094425625. Invoice charges remain unknown. Reasoning tokens are included in output and are charged once. The sixteen smoke assignments are excluded from evaluation rates.

This controlled study adapts inspection and feedback mechanisms inspired by ReAct and Self-Debugging. It evaluates a restricted one-edit interface on authored financial declarations. The intervals resample whole economic families and describe this task sample. No narrative diagnosis was scored.

The released synthetic inputs, held transactions, model declarations and observations permit independent case-level regrading. Authenticating provider traffic additionally requires the retained private captures.

[Evaluation package](evaluation.json.gz) · [Development smoke](smoke.json.gz) · [Registered manifest](manifest.json) · [Closure](closure.json)

[Protocol](https://github.com/hnt119/agenthon-quant-lab/blob/1db8b006052abf1d7818175a16bad1a0cfff0238/experiments/matched-financial-repair-v2/protocol.md) · [Scoring source](https://github.com/hnt119/agenthon-quant-lab/blob/1db8b006052abf1d7818175a16bad1a0cfff0238/matched_v2/analysis.py)

From the root of a checkout containing this report, use Python 3.12 and a fresh output directory. This command regrades both phases from the public case records and rebuilds the exhibit offline.

```sh
python3.12 -B scripts/report_successor_repair.py \
  --package reports/matched-financial-repair-v2 \
  --out runs/successor-report \
  --source-revision 1db8b006052abf1d7818175a16bad1a0cfff0238
cmp reports/matched-financial-repair-v2/public.json runs/successor-report/public.json
```

The [public exhibit](public.json) and [verification receipt](verification.json) link the result to the released records.
