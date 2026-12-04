"""Injectable offline qualification against real frozen accounting/transport helpers."""
import base64
from datetime import datetime, timezone
import importlib
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest

from provider.gateway import Gateway, GatewayStop, MAX_INPUT, MAX_OUTPUT, NEW_CAP, PRIOR, configs, digest, canonical

FROZEN_ROOT = os.environ.get('ENGINEERING_FROZEN_ROOT')
FROZEN_SHA = '387b805acf508b57318900200417c91694791305dd3170b76b84fd449dd7d8d0'
if FROZEN_ROOT:
    sys.path.insert(0, FROZEN_ROOT)
    frozen = importlib.import_module('matched_v2.transport')
AT = datetime(2026, 12, 3, 8, tzinfo=timezone.utc)


def qualification():
    return dict(project_id='proj_offline', standard_global=True, unknown_premiums=[],
        verified_utc='2026-12-03T07:00:00+00:00', valid_until_utc='2026-12-03T09:00:00+00:00',
        evidence_kind='offline_mock', models={model: dict(available=True,
            access_http_status=200, metadata={'id': model, 'object': 'model'}, prices=config['prices'])
            for model, config in configs().items()})


class MockTransport:
    def __init__(self, root, *, count=100, status=200, unknown=False, incomplete=False,
                 cache=False, duplicate=False, crash=False, count_status=200, interrupt_count=False):
        self.root, self.count, self.status, self.unknown = root, count, status, unknown
        self.incomplete, self.cache, self.duplicate, self.crash = incomplete, cache, duplicate, crash
        self.count_status, self.interrupt_count = count_status, interrupt_count
        self.operations = []
        self.requests = []

    def __call__(self, operation, body, timeout, cancelled):
        self.operations.append(operation)
        self.requests.append(body)
        n = len(self.operations)
        if operation == 'count':
            if self.interrupt_count:
                raise KeyboardInterrupt()
            value = dict(object='response.input_tokens', input_tokens=self.count)
        else:
            # Independent database read confirms durable intent before send.
            with sqlite3.connect(Path(self.root)/'gateway.sqlite3') as db:
                record = json.loads(db.execute('SELECT record FROM calls ORDER BY rowid DESC LIMIT 1').fetchone()[0])
                assert record['generation_dispatched'] is True
                assert record['state'] == 'dispatched'
            if self.crash:
                raise TimeoutError('simulated uncertain response')
            details = {'cached_tokens': 10 if self.cache else 0}
            if self.cache:
                details.update(cache_write_tokens=30,
                    cache_write_tokens_details={'ttl_30m_tokens': 10, 'ttl_12h_tokens': 20})
            value = dict(id='resp_same' if self.duplicate else 'resp_'+str(n), model=body['model'],
                status='incomplete' if self.incomplete else 'completed', service_tier='default', tools=[],
                output=[dict(type='message', role='assistant', status='completed',
                            content=[dict(type='output_text', text='free form Python or tool JSON')])],
                usage=None if self.unknown else dict(input_tokens=self.count, output_tokens=20,
                    total_tokens=self.count+20, input_tokens_details=details,
                    output_tokens_details={'reasoning_tokens': 5}))
        raw = canonical(value)
        return dict(status=self.status if operation == 'generate' else self.count_status,
                    request_id='req_'+str(n), raw=base64.b64encode(raw).decode(),
                    fault=None if (self.status if operation == 'generate' else self.count_status) == 200 else 'http_non_success',
                    latency_seconds=0.01)


@unittest.skipUnless(FROZEN_ROOT, 'set ENGINEERING_FROZEN_ROOT to qualified frozen checkout')
class GatewayTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)/'private-ledger'
        self.gateway = None

    def tearDown(self):
        if self.gateway:
            self.gateway.close()
        self.tmp.cleanup()

    def make(self, **options):
        self.transport = MockTransport(self.root, **options)
        self.gateway = Gateway(self.root, frozen=frozen, frozen_sha256=FROZEN_SHA,
            transport=self.transport, qualification=qualification(), clock=lambda: AT)
        return self.gateway

    def test_common_free_text_and_durable_first_dispatch(self):
        g = self.make()
        self.assertEqual(g.call('gpt-6-luna', 'task', 1, 'serialized tool envelope'),
                         'free form Python or tool JSON')
        self.assertEqual(self.transport.operations, ['count', 'generate'])
        self.assertEqual(self.transport.requests[-1]['text'], {'format': {'type': 'text'}})
        self.assertEqual(self.transport.requests[-1]['tools'], [])
        self.assertEqual(self.transport.requests[-1]['max_output_tokens'], MAX_OUTPUT)
        r = g.records()[0]
        self.assertEqual(r['settled_nanousd'], 100*100+20*500)
        self.assertTrue(r['usage_known'])
        self.assertEqual(r['response_id'], 'resp_2')
        self.assertEqual(g.totals()['actual_paid_usd'], 0)

    def test_known_incomplete_bills_output_reasoning_once(self):
        g = self.make(incomplete=True, cache=True)
        with self.assertRaises(GatewayStop):
            g.call('gpt-6.2-sol', 'task', 1, 'repair')
        r = g.records()[0]
        expected = 60*2000+10*100+10*2500+20*5000+20*10000
        self.assertEqual(r['settled_nanousd'], expected)
        self.assertEqual(r['state'], 'invalid_response')
        self.assertEqual(r['response_status'], 'incomplete')
        self.assertEqual(g.totals()['held_nanousd'], 0)

    def test_unknown_usage_holds_reservation_and_blocks_every_new_dispatch(self):
        g = self.make(unknown=True)
        with self.assertRaises(GatewayStop):
            g.call('gpt-6-luna', 'task', 1, 'repair')
        self.assertFalse(g.records()[0]['usage_known'])
        self.assertIsNone(g.records()[0]['settled_nanousd'])
        self.assertEqual(g.totals()['held_nanousd'], 100*250+MAX_OUTPUT*500)
        with self.assertRaises(GatewayStop):
            g.call('gpt-6.2-sol', 'different', 1, 'repair')
        self.assertEqual(len(self.transport.operations), 2)

    def test_crash_persists_and_restart_cannot_replay(self):
        g = self.make(crash=True)
        with self.assertRaises(GatewayStop):
            g.call('gpt-6-luna', 'task', 1, 'repair')
        g.close()
        self.gateway = Gateway(self.root, frozen=frozen, frozen_sha256=FROZEN_SHA,
            transport=self.transport, qualification=qualification(), clock=lambda: AT)
        with self.assertRaises(GatewayStop):
            self.gateway.call('gpt-6-luna', 'task', 1, 'repair')
        self.assertEqual(len(self.transport.operations), 2)
        self.assertTrue(self.gateway.records()[0]['generation_dispatched'])

    def test_successful_slot_also_cannot_replay(self):
        g = self.make()
        g.call('gpt-6-luna', 'task', 1, 'repair')
        with self.assertRaises(GatewayStop):
            g.call('gpt-6-luna', 'task', 1, 'repair')
        self.assertEqual(len(self.transport.operations), 2)

    def test_oversized_count_never_generates(self):
        g = self.make(count=MAX_INPUT+1)
        with self.assertRaises(GatewayStop):
            g.call('gpt-6-luna', 'task', 1, 'repair')
        self.assertEqual(self.transport.operations, ['count'])
        r = g.records()[0]
        self.assertFalse(r['generation_dispatched'])
        self.assertEqual(r['state'], 'unsent')
        self.assertEqual(r['failure_kind'], 'resource_cap')
        self.assertEqual(r['counted_input'], MAX_INPUT+1)
        self.assertEqual(r['settled_nanousd'], 0)
        self.assertEqual(g.totals()['held_nanousd'], 0)
        self.assertEqual(g.totals()['settled_nanousd'], 0)
        self.assertEqual(len(r['count_raw_sha256']), 64)
        self.assertIsNone(r['raw_response_sha256'])  # no generation response exists
        self.assertEqual(r['last_response_sha256'], r['count_raw_sha256'])

    def test_count_http_error_unsent_zero_hold_but_never_retry_slot(self):
        g = self.make(count_status=401)
        with self.assertRaises(GatewayStop) as caught:
            g.call('gpt-6-luna', 'task', 1, 'repair')
        self.assertEqual(caught.exception.state, 'unsent')
        self.assertEqual(caught.exception.failure_kind, 'provider_protocol_error')
        r = g.records()[0]
        self.assertEqual(r['count_status'], 401)
        self.assertEqual(r['count_request_id'], 'req_1')
        self.assertEqual(r['settled_nanousd'], 0)
        self.assertEqual(g.totals()['held_nanousd'], 0)
        with self.assertRaises(GatewayStop):
            g.call('gpt-6-luna', 'task', 1, 'repair')
        self.assertEqual(self.transport.operations, ['count'])

    def test_count_interruption_retains_hold_for_manual_review(self):
        g = self.make(interrupt_count=True)
        with self.assertRaises(KeyboardInterrupt):
            g.call('gpt-6-luna', 'task', 1, 'repair')
        self.assertEqual(g.records()[0]['state'], 'manual_review')
        self.assertGreater(g.totals()['held_nanousd'], 0)
        with self.assertRaises(GatewayStop):
            g.call('gpt-6.2-sol', 'other', 1, 'repair')
        self.assertEqual(self.transport.operations, ['count'])

    def test_reopen_interrupted_count_intent_fails_closed(self):
        g = self.make()
        g.call('gpt-6-luna', 'task', 1, 'repair')
        record = g.records()[0]
        record.update(state='count_intent', generation_dispatched=False,
                      settled_nanousd=None, usage=None, usage_known=False)
        g.db.execute("UPDATE calls SET state='count_intent',settled=NULL,record=?", (canonical(record),))
        g.close()
        self.gateway = Gateway(self.root, frozen=frozen, frozen_sha256=FROZEN_SHA,
            transport=self.transport, qualification=qualification(), clock=lambda: AT)
        self.assertEqual(self.gateway.records()[0]['state'], 'manual_review')
        self.assertGreater(self.gateway.totals()['held_nanousd'], 0)
        with self.assertRaises(GatewayStop):
            self.gateway.call('gpt-6-luna', 'task', 1, 'repair')
        self.assertEqual(len(self.transport.operations), 2)

    def test_public_records_exclude_private_prompt_and_raw_payloads(self):
        g = self.make()
        g.call('gpt-6-luna', 'task', 1, 'PRIVATE_SENTINEL_DO_NOT_PUBLISH')
        public = json.dumps(g.public_records())
        self.assertNotIn('PRIVATE_SENTINEL_DO_NOT_PUBLISH', public)
        for forbidden in ('raw_response_base64', 'count_transport', 'transport', 'availability', 'answer'):
            self.assertNotIn(forbidden, g.public_records()[0])
        self.assertEqual(len(g.public_records()[0]['raw_response_sha256']), 64)

    def test_six_calls_per_assignment(self):
        g = self.make()
        for turn in range(1, 7):
            g.call('gpt-6-luna', 'task', turn, 'repair')
        with self.assertRaises(GatewayStop):
            g.call('gpt-6-luna', 'task', 7, 'repair')
        self.assertEqual(len(self.transport.operations), 12)

    def test_aggregate_reservation_admission_and_old_cost(self):
        g = self.make()
        g.call('gpt-6-luna', 'first', 1, 'repair')
        # Test-only persistent fixture simulates prior settled consumption.
        g.db.execute('UPDATE calls SET settled=?', (NEW_CAP-1,))
        with self.assertRaises(GatewayStop):
            g.call('gpt-6-luna', 'second', 1, 'repair')
        self.assertEqual(g.totals()['total_exposure_nanousd'], PRIOR+NEW_CAP-1)
        self.assertEqual(len(self.transport.operations), 2)

    def test_duplicate_response_id_retains_unknown(self):
        g = self.make(duplicate=True)
        g.call('gpt-6-luna', 'task', 1, 'repair')
        with self.assertRaises(GatewayStop):
            g.call('gpt-6-luna', 'task', 2, 'repair')
        self.assertEqual(g.records()[1]['state'], 'unknown')
        self.assertGreater(g.totals()['held_nanousd'], 0)

    def test_qualification_401_expired_and_tariff_mismatch_fail_without_transport(self):
        for kind in ('401', 'expired', 'tariff'):
            q = qualification()
            if kind == '401':
                q['models']['gpt-6-luna'].update(available=False, access_http_status=401)
            elif kind == 'expired':
                q['valid_until_utc'] = '2026-12-03T07:30:00+00:00'
            else:
                q['models']['gpt-6-luna']['prices']['output_nanousd_per_token'] = 0
            t = MockTransport(self.root)
            with self.assertRaises(GatewayStop):
                Gateway(self.root, frozen=frozen, frozen_sha256=FROZEN_SHA,
                        transport=t, qualification=q, clock=lambda: AT)
            self.assertEqual(t.operations, [])

    def test_source_and_persistent_campaign_identity(self):
        g = self.make()
        with self.assertRaises(GatewayStop):
            Gateway(self.root, frozen=frozen, frozen_sha256='0'*64,
                    transport=self.transport, qualification=qualification(), clock=lambda: AT)
        q = qualification()
        q['verified_utc'] = '2026-12-03T07:01:00+00:00'
        with self.assertRaises(GatewayStop):
            Gateway(self.root, frozen=frozen, frozen_sha256=FROZEN_SHA,
                    transport=self.transport, qualification=q, clock=lambda: AT)


if __name__ == '__main__':
    unittest.main()
