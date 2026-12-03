# Four ways to repair a financial program

Does a model make better repairs if it can inspect an intermediate calculation, test an edit, or do both? This successor compares the four methods within GPT-6 Luna and within GPT-6.2 Sol. The primary question is whether inspection improves Luna's exact repairs over direct correction. A final program must handle the displayed transaction and four additional transactions, including their intermediate accounting values.

The design includes spot execution, FX remittance, bond settlement, dividend withholding, short carry, futures margin, and six other financial contracts. For each family, two different defects produce the same displayed wealth discrepancy. Each method also receives a correct program it should preserve. Each session gets the original program and the same menu of typed changes. This gives direct correction enough information to succeed and lets inspection or execution add evidence. [Frozen design and decision rule](protocol.md) · [Tariffs](tariff.json) · [Cumulative exposure](prior-exposure.json)

## What the readiness checks establish

The stopped predecessor's exact response reported ordinary input, a short-duration cache write and output. The new transport and an independent accountant replay it from retained bytes at $0.00021080. The predecessor's ledger keeps its $0.00040475 reservation. The successor tests mixed short and long writes, cached reads, ordinary input, reasoning within output, malformed usage, concurrency, interruptions and duplicate attempts. Known-cost invalid choices retain their costs and count against the original assignments. [Earlier stopped campaign](../../reports/matched-financial-repair-v1/README.md)

The offline rehearsal exercises the entire assignment schedule on separate numbers with a synthetic provider. It can qualify wiring, treatment delivery, financial scoring, cumulative costs, and the public regrading path. Model performance requires actual generation receipts. A live smoke uses two public development cases from a separate financial contract. All sixteen smoke assignments must deliver their intended observations and reach valid final answers with independently reconciled costs and scores. Financial errors on a smoke answer are allowed. A passing smoke unlocks the frozen evaluation in the same one-time invocation.

## Completed comparison

All 16 live development assignments passed admission. Both models then completed all 288 evaluation assignments. Every final answer and assigned observation was accounted for. The [report and worked example](../../reports/matched-financial-repair-v2/README.md) give the paired finding and all eight method rows. The two compressed data files in that directory include the synthetic transactions, typed answers and delivered observations needed for public regrading.

The [manifest](manifest.json) binds the two models, roster, treatment order, implementation and spending bounds. The [independent case checks](case-qualification.json) cover the 36 evaluation starts and both [development cases](smoke-cases.json). The earlier [offline receipt](offline.json) records a separate synthetic rehearsal. The [live closure](../../reports/matched-financial-repair-v2/closure.json) binds the measured smoke and evaluation.

A second, read-only calculation priced the original provider responses and compared them with the reservation ledger. All 912 count responses and 912 generation responses matched. Smoke settled $0.044976600 and evaluation $0.893210075, with zero held on this run. Earlier campaigns carry $0.135569000 settled and $0.020669950 held, giving $1.094425625 cumulative exposure. A provider invoice was unavailable. The actual count responses were retained. Count requests can be reconstructed from the registered generation fields. [Aggregate billing audit](../../reports/matched-financial-repair-v2/billing-audit.json) · [Historical exposure](prior-exposure.json)

## Reproduce the checks

Use Python 3.12+ in the research checkout. These study commands use the standard library. The published financial package retains its own release identity.

~~~sh
python3.12 -B scripts/successor_financial_repair.py check
python3.12 -B -m unittest discover -s tests -p 'test_successor_*.py'
~~~

The public registration bound the private case packet before evaluation. The case packet is now available in the [evaluation export](../../reports/matched-financial-repair-v2/evaluation.json.gz). Researchers can use the [public reproduction commands](../../reports/matched-financial-repair-v2/README.md#cost-limits-and-reproduction) from a clean checkout with Python 3.12. Raw provider captures and the reservation database stay local.

After a completed live run, the following commands replay the original private capture into a new directory and verify the sanitized public files. They make zero provider requests.

~~~sh
python3.12 -B scripts/successor_financial_repair.py replay --out runs/successor-replay
python3.12 -B scripts/successor_financial_repair.py verify-public runs/successor-replay/smoke.json
python3.12 -B scripts/successor_financial_repair.py verify-public runs/successor-replay/evaluation.json
~~~

To rebuild the concise report, eight-row exhibit and worked example from the released bytes:

~~~sh
python3.12 -B scripts/report_successor_repair.py --package reports/matched-financial-repair-v2 --out runs/successor-report --source-revision 1db8b006052abf1d7818175a16bad1a0cfff0238
~~~

The releasable packet contains synthetic contracts, held transactions, typed answers, observations and reference grades. The public checker regrades cases and recalculates paired comparisons. Verifying that the original provider returned those answers requires the private receipts. The smoke remains separate from the evaluation.
