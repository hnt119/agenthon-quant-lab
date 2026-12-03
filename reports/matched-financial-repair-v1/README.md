# The matched financial repair comparison stopped before its first repair

**Can a model distinguish financial errors with the same visible symptom by inspecting an intermediate calculation or testing a provisional edit?** The campaign opened on 3 December 2026 and stopped on the first turn of direct repair. The model returned a valid stage selection. The frozen launcher could not settle the cache-write usage on the response and halted before asking for a provisional edit. No final program was submitted. The relative value of the four methods remains unmeasured.

## What could be scored

All 24 starting programs were independently checked before launch. Each method was assigned the same 16 defective and eight correct starts twice. A repair required a final program to pass six accounting checks on each of four additional transactions. The registered scorer retained every assignment. [Protocol and decision rule](../../experiments/matched-financial-repair-v1/protocol.md) · [Private case qualification summary](../../experiments/matched-financial-repair-v1/case-qualification.json)

| Method | Assigned (defect / correct) | Sessions started | Final answers | Missing final answers |
| --- | ---: | ---: | ---: | ---: |
| Direct repair | 32 / 16 | 1 | 0 | 48 |
| Inspect an intermediate calculation | 32 / 16 | 0 | 0 | 48 |
| Test a provisional edit | 32 / 16 | 0 | 0 | 48 |
| Combine inspection and execution | 32 / 16 | 0 | 0 | 48 |
| **Total** | **128 / 64** | **1** | **0** | **192** |

The direct arm's opening turn allowed only the neutral stage action. Its two later turns and all 191 other sessions were unrun. There were zero observed repairs, preserved controls, regressions or invalid final answers. All 192 missing answers stay in the assigned denominators. There was no delivered intermediate calculation, provisional execution or completed pair from which to estimate repair performance. The primary and secondary contrasts, their intervals, and cost per additional repair are unmeasured. The earlier completed binary-rule study has its own results. [Aggregate score](public.json) · [Earlier two-model comparison](../feedback-comparison-v2/README.md)

## Why the first generation stopped the campaign

The access check, input count and generation each received HTTP 200. Only the generation was a model call. The model returned a complete 7,528-byte envelope in 2.784 seconds. The registered tariff included a price for short cache writes, but the reused settlement validator accepted only zero writes. The saved response reproduces the rejection at the billing step. The launcher retained the reservation and stopped as designed for uncertain settlement. The offline rehearsal had exercised ordinary usage without this positive cache-write case. [Registered launcher and validator](https://github.com/hnt119/agenthon-quant-lab/blob/24d540a7c044972e6c50f260bc3ec21758ce71cf/scripts/run_feedback_pilot.py#L297) · [Offline qualification](../../experiments/matched-financial-repair-v1/qualification.json)

| Recorded usage | Tokens | Frozen US dollars per million | List-price amount |
| --- | ---: | ---: | ---: |
| Ordinary input | 3 | 0.100 | $0.00000030 |
| 30-minute cache-write input | 1,104 | 0.125 | $0.00013800 |
| Output, including 126 reasoning tokens | 145 | 0.500 | $0.00007250 |
| **Total** | **1,252** | | **$0.00021080** |

The input-count receipt, obtained in 3.513 seconds, also records 1,107 input tokens. Cached reads and 12-hour writes were zero. The original ledger shows **$0 settled** and **$0.00040475 held** for one generation. Its upper bound used all 1,107 input tokens at the highest registered write rate and reserved 256 output tokens. The later usage calculation and the hold describe the same request. Adding them would double-count exposure. The invoice charge remains unknown. [Frozen tariff](../../experiments/matched-financial-repair-v1/prices.json) · [Supplemental receipt reconciliation](billing-audit.json)

## Verify offline

From this PR's source, using Python 3.12+, run:

~~~sh
python3.12 -B scripts/matched_financial_repair.py verify-public reports/matched-financial-repair-v1/public.json
python3.12 -B scripts/check_matched_stopped_receipt.py verify-public reports/matched-financial-repair-v1/billing-audit.json --public reports/matched-financial-repair-v1/public.json
~~~

The public checks verify the assigned denominators, incomplete outcomes, commitments and cost arithmetic. The registering machine additionally replays the private case packet, raw provider evidence, opening record and read-only reservation ledger. From that machine, the following commands recheck the saved receipts without contacting the provider. Use a fresh output path.

~~~sh
python3.12 -B scripts/matched_financial_repair.py score --out /tmp/matched-stopped-replay.json
cmp /tmp/matched-stopped-replay.json reports/matched-financial-repair-v1/public.json
python3.12 -B scripts/check_matched_stopped_receipt.py check-private reports/matched-financial-repair-v1/billing-audit.json --public reports/matched-financial-repair-v1/public.json
~~~

A second private replay reproduced the public score byte for byte. All 14 original campaign files retained the same hashes before and after the audit. A future launcher would need a separately qualified cache-write settlement path and an independently reconciled fixture with nonzero write usage before another live comparison.
