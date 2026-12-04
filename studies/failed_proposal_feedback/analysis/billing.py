"""Post-close public billing projection; frozen provider auditor remains unchanged.

Run from the repository root after integration:
  python3.12 -B -m studies.failed_proposal_feedback.analysis.billing VAULT --out NEW_FILE
Optional --expected-closure PUBLIC_CLOSURE requires an exact receipt match.
"""

from __future__ import annotations

import argparse
import base64
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sqlite3

from studies.failed_proposal_feedback.provider import audit as frozen

TOTAL_FIELDS = (
    'calls_reserved',
    'generation_dispatched',
    'raw_usage_recomputed',
    'unsent',
    'settled_nanousd',
    'held_nanousd',
    'new_exposure_nanousd',
    'prior_nanousd',
    'total_exposure_nanousd',
    'prior_historical_hold_nanousd',
    'cumulative_known_hold_nanousd',
)
TOKEN_FIELDS = (
    'input_tokens',
    'ordinary_input_tokens',
    'cached_input_tokens',
    'short_cache_write_tokens',
    'long_cache_write_tokens',
    'output_tokens',
    'reasoning_tokens',
    'total_tokens',
)
GROUP_FIELDS = (
    'reserved_calls',
    'generation_dispatched',
    'usage_recomputed_calls',
    'settled_nanousd',
    'held_nanousd',
)


def read(path):
    return json.loads(Path(path).read_bytes())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def require(ok, code):
    if not ok:
        raise ValueError('post_close_billing/' + code)


def build(vault, *, expected_closure=None):
    """Return sanitized JSON-safe audit with independently validated count recovery."""
    vault = Path(vault).expanduser().resolve(strict=True)
    path = vault / 'gateway/gateway.sqlite3'
    closure_path = vault / 'closure.json'
    before = sha(path)
    closure_bytes = closure_path.read_bytes()
    closure = json.loads(closure_bytes)
    require(
        closure.get('status') == 'complete' and closure.get('terminal_initials') == 28,
        'expected_complete_closure',
    )
    if expected_closure is not None:
        wanted = (
            read(expected_closure)
            if isinstance(expected_closure, (str, Path))
            else expected_closure
        )
        require(closure == wanted, 'expected_closure_changed')

    study = Path(frozen.__file__).resolve().parents[1]
    repo = study.parents[1]
    registration = study / 'registration.json'
    reg = read(registration)
    require(closure['registration'] == sha(registration), 'closure_registration')
    relative = Path(frozen.__file__).resolve().relative_to(repo).as_posix()
    source_sha = sha(frozen.__file__)
    require(reg['files'].get(relative) == source_sha, 'registered_auditor_changed')

    result = frozen.audit_gateway(path, closure['ledger'])
    require(
        result.get('passed') is True and not result.get('discrepancies'),
        'frozen_audit_failed',
    )
    require(result.get('lifecycle') == 'complete', 'ledger_not_complete')
    with sqlite3.connect(path.as_uri() + '?mode=ro', uri=True) as db:
        db.execute('PRAGMA query_only=ON')
        db.execute('BEGIN')
        header = json.loads(
            db.execute('SELECT identity FROM header WHERE singleton=1').fetchone()[0]
        )
        rows = db.execute(
            'SELECT model,assignment,turn,state,reserved,settled,counted,record '
            'FROM calls ORDER BY rowid'
        ).fetchall()
    require(header['registration_sha256'] == closure['registration'], 'ledger_registration')

    raw_count = 0
    raw_settled = 0
    for model, assignment, turn, state, reserved, settled, counted, blob in rows:
        record = json.loads(blob)
        if record.get('raw_response_base64') is not None:
            raw = base64.b64decode(record['raw_response_base64'], validate=True)
            normalized, amount = frozen.recompute_usage(raw, model, counted)
            require(
                hashlib.sha256(raw).hexdigest() == record['raw_response_sha256'],
                'raw_response_hash',
            )
            require(
                normalized == record.get('usage') and record.get('usage_known') is True,
                'raw_normalized_usage',
            )
            require(
                amount == settled == record.get('settled_nanousd'),
                'raw_normalized_cost',
            )
            raw_count += 1
            raw_settled += amount
        else:
            require(
                record.get('generation_dispatched') is False
                and state == 'unsent'
                and settled == 0,
                'unresolved_usage',
            )

    # Frozen line 224 shadows its integer observed counter only on complete runs.
    # Do not stringify, serialize, or otherwise export this private row map.
    original = result['totals']['raw_usage_recomputed']
    if isinstance(original, dict):
        exact_map = {(r[0], r[1]): r for r in rows}
        require(original == exact_map, 'unexpected_counter_map')
        require(result['lifecycle'] == 'complete', 'counter_fix_scope')
        fixed = True
    else:
        require(type(original) is int and original == raw_count, 'raw_usage_counter')
        fixed = False

    public_rows = result['rows']
    groups = result['by_scope_model_phase']
    require(
        raw_count == sum(r.get('usage_recomputed') is True for r in public_rows),
        'row_raw_count',
    )
    require(
        raw_count == sum(g['usage_recomputed_calls'] for g in groups),
        'group_raw_count',
    )
    require(
        raw_settled
        == result['totals']['settled_nanousd']
        == closure['ledger']['settled_nanousd'],
        'raw_group_cost',
    )
    require(
        len(rows) == result['totals']['calls_reserved'] == closure['ledger']['calls_reserved'],
        'call_count',
    )
    require(sum(g['reserved_calls'] for g in groups) == len(rows), 'group_call_count')
    require(
        sum(g['settled_nanousd'] for g in groups) == raw_settled,
        'group_settlement',
    )

    totals = {
        k: result['totals'][k]
        for k in TOTAL_FIELDS
        if k != 'raw_usage_recomputed'
    }
    totals['raw_usage_recomputed'] = raw_count
    require(
        all(type(x) is int and x >= 0 for x in totals.values()),
        'public_numeric_totals',
    )
    for k, v in closure['ledger'].items():
        if k in totals:
            require(v == totals[k], 'closure_' + k)

    public_groups = []
    for g in groups:
        require(
            g['scope'] in ('development', 'scored')
            and g['model'] in ('gpt-6-luna', 'gpt-6.2-sol')
            and g['phase'] in ('initial', 'masked', 'feedback'),
            'public_group_identity',
        )
        p = {k: g[k] for k in ('scope', 'model', 'phase') + GROUP_FIELDS}
        p['known_token_sums'] = {k: g['known_token_sums'][k] for k in TOKEN_FIELDS}
        require(
            all(type(p[k]) is int and p[k] >= 0 for k in GROUP_FIELDS),
            'public_group_counts',
        )
        require(
            all(type(v) is int and v >= 0 for v in p['known_token_sums'].values()),
            'public_token_counts',
        )
        public_groups.append(p)

    allowed_states = {
        'complete',
        'invalid_response',
        'unsent',
        'unknown',
        'manual_review',
        'count_intent',
        'dispatch_intent',
        'dispatched',
    }
    require(set(result['states']) <= allowed_states, 'public_states')
    unchanged = sha(path) == before and closure_path.read_bytes() == closure_bytes
    require(unchanged, 'receipt_changed_during_read')

    return dict(
        schema='independent-failed-proposal-billing/v1',
        read_only=True,
        passed=True,
        mode=result['mode'],
        lifecycle=result['lifecycle'],
        totals=totals,
        states=deepcopy(result['states']),
        by_scope_model_phase=public_groups,
        discrepancies=[],
        prices_unit=result['prices_unit'],
        cost_unit=result['cost_unit'],
        actual_paid_usd=result['actual_paid_usd'],
        serialization_addendum=dict(
            field='totals.raw_usage_recomputed',
            registered_value_type=type(original).__name__,
            corrected_public_value=raw_count,
            cause='Frozen complete-run membership check shadows the temporary raw-usage counter.',
            source=relative + ':224,236',
            source_sha256=source_sha,
            count_recovery_applied=fixed,
            private_map_exported=False,
            scope='Public count serialization only; original source, receipts, usage and costs remain unchanged.',
        ),
        post_close_validation=dict(
            registration_sha256=closure['registration'],
            closure_sha256=hashlib.sha256(closure_bytes).hexdigest(),
            expected_closure_supplied=expected_closure is not None,
            receipt_bytes_unchanged=True,
            count_matches_original_raw_usage=True,
            count_matches_rows=True,
            count_matches_groups=True,
        ),
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('vault', type=Path)
    p.add_argument('--out', required=True, type=Path)
    p.add_argument('--expected-closure', type=Path)
    args = p.parse_args()
    require(not args.out.exists(), 'output_already_exists')
    result = build(args.vault, expected_closure=args.expected_closure)
    # Validate the full public value before opening a file, then write exclusively.
    text = json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + '\n'
    with args.out.open('x') as f:
        f.write(text)


if __name__ == '__main__':
    main()
