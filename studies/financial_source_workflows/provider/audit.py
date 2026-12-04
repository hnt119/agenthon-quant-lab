"""Independent read-only billing audit. No transport or gateway import; stdlib only."""
from __future__ import annotations
import argparse
import base64
from collections import Counter
import hashlib
import json
from pathlib import Path
import sqlite3

# Independently transcribed frozen nanodollar/token tariffs, not imported logic.
TARIFFS = {'gpt-6-luna': (100, 10, 125, 250, 500),
           'gpt-6.2-sol': (2000, 100, 2500, 5000, 10000)}
PRIOR = 1_094_425_625
NEW_CAP = 18_450_432_000
TOTAL_CAP = 20_000_000_000
INPUT_CAP, OUTPUT_CAP = 6656, 2304


def _unique(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError('duplicate_key')
        out[key] = value
    return out


def _json(raw):
    return json.loads(raw, object_pairs_hook=_unique)


def _check(ok):
    if not ok:
        raise ValueError('invalid_usage')


def recompute_usage(raw: bytes, model: str, counted: int | None):
    """Price original provider usage without trusting normalized gateway fields."""
    _check(0 < len(raw) <= 131072 and model in TARIFFS)
    body = _json(raw)
    _check(isinstance(body, dict) and body.get('model') == model)
    u = body['usage']
    _check(isinstance(u, dict) and set(u) == {'input_tokens', 'output_tokens', 'total_tokens',
                                           'input_tokens_details', 'output_tokens_details'})
    detail, output = u['input_tokens_details'], u['output_tokens_details']
    _check(isinstance(detail, dict) and 'cached_tokens' in detail and
           set(detail) <= {'cached_tokens', 'cache_write_tokens', 'cache_write_tokens_details'})
    _check(isinstance(output, dict) and set(output) <= {'reasoning_tokens'})
    writes = detail.get('cache_write_tokens_details', {})
    _check(isinstance(writes, dict) and set(writes) <= {'ttl_30m_tokens', 'ttl_12h_tokens'})
    i, o, total = u['input_tokens'], u['output_tokens'], u['total_tokens']
    cached, written = detail['cached_tokens'], detail.get('cache_write_tokens', 0)
    short, long = writes.get('ttl_30m_tokens', 0), writes.get('ttl_12h_tokens', 0)
    reasoning = output.get('reasoning_tokens', 0)
    _check(all(type(x) is int and x >= 0 for x in (i, o, total, cached, written, short, long, reasoning)))
    _check(0 < i <= INPUT_CAP and o <= OUTPUT_CAP and total == i+o and reasoning <= o
           and short+long == written and cached+written <= i and (counted is None or counted == i))
    normalized = dict(input_tokens=i, ordinary_input_tokens=i-cached-written,
        cached_input_tokens=cached, short_cache_write_tokens=short, long_cache_write_tokens=long,
        output_tokens=o, reasoning_tokens=reasoning, total_tokens=total)
    rates = TARIFFS[model]
    amount = ((i-cached-written)*rates[0]+cached*rates[1]+short*rates[2]
              +long*rates[3]+o*rates[4])
    return normalized, amount


def audit_gateway(database_path, expected_campaign=None):
    """Read a saved ledger using mode=ro and return a public numeric receipt.

    `expected_campaign` optionally supplies normalized campaign totals to compare.
    No prompt, raw response, assignment name, provider ID or exception text is
    returned. Private rows are not modified, even if an audit discrepancy exists.
    """
    path = Path(database_path).resolve(strict=True)
    if not path.is_file():
        raise ValueError('database_file_required')
    uri = path.as_uri()+'?mode=ro'
    db = sqlite3.connect(uri, uri=True)
    issues, public = [], []
    def issue(code, slot=None):
        issues.append(dict(code=code, **({'slot_sha256': slot} if slot else {})))
    try:
        db.execute('PRAGMA query_only=ON')
        db.execute('BEGIN')  # coherent read snapshot across header/call rows
        identity = _json(db.execute('SELECT identity FROM header WHERE singleton=1').fetchone()[0])
        versions = {
            'engineering-free-text-gateway/v2': (1_094_425_625, 18_450_432_000),
            'engineering-single-action-amendment/v1': (1_095_540_775, 18_449_316_850),
            'engineering-final-action-schema/v1': (1_141_977_900, 18_402_879_725),
        }
        version = identity.get('schema', 'engineering-free-text-gateway/v2')
        if version not in versions:
            issue('unknown_ledger_version')
        carried_prior, remaining_cap = versions.get(version, (PRIOR, NEW_CAP))
        if identity.get('prior_nanousd') != carried_prior:
            issue('header_previous_exposure')
        if identity.get('new_cap_nanousd') != remaining_cap or identity.get('total_cap_nanousd') != TOTAL_CAP:
            issue('header_cap')
        keys = ('ordinary_input_nanousd_per_token', 'cached_input_nanousd_per_token',
                'short_cache_write_nanousd_per_token', 'long_cache_write_nanousd_per_token',
                'output_nanousd_per_token')
        for model, rates in TARIFFS.items():
            config = identity.get('configs', {}).get(model, {})
            prices = config.get('prices', {})
            if any(prices.get(k) != v for k, v in zip(keys, rates)) or prices.get('input_count_nanousd_per_request') != 0:
                issue('header_tariff')
            if config.get('max_input_tokens') != INPUT_CAP or config.get('max_output_tokens') != OUTPUT_CAP:
                issue('header_token_limits')
        rows = db.execute('SELECT model,assignment,turn,state,reserved,settled,counted,record FROM calls ORDER BY rowid').fetchall()
        settled_sum = held_sum = dispatched = observed = unsent = 0
        states, assignment_counts = Counter(), Counter()
        for model, assignment, turn, state, reserved, settled, counted, blob in rows:
            slot = hashlib.sha256(json.dumps([model, assignment, turn], separators=(',', ':')).encode()).hexdigest()
            r = _json(blob)
            for name, actual in (('model', model), ('assignment', assignment), ('turn', turn), ('state', state),
                                 ('reserved_nanousd', reserved), ('settled_nanousd', settled), ('counted_input', counted)):
                if r.get(name) != actual:
                    issue('normalized_row_'+name, slot)
            states[state] += 1
            assignment_counts[(model, assignment)] += 1
            if model not in TARIFFS or type(reserved) is not int or reserved < 0 or (settled is not None and (type(settled) is not int or not 0 <= settled <= reserved)):
                issue('accounting_bounds', slot)
                continue
            if type(turn) is not int or not 1 <= turn <= 6:
                issue('turn_ceiling', slot)
            generation = r.get('generation_dispatched') is True
            dispatched += int(generation)
            held = reserved if settled is None else 0
            held_sum += held
            settled_sum += settled or 0
            rates = TARIFFS[model]
            maximum = INPUT_CAP*max(rates[:4])+OUTPUT_CAP*rates[4]
            if reserved > maximum:
                issue('reservation_ceiling', slot)
            if type(counted) is int and 0 < counted <= INPUT_CAP:
                if reserved != counted*max(rates[:4])+OUTPUT_CAP*rates[4]:
                    issue('counted_reservation', slot)
            count_transport = r.get('count_transport')
            if isinstance(count_transport, dict) and count_transport.get('raw') is not None:
                try:
                    count_raw = base64.b64decode(count_transport['raw'], validate=True)
                    if hashlib.sha256(count_raw).hexdigest() != r.get('count_raw_sha256'):
                        issue('raw_count_hash', slot)
                    if count_transport.get('status') == 200 and count_transport.get('fault') is None:
                        count_body = _json(count_raw)
                        if not isinstance(count_body, dict) or count_body.get('object') != 'response.input_tokens' or count_body.get('input_tokens') != counted:
                            issue('raw_count_vs_normalized_count', slot)
                except (ValueError, TypeError, KeyError, UnicodeError):
                    issue('raw_count_unreadable', slot)
            recomputed = normalized = None
            raw = None
            encoded = r.get('raw_response_base64')
            if encoded is not None:
                try:
                    raw = base64.b64decode(encoded, validate=True)
                    if hashlib.sha256(raw).hexdigest() != r.get('raw_response_sha256'):
                        issue('raw_response_hash', slot)
                    normalized, recomputed = recompute_usage(raw, model, counted)
                    observed += 1
                except (ValueError, TypeError, KeyError, UnicodeError):
                    if settled is not None and state != 'unsent':
                        issue('settled_usage_unverifiable', slot)
            if state == 'unsent':
                unsent += 1
                if generation or settled != 0 or held != 0 or raw is not None:
                    issue('unsent_accounting', slot)
            elif settled is not None:
                if not generation or recomputed is None:
                    issue('settled_without_original_usage', slot)
                elif settled != recomputed:
                    issue('raw_vs_settled_cost', slot)
                if normalized != r.get('usage'):
                    issue('raw_vs_normalized_usage', slot)
            elif state not in ('unknown', 'manual_review', 'count_intent', 'dispatch_intent', 'dispatched'):
                issue('unsettled_state', slot)
            if generation and (counted is None or not 0 < counted <= INPUT_CAP):
                issue('dispatched_without_bounded_count', slot)
            public.append(dict(slot_sha256=slot, model=model, turn=turn, state=state,
                generation_dispatched=generation, usage_recomputed=normalized is not None,
                recomputed_nanousd=recomputed, settled_nanousd=settled, held_nanousd=held,
                reserved_nanousd=reserved, raw_response_sha256=r.get('raw_response_sha256'),
                count_raw_sha256=r.get('count_raw_sha256')))
        if any(n > 6 for n in assignment_counts.values()):
            issue('assignment_call_ceiling')
        totals = dict(calls_reserved=len(rows), generation_dispatched=dispatched,
            raw_usage_recomputed=observed, unsent=unsent, settled_nanousd=settled_sum,
            held_nanousd=held_sum, new_exposure_nanousd=settled_sum+held_sum,
            prior_nanousd=carried_prior, total_exposure_nanousd=carried_prior+settled_sum+held_sum)
        if totals['new_exposure_nanousd'] > remaining_cap or totals['total_exposure_nanousd'] > TOTAL_CAP:
            issue('aggregate_cap')
        if expected_campaign is not None:
            for key, value in expected_campaign.items():
                if key in totals and totals[key] != value:
                    issue('campaign_total_'+key)
        return dict(schema='independent-provider-billing-audit/v1', read_only=True,
            passed=not issues, mode=identity.get('mode'), totals=totals,
            states=dict(sorted(states.items())), rows=public, discrepancies=issues,
            prices_unit='nanodollars per token', cost_unit='nanodollars',
            actual_paid_usd=None if identity.get('mode') == 'live' else 0)
    finally:
        db.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('database')
    parser.add_argument('--expected-campaign', help='JSON file with normalized totals')
    args = parser.parse_args()
    expected = json.loads(Path(args.expected_campaign).read_text()) if args.expected_campaign else None
    result = audit_gateway(args.database, expected)
    print(json.dumps(result, sort_keys=True, indent=2))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
