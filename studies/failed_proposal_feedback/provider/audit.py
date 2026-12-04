"""Independent read-only billing audit. No transport or gateway import; stdlib only."""
from __future__ import annotations
import argparse
import base64
from collections import Counter
import hashlib
import json
from pathlib import Path

from .policy import SLOTS, slot_id, PRIOR_BILLING_SHA256, PRIOR_CLOSURE_SHA256, PRIOR_HISTORICAL_HOLD_NANOUSD
import sqlite3

# Independently transcribed frozen nanodollar/token tariffs, not imported logic.
TARIFFS = {'gpt-6-luna': (100, 10, 125, 250, 500),
           'gpt-6.2-sol': (2000, 100, 2500, 5000, 10000)}
PRIOR = 1_717_042_900
NEW_CAP = 18_282_957_100
RESOURCE_CAP = 2_483_712_000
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
        if identity.get('schema') != 'failed-proposal-provider/v1':
            issue('unknown_ledger_version')
        carried_prior, remaining_cap = PRIOR, NEW_CAP
        lifecycle=db.execute('SELECT status FROM lifecycle WHERE id=1').fetchone()[0]
        eligibility=set()
        for m,scope,case_id,evidence_blob in db.execute('SELECT model,scope,case_id,evidence FROM eligibility'):
            eligibility.add((m,scope,case_id))
            try:
                evidence=_json(evidence_blob)
                initial=slot_id(scope,case_id,m,'initial')
                row=db.execute('SELECT state,record FROM calls WHERE model=? AND assignment=? AND turn=1',(m,initial)).fetchone()
                if not row or row[0]!='complete' or evidence.get('initial_response_sha256')!=_json(row[1]).get('raw_response_sha256'):
                    issue('eligibility_initial_binding')
                if any(not isinstance(evidence.get(k),str) or len(evidence[k])!=64 or any(c not in '0123456789abcdef' for c in evidence[k]) for k in ('evidence_sha256','initial_source_sha256')):
                    issue('eligibility_evidence_digest')
            except (ValueError,TypeError,KeyError):
                issue('eligibility_schema')
        if identity.get('resource_cap_nanousd')!=RESOURCE_CAP or identity.get('max_calls_per_assignment')!=1 or identity.get('max_generations')!=84 or identity.get('max_free_counts')!=84 or identity.get('max_generations_per_model')!=42:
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
                if phase!='initial' and (model,scope,case_id) not in eligibility:
                    issue('revision_without_initial_eligibility',slot)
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
            observed={(row[0],row[1]):row for row in rows}
            for (model,assignment),(scope,case_id,phase) in SLOTS.items():
                if phase=='initial' or (model,scope,case_id) in eligibility:
                    row=observed.get((model,assignment))
                    allowed=('complete','invalid_response') if scope=='scored' else ('complete',)
                    if row is None or row[3] not in allowed or row[5] is None:
                        issue('incomplete_registered_schedule')
        if any(n > 1 for n in assignment_counts.values()):
            issue('assignment_call_ceiling')
        if len(rows)>84 or any(sum(1 for r in rows if r[0]==m)>42 for m in TARIFFS):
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
        return dict(schema='independent-failed-proposal-billing/v1', read_only=True,
            passed=not issues, mode=identity.get('mode'), lifecycle=lifecycle,totals=totals,
            states=dict(sorted(states.items())), rows=public,by_scope_model_phase=[grouped[k] for k in sorted(grouped)],discrepancies=issues,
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


def audit_prior_v3(database_path, *, expected_database_sha256, public_billing, public_closure):
    """Independently reconcile the immutable stopped predecessor; no writes/calls.

    The lead separately verifies original project identity in private access
    receipts. This function never exports that project identity or raw records.
    """
    path=Path(database_path).resolve(strict=True)
    before=hashlib.sha256(path.read_bytes()).hexdigest()
    if before!=expected_database_sha256:
        raise ValueError('prior_database_checksum')
    braw=Path(public_billing).read_bytes();craw=Path(public_closure).read_bytes()
    if hashlib.sha256(braw).hexdigest()!=PRIOR_BILLING_SHA256 or hashlib.sha256(craw).hexdigest()!=PRIOR_CLOSURE_SHA256:
        raise ValueError('prior_public_receipt_digest')
    billing=_json(braw);closure=_json(craw)
    settled=held=dispatched=known=0
    with sqlite3.connect(path.as_uri()+'?mode=ro',uri=True) as db:
        db.execute('PRAGMA query_only=ON');db.execute('BEGIN')
        identity=_json(db.execute('SELECT identity FROM header').fetchone()[0])
        if identity['schema']!='engineering-final-action-schema/v1' or identity['prior_nanousd']!=1_141_977_900:
            raise ValueError('prior_ledger_identity')
        rows=db.execute('SELECT model,settled,reserved,counted,record FROM calls').fetchall()
        for model,amount,reserved,counted,blob in rows:
            record=_json(blob)
            held+=reserved if amount is None else 0
            settled+=amount or 0
            dispatched+=int(record.get('generation_dispatched') is True)
            if record.get('raw_response_base64') is not None:
                raw=base64.b64decode(record['raw_response_base64'],validate=True)
                normalized,recomputed=recompute_usage(raw,model,counted)
                if normalized!=record.get('usage') or amount!=recomputed or hashlib.sha256(raw).hexdigest()!=record['raw_response_sha256']:
                    raise ValueError('prior_raw_usage_or_cost')
                known+=1
    total=identity['prior_nanousd']+settled+held
    if not (closure['status']=='complete' and closure['terminal_assignments']==104
        and billing['passed'] is True and len(rows)==dispatched==known==235
        and settled==575_065_000 and held==0 and total==PRIOR
        and closure['ledger']['settled_nanousd']==settled and billing['ledger']['total_exposure_nanousd']==total):
        raise ValueError('prior_closed_accounting')
    unchanged=hashlib.sha256(path.read_bytes()).hexdigest()==before
    if not unchanged:raise ValueError('prior_database_changed_during_audit')
    return dict(schema='failed-proposal-prior-reconciliation/v1',passed=True,read_only=True,
        database_bytes_unchanged=unchanged,raw_usage_recomputed=known,generation_dispatched=dispatched,
        settled_nanousd=settled,held_nanousd=held,carried_prior_nanousd=identity['prior_nanousd'],
        cumulative_exposure_nanousd=total,actual_invoice_paid_usd=None)
