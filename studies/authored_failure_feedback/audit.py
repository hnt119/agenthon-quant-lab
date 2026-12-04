"""Independent read-only billing audit. No transport or gateway import; stdlib only."""
from __future__ import annotations
import argparse
import base64
from collections import Counter
import hashlib
import json
import math
from pathlib import Path

from .policy import SLOTS, PRIOR_HISTORICAL_HOLD_NANOUSD
import sqlite3

# Independently transcribed frozen nanodollar/token tariffs, not imported logic.
TARIFFS = {'gpt-6-luna': (100, 10, 125, 250, 500)}
PRIOR = 1_822_582_450
NEW_CAP = 18_177_417_550
RESOURCE_CAP = 214_016_000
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
        if identity.get('schema') != 'authored-failure-provider/v1':
            issue('unknown_ledger_version')
        carried_prior, remaining_cap = PRIOR, NEW_CAP
        lifecycle=db.execute('SELECT status FROM lifecycle WHERE id=1').fetchone()[0]
        if identity.get('resource_cap_nanousd')!=RESOURCE_CAP or identity.get('max_calls_per_assignment')!=1 or identity.get('max_generations')!=76 or identity.get('max_free_counts')!=76 or identity.get('max_generations_per_model')!=76:
            issue('header_resource_inventory')
        if identity.get('historical_hold_in_prior_nanousd')!=PRIOR_HISTORICAL_HOLD_NANOUSD:
            issue('header_prior_historical_hold')
        canonical=lambda x:json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()
        if identity.get('registered_slots_sha256')!=hashlib.sha256(canonical(sorted((m,a,*v) for (m,a),v in SLOTS.items()))).hexdigest():
            issue('header_registered_slots')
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
        grouped={}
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
            if (model,assignment) not in SLOTS:
                issue('unregistered_slot',slot)
            else:
                scope,case_id,phase=SLOTS[model,assignment]
            if type(turn) is not int or turn != 1:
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
            if (model,assignment) in SLOTS:
                scope,case_id,phase=SLOTS[model,assignment]
                key=(scope,model,phase)
                if key not in grouped:
                    grouped[key]=dict(scope=scope,model=model,phase=phase,reserved_calls=0,generation_dispatched=0,
                        usage_recomputed_calls=0,settled_nanousd=0,held_nanousd=0,
                        known_token_sums={k:0 for k in ('input_tokens','ordinary_input_tokens','cached_input_tokens',
                            'short_cache_write_tokens','long_cache_write_tokens','output_tokens','reasoning_tokens','total_tokens')})
                g=grouped[key]
                g['reserved_calls']+=1;g['generation_dispatched']+=int(generation)
                g['settled_nanousd']+=settled or 0;g['held_nanousd']+=held
                if normalized is not None:
                    g['usage_recomputed_calls']+=1
                    for k,v in normalized.items():g['known_token_sums'][k]+=v
            public.append(dict(slot_sha256=slot, model=model, turn=turn, state=state,
                generation_dispatched=generation, usage_recomputed=normalized is not None,
                recomputed_nanousd=recomputed, settled_nanousd=settled, held_nanousd=held,
                reserved_nanousd=reserved, raw_response_sha256=r.get('raw_response_sha256'),
                count_raw_sha256=r.get('count_raw_sha256')))
        if lifecycle=='complete':
            registered_rows={(row[0],row[1]):row for row in rows}
            for (model,assignment),(scope,case_id,phase) in SLOTS.items():
                row=registered_rows.get((model,assignment))
                allowed=('complete','invalid_response') if scope=='scored' else ('complete',)
                if row is None or row[3] not in allowed or row[5] is None:
                    issue('incomplete_registered_schedule')
        if any(n > 1 for n in assignment_counts.values()):
            issue('assignment_call_ceiling')
        if len(rows)>76 or any(sum(1 for r in rows if r[0]==m)>76 for m in TARIFFS):
            issue('study_call_inventory')
        totals = dict(calls_reserved=len(rows), generation_dispatched=dispatched,
            raw_usage_recomputed=observed, unsent=unsent, settled_nanousd=settled_sum,
            held_nanousd=held_sum, new_exposure_nanousd=settled_sum+held_sum,
            prior_nanousd=carried_prior, total_exposure_nanousd=carried_prior+settled_sum+held_sum,
            prior_historical_hold_nanousd=PRIOR_HISTORICAL_HOLD_NANOUSD,
            cumulative_known_hold_nanousd=PRIOR_HISTORICAL_HOLD_NANOUSD+held_sum)
        if totals['new_exposure_nanousd'] > min(remaining_cap,RESOURCE_CAP) or totals['total_exposure_nanousd'] > TOTAL_CAP:
            issue('aggregate_cap')
        if expected_campaign is not None:
            for key, value in expected_campaign.items():
                if key in totals and totals[key] != value:
                    issue('campaign_total_'+key)
        return dict(schema='independent-authored-failure-billing/v1', read_only=True,
            passed=not issues, mode=identity.get('mode'), lifecycle=lifecycle,totals=totals,
            states=dict(sorted(states.items())), rows=public,by_scope_model_phase=[grouped[k] for k in sorted(grouped)],discrepancies=issues,
            prices_unit='nanodollars per token', cost_unit='nanodollars',
            actual_paid_usd=None if identity.get('mode') == 'live' else 0)
    finally:
        db.close()



def audit_closed(vault, *, expected_closure=None):
    """Public read-only closed-ledger receipt, with fresh retrieval evidence.

    No sources, prompts, provider IDs or private slot identifiers are exported.
    An unknown operation stays held and is never imputed as zero.
    """
    vault=Path(vault).expanduser().resolve(strict=True)
    path=vault/'gateway/gateway.sqlite3'
    before=hashlib.sha256(path.read_bytes()).hexdigest()
    closure_bytes=(vault/'closure.json').read_bytes()
    closure=_json(closure_bytes)
    if expected_closure is not None:
        expected=_json(Path(expected_closure).read_bytes()) if isinstance(expected_closure,(str,Path)) else expected_closure
        if closure!=expected:raise ValueError('expected_closure_changed')
    if closure.get('status') not in ('complete','stopped'):
        raise ValueError('closed_receipt_required')
    result=audit_gateway(path,closure['ledger'])
    if not result['passed']:raise ValueError('original_usage_audit_discrepancy')
    with sqlite3.connect(path.as_uri()+'?mode=ro',uri=True) as db:
        db.execute('PRAGMA query_only=ON');db.execute('BEGIN')
        header=_json(db.execute('SELECT identity FROM header').fetchone()[0])
        records=[_json(row[0]) for row in db.execute('SELECT record FROM calls')]
    if closure['registration']!=header['registration_sha256']:
        raise ValueError('closed_registration_mismatch')
    # Preserve the original retrieval; do not fetch a new quote during audit.
    canonical=lambda x:json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()
    quotes=[]
    for file in (vault/'preflight').rglob('*.json'):
        item=_json(file.read_bytes())
        if isinstance(item,dict) and item.get('schema')=='authored-feedback-fresh-tariff/v1':
            if hashlib.sha256(canonical(item)).hexdigest()==header['fresh_tariff_receipt_sha256']:
                if item not in quotes:quotes.append(item)
    if len(quotes)!=1:raise ValueError('original_fresh_tariff_receipt_missing_or_ambiguous')
    from .pricing import validate_receipt
    from datetime import datetime
    quote=quotes[0]
    times=[];count_times=[];timed=dispatched=0
    for record in records:
        if record.get('generation_dispatched') is True:
            dispatched+=1
            validate_receipt(quote,at=datetime.fromisoformat(record['dispatch_utc']))
            t=record.get('generation_latency_seconds')
            if type(t) in (int,float) and math.isfinite(t) and 0<=t<=120:
                times.append(t);timed+=1
        t=record.get('count_transport',{}).get('latency_seconds')
        if type(t) in (int,float) and math.isfinite(t) and 0<=t<=120:count_times.append(t)
    if hashlib.sha256(path.read_bytes()).hexdigest()!=before or (vault/'closure.json').read_bytes()!=closure_bytes:
        raise ValueError('receipt_changed_during_read')
    public={k:v for k,v in result.items() if k!='rows'}
    public.update(registration_sha256=closure['registration'],closure_status=closure['status'],
        original_receipts_unchanged=True,
        pricing_sources=quote['sources'],price_verified_at=quote['verified_at'],price_expires_at=quote['expires_at'],
        timing=dict(generation_observations=timed,generation_dispatched=dispatched,
                    generation_seconds=math.fsum(times) if timed==dispatched else None,
                    free_count_timing_observations=len(count_times),free_count_seconds=math.fsum(count_times)),
        limitations=['Tariff/list cost, not provider invoice confirmation.',
                    'Unknown reservations remain held; no operation is replayed or redispatched.',
                    'Timing is recorded client-transport time, separate from local grading.'])
    return public


def main():
    parser=argparse.ArgumentParser(description='Read-only original provider usage/cost reconciliation; no network.')
    parser.add_argument('vault',type=Path)
    parser.add_argument('--out',required=True,type=Path)
    parser.add_argument('--expected-closure',type=Path)
    args=parser.parse_args()
    if args.out.exists():raise ValueError('output_already_exists')
    value=audit_closed(args.vault,expected_closure=args.expected_closure)
    text=json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n'
    with args.out.open('x') as handle:handle.write(text)


if __name__=='__main__':main()
