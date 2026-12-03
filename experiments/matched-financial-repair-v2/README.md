# Four ways to repair a financial program

Does a model make better repairs if it can inspect an intermediate calculation, test an edit, or do both? This successor compares the four methods within GPT-6 Luna and within GPT-6.2 Sol. The primary question is whether inspection improves Luna's exact repairs over direct correction. A final program must handle the displayed transaction and four additional transactions, including their intermediate accounting values.

The design includes spot execution, FX remittance, bond settlement, dividend withholding, short carry, futures margin, and six other financial contracts. For each family, two different defects produce the same displayed wealth discrepancy. Each method also receives a correct program it should preserve. Each session gets the original program and the same menu of typed changes. This gives direct correction enough information to succeed and lets inspection or execution add evidence. [Frozen design and decision rule](protocol.md) · [Tariffs](tariff.json) · [Cumulative exposure](prior-exposure.json)

## What the readiness checks establish

The stopped predecessor's exact response reported ordinary input, a short-duration cache write and output. The new transport and an independent accountant replay it from retained bytes at $0.00021080. The predecessor's ledger keeps its $0.00040475 reservation. The successor tests mixed short and long writes, cached reads, ordinary input, reasoning within output, malformed usage, concurrency, interruptions and duplicate attempts. Known-cost invalid choices retain their costs and count against the original assignments. [Earlier stopped campaign](../../reports/matched-financial-repair-v1/README.md)

The offline rehearsal exercises the entire assignment schedule on separate numbers with a synthetic provider. It can qualify wiring, treatment delivery, financial scoring, cumulative costs, and the public regrading path. Model performance requires actual generation receipts. A live smoke uses two public development cases from a separate financial contract. All sixteen smoke assignments must deliver their intended observations and reach valid final answers with independently reconciled costs and scores. Financial errors on a smoke answer are allowed. A passing smoke unlocks the frozen evaluation in the same one-time invocation.

## Registration status

The [manifest](manifest.json) binds the two models, roster, treatment order, implementation and spending bounds. The [independent case checks](case-qualification.json) cover all 36 evaluation starts and both [public development cases](smoke-cases.json). The [offline receipt](offline.json) records 912 simulated generations and a private-to-public replay of both phases. It contains zero measured model outcomes. The first live action is the development smoke, followed by automatic admission to the evaluation only if that smoke passes.

## Reproduce the checks

Use Python 3.12+ in the research checkout. These study commands use the standard library. The published financial package retains its own release identity.

~~~sh
python3.12 -B scripts/successor_financial_repair.py check
python3.12 -B -m unittest discover -s tests -p 'test_successor_*.py'
~~~

The public registration binds the private case packet without disclosing it before the live evaluation. On the registering machine, use `check-private` to verify the packet and financial references. Raw provider responses and the reservation database stay local. The owner-authorized launcher requires a matching manifest and offline qualification, a fresh private campaign directory and project access for both models. It refuses to reopen a campaign. Use `inspect-stopped` offline if dispatch stops before closure.

After a completed live run, the following commands replay the original private capture into a new directory and verify the sanitized public files. They make zero provider requests.

~~~sh
python3.12 -B scripts/successor_financial_repair.py replay --out runs/successor-replay
python3.12 -B scripts/successor_financial_repair.py verify-public runs/successor-replay/smoke.json
python3.12 -B scripts/successor_financial_repair.py verify-public runs/successor-replay/evaluation.json
~~~

To build the concise report, eight-row exhibit and worked example after a verified live closure:

~~~sh
python3.12 -B scripts/report_successor_repair.py --package runs/successor-replay --out runs/successor-report
~~~

The releasable packet contains synthetic contracts, held transactions, typed answers, observations and reference grades. The public checker regrades cases and recalculates paired comparisons. Verifying that the original provider returned those answers requires the private receipts. The smoke remains separate from the evaluation.
