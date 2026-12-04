# Authored financial failures and execution feedback

[Study report](../../reports/authored-failure-feedback-v1/README.md) · [Protocol](protocol.json) · [Committed assignments](assignments.json)

## Completed campaign

The single authorized run has closed with 76 saved replies. For a public reproduction, use the [offline commands in the report](../../reports/authored-failure-feedback-v1/README.md#evidence-and-offline-reproduction). The [original operator guide](https://github.com/hnt119/agenthon-quant-lab/blob/7a2a2af49bb4e388fffa32394ea4fa8b5da92806/studies/authored_failure_feedback/README.md) preserves the launch procedure and controls.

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
