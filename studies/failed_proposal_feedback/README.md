# Can execution feedback rescue a failed financial repair?

The [previous pilot](../../reports/financial-source-workflows-v3/README.md) tested whole workflows. Both models passed the public checks on all 24 first proposals in the Self-Debugging condition. This follow-up asks what happens **after a first proposal produces a numerical discrepancy**.

Each model gets one opportunity to propose a repair on each of twelve scored projects. The projects cover partial fills and refunds, portfolio flows, contingent claims, bond settlement, portfolio risk and loan accounting. Two separate development projects check the workflow first. The starts contain authored defects. A model that fixes a project on its first attempt contributes to the initial results and never enters the revision comparison. [Fixed roster](tasks/roster.json) · [Registered analysis and stopping rules](protocol.json)

When an eligible initial fails, the runner saves its exact source. Both revisions start from that source and learn that a public numerical check failed. One receives up to two observed discrepancies with input, field, expected value and actual value. Each gets the same single source-edit opportunity. The independent grader checks the complete result and counts previously passing probes that broke. Hidden probes, financial references and the sibling revision stay outside both model contexts. Comparing the branches estimates the effect of supplying those particular numbers on the eligible proposals in this authored corpus. It cannot rank complete agents on arbitrary debugging tasks.

## Qualification and status

The qualified Python interface lists the permitted imports, attributes and names in the prompt. Candidate programs execute only in the pinned, network-disabled container. All fourteen original projects failed at least one public financial check and retained at least one passing hidden check. Fourteen authored corrections passed the protected tests and every one of their six numerical probes. A scripted development fork also demonstrated both feedback paths and independently reconciled the mock usage. These are engineering checks. [Qualification receipt](qualification.json) · [Enforced interface](tasks/permitted-interface.json) · [Accounting and request limits](provider/README.md)

At registration there were zero model observations in this experiment. A new generation is authorized only through the registered launcher. Current project access is checked before creating the campaign directory, and the same directory cannot be reused. Additional worst-case list-price exposure is $2.483712 across development and evaluation. The verified prior exposure of $1.717042900 includes $0.020669950 held from earlier requests. The owner’s total ceiling is $20. [Prior accounting](provider/prior-v3-readonly.json)

## Custodian commands

Use the prepared checkout containing the locally sealed grading files and the original private receipt directory. The public registration commits the hashes of those files. A public clone alone cannot start the registered experiment. The runner uses the original project credentials in the operator's terminal. Use Python 3.12 with the qualified Docker image already available. The first two commands are offline.

```sh
study=studies/failed_proposal_feedback
shasum -a 256 "$study/registration.json"
python3.12 -B "$study/launch.py" status
python3.12 -B "$study/launch.py" check --registration-sha256 <approved-digest>
```

The once-only live command takes `run --registration-sha256 <approved-digest> --cumulative-usd 20`. Keep the project key private. The recorder saves proposals, grades and reservations as it goes. If a campaign has already opened, inspect its receipts. Uncertain requests are never automatically retried. No inference is needed to read or verify saved results.

The operator keeps the sealed evaluator inputs outside public Git. The custody copy contains only the five registered fixture and grading files. Restore them to `tasks/` in the prepared checkout if needed, then use the registered checker to verify each hash. Credentials and provider receipts belong in the original private storage.

After the campaign closes, the [analysis tool](analysis/replay.py) can reconstruct the actual answers and independently grade them. Publish only the reviewed projection and receipt. The public replay requires the pinned Docker image and the disclosed closed observations. It runs without the evaluator’s private oracle. The recorded tariff comes from the provider’s [standard API pricing](https://developers.openai.com/api/docs/pricing).

For custodial review after closure, choose a new writable output directory. The gateway audit separately reconciles saved provider envelopes and uncertain reservations. The public replay uses the redacted projection.

```sh
study=studies/failed_proposal_feedback
vault="$HOME/.local/share/agenthon-quant-lab/failed-proposal-feedback-v1"
out=$(mktemp -d)
python3.12 -B -m studies.failed_proposal_feedback.provider.audit "$vault/gateway/gateway.sqlite3" > "$out/billing.json"
python3.12 -B "$study/analysis/replay.py" capture --vault "$vault" --output "$out/closed.json"
python3.12 -B "$study/analysis/replay.py" replay --projection "$out/closed.json" --output "$out/verification.json"
```
