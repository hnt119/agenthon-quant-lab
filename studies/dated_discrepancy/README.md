# Operator guide · dated financial discrepancy study

Development closed on 9 December 2026 Singapore time. The operator's configured project returned four complete revisions and one incomplete response. The incomplete response triggered the registered stop. The scored stage was conditional on a qualifying development close and is ineligible. The read-only HTTP 401 in the [pre-launch qualification](../../reports/dated-discrepancy-v1/qualification.json) predates this run. [Findings](../../reports/dated-discrepancy-v1/README.md#what-the-development-pilot-measured) · [Aggregate receipt](../../reports/dated-discrepancy-v1/development.json)

## Recheck the closed pilot

Only the committed aggregate and public rehearsal are available in a public checkout. To regrade the original replies, the custodian can run these offline commands separately with the original private development receipts and registered bundle. The audit selects only development programs and emits aggregate results. Choose a fresh output filename.

```sh
PYTHONPATH=src:. python3.12 -B scripts/audit_dated_development.py --out /tmp/dated-development-audit.json
```

```sh
cmp /tmp/dated-development-audit.json reports/dated-discrepancy-v1/development.json
```

The five provider responses reconciled to $0.004438375 at list prices, including the incomplete response. The stage has $0 outstanding. Historical and current settled amounts sum to $1.825694300 with $0.020669950 in prior unresolved reservations, for $1.846364250 cumulative recorded exposure. Invoice amounts are unavailable.

## Registered development run

The first terminal attempt stopped when the CLI omitted two arguments to the launcher. It created no development ledger, reservation or provider request. The corrected registration changes only the launcher file hash. The private corpus, protocol, all 60 request hashes and their order match the [original registration](https://github.com/hnt119/agenthon-quant-lab/blob/79d31fe074f6f9eb54a9d92760874bc0f01c765d/studies/dated_discrepancy/registration.json). A command-line regression test uses public fixtures and mock replies to complete and score 12 revisions and check that a second launch is refused.

The archived [launch instructions and registration](https://github.com/hnt119/agenthon-quant-lab/tree/77a79aa65450bf8df6408d28d119e7d5f3ff8977/studies/dated_discrepancy) identify the original source and operator command. The stage has closed.

Raw provider evidence and grading records belong under the user's private research directory. The public registration commits to the programs, paths and request bodies by hash. It discloses aggregate coverage and assignment order. The public corpus generator and deterministic rehearsal can be exercised in a fresh checkout. Reproducing the *exact* sealed corpus requires its private seed or original bundle.

The tariff check read the Standard short-context Luna price on 8 December at 17:17 UTC. Prices per million tokens were $0.10 ordinary input, $0.01 cached input, $0.125 and $0.25 for the two cache-write durations, and $0.50 output. With 8,192 input tokens priced at the most expensive admitted input category and 1,024 output tokens, the reservation is $0.00256 per generation. Twelve development slots reserve at most $0.03072, and 48 scored slots would reserve at most a further $0.12288. Prior local exposure was $1.841925875, including $0.020669950 in outstanding reservations. Charges are recorded at list price. [Official pricing](https://developers.openai.com/api/docs/pricing) · [Prior billing reconciliation](../../reports/authored-failure-feedback-v1/independent-billing.json)

Each stage has one hour, one generation per slot, a free provider-side input count including the response schema, and no retries. Count and generation bytes and identifiers are stored privately. A response with uncertain billing retains its reservation. A separate verifier reconstructs delivered programs and token charges from the original provider evidence. A stopped stage cannot automatically resume. A full-development primary repair ceiling stops the study. Missing/invalid development replies or unresolved costs also prevent promotion. After an informative and qualified development close, review its results and obtain separate owner authorization before the scored stage.

[Registration](registration.json) · [Scoring rules](protocol.json) · [Financial reference](finance.py) · [Paired analysis](scoring.py)
