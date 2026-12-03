# Reproducing the matched financial repair comparison

The study compares direct correction, selecting one intermediate calculation, testing a provisional edit, and combining the two. Every arm sees the full program. Additional buy and sell transactions determine whether the repair generalizes. [Protocol and decision rule](protocol.md) · [Registered identities](manifest.json) · [Local financial qualification](case-qualification.json) · [Offline transport and replay qualification](qualification.json)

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

## One manual dispatch

Run once in the owner's shell with `OPENAI_PROJECT_ID` and `OPENAI_API_KEY` already exported. The launcher checks project access and the offline qualification before admitting a generation. The registered command is shown below. Private holdings for this study are stored under `~/.local/share/agenthon-quant-lab/matched-financial-repair-v1/`. They contain sealed cases and raw provider records. Keep them outside Git. The launcher requires a new campaign directory. Never restart a stopped campaign: score the preserved records. A separate stopped-campaign audit reconciles any interrupted tail against its opening marker and ledger. A partial assignment stays missing; settled and unresolved charges retain their distinct values. Contradictory evidence blocks publication.

In the registered source checkout:

```sh
python3 -B scripts/matched_financial_repair.py run --authorize-usd 0.505728 --manifest-sha256 572a9747553d9f42339943a8d91924d7a31692eafc840b0c07c48d0fbba34350
```

From the same registered source after the launcher returns, private scoring is read-only and makes zero provider requests:

```sh
python3 -B scripts/matched_financial_repair.py score --out /tmp/agenthon-matched-public.json
python3 -B scripts/matched_financial_repair.py verify-public /tmp/agenthon-matched-public.json
python3 -B scripts/render_matched_repair.py --public /tmp/agenthon-matched-public.json --out /tmp/agenthon-matched-report
```

Use fresh output paths. A checked report can disclose family totals and rates. Neither private transaction cases nor raw responses belong on the portfolio. Interim infrastructure completion or a blocked access check is reported separately from a model result. The paused human-adjudicated study and the historical binary-rule study have their own evidence.
