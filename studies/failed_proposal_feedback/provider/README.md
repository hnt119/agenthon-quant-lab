# Failed-proposal feedback provider boundary

This is a fresh fixed provider class, staged for `studies/failed_proposal_feedback/provider/`. It never opens or changes an old campaign ledger for writing. Importing it makes no request. No live request was made while building or testing it.

## Exact API

```python
from provider import Gateway, make_live_gateway, check_access, slot_id

# Only the authorized lead calls this optional helper. It sends two bounded
# model-metadata GETs, with no vault, reservation, count or generation.
q = check_access(frozen=frozen_transport_module,
                 project_id=original_project_id,
                 tariff_path=published_tariff_path,
                 key_env='OPENAI_API_KEY')

# Explicit live constructor. It does not send metadata/count/generation requests.
g = make_live_gateway(new_private_vault / 'gateway',
    frozen=frozen_transport_module,
    contract=qualified_typed_action_contract_module,
    qualification=q,
    registration_sha256=registration_digest,
    key_env='OPENAI_API_KEY')

initial_id = slot_id('scored', 'p01', 'gpt-6-luna', 'initial')
raw_text = g.call('gpt-6-luna', initial_id, 1, initial_prompt)

# The runner independently applies/grades the initial proposal. Only if the
# registered eligibility rule passes may it attest the saved evidence hashes.
g.authorize_revisions('gpt-6-luna', 'scored', 'p01',
    evidence_sha256=eligibility_artifact_digest,
    initial_source_sha256=initial_proposal_source_digest)

# Each branch gets exactly one independent slot. The runner must reset both
# branches to the same eligible initial source; the provider never executes code.
for phase in ('masked', 'feedback'):
    assignment = slot_id('scored', 'p01', 'gpt-6-luna', phase)
    raw_branch_text = g.call('gpt-6-luna', assignment, 1, branch_prompts[phase])

# After the complete registered schedule (not merely the example above):
g.finalize('complete')
g.close()
```

On a stopped run use `g.finalize('stopped')`, then `g.close()`. Holds remain held. Calling `close()` on an open campaign also marks it stopped. Complete closure requires every initial slot and every authorized revision pair. A scored `invalid_response` with independently known settled usage remains an unevaluable outcome and may coexist with complete campaign closure; development slots must have provider-complete responses. The runner separately enforces economic/source eligibility and development evaluability. A new Gateway instance refuses any existing database, including a successfully closed one. There is no continuation or retry API. Inspect old ledgers through the read-only auditor only.

For offline injection:

```python
g = Gateway(temporary_new_directory,
    frozen=frozen_transport_module,
    contract=qualified_typed_action_contract_module,
    transport=mock_transport,
    qualification=offline_qualification,
    registration_sha256='a' * 64,
    mode='offline_mock', clock=fixed_utc_clock)
```

The mock callable implements the existing frozen `(operation, body, timeout, cancelled)` API and returns exactly `status`, `request_id`, base64 `raw`, `fault`, `latency_seconds`. `check_access(..., transport=mock_transport)` produces explicitly labelled offline evidence. It cannot qualify a live run. `provider/test_gateway.py` includes reusable fake responses and an offline qualification example. This class requires the same dated metadata/price fields returned by `check_access`.

## Fixed identities and operations

`slot_id(scope, case_id, model, phase)` is the first 20 SHA-256 characters of:

```text
failed-proposal-feedback-v1|scope|case_id|model|phase
```

Development IDs are `dev01`, `dev02`; scored IDs are `p01` through `p12`. The models are `gpt-6-luna` and `gpt-6.2-sol`; phases are `initial`, `masked`, `feedback`. These reconstruct exactly 84 possible slots. Every call uses turn `1`. Unknown IDs, a second attempt, or an unapproved revision fail before counting.

All slots use the exact immutable financial-source study `action_contract.response_format('direct')`. It admits typed keep/full replacements/exact-text patches against the four existing `finproj` source paths; no inspection/testing/tool actions, shell, hosted tool, preset financial repair menu or indexed answer selector exists at this boundary. The schema is syntax only. The runner retains and interprets the original returned text; the provider does not execute financial code or decide economic eligibility.

The runner's eligibility attestation is immutable and bound to the actual completed initial provider response hash plus its supplied evidence and initial-source hashes. The gateway proves that a completed initial response exists and that authorization was recorded, not that the financial eligibility assessment is scientifically correct. That assessment and branch reset belong to the independent runner/grader.

## Named limits and cumulative accounting

- Four-hour wall-clock and monotonic deadline, additionally bounded by metadata and published-price expiry.
- At most 84 free count operations and 84 generations, at most 42 slots per model, one generation per deterministic slot.
- Per request: at most 6,656 provider-counted input tokens and 2,304 output tokens, including reasoning. Standard/default service, low reasoning, no hosted tools.
- Prior exposure: **$1.717042900**, including the earlier **$0.020669950** historical hold. The historical hold is already inside prior exposure and is not added a second time.
- Remaining cumulative headroom: **$18.282957100**, with a **$20** cumulative cap.
- The tighter worst-case reservation implied by all 84 possible calls is **$2.483712000**. Both this study resource bound and the cumulative budget are enforced.

Reservations price input at the largest known input bucket, including long cache writes, plus the maximum output. Durable count intent precedes counting; generation intent commits before the first generation operation. Free count failures confirmed before generation settle at zero and release current holds, while consuming their no-repeat slot. A positive count above the ceiling is a resource stop. Unknown post-dispatch usage retains a hold and blocks all subsequent admissions. Raw responses, hashes, request/response identities, statuses, count diagnostics, usage buckets and settled amounts are retained privately. There are no automatic retries, no uncertain replays and no overwritten ledgers.

The published tariff and typed-contract source hashes are fixed in `policy.py`; the dated tariff is verified December 3, 2026 and expires December 9. Metadata checks are project-bound, fixed-origin HTTPS with verified CA/hostname, no redirects and no retries through the original immutable transport. The lead must separately verify the original project identity and independently retained checksum of the closed V3 private database before allowing live initialization.

## Independent audits

`provider.audit.audit_gateway(database_path, expected_campaign=None)` opens SQLite `mode=ro`, takes a read snapshot and independently recomputes original raw provider usage against separately transcribed frozen tariffs. It compares raw and normalized usage/cost, count/response hashes, holds, carried exposure, resource limits, slots and initial-eligibility bindings. It returns scope/model/phase known-token and cost totals without raw payloads or provider/account identities. The deterministic study-slot hashes in per-slot rows are public registry references, not provider IDs.

`audit_prior_v3(database_path, expected_database_sha256=..., public_billing=..., public_closure=...)` independently reconciles all 235 original V3 usage records against the pinned public receipts. Supply an independently retained private checksum; do not derive it from an untrusted database at audit time. It verifies $0.575065000 V3 settled, zero V3 holds, and $1.717042900 cumulative exposure without changing the old database. The lead checks original project identity separately. The successful read-only predecessor reconciliation is saved as `prior-v3-readonly.json`.

`records()` and exceptions' `.record` are private evidence with raw data; do not publish them. `public_records()` is an allowlisted diagnostic projection. Audit figures are tariff/list costs, not verified invoice payments. Undated model aliases do not establish fixed model weights.

## Offline checks

```sh
AQ_FROZEN_REPO="$PWD" PYTHONDONTWRITEBYTECODE=1 \
  python3.12 -m unittest studies.failed_proposal_feedback.provider.test_gateway studies.failed_proposal_feedback.provider.test_audit -v
```

Fifteen distinct offline tests passed: exact slot/cap arithmetic, typed schema, durable first dispatch, known pricing, raw/normalized tamper detection, predecessor accounting, eligible independent revisions, no-repeat/no-resume, unsent/unknown distinctions, complete schedule closure, deadline, read-only database bytes and mocked metadata success/failure without vault creation. No generated code, live metadata or generation was executed by those tests. The real predecessor audit was read-only and made no network call.
