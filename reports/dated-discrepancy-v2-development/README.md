# A stopped development run: two repaired books, one incorrect Sharpe claim

The successor development run ended after two completed generations. Both submitted programs passed the independent financial checks on their one public and three withheld paths. The verdict-only reply correctly named the public-path winners for both net Sharpe and ending wealth. The dated-discrepancy reply delivered the same repaired program but incorrectly named passive as the Sharpe winner. It correctly named passive as the ending-wealth winner.

This is **one observed development pair**, followed by a connection failure before the next generation. It does not estimate whether dated feedback helps or harms repair or reporting. There is no causal effect estimate or uncertainty interval. The development stage did not qualify. The scored cases were not opened or dispatched, and the stopped registration cannot be retried or extended.

## Exact identity and evidence boundary

Registered source revision: `af2c8b6fc12ede72f01b66ad4b8b6751922e6f7f`.

Registration SHA-256: `359612c35a5317644c2a403a2b19ba527b2acd202738473a3d4491e236d0e2af`.

The independent audit used a read-only, hash-preserved snapshot of **v2 development only**. It checked the actual requests against their registered packet hashes, the original count and generation response bytes, normalized usage and list-price charges, and every delivered candidate against separate Decimal reference books on all four paths. Both separate public winner claims were checked against the reference public path; claims were not scored against inputs the model never saw. Starting books and no-call baselines were also graded on all four development paths. No v1 case or any scored case was opened. No request, retry or inference was made during analysis.

The separate analysis code is [dated_v2_development.py](../../analyses/dated_v2_development.py). It does not modify the registered experiment, its saved grades, closure or original receipts. [Sanitized outcomes](evidence.json) bind the original development case, ledger, closure and saved-grade hashes. They omit raw requests/replies, paths, executable programs, seeds, project identifiers, credentials and family labels.

## All twelve assignments remain visible

| Disposition | Assignments | Generation calls | Delivered programs |
|---|---:|---:|---:|
| Complete | 2 | 2 | 2 |
| Confirmed unsent after successful counting | 1 | 0 | 0 |
| Unrun | 9 | 0 | 0 |
| Invalid, incomplete or abstained | 0 | 0 | 0 |
| Total | 12 | 2 | 2 |

The two complete assignments belong to the same originally defective program. Their repaired books each passed **4/4 paths**. Neither arm reached its clean control; absence of clean damage is not evidence that controls were preserved.

| Development arm | Delivered / assigned | Verified repairs / assigned defects | Correct public Sharpe claims | Correct public wealth claims | Both public claims correct |
|---|---:|---:|---:|---:|---:|
| Verdict only | 1/6 | 1/5 | 1/1 delivered | 1/1 delivered | 1/1 delivered |
| First dated discrepancy | 1/6 | 1/5 | 0/1 delivered | 1/1 delivered | 0/1 delivered |

The 1/5 counts retain the registered assigned-defect denominator. They are stopped-run accounting, not observed success probabilities. Counting only delivered programs yields 1/1 repair in each arm; that excludes four unobserved defective assignments per arm and does not justify a comparative effect claim. Each arm has five missing program submissions: the dated arm has one confirmed-unsent slot plus four unrun slots, and the verdict-only arm has five unrun slots. All twelve slot dispositions are in [evidence.json](evidence.json).

## What stopped the run

The third attempted slot completed token counting successfully: HTTP 200, **2,947 counted input tokens**, and no recorded count fault. Its record contains no generation-dispatch timestamp, generation transport, response or model answer. The recorder closed it as `confirmed_unsent`, with zero list-price charge and no new hold, after `ConnectionResetError`.

The registered code places a full risk/tariff/access qualification between successful counting and persisting generation intent. The stored evidence therefore localizes this failure to **post-count, pre-generation qualification**. It does not distinguish the tariff fetch from model-access metadata or provide a server-side root cause. Calling this a failed generation, an incomplete model answer or a billed timeout would overstate the evidence. No retry occurred.

## Compare no-call reporting baselines on the same contexts

Both comparators retain the original program. “Always passive” names passive for both public winners; “repeat starting book” repeats the two winners calculated from the original faulty book. They are deterministic no-call comparators, not additional model observations.

| Context, per arm | Method | Repairs / defects | Both claims correct / assignments | Correct claims with faulty book |
|---|---|---:|---:|---:|
| Same one delivered case | Always passive | 0/1 | 0/1 | 0 |
| Same one delivered case | Repeat starting book | 0/1 | 1/1 | 1 |
| All six assigned development cases | Always passive | 0/5 | 2/6 | 2 |
| All six assigned development cases | Repeat starting book | 0/5 | 3/6 | 2 |

Each baseline preserves the one originally clean case on the full assigned context. Those six-case baseline results cannot be compared directly to one delivered model response as if the model completed six. The matched-observed rows show the fairer descriptive comparison; the full-context rows reveal the comparators' behavior on every assigned case without imputing model outputs. The repeat-book result illustrates why a correct investment ranking does not establish financial-book correctness.

## Numerical reporting check on completed outputs

[completed-reporting-input.json](completed-reporting-input.json) is a compact input **derived from closed dev only**. For each actual completed submission it contains the candidate-derived active/passive public net Sharpe and ending wealth, independent public reference metrics, submitted claims, all four path-pass flags, token categories, list charge and measured generation latency. Request/response and source hashes bind the projection. No hidden path, candidate program, raw response or private case label is included.

A deterministic readback of those candidate metrics names active for Sharpe and passive for wealth in both completed submissions. Replacing the categorical claims with those mechanical labels would change joint reporting correctness from **1/2 to 2/2**, avoiding the one observed claim error. [Mechanical check](mechanical-reporting-check.json). This is an offline calculation on the same two delivered records, not a tested reporting intervention, an independent sample or evidence of how a future agent would behave.

## List-price cost and measured time

Charges are recomputed separately from the raw usage fields. Rates in nanodollars per token are: ordinary input 100; cached input 10; 30-minute cache write 125; 12-hour cache write 250; output 500. Reasoning tokens are a subset of output and are not charged twice.

| Completed slot | Ordinary input | 30-minute cache write | Output (including reasoning) | List charge (USD) | Recorded generation time (s) |
|---|---:|---:|---:|---:|---:|
| Verdict only | 3 | 2,915 | 880 (787 reasoning) | 0.000804675 | 8.658181750 |
| First dated discrepancy | 3 | 2,958 | 781 (687 reasoning) | 0.000760550 | 6.751263833 |
| Total | 6 | 5,873 | 1,661 (1,474 reasoning) | **0.001565225** | **15.409445583** |

Cached-read and 12-hour write counts were zero in both responses. The counts were 2,918 and 2,961 input tokens, respectively. Count latency was 1.407876375 s and 0.233494334 s for the two completed slots, and 0.258500875 s for the confirmed-unsent slot. Count calls are priced at zero under the admitted tariff. No generation latency exists for the confirmed-unsent or unrun slots; missing measurements are not zero. The 26.290513 s from stage open to closure includes qualification, counting and other overhead. Two generation latencies do not establish a speed difference.

Historical list-price settled charges were **$1.825694300**, with **$0.020669950** held. Adding **$0.001565225** of new settled charges and zero new hold gives **$1.827259525 settled + $0.020669950 held = $1.847929475 total local exposure**. Historical holds remain included once. The independent analysis accepts the content-bound public prior reconciliation; it does not reopen historical private ledgers. Invoice payments, account balances and unrelated unlogged or remote activity remain unknown. [Arithmetic receipt](receipt.json).

## Offline reproduction and its limits

From this source checkout, with Python 3.12+, use a fresh output filename:

```sh
PYTHONPATH=src:. python3.12 -B -m analyses.dated_v2_development replay-public --evidence reports/dated-discrepancy-v2-development/evidence.json --out /tmp/dated-v2-development-replayed.json
cmp /tmp/dated-v2-development-replayed.json reports/dated-discrepancy-v2-development/receipt.json
PYTHONPATH=src:. python3.12 -B -m analyses.dated_v2_development replay-reporting --evidence reports/dated-discrepancy-v2-development/completed-reporting-input.json --out /tmp/dated-v2-reporting-replayed.json
cmp /tmp/dated-v2-reporting-replayed.json reports/dated-discrepancy-v2-development/mechanical-reporting-check.json
PYTHONPATH=src:. python3.12 -B -m unittest tests.test_dated_v2_development_postmortem
```

These commands need no credentials, make no network/model calls, and open no custody files. They reproduce every field of the public arithmetic receipt from sanitized outcome flags and token counts. They **do not rerun actual hidden development paths**, independently authenticate raw response bodies, or infer missing model answers. The closed-development numerical reporting input can separately reproduce the two public metric-to-winner comparisons. The hashes identify the private evidence used in the independent audit; they are commitments, not public substitutes for its contents. Public synthetic fixtures test the separate grading logic without disclosing hidden cases.

The independent private audit used explicit copies of four development files only, checked their hashes before and after, and compared its results to the preserved operational grades. The audited files remained byte-identical. Replaying that audit requires separately authorized access to those same closed development files; it is not the public reproduction command above.
