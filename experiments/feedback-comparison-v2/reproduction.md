# Reproduce the financial feedback comparison

The registered [protocol](protocol.md) and [manifest](manifest.json) specify two feedback conditions for each of two models. The [original development example](../feedback-pilot-v1/development.json) illustrates the financial task. Read [the deterministic reference](../../reports/feedback-deterministic-reference-v1/README.md) separately for the twenty-program, single-pass result.

## Worked example from the public development set

A buyer starts with $1,000 and pays $200 for an asset. A fee of 25 basis points costs $200 × 25 / 10,000 = $0.50, leaving $799.50 in cash. A percentage rule divides by 100 and charges $50, leaving $750. The numerical condition reports that the fee and closing cash fail their checks. With two allowed rules, switching to the alternative fixes both values. The original development example was excluded from every scored assignment. [Public inputs](../feedback-pilot-v1/development.json) · [Financial contract](../feedback-pilot-v1/gateway.py)

## Public checks

From a source checkout at the revision linked by the study, recalculate the four published rows, the paired family intervals, and the cost totals with Python 3.12. This command reads only the public results and registered tariff. It needs no API key or private inputs.

```sh
python3 scripts/check_feedback_exhibit.py reports/feedback-comparison-v2/public.json
```

To exercise the broader offline test suite, install the project in its local environment.

```sh
python3 scripts/setup.py
.venv/bin/python -m unittest discover -s tests -p 'test_comparison_*.py' -v
```

These checks use local test inputs. The [offline qualification receipt](../../reports/feedback-comparison-v2-qualification/offline.json) records a separate complete scripted rehearsal on the committed private packet. Its simulated costs, latency and financial decisions are engineering evidence.

## Independent replay with the owner-held records

An authorized custodian with the original private packet and recorded campaign can reproduce the public scoring without API access. Use a new output directory.

```sh
.venv/bin/python scripts/score_feedback_comparison.py \
  --private-dir "$PRIVATE_PACKET" --capture-dir "$RECORDED_CAMPAIGN" \
  --out /tmp/feedback-comparison-replay
```

The scorer reconstructs the assignment order and financial references, validates outputs against the permitted one-edit contract, reconciles the stored provider responses and reservations, and resamples ten paired financial families. Only aggregate results may be exported. The starting programs, reference keys, account identifiers and individual responses stay in the private evidence store. The public offline tests can be repeated freely. Regenerating live responses would require separate authorization and would constitute a new run.

## Billing and operational evidence

The [pricing record](pricing-2026-12-02.json) gives the rates used for reservations and settlement. A completed generation with an invalid decision still incurs any confirmed provider usage. A dispatched response with unverified usage retains its reservation and stops subsequent dispatch. Each model has 120 authorized generations, 120 input counts and one project-scoped metadata lookup within a shared one-hour window. The campaign writes its decision to proceed only after qualifying both model identities. Unsent assignments retain their denominators. Charges reported from usage represent provider list prices; invoices may differ.
