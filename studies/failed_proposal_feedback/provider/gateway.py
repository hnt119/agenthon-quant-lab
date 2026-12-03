"""Fixed one-call-per-slot provider gateway for the paired failed-proposal study."""
from __future__ import annotations
from datetime import datetime, timezone, timedelta
import hashlib
import json
import math
from pathlib import Path
import re
import sqlite3
import time
from typing import Any

from .policy import (STUDY_ID, MODELS, SLOTS, slot_id, MAX_INPUT, MAX_OUTPUT,
    MAX_COUNTS, MAX_GENERATIONS, MAX_GENERATIONS_PER_MODEL, MAX_DURATION_SECONDS,
    CUMULATIVE_CAP_NANOUSD, PRIOR_EXPOSURE_NANOUSD, PRIOR_HISTORICAL_HOLD_NANOUSD,
    AVAILABLE_NANOUSD, MAX_RESOURCE_RESERVATION_NANOUSD, FROZEN_TRANSPORT_SHA256, CONTRACT_SHA256,
    TARIFF_SHA256, TARIFF_VERIFIED_ON, TARIFF_EXPIRES_UTC)

MAX_CALLS = 1
NEW_CAP = AVAILABLE_NANOUSD
PRIOR = PRIOR_EXPOSURE_NANOUSD
TOTAL_CAP = CUMULATIVE_CAP_NANOUSD
TARIFFS = {
    'gpt-6-luna': (100, 10, 125, 250, 500),
    'gpt-6.2-sol': (2000, 100, 2500, 5000, 10000),
}
PRICE_KEYS = ('ordinary_input_nanousd_per_token', 'cached_input_nanousd_per_token',
              'short_cache_write_nanousd_per_token', 'long_cache_write_nanousd_per_token',
              'output_nanousd_per_token')


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def now():
    return datetime.now(timezone.utc)


def instant(value):
    result = datetime.fromisoformat(value)
    if result.utcoffset() is None or result.utcoffset().total_seconds() != 0:
        raise ValueError('qualification requires UTC')
    return result


def require(ok, reason):
    if not ok:
        raise GatewayStop(reason)


class GatewayStop(ValueError):
    def __init__(self, reason, *, record=None):
        super().__init__(reason)
        self.code = reason
        self.record = record
        self.state = record.get('state') if record else None
        self.failure_kind = record.get('failure_kind') if record else None


def configs():
    return {model: dict(prices=dict(zip(PRICE_KEYS, TARIFFS[model]),
                                   input_count_nanousd_per_request=0),
                       max_input_tokens=MAX_INPUT, max_output_tokens=MAX_OUTPUT,
                       reasoning={'effort': 'low'}) for model in MODELS}


class Gateway:
    """Serial reserve/count/dispatch/settle adapter over frozen transport helpers.

    `frozen` is the qualified matched_v2.transport module; `transport` has its
    established (operation, body, timeout, cancelled) -> metadata/base64 API.
    No transport is created or called on import/initialization.
    """
    def __init__(self, root, *, frozen, contract, transport, qualification,
                 registration_sha256, mode='offline_mock', clock=now, timeout=60,
                 cancelled=lambda: False, monotonic=time.monotonic):
        self.monotonic = monotonic
        self.started_monotonic = monotonic()
        self.prior_nanousd = PRIOR
        self.new_cap_nanousd = NEW_CAP
        require(re.fullmatch(r'[a-f0-9]{64}', registration_sha256 or ''), 'registration_digest')
        require(digest(Path(contract.__file__).read_bytes()) == CONTRACT_SHA256, 'typed_contract_digest')
        self.contract = contract
        self.started_utc = clock()
        self.deadline_utc = self.started_utc + timedelta(seconds=MAX_DURATION_SECONDS)
        parts = Path(root).expanduser().resolve().parts
        require(not any(p.startswith('financial-source-workflows-') for p in parts), 'old_vault_forbidden')
        require(mode != 'live' or STUDY_ID in parts, 'separate_registered_vault_required')
        require(mode in ('offline_mock', 'live'), 'mode')
        require(type(timeout) in (int, float) and 0 < timeout <= 60, 'timeout')
        require(digest(Path(frozen.__file__).read_bytes()) == FROZEN_TRANSPORT_SHA256, 'frozen_source_digest')
        if mode == 'live':
            require(type(transport) is frozen.LiveTransport, 'live_transport_identity')
        else:
            require(type(transport) is not frozen.LiveTransport, 'mock_transport_identity')
        self.frozen, self.transport, self.clock = frozen, transport, clock
        self.timeout, self.cancelled, self.mode = timeout, cancelled, mode
        self.qualification = json.loads(canonical(qualification))
        self._qualified()
        self.root = Path(root)
        require(not self.root.is_symlink(), 'symlink_root')
        require(not (self.root/'gateway.sqlite3').exists(), 'existing_campaign_no_resume')
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        require(self.root.stat().st_mode & 0o077 == 0, 'private_root_permissions')
        path = self.root / 'gateway.sqlite3'
        require(not path.is_symlink(), 'symlink_database')
        self.db = sqlite3.connect(path, isolation_level=None, timeout=5)
        self.db.execute('PRAGMA synchronous=FULL')
        self.db.execute('PRAGMA journal_mode=DELETE')
        self.db.execute('CREATE TABLE IF NOT EXISTS header (singleton INTEGER PRIMARY KEY,identity BLOB NOT NULL)')
        self.db.execute('CREATE TABLE IF NOT EXISTS calls (model TEXT, assignment TEXT, turn INTEGER, '
                        'state TEXT NOT NULL,reserved INTEGER NOT NULL,settled INTEGER,counted INTEGER,'
                        'request BLOB NOT NULL, record BLOB NOT NULL,PRIMARY KEY(model,assignment,turn))')
        self.db.execute('CREATE TABLE IF NOT EXISTS ids (kind TEXT,id TEXT,slot TEXT,PRIMARY KEY(kind,id))')
        self.db.execute('CREATE TABLE eligibility (model TEXT,scope TEXT,case_id TEXT,evidence BLOB,PRIMARY KEY(model,scope,case_id))')
        self.db.execute('CREATE TABLE lifecycle (id INTEGER PRIMARY KEY,status TEXT)')
        self.db.execute("INSERT INTO lifecycle VALUES (1,'open')")
        path.chmod(0o600)
        identity = canonical(dict(schema='failed-proposal-provider/v1', mode=mode,
            gateway_sha256=digest(Path(__file__).read_bytes()),
            policy_sha256=digest(Path(__file__).with_name('policy.py').read_bytes()),
            frozen_sha256=FROZEN_TRANSPORT_SHA256, contract_sha256=CONTRACT_SHA256,
            registration_sha256=registration_sha256,
            qualification_sha256=digest(canonical(qualification)),
            registered_slots_sha256=digest(canonical(sorted((m,a,*v) for (m,a),v in SLOTS.items()))),
            configs=configs(), new_cap_nanousd=NEW_CAP, prior_nanousd=PRIOR,
            historical_hold_in_prior_nanousd=PRIOR_HISTORICAL_HOLD_NANOUSD,
            resource_cap_nanousd=MAX_RESOURCE_RESERVATION_NANOUSD,
            total_cap_nanousd=TOTAL_CAP, max_calls_per_assignment=1,
            max_generations=MAX_GENERATIONS,max_free_counts=MAX_COUNTS,
            max_generations_per_model=MAX_GENERATIONS_PER_MODEL,
            opened_utc=self.started_utc.isoformat(), deadline_utc=self.deadline_utc.isoformat()))
        self.db.execute('INSERT OR IGNORE INTO header VALUES (1,?)', (identity,))
        require(self.db.execute('SELECT identity FROM header').fetchone()[0] == identity,
                'persistent_identity_changed')
        # A process may have vanished during the count. Do not infer completion,
        # silently clear its hold, or send it again on reopening.
        for model, assignment, turn, saved in self.db.execute(
                "SELECT model,assignment,turn,record FROM calls WHERE state='count_intent'").fetchall():
            record = json.loads(saved)
            record.update(state='manual_review', failure_kind='interrupted_pre_dispatch',
                          failure_code='interrupted_count_intent')
            self._save((model, assignment, turn), record, state='manual_review')

    def _qualified(self):
        require(self.started_utc <= self.clock() < self.deadline_utc and
            0 <= self.monotonic()-self.started_monotonic < MAX_DURATION_SECONDS, 'four_hour_deadline')
        q = self.qualification
        require(isinstance(q, dict) and q.get('standard_global') is True and q.get('unknown_premiums') == [],
                'qualified_global_tariffs')
        require(isinstance(q.get('project_id'), str) and re.fullmatch(r'proj_[A-Za-z0-9_-]{1,100}', q['project_id']),
                'qualified_project')
        at = self.clock()
        require(q.get('tariff_sha256')==TARIFF_SHA256 and q.get('tariff_verified_on')==TARIFF_VERIFIED_ON
            and TARIFF_VERIFIED_ON<=at.date().isoformat() and at<instant(TARIFF_EXPIRES_UTC),'dated_published_tariff')
        require(instant(q['verified_utc']) <= at < instant(q['valid_until_utc']), 'qualification_expired')
        require(isinstance(q.get('models'), dict) and set(q['models']) == set(MODELS), 'qualified_models')
        for model in MODELS:
            m = q['models'][model]
            require(m.get('available') is True and isinstance(m.get('metadata'), dict)
                    and m['metadata'].get('id') == model and m.get('access_http_status') == 200,
                    'model_availability_unknown')
            require(m.get('prices') == configs()[model]['prices'], 'qualified_tariff_mismatch')
        if self.mode == 'live':
            require(q.get('evidence_kind') == 'live_read_only', 'live_access_evidence_required')

    def authorize_revisions(self, model, scope, case_id, *, evidence_sha256, initial_source_sha256):
        """Record runner's independent eligibility attestation; no candidate runs here."""
        self._qualified()
        initial=slot_id(scope,case_id,model,'initial')
        require(all(isinstance(v,str) and re.fullmatch(r'[a-f0-9]{64}',v) for v in
            (evidence_sha256,initial_source_sha256)), 'eligibility_evidence_digests')
        row=self.db.execute('SELECT state,record FROM calls WHERE model=? AND assignment=? AND turn=1',
            (model,initial)).fetchone()
        require(row is not None and row[0]=='complete','initial_not_complete')
        record=json.loads(row[1])
        evidence=canonical(dict(evidence_sha256=evidence_sha256,initial_source_sha256=initial_source_sha256,
            initial_response_sha256=record['raw_response_sha256']))
        require(self.db.execute('SELECT status FROM lifecycle').fetchone()[0]=='open','campaign_closed_no_resume')
        try:
            self.db.execute('INSERT INTO eligibility VALUES (?,?,?,?)',(model,scope,case_id,evidence))
        except sqlite3.IntegrityError:
            raise GatewayStop('eligibility_already_recorded_no_repeat') from None

    def finalize(self, status):
        require(status in ('complete','stopped'),'terminal_status')
        require(self.db.execute('SELECT status FROM lifecycle').fetchone()[0]=='open','campaign_already_closed')
        if status=='complete':
            require(self.totals()['held_nanousd']==0,'unresolved_reservation')
            for (model,assignment),(scope,case_id,phase) in SLOTS.items():
                if phase=='initial' or self.db.execute('SELECT COUNT(*) FROM eligibility WHERE model=? AND scope=? AND case_id=?',
                    (model,scope,case_id)).fetchone()[0]:
                    row=self.db.execute('SELECT state,settled FROM calls WHERE model=? AND assignment=? AND turn=1',
                        (model,assignment)).fetchone()
                    allowed=('complete','invalid_response') if scope=='scored' else ('complete',)
                    require(row is not None and row[0] in allowed and row[1] is not None,'incomplete_registered_schedule')
        self.db.execute('UPDATE lifecycle SET status=? WHERE id=1',(status,))

    def close(self):
        self.db.execute("UPDATE lifecycle SET status='stopped' WHERE id=1 AND status='open'")
        self.db.close()

    def totals(self):
        settled, held, count = self.db.execute('SELECT COALESCE(SUM(settled),0),'
            'COALESCE(SUM(CASE WHEN settled IS NULL THEN reserved ELSE 0 END),0),COUNT(*) FROM calls').fetchone()
        return dict(settled_nanousd=settled, held_nanousd=held,
                    new_exposure_nanousd=settled+held, prior_nanousd=self.prior_nanousd,
                    total_exposure_nanousd=self.prior_nanousd+settled+held, calls_reserved=count,
                    actual_paid_usd=None if self.mode == 'live' else 0, mode=self.mode,
                    prior_historical_hold_nanousd=PRIOR_HISTORICAL_HOLD_NANOUSD,
                    cumulative_known_hold_nanousd=PRIOR_HISTORICAL_HOLD_NANOUSD+held)

    def records(self):
        return [json.loads(row[0]) for row in self.db.execute('SELECT record FROM calls ORDER BY rowid')]

    def public_records(self):
        """Allowlisted diagnostics only; raw requests/responses stay private."""
        keys = ('model', 'assignment', 'turn', 'mode', 'state', 'failure_kind', 'failure_code',
                'status', 'response_status', 'count_status', 'count_request_id', 'request_id',
                'response_id', 'usage', 'usage_known', 'settled_nanousd', 'reserved_nanousd',
                'counted_input', 'generation_dispatched', 'generation_latency_seconds',
                'request_sha256', 'count_raw_sha256', 'raw_response_sha256', 'last_response_sha256')
        return [{key: record.get(key) for key in keys} for record in self.records()]

    def _save(self, key, record, *, state=None, reserved=None, settled=None, counted=None):
        fields = ['record=?']
        values: list[Any] = [canonical(record)]
        for name, value in (('state', state), ('reserved', reserved), ('settled', settled), ('counted', counted)):
            if value is not None:
                fields.append(name+'=?')
                values.append(value)
        self.db.execute('UPDATE calls SET '+','.join(fields)+' WHERE model=? AND assignment=? AND turn=?',
                        (*values, *key))

    def _bind(self, kind, value, key):
        prefix = 'resp_' if kind == 'response' else 'req_'
        require(isinstance(value, str) and re.fullmatch(prefix+r'[A-Za-z0-9_-]{1,160}', value),
                'missing_or_invalid_provider_id')
        self.db.execute('INSERT INTO ids VALUES (?,?,?)', (kind, value, json.dumps(key)))

    def _invoke(self, operation, body):
        remaining=min(self.timeout,(self.deadline_utc-self.clock()).total_seconds(),
            (instant(self.qualification['valid_until_utc'])-self.clock()).total_seconds(),
            MAX_DURATION_SECONDS-(self.monotonic()-self.started_monotonic))
        require(remaining>0,'four_hour_deadline')
        result, raw = self.frozen.previous.invoke(self.transport, operation, body, remaining, self.cancelled)
        require(type(result.get('latency_seconds')) in (int, float)
                and math.isfinite(result['latency_seconds']) and 0 <= result['latency_seconds'] <= 120,
                'latency_unknown')
        return result, raw

    def call(self, model, assignment, turn, prompt):
        """Return one typed source action as text; exactly one attempt per registered slot."""
        self._qualified()
        require(model in MODELS, 'model')
        require((model, assignment) in SLOTS, 'unregistered_assignment')
        scope, case_id, phase = SLOTS[model, assignment]
        require(isinstance(assignment, str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,159}', assignment),
                'assignment')
        require(type(turn) is int and 1 <= turn <= MAX_CALLS, 'turn')
        require(isinstance(prompt, str) and 0 < len(prompt.encode()) <= 56_000, 'prompt_bytes')
        require(not self.cancelled(), 'cancelled')
        # Every independent phase uses the same fixed typed direct source-action schema.
        # There are no hosted tools, action tools or predefined numerical repair choices.
        request = dict(model=model, instructions='Follow the supplied financial code repair workflow.',
            input=[{'role': 'user', 'content': prompt}], text={'format': self.contract.response_format('direct')},
            reasoning={'effort': 'low'}, max_output_tokens=MAX_OUTPUT, store=False,
            stream=False, tools=[], parallel_tool_calls=False, service_tier='default')
        raw_request = canonical(request)
        require(len(raw_request) <= self.frozen.MAX_REQUEST_BYTES, 'request_bytes')
        config = configs()[model]
        reserve = MAX_INPUT * max(TARIFFS[model][:4]) + MAX_OUTPUT*TARIFFS[model][4]
        key = (model, assignment, turn)
        record = dict(model=model, assignment=assignment, turn=turn, mode=self.mode,
            scope=scope,case_id=case_id,phase=phase,
            state='count_intent', status=None, response_status=None, request_id=None, response_id=None,
            usage=None, usage_known=False, settled_nanousd=None, reserved_nanousd=reserve,
            counted_input=None, generation_dispatched=False, generation_latency_seconds=None,
            availability=self.qualification['models'][model], request_sha256=digest(raw_request),
            created_utc=self.clock().isoformat(), raw_response_base64=None,
            raw_response_sha256=None, count_raw_sha256=None, last_response_sha256=None,
            count_status=None, count_request_id=None, failure_kind=None, failure_code=None)
        self.db.execute('BEGIN IMMEDIATE')
        try:
            require(self.db.execute('SELECT status FROM lifecycle WHERE id=1').fetchone()[0]=='open','campaign_closed_no_resume')
            require(self.db.execute('SELECT COUNT(*) FROM calls').fetchone()[0] < MAX_COUNTS, 'global_count_inventory')
            require(self.db.execute('SELECT COUNT(*) FROM calls WHERE model=?',(model,)).fetchone()[0] < MAX_GENERATIONS_PER_MODEL, 'model_inventory')
            if phase != 'initial':
                require(self.db.execute('SELECT COUNT(*) FROM eligibility WHERE model=? AND scope=? AND case_id=?',
                    (model,scope,case_id)).fetchone()[0]==1,'initial_not_eligible_for_revision')
            require(self.db.execute('SELECT COUNT(*) FROM calls WHERE model=? AND assignment=? AND turn=?', key).fetchone()[0] == 0,
                    'slot_already_attempted_no_replay')
            require(self.db.execute('SELECT COUNT(*) FROM calls WHERE settled IS NULL').fetchone()[0] == 0,
                    'unresolved_prior_dispatch')
            n = self.db.execute('SELECT COUNT(*) FROM calls WHERE model=? AND assignment=?', key[:2]).fetchone()[0]
            require(n < MAX_CALLS, 'assignment_call_limit')
            require(turn == n+1, 'nonsequential_turn')
            exposure = self.totals()['new_exposure_nanousd']
            require(exposure+reserve <= self.new_cap_nanousd and exposure+reserve <= MAX_RESOURCE_RESERVATION_NANOUSD
                    and self.prior_nanousd+exposure+reserve <= TOTAL_CAP, 'aggregate_budget')
            self.db.execute('INSERT INTO calls VALUES (?,?,?,?,?,NULL,NULL,?,?)',
                            (*key, 'count_intent', reserve, raw_request, canonical(record)))
            self.db.execute('COMMIT')
        except BaseException:
            self.db.execute('ROLLBACK')
            raise
        try:
            count_body = {k: request[k] for k in self.frozen.previous.COUNT_KEYS}
            meta, raw = self._invoke('count', count_body)
            record['count_transport'] = meta
            record.update(count_raw_sha256=digest(raw), last_response_sha256=digest(raw),
                          count_status=meta['status'], count_request_id=meta['request_id'])
            self._save(key, record)
            require(meta['status'] == 200 and meta['fault'] is None, 'count_transport_failure')
            self._bind('count', meta['request_id'], key)
            value = json.loads(raw, object_pairs_hook=self.frozen.previous.pilot.unique)
            require(isinstance(value, dict) and set(value) == {'object', 'input_tokens'}
                    and value['object'] == 'response.input_tokens', 'count_schema')
            count = value['input_tokens']
            if type(count) is int:
                record['counted_input'] = count
                self._save(key, record, counted=count)
            require(type(count) is int and count > 0, 'count_schema')
            require(count <= MAX_INPUT, 'input_token_ceiling')
            reserve = count*max(TARIFFS[model][:4])+MAX_OUTPUT*TARIFFS[model][4]
            record.update(counted_input=count, reserved_nanousd=reserve, state='dispatch_intent')
            self._save(key, record, state='dispatch_intent', reserved=reserve, counted=count)
            require(not self.cancelled(), 'cancelled_before_generation')
            self._qualified()
            # Durable commit precedes the very first generation operation.
            record.update(state='dispatched', generation_dispatched=True,
                          dispatch_utc=self.clock().isoformat())
            self._save(key, record, state='dispatched')
            meta, raw = self._invoke('generate', request)
            record.update(transport=meta, raw_response_base64=meta['raw'], raw_response_sha256=digest(raw),
                last_response_sha256=digest(raw),
                status=meta['status'], request_id=meta['request_id'],
                generation_latency_seconds=meta['latency_seconds'])
            self._save(key, record)
            try:
                reported = json.loads(raw, object_pairs_hook=self.frozen.previous.pilot.unique)
                if isinstance(reported, dict):
                    record.update(reported_usage=reported.get('usage'),
                                  reported_response_id=reported.get('id'),
                                  reported_model=reported.get('model'),
                                  response_status=reported.get('status'))
                    self._save(key, record)
            except (ValueError, TypeError):
                pass
            require(meta['fault'] is None, 'generation_transport_failure')
            self._bind('request', meta['request_id'], key)
            body, usage, amount = self.frozen.priced_response(raw, meta['status'], model, config, count)
            self._bind('response', body['id'], key)
            require(amount <= reserve, 'settlement_exceeds_reservation')
            record.update(usage=usage, usage_known=True, settled_nanousd=amount,
                          response_id=body['id'], response_status=body.get('status'), state='settled')
            self._save(key, record, state='settled', settled=amount)
            require(body.get('status') == 'completed', 'incomplete_response')
            messages = [x for x in body['output'] if x.get('type') == 'message']
            require(len(messages) == 1 and messages[0].get('role') == 'assistant'
                    and messages[0].get('status') == 'completed', 'message_shape')
            content = messages[0].get('content')
            require(isinstance(content, list) and len(content) == 1 and isinstance(content[0], dict)
                    and content[0].get('type') == 'output_text' and isinstance(content[0].get('text'), str),
                    'free_text_unavailable')
            text = content[0]['text']
            require(bool(text), 'empty_answer')
            record.update(state='complete', answer=text)
            self._save(key, record, state='complete')
            return text
        except BaseException as error:
            # Count is free and generation has not yet been invoked. In a normal
            # caught failure we know no model generation was sent; it is not an
            # unknown billed call. Interruptions retain a conservative hold.
            interrupted = isinstance(error, (KeyboardInterrupt, SystemExit))
            code = str(error) if isinstance(error, GatewayStop) else type(error).__name__
            if not re.fullmatch(r'[A-Za-z0-9_/-]{1,160}', code):
                code = type(error).__name__
            unsent = not record['generation_dispatched'] and not interrupted
            settled = record.get('settled_nanousd') is not None
            if unsent:
                kind = ('resource_cap' if code == 'input_token_ceiling' else
                        'cancelled' if code == 'cancelled_before_generation' else
                        'provider_protocol_error')
                record.update(state='unsent', failure_kind=kind, failure_code=code,
                              settled_nanousd=0, usage_known=True, usage=None)
                self._save(key, record, state='unsent', settled=0)
            else:
                record.update(state='manual_review' if interrupted and not record['generation_dispatched']
                              else 'invalid_response' if settled else 'unknown',
                              failure_kind='interrupted_pre_dispatch' if interrupted and not record['generation_dispatched']
                              else 'invalid_answer' if settled else 'provider_uncertainty',
                              failure_code=code)
                self._save(key, record, state=record['state'])
            if interrupted:
                raise
            raise GatewayStop(record['state']+'/'+code, record=record) from None


def make_live_gateway(root, *, frozen, contract, qualification, registration_sha256,
                      key_env='OPENAI_API_KEY', **kwargs):
    """Explicit live creation only after the lead independently qualifies access."""
    transport=frozen.LiveTransport(configs(),qualification['project_id'],key_env)
    return Gateway(root,frozen=frozen,contract=contract,transport=transport,
        qualification=qualification,registration_sha256=registration_sha256,mode='live',**kwargs)


def check_access(*, frozen, project_id, tariff_path, key_env='OPENAI_API_KEY',
                 transport=None, clock=now, cancelled=lambda: False):
    """Two independent fixed-origin model-metadata GETs; no vault/count/generation.

    Explicitly call only when free access verification is authorized. This helper
    is never invoked automatically by Gateway or make_live_gateway. A supplied
    mock transport yields offline_mock evidence and cannot qualify a live run.
    """
    require(digest(Path(frozen.__file__).read_bytes())==FROZEN_TRANSPORT_SHA256,'frozen_source_digest')
    require(isinstance(project_id,str) and re.fullmatch(r'proj_[A-Za-z0-9_-]{1,100}',project_id),'project_identity')
    raw=Path(tariff_path).read_bytes()
    require(digest(raw)==TARIFF_SHA256,'published_tariff_digest')
    tariff=json.loads(raw)
    at=clock()
    require(at.utcoffset() is not None and at.utcoffset().total_seconds()==0,'utc_access_clock')
    require(TARIFF_VERIFIED_ON<=at.date().isoformat() and at<instant(TARIFF_EXPIRES_UTC)
            and tariff.get('verified_on')==TARIFF_VERIFIED_ON,'published_tariff_date')
    require(all(tariff['model_tariffs'][m]==configs()[m]['prices'] for m in MODELS),'published_tariff_price')
    if transport is None:
        transport=frozen.LiveTransport(configs(),project_id,key_env)
    live=type(transport) is frozen.LiveTransport
    qualification=dict(project_id=project_id,standard_global=True,unknown_premiums=[],
        verified_utc=at.isoformat(),valid_until_utc=min(at+timedelta(seconds=MAX_DURATION_SECONDS),instant(TARIFF_EXPIRES_UTC)).isoformat(),
        tariff_sha256=TARIFF_SHA256,tariff_verified_on=TARIFF_VERIFIED_ON,
        evidence_kind='live_read_only' if live else 'offline_mock',models={})
    for model in MODELS:
        meta,body=frozen.previous.invoke(transport,'access',{'model':model},60,cancelled)
        require(meta['status']==200 and meta['fault'] is None,'model_metadata_access_failed')
        value=json.loads(body,object_pairs_hook=frozen.previous.pilot.unique)
        require(isinstance(value,dict) and value.get('id')==model,'model_metadata_identity')
        qualification['models'][model]=dict(available=True,access_http_status=200,metadata=value,
                                            prices=configs()[model]['prices'])
    return qualification
