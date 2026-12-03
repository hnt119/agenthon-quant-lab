"""New, persistent free-text gateway; does not mutate historical matched_v2 state."""
from __future__ import annotations
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re
import sqlite3
from typing import Any

from amendment.provider_changes import (response_format, identity as amendment_identity,
    verify_closure, AMENDED_SCHEMA, CARRIED_PRIOR_NANOUSD, REMAINING_NEW_CAP_NANOUSD)
from final_wire.provider_policy import (response_format as final_response_format,
    identity as final_identity, verify_closure as verify_final_closure,
    verify_current_tariffs, METHOD_BY_SLOT, FINAL_SCHEMA, FINAL_PRIOR_NANOUSD,
    FINAL_NEW_CAP_NANOUSD)

MODELS = ('gpt-6-luna', 'gpt-6.2-sol')
MAX_INPUT = 6656
MAX_OUTPUT = 2304
MAX_CALLS = 6
NEW_CAP = 18_450_432_000
PRIOR = 1_094_425_625
TOTAL_CAP = 20_000_000_000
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
    def __init__(self, root, *, frozen, frozen_sha256, transport, qualification,
                 mode='offline_mock', clock=now, timeout=60, cancelled=lambda: False, amended=False, final=False):
        require(type(amended) is bool and type(final) is bool, 'policy_flag')
        require(not (amended and final), 'conflicting_policy_versions')
        self.final = final
        self.amended = amended
        self.prior_nanousd = FINAL_PRIOR_NANOUSD if final else CARRIED_PRIOR_NANOUSD if amended else PRIOR
        self.new_cap_nanousd = FINAL_NEW_CAP_NANOUSD if final else REMAINING_NEW_CAP_NANOUSD if amended else NEW_CAP
        if final:
            verify_final_closure(root, mode=mode)
        elif amended:
            verify_closure(root, mode=mode)
        require(mode in ('offline_mock', 'live'), 'mode')
        require(type(timeout) in (int, float) and 0 < timeout <= 60, 'timeout')
        require(digest(Path(frozen.__file__).read_bytes()) == frozen_sha256, 'frozen_source_digest')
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
        path.chmod(0o600)
        identity = canonical(dict(schema=FINAL_SCHEMA if final else AMENDED_SCHEMA if amended else 'engineering-free-text-gateway/v2', mode=mode,
            **({'final_wire': final_identity()} if final else {}),
            **({'amendment': amendment_identity()} if amended else {}),
            gateway_sha256=digest(Path(__file__).read_bytes()),
            frozen_sha256=frozen_sha256, qualification_sha256=digest(canonical(qualification)),
            configs=configs(), new_cap_nanousd=self.new_cap_nanousd, prior_nanousd=self.prior_nanousd,
            total_cap_nanousd=TOTAL_CAP, max_calls_per_assignment=MAX_CALLS))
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
        q = self.qualification
        require(isinstance(q, dict) and q.get('standard_global') is True and q.get('unknown_premiums') == [],
                'qualified_global_tariffs')
        require(isinstance(q.get('project_id'), str) and re.fullmatch(r'proj_[A-Za-z0-9_-]{1,100}', q['project_id']),
                'qualified_project')
        at = self.clock()
        require(instant(q['verified_utc']) <= at < instant(q['valid_until_utc']), 'qualification_expired')
        require(isinstance(q.get('models'), dict) and set(q['models']) == set(MODELS), 'qualified_models')
        for model in MODELS:
            m = q['models'][model]
            require(m.get('available') is True and isinstance(m.get('metadata'), dict)
                    and m['metadata'].get('id') == model and m.get('access_http_status') == 200,
                    'model_availability_unknown')
            require(m.get('prices') == configs()[model]['prices'], 'qualified_tariff_mismatch')
        if getattr(self, 'final', False):
            verify_current_tariffs(self.clock(), configs())
        if self.mode == 'live':
            require(q.get('evidence_kind') == 'live_read_only', 'live_access_evidence_required')

    def close(self):
        self.db.close()

    def totals(self):
        settled, held, count = self.db.execute('SELECT COALESCE(SUM(settled),0),'
            'COALESCE(SUM(CASE WHEN settled IS NULL THEN reserved ELSE 0 END),0),COUNT(*) FROM calls').fetchone()
        return dict(settled_nanousd=settled, held_nanousd=held,
                    new_exposure_nanousd=settled+held, prior_nanousd=self.prior_nanousd,
                    total_exposure_nanousd=self.prior_nanousd+settled+held, calls_reserved=count,
                    actual_paid_usd=None if self.mode == 'live' else 0, mode=self.mode)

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
        result, raw = self.frozen.previous.invoke(self.transport, operation, body, self.timeout, self.cancelled)
        require(type(result.get('latency_seconds')) in (int, float)
                and math.isfinite(result['latency_seconds']) and 0 <= result['latency_seconds'] <= 120,
                'latency_unknown')
        return result, raw

    def call(self, model, assignment, turn, prompt):
        """Return one common free-text Responses output. Never retries any slot."""
        self._qualified()
        require(model in MODELS, 'model')
        require(not self.final or (model, assignment) in METHOD_BY_SLOT, 'unregistered_final_slot')
        require(isinstance(assignment, str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,159}', assignment),
                'assignment')
        require(type(turn) is int and 1 <= turn <= MAX_CALLS, 'turn')
        require(isinstance(prompt, str) and 0 < len(prompt.encode()) <= 56_000, 'prompt_bytes')
        require(not self.cancelled(), 'cancelled')
        # Native tool/action envelopes are serialized by the arm into this prompt.
        # Provider-side hosted/function tools and strict choice schemas are absent.
        request = dict(model=model, instructions='Follow the supplied financial code repair workflow.',
            input=[{'role': 'user', 'content': prompt}], text={'format': final_response_format(model, assignment) if self.final else
                response_format(model, assignment) if self.amended else {'type': 'text'}},
            reasoning={'effort': 'low'}, max_output_tokens=MAX_OUTPUT, store=False,
            stream=False, tools=[], parallel_tool_calls=False, service_tier='default')
        raw_request = canonical(request)
        require(len(raw_request) <= self.frozen.MAX_REQUEST_BYTES, 'request_bytes')
        config = configs()[model]
        reserve = MAX_INPUT * max(TARIFFS[model][:4]) + MAX_OUTPUT*TARIFFS[model][4]
        key = (model, assignment, turn)
        record = dict(model=model, assignment=assignment, turn=turn, mode=self.mode,
            state='count_intent', status=None, response_status=None, request_id=None, response_id=None,
            usage=None, usage_known=False, settled_nanousd=None, reserved_nanousd=reserve,
            counted_input=None, generation_dispatched=False, generation_latency_seconds=None,
            availability=self.qualification['models'][model], request_sha256=digest(raw_request),
            created_utc=self.clock().isoformat(), raw_response_base64=None,
            raw_response_sha256=None, count_raw_sha256=None, last_response_sha256=None,
            count_status=None, count_request_id=None, failure_kind=None, failure_code=None)
        self.db.execute('BEGIN IMMEDIATE')
        try:
            require(self.db.execute('SELECT COUNT(*) FROM calls WHERE model=? AND assignment=? AND turn=?', key).fetchone()[0] == 0,
                    'slot_already_attempted_no_replay')
            require(self.db.execute('SELECT COUNT(*) FROM calls WHERE settled IS NULL').fetchone()[0] == 0,
                    'unresolved_prior_dispatch')
            n = self.db.execute('SELECT COUNT(*) FROM calls WHERE model=? AND assignment=?', key[:2]).fetchone()[0]
            require(n < MAX_CALLS, 'assignment_call_limit')
            require(turn == n+1, 'nonsequential_turn')
            exposure = self.totals()['new_exposure_nanousd']
            require(exposure+reserve <= self.new_cap_nanousd and self.prior_nanousd+exposure+reserve <= TOTAL_CAP, 'aggregate_budget')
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


def make_live_gateway(root, *, frozen, frozen_sha256, qualification,
                      key_env='OPENAI_API_KEY', **kwargs):
    """Explicit live constructor; never call as a credential/access probe.

    Frozen LiveTransport uses project-bound spawned workers, fixed api.openai.com
    HTTPS origin, CERT_REQUIRED/hostname checking and a populated CA trust store,
    no redirects and no retries. Missing/invalid access metadata fails BEFORE the
    live transport is constructed. Caller must separately authorize live use.
    """
    # Validate qualification first without reading credentials/creating transport.
    probe = object.__new__(Gateway)
    probe.qualification, probe.clock, probe.mode = qualification, kwargs.get('clock', now), 'live'
    probe._qualified()
    transport = frozen.LiveTransport(configs(), qualification['project_id'], key_env)
    return Gateway(root, frozen=frozen, frozen_sha256=frozen_sha256,
                   transport=transport, qualification=qualification, mode='live', **kwargs)
