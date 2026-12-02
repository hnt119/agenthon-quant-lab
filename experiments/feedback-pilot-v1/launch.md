# Optional launch integration for the financial feedback pilot

The current task authorizes offline preparation and tests. A future real pilot requires a separate owner authorization for this exact manifest and the proposed **$0.33072** maximum allocation. The frozen manifest retains its original $5 outer limit. Creating a configuration file supplies no new spending permission. The earlier 72-case human-adjudicated study retains its original gate.

The launcher uses the private twenty-case packet and the immutable rendered request order. It dispatches at most 120 final revisions, one per assigned case, condition and repetition. Both branches begin from the same authored program. A count request and a model access lookup are operational calls with separately recorded outcomes. The launcher does not request model-generated provisional programs, agent tools, retrieval or executable code. The independent scorer runs afterward, with the references confined to trusted scoring.

## Offline checks and remaining gates

Run the public dummy transport tests without credentials:

~~~sh
python3 -m unittest discover -s tests -p test_feedback_pilot_launch.py -v
~~~

These tests use only the public development examples and mocked HTTP results. They check durable reservation before dispatch, byte-bounded responses, cancellation, deadlines, exact input counts, immutable slot identities, preserved uncertain requests and recovery after usage settlement. Their outcome provides no evidence of model repair effectiveness.

A future operator must supply the owner-held private packet, the aggregate offline qualification receipt, the independent Fraction reference acceptance receipt, a current dated pricing receipt, and a separate owner authorization bound to their exact hashes. The private packet and campaign output must be outside the repository. Private gate files use mode 0600 and campaign directories use 0700. The owner confirms stewardship of the packet and the separately authorized exact command. No additional reviewer is required by this launcher.

The model alias remains gpt-6-luna. No dated weights revision is exposed in the inspected model catalogue. The owner authorization explicitly accepts that limitation. Each campaign makes one project-scoped model metadata lookup, using its selected project key and OpenAI-Project identity. Metadata access establishes availability through that credential, while the first actual count and generation requests independently test their endpoint/schema support. The current implementation has only been exercised offline. The separate model-access receipt identifies the result for a particular project. Mock results alone establish neither project access nor provider billing.

The campaign evidence mode is selected from the actual transport factory. The CLI's real fixed-origin transport records live mode. An injected offline transport records scripted_mock mode, with zero actual model calls and zero actual spend. Its simulated generation counts, token usage and ledger charges remain available under explicit simulation fields. Mode is bound in the immutable campaign header and cannot be selected with a CLI flag or changed on restart. Mocked records cannot be promoted into live evidence by reusing their output folder.

## Dated price and authorization records

The [2 December 2026 tariff receipt](../../reports/feedback-pilot-preflight/pricing-2026-12-02.json) records the standard global list prices per million tokens: $0.10 for input, $0.01 for cached input, $0.125 for cache writes and $0.50 for output. Input-token counting is free. The campaign reserves $0.25 per million for every input token and $0.50 per million output tokens, including reasoning. At 120 requests with at most 10,000 inputs and 512 outputs each, this gives **$0.002756 per request and $0.33072 for the campaign**. The proposed cap equals that maximum. Confirm standard global billing for the chosen project and recheck rates before launch. The current price window ends on 9 December 2026 UTC. Regional or fast premiums, changed rates and unknown billing require a new qualification. [Official model prices](https://developers.openai.com/api/docs/models/gpt-6-luna) · [Counting tariff](https://help.openai.com/en/articles/4936856-understanding-and-counting-tokens)

For a separate project-access preflight, run the following in a terminal with OPENAI_API_KEY and OPENAI_PROJECT_ID already exported. Set QUANT_PILOT_PRIVATE to the steward's existing private packet directory. Use a fresh receipt path. This makes one read-only model metadata request. A matching HTTP 200 qualifies model discovery for that credential only. Counting, generation, schema compatibility and invoice settlement are separate checks.

~~~sh
python3 scripts/check_feedback_access.py --out "$QUANT_PILOT_PRIVATE/project-access.json"
~~~

**Authorization to request from the owner.** Run one financial-feedback-pilot-v1 campaign with manifest **93186fdc782e5287def6adab98546659e8b2fdbd857cda42d38b1d6e2c7f1de8**, using the designated standard global project and the gpt-6-luna alias. Permit at most 120 generations, 120 input counts and one campaign model lookup, with a total reservation ceiling of **US$0.33072**, a one-hour deadline and zero retries. End the campaign on unresolved generation usage and retain the reservation. Score the original paired assignments, including failures. The project, UTC validity window and acceptance of the undated alias must be specified by the owner.

The [unsigned request](authorization-request.json) binds the exact launcher, manifest, qualification, reference and price receipts. Its empty owner, project and time fields prevent dispatch. Only after explicit authorization, copy it into a new private file with mode 0600. Enter the approving owner, the confirmed project ID, acceptance of the alias and the authorized issue and expiry times in UTC. Set expiry within the tariff window. The hard deadline may shorten that window further. The exact cap in the command must equal the approved record.

Keep these receipts unchanged once a campaign starts. A restart checks their identities and the originally authorized allocation. The API key is read only from the named environment variable. Keys are absent from receipts, model inputs and printed summaries. Project identity is recorded privately. The endpoint origin is fixed to api.openai.com, TLS verification stays enabled, redirects are unsupported, and HTTP status plus the provider request ID are retained when available.

## Exact future manual command

After separate authorization, run from the qualified revision, with the project environment variables and QUANT_PILOT_PRIVATE set as above. Use a new campaign directory for the first invocation. The command prints aggregate status only.

~~~sh
python3 scripts/run_feedback_pilot.py \
  --live \
  --manifest-sha256 93186fdc782e5287def6adab98546659e8b2fdbd857cda42d38b1d6e2c7f1de8 \
  --bundle "$QUANT_PILOT_PRIVATE" \
  --out "$QUANT_PILOT_PRIVATE/campaign-01" \
  --authorization "$QUANT_PILOT_PRIVATE/owner-authorization.json" \
  --qualification reports/feedback-pilot-preflight/mock.json \
  --references reports/feedback-pilot-preflight/references.json \
  --prices reports/feedback-pilot-preflight/pricing-2026-12-02.json \
  --authorize-usd 0.33072 \
  --project-id "$OPENAI_PROJECT_ID" \
  --key-env OPENAI_API_KEY \
  --cancel-file "$QUANT_PILOT_PRIVATE/stop-feedback-campaign"
~~~

Omitting the live opt-in refuses to initialize the real transport. An expired receipt, changed manifest, changed prompt or gateway, unknown price, excessive count, insufficient budget, altered request order or missing independent reference acceptance stops admission. The public manifest continues to record zero authorization; separate authorization is campaign-specific.

## Persistent limits and failure records

Every request reserves its exact provider-counted input at the conservative reservation price and the full 512-token output ceiling before any generation send. At most 10,000 input tokens and 120 generation reservations are permitted. The existing ledger refuses duplicate reservation IDs. Confirmed usage must match the counted input exactly, remain within the output ceiling and use only supported standard cache accounting. The conservative full-envelope campaign exposure is $0.33072 under the frozen rates. The requested campaign allocation is exactly this amount.

The total deadline is at most 3,600 seconds from first campaign creation, shortened by the authorization and pricing expiries. Each access, counting or generation call has a wall deadline no longer than 30 seconds. A child transport process can be terminated on deadline, cancellation or keyboard interruption. The provider may have processed a generation before that interruption; its reservation remains unresolved. There are no automatic retries. A restart preserves the original deadline and cannot turn a missing reply into a new dispatch.

The private campaign file binds all 120 slots in exact counterbalanced order. Each slot can contain a count intent and result, generation intent, bounded raw response, transport metadata and final decision record. Count and request identity precede the next action. Successful responses settle confirmed usage before schema validation, so malformed or incomplete answers can be recorded as failures with known cost. Missing or unsupported usage, absent or nondefault response service tier, hosted-tool charges, positive or unmapped cache writes, unknown price identity and input-count mismatch keep the reservation held. The documented zero cache-write detail counters are accepted. A persistent identity registry binds each provider response ID and generation request header ID to exactly one slot and raw-response hash before settlement. Duplicated or reassigned provider identities retain the affected reservation. A complete saved response can be reconciled after an interruption, including a crash after ledger settlement but before final-record persistence.

The deterministic records.json projection retains every assigned slot. A reserved call without a reliable result is unknown. An undispatched slot remains not_run. Existing final files and numbered snapshot files are immutable. The summary never calls an unresolved reservation a settled charge. Provider invoice reconciliation remains separate from the list-price ledger.

To request cancellation, create the chosen stop file or interrupt the process. Preserve all files afterward. Review the private records and use the separate independent scoring utility. Do not edit the campaign, delete its ledger or rerun an uncertain slot to obtain a preferred answer.
