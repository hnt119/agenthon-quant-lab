# Does the first dated ledger discrepancy help repair a backtest?

This successor is registered locally. Its six development programs and 24 reserved programs have no model observations. The earlier study closed on an incomplete fifth development reply. Its two arms each submitted two verified repairs, with different public winner claims. Its scored programs remain sealed. [Previous development record](../dated-discrepancy-v1/development.json)

## Comparison

GPT-6 Luna gets one revision per assignment. Both arms see the same synthetic prices, financial specification, typed starting program, ordinary test results, starting-book summary and numerical pass/fail verdict. When a program fails, the dated arm additionally sees the date, field, observed value and expected value of the first public-ledger mismatch. On clean starts the two requests are identical.

The primary outcome is a correct program on **all four paths**, divided by every assigned defective program in that arm. The reference ledger independently reconstructs both portfolios. Two separate claims identify who wins on public-path net Sharpe and ending wealth. Reporting also counts correct claims accompanying a faulty ledger, damaged clean controls, abstentions, invalid replies, nondeliveries and unrun assignments. Two no-call controls retain the starting program and either always name passive or repeat the starting books’ two winners.

| Stage | Programs per arm | Composition | Maximum generations | Maximum additional exposure |
|---|---:|---|---:|---:|
| Development | 6 | 2 ranking reversals, 3 other defects, 1 clean | 12 | $0.049152 |
| Conditional scored | 24 | 2 reversing, 1 preserving and 1 clean per family | 48 | $0.196608 |

Both cohorts contain active and passive Sharpe winners and both directions of disagreement with terminal wealth. Each case has one public and three withheld paths. Scored uncertainty resamples paired financial-error families 20,000 times. The registered meaningful-benefit criterion is a repair-rate increase of at least 15 percentage points and a positive lower percentile bound. One scored defective pair represents 5.56 points. Six authored families limit generalization. A lower bound from these cases describes this comparison. It cannot establish an investment advantage. [Frozen protocol](../../studies/dated_discrepancy_v2/protocol.json) · [Registration](../../studies/dated_discrepancy_v2/registration.json) · [Pre-call qualification](registration-check.json)

## Budget and gates

The official standard short-context tariff was checked on 9 December Singapore time. At the highest admitted input category, 8,192 input tokens at $0.25 per million and 4,096 output tokens at $0.50 per million reserve **$0.004096** per generation. Ordinary input is $0.10 per million. The recorder checks current tariff categories, project access, prior exposure, input count and remaining time before dispatch. An unexpected category or changed binding blocks the run. [Registration tariff](official-tariff-at-registration.json) · [Official pricing](https://developers.openai.com/api/docs/pricing)

Historical recorded list-price charges are $1.825694300. Outstanding holds are $0.020669950. Together they give $1.846364250 of local exposure. Development brings the maximum to $1.895516250. With a separately authorized scored stage the maximum becomes $2.092124250. Invoice charges and activity outside the inventoried project records are unobserved. [Reconciliation](prior-exposure.json)

The absolute cutoff is **10 December 2026 at 23:59:59 Singapore time (15:59:59 UTC)**. Each stage also has a one-hour time limit. A missing, invalid, incomplete, abstained or uncertain development reply stops further dispatch. Any ambiguous charge retains its reservation. A development repair ceiling in both arms closes the study. Only a fully reconciled qualifying development close can lead to a separate scored authorization.

## Offline reproduction

From the registered source checkout with Python 3.12 and the project dependencies, use a new output directory. These commands need no credentials and open no sealed case files.

```sh
PYTHONPATH=src:. python3.12 -B -m studies.dated_discrepancy_v2.qualification check-public
PYTHONPATH=src:. python3.12 -B -m studies.dated_discrepancy_v2.rehearsal --out runs/dated-v2-mock
shasum -a 256 runs/dated-v2-mock/rehearsal.json
```

The rehearsal exercised 12 development and 48 scored fixture replies. It graded both model arms and both reporting baselines and rejected repeat dispatch. The expected transcript digest is recorded separately. The scored fixture stage in this rehearsal uses public demonstration programs. [Offline receipt](offline-rehearsal.json)

## Owner decision

The requested authorization is limited to **12 development generations, $0.049152 total**, for registration `359612c35a5317644c2a403a2b19ba527b2acd202738473a3d4491e236d0e2af`. With that authorization, the owner can use the terminal containing the project's configured credentials, from the registered checkout. Use the command on one line.

```sh
PYTHONPATH=src:. python3.12 -B -m studies.dated_discrepancy_v2.campaign run --stage development --authorize-usd 0.049152 --registration-sha256 359612c35a5317644c2a403a2b19ba527b2acd202738473a3d4491e236d0e2af
```

A read-only score can be written after terminal closure with the same registration:

```sh
PYTHONPATH=src:. python3.12 -B -m studies.dated_discrepancy_v2.campaign score --stage development --registration-sha256 359612c35a5317644c2a403a2b19ba527b2acd202738473a3d4491e236d0e2af --out /private/tmp/dated-v2-private-development-score.json
```

Keep the detailed grades and custody files private. They contain case-level evidence. If the runner stops, retain the first ledger and report the stopping reason before considering any further action.
