# Operator guide · dated financial discrepancy study

The six development programs and 24 scored programs have been registered. At registration, 120 public/withheld paths passed an independent clean-program replay. There are zero live model observations. The owner authorized the development pilot up to $0.03072. On 9 December 2026 (Singapore time), the read-only project model lookup returned HTTP 401 `invalid_api_key`. No input-count or generation request was sent. The scored stage has no spending authorization. [Research question and public rehearsal](../../reports/dated-discrepancy-v1/README.md) · [Qualification](../../reports/dated-discrepancy-v1/qualification.json)

## Registered development run

Use the review branch on the machine holding the original private custody bundle. From the repository root, set `OPENAI_PROJECT_ID` and `OPENAI_API_KEY` in your own terminal for the same project. The first command verifies the full frozen roster offline. The second rechecks prices, access and the historical ledgers before claiming the development stage. Give the launcher time to finish. If it stops, inspect its receipts.

```sh
export PYTHONPATH=src:.
python3.12 -B -m studies.dated_discrepancy.campaign check --registration-sha256 60db69d706038a2bfe80d3ffd11d4e42d68ada64085ce42c0977be33d97a1842
python3.12 -B -m studies.dated_discrepancy.campaign run --stage development --authorize-usd 0.03072 --registration-sha256 60db69d706038a2bfe80d3ffd11d4e42d68ada64085ce42c0977be33d97a1842
```

After the pilot, this read-only command reconstructs each grade and charge from the private receipts. Choose a fresh private output file.

```sh
PYTHONPATH=src:. python3.12 -B -m studies.dated_discrepancy.campaign score --stage development --registration-sha256 60db69d706038a2bfe80d3ffd11d4e42d68ada64085ce42c0977be33d97a1842 --out "$HOME/dated-development-private.json"
```

Raw provider evidence and grading records belong under the user's private research directory. The public registration commits to the programs, paths and request bodies by hash. It discloses aggregate coverage and assignment order. The public corpus generator and deterministic rehearsal can be exercised in a fresh checkout. Reproducing the *exact* sealed corpus requires its private seed or original bundle.

The tariff check read the Standard short-context Luna price on 8 December at 17:17 UTC. Prices per million tokens were $0.10 ordinary input, $0.01 cached input, $0.125 and $0.25 for the two cache-write durations, and $0.50 output. With 8,192 input tokens priced at the most expensive admitted input category and 1,024 output tokens, the reservation is $0.00256 per generation. Twelve development slots reserve at most $0.03072, and 48 scored slots would reserve at most a further $0.12288. Prior local exposure was $1.841925875, including $0.020669950 in outstanding reservations. Charges are recorded at list price. [Official pricing](https://developers.openai.com/api/docs/pricing) · [Prior billing reconciliation](../../reports/authored-failure-feedback-v1/independent-billing.json)

Each stage has one hour, one generation per slot, a free provider-side input count including the response schema, and no retries. Count and generation bytes and identifiers are stored privately. A response with uncertain billing retains its reservation. A separate verifier reconstructs delivered programs and token charges from the original provider evidence. A stopped stage cannot automatically resume. A full-development primary repair ceiling stops the study. Missing/invalid development replies or unresolved costs also prevent promotion. After an informative and qualified development close, review its results and obtain separate owner authorization before the scored stage.

[Registration](registration.json) · [Scoring rules](protocol.json) · [Financial reference](finance.py) · [Paired analysis](scoring.py)
