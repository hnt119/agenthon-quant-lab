# Reproducing the matched financial repair comparison

The study compares direct correction, selecting one intermediate calculation, testing a provisional edit, and combining the two. Every arm sees the full program. Additional buy and sell transactions determine whether the repair generalizes. [Protocol and decision rule](protocol.md) · [Registered identities](manifest.json) · [Local financial qualification](case-qualification.json) · [Offline transport and replay qualification](qualification.json)

**Campaign closed on 3 December 2026.** One direct-method generation returned. The launcher stopped during settlement, before any of the 192 assignments produced a final answer. The saved receipts have been independently checked. [Findings and offline reproduction](../../reports/matched-financial-repair-v1/README.md)

**What each check establishes.** The private-packet check independently interprets the financial expressions and calculates the required balances. The rehearsal uses separate public fixture numbers and scripted responses. It exercises all 192 assignments and verifies the request, receipt, ledger and scoring paths. Its responses provide zero observations about model performance. Public result verification, once an exhibit exists, recomputes outcome totals, paired intervals and the decision from released family statistics. Regrading individual repairs and authenticating usage require the original private packet and provider receipts.

Use a checkout of the research branch and Python 3.12+. These research commands use the standard library. The published v0.5.0 financial CLI has a separate release identity.

```sh
python3 -B scripts/matched_financial_repair.py check-public-registration
python3 -B -m unittest discover -s tests -p 'test_matched_*.py'
```

On the registering machine, with the private store intact:

```sh
python3 -B scripts/matched_financial_repair.py check-private
python3 -B scripts/matched_financial_repair.py qualify --out /tmp/agenthon-new-offline-qualification.json
```

The second command requires a fresh output path. It makes zero network requests. The registration binds exactly one private packet, the order of 192 sessions, source and prompt hashes, model, tariff and budget. The owner-approved ceiling for this question is $20. The launcher admits **only the stricter $0.505728** exposure for the registered model and slots. A change in applicable prices requires a fresh check. An undated model alias also limits exact replication across dates.

## Replay the stopped campaign

The [original registered launch instructions](https://github.com/hnt119/agenthon-quant-lab/blob/24d540a7c044972e6c50f260bc3ec21758ce71cf/experiments/matched-financial-repair-v1/README.md#one-manual-dispatch) preserve the manual command used for this run. The offline [reproduction guide](../../reports/matched-financial-repair-v1/README.md#verify-offline) covers the public arithmetic and private receipt replay. The stopped campaign retains its original reservation.
