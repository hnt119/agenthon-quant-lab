# Four ways to repair a financial program

**Additional tool information did not establish a repair advantage. A reliable repair workflow must fix defects while preserving programs that are already correct.**

Each method received the same 24 defective programs and 12 correct ones. The independent grader checked the final edit on the displayed transaction and four hidden transactions, including intermediate accounting values.

| Luna method | Defects repaired /24 | Originally correct programs damaged /12 | Final programs correct /36 |
| --- | ---: | ---: | ---: |
| Direct repair | 22 | 4 | 30 |
| Inspect a calculation | 19 | 6 | 25 |
| Test a proposed repair | 18 | 0 | 30 |
| Inspect and test | 18 | 4 | 26 |

The 30/36 tie is descriptive. Direct repair fixed four more defects than testing and damaged four more correct programs. The registered primary comparison was **inspection versus direct repair on defects**. Luna repaired 19/24 with inspection and 22/24 directly, a difference of −12.5 percentage points (family-paired 95% interval −33.3 to +8.3).

Sol repaired 24/24 defects and damaged 0/12 correct programs under every method. This left no observed room for improvement. Every resampled family had a paired difference of zero, so the bootstrap intervals were [0, 0]. Those intervals establish neither equivalence nor certainty about performance on unseen problems. [All eight method rows and paired estimates](../../reports/matched-financial-repair-v2/README.md)

In the worked purchase, inspection showed `slippage = 0`. The contract required a charge of **+4**, and Luna selected **−4**. With both tools, Luna first tested the correct +4 edit and received a zero difference in closing wealth. It then changed its final answer to −4. [Recorded choices and financial checks](../../reports/matched-financial-repair-v2/README.md#follow-one-starting-program)

The design includes spot execution, FX remittance, bond settlement, dividend withholding, short carry, futures margin, and six other financial contracts. For each family, two different defects produce the same displayed wealth discrepancy. Each method also receives a correct program it should preserve. Each session gets the original program and the same menu of typed changes. This gives direct correction enough information to succeed and lets inspection or execution add evidence. [Frozen design and decision rule](protocol.md) · [Tariffs](tariff.json) · [Cumulative exposure](prior-exposure.json)

The earlier campaign stopped on a cache-write billing check before a final repair was recorded. Its ledger and reservation remain separate. [Operational record](../../reports/matched-financial-repair-v1/README.md)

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
