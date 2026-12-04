# Authored financial failures and execution feedback

[Study report](../../reports/authored-failure-feedback-v1/README.md) · [Protocol](protocol.json) · [Committed assignments](assignments.json)

## Operator workflow

The operator uses Python 3.12, the established pinned Docker image and the original project credentials. Keep the locally sealed corpus and original spending ledgers in their established custody locations. A public clone contains the failed programs and public examples. Additional inputs and correct source programs stay with the custodian before the study closes.

In the registered checkout, with Docker running and the original project’s `OPENAI_PROJECT_ID` and `OPENAI_API_KEY` set in your terminal, run the following command once.

```sh
python3.12 -B -m studies.authored_failure_feedback.launch run \
  --registration-sha256 c5c0dccf2c486f358280824a56b7a4f9c618f59c5d817cfa4098d6ba5ca42c66 \
  --cumulative-usd 20
```

To verify the local inputs without dispatch, use `check` with the same registration digest. The launcher reads current official pricing and checks project access before opening the generation ledger. A pre-dispatch reservation accounts for maximum output and the costliest input category. An uncertain charge stops the run. The four-hour deadline and 76 generation slots include both development and evaluation. [Source of published prices](https://developers.openai.com/api/docs/pricing) · [Reconciled prior exposure](../../reports/authored-failure-feedback-v1/prior-exposure.json)

The maximum additional list-price exposure is $0.214016. The cumulative maximum is $2.036598450, including the $0.020669950 historical reservation. These amounts use the tracked local study ledgers. Actual invoice charges and unrelated spending are unknown.

## Inspect a completed or stopped run

Use `python3.12 -B -m studies.authored_failure_feedback.launch status` to inspect the saved closure. From the same registered revision, the custodian can reconstruct the model submissions and grade them without credentials or additional requests.

```sh
vault="$HOME/.local/share/agenthon-quant-lab/authored-failure-feedback-v1"
corpus="$HOME/.local/share/agenthon-quant-lab/custody/authored-failure-feedback-v1/attempts.json"
out=$(mktemp -d)
python3.12 -B -m studies.authored_failure_feedback.audit "$vault" --out "$out/billing.json"
python3.12 -B -m studies.authored_failure_feedback.replay capture --vault "$vault" --corpus "$corpus" --output "$out/capture.json"
python3.12 -B -m studies.authored_failure_feedback.replay replay --input "$out/capture.json" --output "$out/replay.json"
python3.12 -B -m studies.authored_failure_feedback.analysis "$out/capture.json" --output "$out/analysis.json"
```

The capture checks raw responses in the read-only ledger and repeats the financial grading in the isolated worker. The public replay uses the disclosed observations. The analysis computes the registered contrast and preservation measures, while the billing audit independently reprices the original usage records. Keep private provider envelopes and the local ledger outside Git.
