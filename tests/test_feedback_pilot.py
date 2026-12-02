"""Public dummy tests for the proposed model pilot. No private packet or provider."""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

ROOT=Path(__file__).resolve().parents[1]
HERE=ROOT/'experiments/feedback-pilot-v1'
spec=importlib.util.spec_from_file_location('qualified_feedback_pilot',HERE/'pilot.py')
p=importlib.util.module_from_spec(spec);spec.loader.exec_module(p)
g=p


def case():
    return dict(id='public-dummy',family='bps_fee',classification='defective',
                inputs=dict(cash='1000',notional='200',fee_bps='25'),
                program=dict(operation='bps_fee',rule='percent'))


class FeedbackPilotTests(unittest.TestCase):
    def test_exact_matched_request_and_no_hidden_metadata(self):
        c=case()
        b,v=(p.request(c,m) for m in ('masked','verifier'))
        x,y=(json.loads(r['input'][0]['content'][0]['text']) for r in (b,v))
        self.assertTrue(all(r['status']=='mask' for r in x['feedback']))
        self.assertTrue(any(r['status']=='fail' for r in y['feedback']))
        x.pop('feedback');y.pop('feedback')
        self.assertEqual(x,y)
        b['input']=[];v['input']=[]
        self.assertEqual(b,v)
        c.update(expected='PRIVATE',classification='clean',family='anything',id='SECRET')
        self.assertEqual(p.model_view(c,p.feedback(c)),p.model_view(case(),p.feedback(case())))
        self.assertEqual(b['tools'],[])
        self.assertTrue(b['text']['format']['strict'])

    def test_visible_contract_values_and_reject_code(self):
        self.assertEqual(p.execute({'operation':'bps_fee','rule':'bps'},case()['inputs']),{'fee':'0.5','cash':'799.5'})
        self.assertEqual(p.execute(case()['program'],case()['inputs']),{'fee':'50','cash':'750'})
        for program in [dict(operation='python',rule='exec'),dict(operation='bps_fee',rule='bps',code='print(1)')]:
            with self.assertRaises(ValueError):p.execute(program,case()['inputs'])

    def test_persistent_budget_caps_count_and_restart(self):
        with TemporaryDirectory() as td:
            db=Path(td)/'ledger.sqlite'
            ledger=p.BudgetLedger(db,500000)
            held=ledger.reserve('first',600)
            with self.assertRaises(ValueError):ledger.reserve('second',600)
            ledger.close()
            replay=p.BudgetLedger(db,500000)
            self.assertEqual(replay.totals()['held_nanousd'],held)
            with self.assertRaises((ValueError,sqlite3.Error)):replay.reserve('first',1)
            with self.assertRaises(ValueError):replay.settle('first',{'input_tokens':599,'output_tokens':40,'cached_input_tokens':0})
            self.assertEqual(replay.totals()['held_nanousd'],held)
            cost=replay.settle('first',{'input_tokens':600,'output_tokens':40,'cached_input_tokens':0})
            self.assertEqual(cost,80000)
            self.assertEqual(replay.totals()['held_nanousd'],0)
            replay.close()
            with self.assertRaises(ValueError):p.BudgetLedger(db,600000)

    def test_uncertain_delivery_and_cancellation_keep_reservation(self):
        with TemporaryDirectory() as td:
            ledger=p.BudgetLedger(Path(td)/'ledger.sqlite')
            amount=ledger.reserve('uncertain',600)
            for raw,status in [(b'',200),(b'{',200),(b'{}',503)]:
                with self.assertRaises((ValueError,KeyError)):
                    p.reconcile_response(raw,'bps_fee',ledger,'uncertain',status)
                self.assertEqual(ledger.totals()['held_nanousd'],amount)
            try:raise KeyboardInterrupt()
            except KeyboardInterrupt:pass
            ledger.close()
            replay=p.BudgetLedger(Path(td)/'ledger.sqlite')
            self.assertEqual(replay.totals()['held_nanousd'],amount)
            replay.close()

    def test_byte_boundaries_and_oversized_tool_like_arguments(self):
        raw=p.mock_response(case(),0)
        for size in (p.MAX_RESPONSE_BYTES-1,p.MAX_RESPONSE_BYTES):
            accepted=raw+b' '*(size-len(raw))
            decision,usage=p.validate_response(accepted,'bps_fee')
            self.assertTrue(decision['abstain'])
        with self.assertRaisesRegex(ValueError,'response_too_large'):
            p.validate_response(raw+b' '*(p.MAX_RESPONSE_BYTES+1-len(raw)),'bps_fee')
        envelope=json.loads(raw)
        result=json.loads(envelope['output'][0]['content'][0]['text'])
        result['rule']='x'*20000
        envelope['output'][0]['content'][0]['text']=json.dumps(result)
        with self.assertRaises(ValueError):p.validate_response(p.canonical(envelope),'bps_fee')

    def test_usage_settles_before_invalid_or_incomplete_decision(self):
        for mutation in ('incomplete','malformed'):
            with TemporaryDirectory() as td:
                ledger=p.BudgetLedger(Path(td)/'ledger.sqlite');ledger.reserve('x',600)
                envelope=json.loads(p.mock_response(case(),0))
                if mutation=='incomplete':envelope['status']='incomplete'
                else:envelope['output'][0]['content'][0]['text']='{}'
                result=p.reconcile_response(p.canonical(envelope),'bps_fee',ledger,'x')
                self.assertEqual(result['status'],'invalid_response')
                self.assertEqual((ledger.totals()['settled_nanousd'],ledger.totals()['held_nanousd']),(80000,0))
                ledger.close()

    def test_missing_or_malformed_usage_is_not_zero(self):
        for usage in (None,{}, {'input_tokens':600,'output_tokens':40,'total_tokens':1,'input_tokens_details':{'cached_tokens':0},'output_tokens_details':{'reasoning_tokens':0}}):
            with TemporaryDirectory() as td:
                ledger=p.BudgetLedger(Path(td)/'ledger.sqlite');held=ledger.reserve('x',600)
                envelope=json.loads(p.mock_response(case(),0));envelope['usage']=usage
                with self.assertRaises((ValueError,KeyError,TypeError)):
                    p.reconcile_response(p.canonical(envelope),'bps_fee',ledger,'x')
                self.assertEqual(ledger.totals()['held_nanousd'],held)
                ledger.close()

    def test_parameter_or_price_mutation_fails_closed(self):
        manifest=p.read(HERE/'manifest.json')
        for mutate in [lambda m:m['model'].update(id='unknown'),lambda m:m.update(authorized_usd=5),
                       lambda m:m['prices'].update(output_nanousd_per_token=0),lambda m:m['parameters'].update(tools=[{}])]:
            changed=deepcopy(manifest);mutate(changed)
            with self.assertRaises(ValueError):p.manifest_valid(changed)


if __name__=='__main__':unittest.main()
