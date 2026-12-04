"""Saved HTTP-shaped mock records only; no provider or network dependency."""
import base64
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from provider.audit import audit_gateway, recompute_usage, PRIOR, INPUT_CAP, OUTPUT_CAP


def encode(x):
    return json.dumps(x, sort_keys=True, separators=(',', ':')).encode()


class AuditTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name)/'saved.sqlite3'
        db = sqlite3.connect(self.path)
        db.execute('CREATE TABLE header(singleton INTEGER PRIMARY KEY,identity BLOB)')
        db.execute('CREATE TABLE calls(model TEXT,assignment TEXT,turn INTEGER,state TEXT,reserved INTEGER,settled INTEGER,counted INTEGER,record BLOB)')
        names = ('ordinary_input_nanousd_per_token', 'cached_input_nanousd_per_token',
                 'short_cache_write_nanousd_per_token', 'long_cache_write_nanousd_per_token', 'output_nanousd_per_token')
        self.configs = {m: dict(prices=dict(zip(names, rates), input_count_nanousd_per_request=0),
            max_input_tokens=INPUT_CAP, max_output_tokens=OUTPUT_CAP)
            for m, rates in [('gpt-6-luna', (100,10,125,250,500)), ('gpt-6.2-sol', (2000,100,2500,5000,10000))]}
        db.execute('INSERT INTO header VALUES(1,?)', (encode(dict(mode='offline_mock',prior_nanousd=PRIOR,
            new_cap_nanousd=18_450_432_000,total_cap_nanousd=20_000_000_000,configs=self.configs)),))
        # 100 input: 60 ordinary, 10 cached, 10 short writes, 20 long writes.
        usage = dict(input_tokens=100,output_tokens=20,total_tokens=120,
            input_tokens_details=dict(cached_tokens=10,cache_write_tokens=30,
                cache_write_tokens_details=dict(ttl_30m_tokens=10,ttl_12h_tokens=20)),
            output_tokens_details=dict(reasoning_tokens=5))
        raw = encode(dict(model='gpt-6-luna',id='resp_private',usage=usage,
                          output=[dict(text='PRIVATE_SENTINEL_NEVER_EXPORT')]))
        normalized, self.amount = recompute_usage(raw, 'gpt-6-luna', 100)
        reservation = 100*250+OUTPUT_CAP*500
        record = dict(model='gpt-6-luna',assignment='PRIVATE_ASSIGNMENT',turn=1,state='complete',
            reserved_nanousd=reservation,settled_nanousd=self.amount,counted_input=100,
            generation_dispatched=True,raw_response_base64=base64.b64encode(raw).decode(),
            raw_response_sha256=hashlib.sha256(raw).hexdigest(),usage=normalized,
            count_raw_sha256=None)
        self.record = record
        db.execute('INSERT INTO calls VALUES(?,?,?,?,?,?,?,?)',
            ('gpt-6-luna','PRIVATE_ASSIGNMENT',1,'complete',reservation,self.amount,100,encode(record)))
        unknown = dict(model='gpt-6.2-sol',assignment='other',turn=1,state='unknown',
            reserved_nanousd=100*5000+OUTPUT_CAP*10000,settled_nanousd=None,counted_input=100,
            generation_dispatched=True,raw_response_base64=None,raw_response_sha256=None,usage=None)
        self.held = unknown['reserved_nanousd']
        db.execute('INSERT INTO calls VALUES(?,?,?,?,?,?,?,?)',
            ('gpt-6.2-sol','other',1,'unknown',self.held,None,100,encode(unknown)))
        unsent = dict(model='gpt-6-luna',assignment='long',turn=1,state='unsent',
            reserved_nanousd=INPUT_CAP*250+OUTPUT_CAP*500,settled_nanousd=0,counted_input=INPUT_CAP+1,
            generation_dispatched=False,raw_response_base64=None,raw_response_sha256=None,usage=None)
        db.execute('INSERT INTO calls VALUES(?,?,?,?,?,?,?,?)',
            ('gpt-6-luna','long',1,'unsent',unsent['reserved_nanousd'],0,INPUT_CAP+1,encode(unsent)))
        db.commit()
        db.close()

    def tearDown(self):
        self.temp.cleanup()

    def test_independent_read_only_recompute_and_private_export(self):
        before = self.path.read_bytes()
        result = audit_gateway(self.path)
        self.assertTrue(result['passed'], result['discrepancies'])
        self.assertEqual(result['totals']['settled_nanousd'], self.amount)
        self.assertEqual(result['totals']['held_nanousd'], self.held)
        self.assertEqual(result['totals']['total_exposure_nanousd'], PRIOR+self.amount+self.held)
        self.assertEqual(result['totals']['calls_reserved'], 3)
        self.assertEqual(result['totals']['unsent'], 1)
        self.assertEqual(result['totals']['generation_dispatched'], 2)
        self.assertEqual(self.path.read_bytes(), before)
        text = json.dumps(result)
        for private in ('PRIVATE_SENTINEL_NEVER_EXPORT', 'PRIVATE_ASSIGNMENT', 'resp_private', 'raw_response_base64'):
            self.assertNotIn(private, text)

    def test_tampered_normalized_usage_detected_against_original_raw(self):
        record = dict(self.record, usage=dict(self.record['usage'], output_tokens=25))
        with sqlite3.connect(self.path) as db:
            db.execute('UPDATE calls SET record=? WHERE assignment=?', (encode(record),'PRIVATE_ASSIGNMENT'))
        result = audit_gateway(self.path)
        self.assertFalse(result['passed'])
        self.assertIn('raw_vs_normalized_usage', [i['code'] for i in result['discrepancies']])

    def test_tampered_settlement_and_campaign_total_detected(self):
        record = dict(self.record, settled_nanousd=self.amount+1)
        with sqlite3.connect(self.path) as db:
            db.execute('UPDATE calls SET settled=?,record=? WHERE assignment=?',
                       (self.amount+1,encode(record),'PRIVATE_ASSIGNMENT'))
        result = audit_gateway(self.path, {'settled_nanousd': self.amount})
        codes = [i['code'] for i in result['discrepancies']]
        self.assertIn('raw_vs_settled_cost', codes)
        self.assertIn('campaign_total_settled_nanousd', codes)

    def test_reasoning_is_subset_of_output_not_extra_bill(self):
        self.assertEqual(self.amount, 60*100+10*10+10*125+20*250+20*500)


if __name__ == '__main__':
    unittest.main()
