# Source-specific bounded provider gateway

`Gateway.call(model, assignment, turn, prompt) -> str` is the single generation boundary. Direct, adapted and native arms serialize their tool/action envelope into the prompt and all receive the same free-text Responses output. No strict choice schema, repair menu, provider-hosted tools or function-calling service is used. Only `gpt-6-luna` and `gpt-6.2-sol`, standard global/default service, low reasoning, nonstreamed nonstored Responses are permitted.

The module makes no requests on import or initialization. Offline tests use mocks only. The live constructor must only be used after owner authorization and separately verified access/price metadata. Current HTTP 401 access evidence cannot satisfy the live gate.

## Integration

```python
from provider import Gateway, make_live_gateway
import matched_v2.transport as frozen

# `qualification` must be the checked receipt shape below, not fictional access.
# This explicit constructor reads the key only after metadata validates.
gateway = make_live_gateway(private_new_directory,
    frozen=frozen,
    frozen_sha256='387b805acf508b57318900200417c91694791305dd3170b76b84fd449dd7d8d0',
    qualification=qualification,
    key_env='OPENAI_API_KEY')

# Run only after the external campaign gates are clear.
answer = gateway.call(model, assignment_id, turn, serialized_prompt)
records = gateway.records()  # PRIVATE: includes raw research prompts/responses
public_diagnostics = gateway.public_records()  # allowlisted status/usage/hashes only
totals = gateway.totals()
gateway.close()
```

For offline injection use `Gateway(..., transport=mock_transport, mode='offline_mock')` instead. The mock callable accepts `(operation, body, timeout, cancelled)` and returns the established transport dict with exactly `status`, `request_id`, base64 `raw`, `fault`, and `latency_seconds`. Operations are `count` and `generate`. Offline evidence is explicitly labelled and reports zero actual paid spend; live actual paid USD remains unknown. Settled values are validated tariff/list-cost amounts, not claimed invoice amounts.

`assignment_id` must be unique per project/model/method allocation and contain only letters, digits, underscore, period, colon or hyphen. Turns are sequential 1–6. The `(model, assignment_id, turn)` slot is durable and cannot be called again, including after completion. A new directory is a new ledger, so the campaign scheduler must always reopen the same canonical private directory and must not create parallel ledgers for the same authorization. Existing historical receipts/databases are never opened or edited.

## Verified metadata receipt

Required shape (replace all dates/metadata with actual qualified read-only evidence):

```python
{
  'project_id': 'proj_actual',
  'standard_global': True,
  'unknown_premiums': [],
  'verified_utc': '<actual UTC ISO timestamp>',
  'valid_until_utc': '<actual UTC ISO expiry>',
  'evidence_kind': 'live_read_only',
  'models': {
    'gpt-6-luna': {
      'available': True,
      'access_http_status': 200,
      'metadata': {'id': 'gpt-6-luna', ...actual model metadata...},
      'prices': {
        'ordinary_input_nanousd_per_token': 100,
        'cached_input_nanousd_per_token': 10,
        'short_cache_write_nanousd_per_token': 125,
        'long_cache_write_nanousd_per_token': 250,
        'output_nanousd_per_token': 500,
        'input_count_nanousd_per_request': 0
      }
    },
    'gpt-6.2-sol': {  # same keys, actual Sol metadata and these prices:
      ...
      'prices': {
        'ordinary_input_nanousd_per_token': 2000,
        'cached_input_nanousd_per_token': 100,
        'short_cache_write_nanousd_per_token': 2500,
        'long_cache_write_nanousd_per_token': 5000,
        'output_nanousd_per_token': 10000,
        'input_count_nanousd_per_request': 0
      }
    }
  }
}
```

The GET model-metadata HTTP 200 requirement remains mandatory for both models; a successful count does not replace it. The constructor and every call check availability, exact tariffs, UTC validity and source digest. The entire receipt digest, frozen transport digest, mode and fixed budgets bind the persistent campaign header. This validates the receipt's structure and freshness; the owner/coordinator must independently verify its contents from the official source. Aliases do not establish fixed model weights; retain the metadata and provider response identity without claiming a fixed weight revision.

## Budget and persistence

- At most 6,656 provider-counted input tokens and 2,304 output tokens per generation, including reasoning in output usage; at most six model calls per assignment.
- Reserve maximum input at the most expensive known input bucket (12-hour cache writes), plus maximum output, **before counting or generation**. Once counted, lower reservation to counted input times the worst input rate plus maximum output.
- Additional aggregate settled-plus-held exposure cannot exceed **$18.450432**. Prior exposure is **$1.094425625**. Both additionally obey the $20 total cap. No prior exposure is treated as zero or reset.
- SQLite uses `BEGIN IMMEDIATE` for admission and `synchronous=FULL`; full generation-dispatch intent commits before invoking the transport. Calls, raw request, count receipt, raw response, IDs, statuses, generation latency, usage and settlement are retained in the private database.
- Confirmed pre-generation failures after the free count are `state='unsent'`, `settled_nanousd=0`, with zero current hold. A valid positive count above 6,656 is `failure_kind='resource_cap'`; HTTP/schema/identity errors during counting are `provider_protocol_error`. These are distinct from missing or uncertain generation usage. The slot is still attempted and cannot be retried. The runner should treat the former as a method resource ceiling and the latter as a provider protocol stop.
- An interrupted `count_intent` is conservatively `manual_review` on reopening with its hold intact. Caught interruptions before dispatch likewise retain a hold. A missing/failed/uncertain **post-dispatch** operation retains its reservation and blocks every future admission. There are no automatic retries or uncertain replays, including after process restart. A duplicate generation request/response identity also blocks rather than silently reattributing usage.
- Validated usage is priced independently before answer validity is checked. Thus an incomplete/refused/malformed answer can have known settled usage. Missing/unvalidated usage retains a hold, never a zero cost. Reported raw usage/model/response identity remain recorded even when attribution or schema validation fails.
- Input cache buckets are disjoint. Ordinary input is the remainder; short and long writes are priced separately. Output, including reasoning, is billed exactly once using frozen `usage_price`/`priced_response`.

A generation callback timeout or hard process crash cannot be assumed unbilled. The durable pending row survives and blocks further dispatch. No recovery path sends another request.

`GatewayStop` exposes `.code`, `.state`, `.failure_kind` and `.record` to the private runner. The `.record` and `records()` results contain raw private diagnostics and must not be published directly. `public_records()` uses a fixed allowlist that excludes prompts, raw payloads, answers, transport objects, access metadata and exception text. Count diagnostics include status, request identity and exact `count_raw_sha256`; `last_response_sha256` identifies the most recent actual count/generation response. `raw_response_sha256` is specifically the generation response hash and is present as `None` when no generation response exists. `reserved_nanousd` is the historical admitted reservation, not a claim of current held cost; use totals' held figure or the settlement state. Confirmed unsent cost zero follows from no dispatched generation and the free-count tariff, not from missing usage.

## Source and transport

Qualified source: `matched_v2/transport.py`, SHA-256 `387b805acf508b57318900200417c91694791305dd3170b76b84fd449dd7d8d0`. The gateway reuses its immutable usage validation/pricing and `previous.invoke`; it deliberately replaces its enum-schema request/answer policy with free-text processing. No frozen file or historical ledger is modified.

The live factory reuses frozen `LiveTransport`, established `ModelTransport`, and `run_feedback_pilot`'s bounded spawned HTTP worker. That worker uses a fixed `api.openai.com` HTTPS origin, explicitly checks a populated CA store plus `CERT_REQUIRED` and hostname verification, falls back to `/etc/ssl/cert.pem` only when no configured trust location exists, and follows no redirects. It has fixed routes, project binding, bounded response bytes/time, and no retry loop. Retain the complete qualified checkout because imported frozen helpers are part of this source dependency.

## Offline qualification

```sh
cd studies/financial_source_workflows
ENGINEERING_FROZEN_ROOT="$(git rev-parse --show-toplevel)" python3 -m unittest provider.test_gateway methods.test_adapters -v
```

The gateway tests import the real frozen pricing/response helpers and inject only mocked HTTP-shaped responses. They verify durable first dispatch, exact cache/ordinary/output/reasoning arithmetic, incomplete versus unknown usage, restart/no replay, six-call limit, aggregate caps, count ceiling, duplicate IDs, and invalid/expired/401 metadata gates. No generated candidate, live model request or API access request is executed by this test suite.
