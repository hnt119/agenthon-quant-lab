# Optional launch integration for the financial feedback pilot

The current task authorizes offline preparation and tests. A future real pilot requires a separate owner authorization for this exact manifest and a maximum allocation no greater than $5. Creating a configuration file supplies no new spending permission. The earlier 72-case human-adjudicated study retains its original gate.

The launcher uses the private twenty-case packet and the immutable rendered request order. It dispatches at most 120 final revisions, one per assigned case, condition and repetition. Both branches begin from the same authored program. A count request and a model access lookup are operational calls with separately recorded outcomes. The launcher does not request model-generated provisional programs, agent tools, retrieval or executable code. The independent scorer runs afterward, with the references confined to trusted scoring.

## Offline checks and remaining gates

Run the public dummy transport tests without credentials:

~~~sh
python3 -m unittest discover -s tests -p test_feedback_pilot_launch.py -v
~~~

These tests use only the public development examples and mocked HTTP results. They check durable reservation before dispatch, byte-bounded responses, cancellation, deadlines, exact input counts, immutable slot identities, preserved uncertain requests and recovery after usage settlement. Their outcome provides no evidence of model repair effectiveness.

A future operator must supply the owner-held private packet, the aggregate offline qualification receipt, the independent Fraction reference acceptance receipt, a current dated pricing receipt, and a separate owner authorization bound to their exact hashes. The private packet and campaign output must be outside the repository. Private gate files use mode 0600 and campaign directories use 0700. The owner confirms stewardship of the packet and the separately authorized exact command. No additional reviewer is required by this launcher.

The model alias remains gpt-6-luna. No dated weights revision is exposed in the inspected model catalogue. The owner authorization explicitly accepts that limitation. Each campaign makes one project-scoped model metadata lookup, using its selected project key and OpenAI-Project identity. Metadata access establishes availability through that credential, while the first actual count and generation requests independently test their endpoint/schema support. The current implementation has only been exercised offline. No project access, live API behavior or provider billing has been qualified during this task.

The campaign evidence mode is selected from the actual transport factory. The CLI's real fixed-origin transport records live mode. An injected offline transport records scripted_mock mode, with zero actual model calls and zero actual spend. Its simulated generation counts, token usage and ledger charges remain available under explicit simulation fields. Mode is bound in the immutable campaign header and cannot be selected with a CLI flag or changed on restart. Mocked records cannot be promoted into live evidence by reusing their output folder.

## Dated price and authorization records

The pricing receipt contains these fields, with the complete prices object copied from the exact manifest:

~~~json
{
  "manifest_sha256": "<exact manifest hash>",
  "model": "gpt-6-luna",
  "prices": "<the complete JSON prices object from manifest.json>",
  "standard_global": true,
  "unknown_premiums": [],
  "input_count_price_usd": "0",
  "input_count_pricing_source": "https://help.openai.com/en/articles/4936856-understanding-and-counting-tokens",
  "verified_utc": "<actual UTC verification time>",
  "valid_until_utc": "<UTC expiry no later than the intended authorized campaign>"
}
~~~

The linked official Help Center states that counting with POST /v1/responses/input_tokens is free and does not consume normal inference quota. The launcher nevertheless permits only one count per slot, records its actual response and never retries an uncertain count. If that published counting tariff changes or cannot be affirmed, pricing qualification fails and launch must stay blocked. The provider documentation describes the exact counting response and the complete input fields. The count includes the instructions, messages, strict output schema, model, reasoning configuration, tools and parallel-tool setting used for generation. Generation receives the same input-affecting fields. [Input counting API](https://developers.openai.com/api/reference/resources/responses/subresources/input_tokens/methods/count) · [Affirmative counting tariff](https://help.openai.com/en/articles/4936856-understanding-and-counting-tokens)

The separate private owner authorization has this schema:

~~~json
{
  "schema_version": 1,
  "authorized_by": "hnt119",
  "manifest_sha256": "<exact manifest hash>",
  "project_id": "proj_<owner project identity>",
  "accept_model_alias_limitation": true,
  "launcher_sha256": "<SHA-256 of scripts/run_feedback_pilot.py>",
  "maximum_usd": "<separately approved decimal allocation at most 5>",
  "issued_utc": "<actual UTC authorization time>",
  "expires_utc": "<UTC authorization expiry>",
  "qualification_sha256": "<aggregate offline qualification file digest>",
  "reference_sha256": "<independent reference acceptance file digest>",
  "price_sha256": "<dated pricing receipt file digest>"
}
~~~

Keep these receipts unchanged once a campaign starts. A restart checks their identities and the originally authorized allocation. The API key is read only from the named environment variable. Keys are absent from receipts, model inputs and printed summaries. Project identity is recorded privately. The endpoint origin is fixed to api.openai.com, TLS verification stays enabled, redirects are unsupported, and HTTP status plus the provider request ID are retained when available.

## Exact future manual command

After separate authorization, replace the private paths, project identity, exact manifest hash and allocation below with their approved values. The command prints aggregate status only. Its current documented allocation remains a proposal until the owner approves it.

~~~sh
python3 scripts/run_feedback_pilot.py \
  --live \
  --manifest-sha256 93186fdc782e5287def6adab98546659e8b2fdbd857cda42d38b1d6e2c7f1de8 \
  --bundle /absolute/private/feedback-packet \
  --out /absolute/private/new-feedback-campaign \
  --authorization /absolute/private/owner-authorization.json \
  --qualification /absolute/private/offline-qualification.json \
  --references /absolute/private/reference-acceptance.json \
  --prices /absolute/private/dated-price-receipt.json \
  --authorize-usd 5 \
  --project-id proj_OWNER_PROJECT \
  --key-env OPENAI_API_KEY \
  --cancel-file /absolute/private/stop-feedback-campaign
~~~

Omitting the live opt-in refuses to initialize the real transport. An expired receipt, changed manifest, changed prompt or gateway, unknown price, excessive count, insufficient budget, altered request order or missing independent reference acceptance stops admission. The public manifest continues to record zero authorization; separate authorization is campaign-specific.

## Persistent limits and failure records

Every request reserves its exact provider-counted input at the conservative reservation price and the full 512-token output ceiling before any generation send. At most 10,000 input tokens and 120 generation reservations are permitted. The existing ledger refuses duplicate reservation IDs. Confirmed usage must match the counted input exactly, remain within the output ceiling and use only supported standard cache accounting. The conservative full-envelope campaign exposure is $0.33072 under the frozen rates. This ceiling is independent of the larger proposed authorization cap.

The total deadline is at most 3,600 seconds from first campaign creation, shortened by the authorization and pricing expiries. Each access, counting or generation call has a wall deadline no longer than 30 seconds. A child transport process can be terminated on deadline, cancellation or keyboard interruption. The provider may have processed a generation before that interruption; its reservation remains unresolved. There are no automatic retries. A restart preserves the original deadline and cannot turn a missing reply into a new dispatch.

The private campaign file binds all 120 slots in exact counterbalanced order. Each slot can contain a count intent and result, generation intent, bounded raw response, transport metadata and final decision record. Count and request identity precede the next action. Successful responses settle confirmed usage before schema validation, so malformed or incomplete answers can be recorded as failures with known cost. Missing or unsupported usage, absent or nondefault response service tier, hosted-tool charges, positive or unmapped cache writes, unknown price identity and input-count mismatch keep the reservation held. The documented zero cache-write detail counters are accepted. A persistent identity registry binds each provider response ID and generation request header ID to exactly one slot and raw-response hash before settlement. Duplicated or reassigned provider identities retain the affected reservation. A complete saved response can be reconciled after an interruption, including a crash after ledger settlement but before final-record persistence.

The deterministic records.json projection retains every assigned slot. A reserved call without a reliable result is unknown. An undispatched slot remains not_run. Existing final files and numbered snapshot files are immutable. The summary never calls an unresolved reservation a settled charge. Provider invoice reconciliation remains separate from the list-price ledger.

To request cancellation, create the chosen stop file or interrupt the process. Preserve all files afterward. Review the private records and use the separate independent scoring utility. Do not edit the campaign, delete its ledger or rerun an uncertain slot to obtain a preferred answer.
