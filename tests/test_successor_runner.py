"""Data-only three-turn sessions retain actual delivery and missing outcomes."""
from copy import deepcopy
import json
import unittest

from matched_v2 import runner


class FixtureEngine:
    @staticmethod
    def public_case(case):
        return dict(spec='Buy four units; debit notional and fee.', inputs=dict(cash='1000'),
            program=deepcopy(case['program']), allowed_edits=dict(KEEP=None, EDIT_FEE=dict(stage='fee',expression='2')),
            original_output=dict(closing_cash='596',residual='0'))

    @staticmethod
    def inspection_stages(case):
        return ('notional','fee')

    @staticmethod
    def program_for_edit(case, edit):
        program=deepcopy(case['program'])
        if edit=='EDIT_FEE':
            program['fee']='2'
        return program

    @staticmethod
    def inspect_case(case, stage):
        return dict(stage=stage,expression=case['program'][stage],value='404' if stage=='notional' else case['program']['fee'])

    @staticmethod
    def execute_public(case, edit):
        fee=FixtureEngine.program_for_edit(case,edit)['fee']
        return dict(closing_cash='594' if fee=='2' else '596',closing_wealth='1000' if fee=='2' else '1002',residual='0' if fee=='2' else '2')


def case():
    return dict(id='PUBLIC_SMOKE_1',program=dict(notional='404',fee='0'),
                probes=['NEVER_EXPOSE_PRIVATE_PROBE'],reference='NEVER_EXPOSE_REFERENCE')


def manifest():
    config=dict(max_input_tokens=3584,max_output_tokens=2048,reasoning=dict(effort='low'))
    return dict(study_id='matched-successor-test',models={name:deepcopy(config) for name in ('gpt-6-luna','gpt-6.2-sol')},
        primary_model='gpt-6-luna',arms=list(runner.ARMS),repetitions=1,
        limits=dict(calls_per_arm=3,seconds_per_arm=120,request_seconds=30))


def envelope(value, model='gpt-6-luna', state='complete'):
    return dict(id='resp_public_test',model=model,status='completed',
        output=[dict(type='message',role='assistant',status='completed',
            content=[dict(type='output_text',text=json.dumps(value))])],
        _dispatch=dict(mode='scripted_mock',status=state,usage=dict(input_tokens=1107,output_tokens=145,
            cached_input_tokens=0,short_cache_write_tokens=1104,long_cache_write_tokens=0),
            settled_nanousd=210800,reserved_nanousd=404750,latency_seconds=.25))


def provider(arm, *, model='gpt-6-luna', provisional='EDIT_FEE', final='EDIT_FEE', special=None):
    captured=[]
    def dispatch(payload,context):
        captured.append((deepcopy(payload),deepcopy(context)))
        i=len(captured)
        choice=dict(stage='fee' if arm in ('inspection','combined') else 'NOOP') if i==1 else dict(edit=provisional if i==2 else final)
        if special:
            result=special(i,choice)
            if result is not None:
                return result
        return envelope(choice,model)
    return captured,dispatch


class SuccessorRunnerTests(unittest.TestCase):
    def run_session(self, arm='combined', **options):
        calls,dispatch=provider(arm,**{key:options.pop(key) for key in list(options) if key in ('model','provisional','final','special')})
        result=runner.run_arm(case(),arm,1,manifest(),dispatch,engine=FixtureEngine,**options)
        return calls,result

    def test_every_model_and_method_gets_three_isolated_turns_and_real_delivery(self):
        ids=set()
        for model in manifest()['models']:
            for arm in runner.ARMS:
                calls,dispatch=provider(arm,model=model)
                record=runner.run_arm(case(),arm,1,manifest(),dispatch,model=model,engine=FixtureEngine)
                self.assertEqual(record['status'],'complete')
                self.assertEqual(record['model'],model)
                self.assertEqual(len(calls),3)
                self.assertEqual(record['final_program'],dict(notional='404',fee='2'))
                self.assertNotIn(record['session_id'],ids)
                ids.add(record['session_id'])
                for payload,context in calls:
                    self.assertEqual(payload['model'],model)
                    self.assertEqual(payload['max_output_tokens'],2048)
                    self.assertEqual(payload['reasoning'],dict(effort='low'))
                    self.assertTrue(0<context['remaining_seconds']<=30)
                    self.assertEqual(context['phase'],'evaluation')
                for key,turn,visible in [('stage_delivery',2,arm in ('inspection','combined')),
                                         ('execution_delivery',3,arm in ('execution','combined'))]:
                    delivery=record[key]
                    self.assertEqual(delivery['status'],'delivered' if visible else 'masked_noop')
                    self.assertEqual(delivery['delivered_on_turn'],turn)
                    self.assertEqual(delivery['request_sha256'],record['turns'][turn-1]['request_sha256'])
                    self.assertEqual(len(delivery['receipt'].encode()),1024)
                    self.assertIn(delivery['receipt'],record['turns'][turn-1]['delivered_receipts'])
                    receipt=json.loads(delivery['receipt'])
                    self.assertEqual(bool(receipt['data']),visible)
                # Internal original/provisional outputs never become masked observations.
                if arm=='direct':
                    self.assertNotIn('"value"',calls[1][0]['input'][-1]['content'])
                    self.assertNotIn('594',calls[2][0]['input'][-1]['content'])

    def test_keep_on_final_restores_original_and_repeated_edit_retains_provisional(self):
        _,record=self.run_session(final='KEEP')
        self.assertEqual(record['provisional_program']['fee'],'2')
        self.assertEqual(record['final_program']['fee'],'0')
        _,record=self.run_session(final='EDIT_FEE')
        self.assertEqual(record['final_program'],record['provisional_program'])

    def test_private_fields_never_enter_requests_or_inspection(self):
        calls,record=self.run_session()
        text=json.dumps(calls)
        self.assertNotIn('NEVER_EXPOSE',text)
        self.assertNotIn('probes',text)
        self.assertNotIn('reference',text)
        original=json.loads(record['stage_delivery']['receipt'])['data']
        self.assertEqual(original['value'],'0')

    def test_priced_invalid_or_incomplete_ends_one_assignment_without_global_stop(self):
        for kind in ('invalid_response','incomplete'):
            def special(i,value):
                if i!=2:
                    return None
                response=envelope(value,state='invalid_response' if kind=='invalid_response' else 'complete')
                if kind=='incomplete':
                    response['status']='incomplete'
                return response
            calls,record=self.run_session(special=special)
            self.assertEqual(len(calls),2)
            self.assertEqual(record['status'],'invalid_response')
            self.assertFalse(record['stop_dispatch'])
            self.assertIsNone(record['final_action'])
            self.assertEqual(record['turns'][1]['response']['_dispatch']['settled_nanousd'],210800)
            self.assertEqual(record['stage_delivery']['status'],'delivered')
            self.assertEqual(record['execution_delivery']['status'],'not_reached')

    def test_uncertain_dispatch_preserves_receipt_and_stops_globally(self):
        class Unknown(ValueError):
            code='billing_unknown'
            receipt=dict(mode='live',status='unknown',reserved_nanousd=400000)
        def dispatch(payload,context):
            raise Unknown()
        record=runner.run_arm(case(),'direct',1,manifest(),dispatch,engine=FixtureEngine)
        self.assertEqual(record['status'],'unknown')
        self.assertTrue(record['stop_dispatch'])
        self.assertIsNone(record['final_program'])
        self.assertEqual(record['turns'][0]['response']['receipt']['reserved_nanousd'],400000)
        self.assertEqual([t['status'] for t in record['turns']],['unknown','not_run','not_run'])

    def test_unrecognized_dispatch_accounting_is_unknown(self):
        def special(i,value):
            response=envelope(value)
            response['_dispatch']['status']='unknown'
            return response
        calls,record=self.run_session(special=special)
        self.assertEqual(len(calls),1)
        self.assertTrue(record['stop_dispatch'])

    def test_smoke_and_evaluation_have_distinct_request_identity(self):
        _,smoke=self.run_session(phase='smoke')
        _,evaluation=self.run_session()
        self.assertNotEqual(smoke['session_id'],evaluation['session_id'])
        self.assertNotEqual(smoke['turns'][0]['operation_id'],evaluation['turns'][0]['operation_id'])

    def test_cancelled_session_never_dispatches(self):
        calls,record=self.run_session(cancelled=lambda:True)
        self.assertFalse(calls)
        self.assertEqual(record['status'],'cancelled')

    def test_deadline_after_final_response_keeps_cost_and_marks_missing(self):
        times=iter([0,0,1,1,2,2,121,121])
        calls,record=self.run_session(clock=lambda:next(times))
        self.assertEqual(len(calls),3)
        self.assertEqual(record['status'],'timeout')
        self.assertIsNone(record['final_action'])
        self.assertEqual(record['turns'][-1]['response']['_dispatch']['settled_nanousd'],210800)

    def test_duplicate_fields_and_unlisted_actions_rejected(self):
        schema=runner.schema(3,'direct',('fee',),('KEEP','EDIT_FEE'))
        for text in ('{"edit":"KEEP","edit":"EDIT_FEE"}','{"edit":"EXECUTE_SHELL"}',''):
            response=envelope(dict(edit='KEEP'))
            response['output'][0]['content'][0]['text']=text
            with self.assertRaises(ValueError):
                runner.parse_response(response,schema,'gpt-6-luna')

    def test_two_model_smoke_reaches_finals_through_real_cache_aware_adapter(self):
        import base64
        from datetime import datetime,timedelta,timezone
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from matched_v2 import cases,transport
        m=manifest()
        for config in m['models'].values():
            config['prices']=dict(ordinary_input_nanousd_per_token=100,cached_input_nanousd_per_token=10,
                short_cache_write_nanousd_per_token=125,long_cache_write_nanousd_per_token=250,
                output_nanousd_per_token=500,input_count_nanousd_per_request=0)
        requests=[]
        def provider(kind,request,timeout,cancelled):
            requests.append(kind)
            serial=str(len(requests))
            if kind=='count':
                body=dict(object='response.input_tokens',input_tokens=1107)
            else:
                schema=request['text']['format']['schema']
                key=schema['required'][0]
                choice=schema['properties'][key]['enum'][0]
                body=envelope({key:choice},request['model'])
                body.pop('_dispatch')
                body.update(id='resp_successor_runner_'+serial,service_tier='default',
                    usage=dict(input_tokens=1107,output_tokens=145,total_tokens=1252,
                        input_tokens_details=dict(cached_tokens=0,cache_write_tokens=1104,
                            cache_write_tokens_details=dict(ttl_30m_tokens=1104,ttl_12h_tokens=0)),
                        output_tokens_details=dict(reasoning_tokens=126)))
            raw=transport.canonical(body)
            return dict(status=200,request_id='req_successor_runner_'+serial,fault=None,
                raw=base64.b64encode(raw).decode(),latency_seconds=.01)
        with TemporaryDirectory() as temporary:
            dispatch=transport.make_mock_dispatch(Path(temporary)/'campaign',provider,
                project_id='proj_runner',allocation_nanousd=20000000000,prior_exposure_nanousd=404750,
                deadline_utc=(datetime.now(timezone.utc)+timedelta(minutes=10)).isoformat(),
                manifest_sha256='a'*64,price_receipt_sha256='b'*64,models=m['models'],
                phase_limits={phase:{model:24 for model in m['models']} for phase in ('smoke','evaluation')})
            try:
                for original,model,arm,rep in runner.assignment_order(cases.smoke_packet(),m,'smoke'):
                    record=runner.run_arm(original,arm,rep,m,dispatch,model=model,phase='smoke',engine=cases)
                    self.assertEqual(record['status'],'complete')
                    self.assertTrue(all(t['response']['_dispatch']['usage']['short_cache_write_tokens']==1104
                                        for t in record['turns']))
                totals=dispatch.totals()
            finally:
                dispatch.close()
        self.assertEqual(requests.count('count'),48)
        self.assertEqual(requests.count('generate'),48)
        self.assertEqual(totals['simulated_model_calls'],48)
        self.assertEqual(totals['held_nanousd'],0)
        self.assertEqual(totals['settled_nanousd'],48*210800)

    def test_real_case_engine_completes_every_model_method_and_case_without_hidden_inputs(self):
        from matched_v2 import cases
        packet=cases.make_packet(b"synthetic-runner-integration-only".ljust(32,b"."))
        for original, model, arm, repetition in runner.assignment_order(packet,manifest(),"evaluation"):
            captured=[]
            def dispatch(payload,context):
                captured.append(deepcopy(payload))
                stage=cases.inspection_stages(original)[0] if arm in ("inspection","combined") else "NOOP"
                value=dict(stage=stage) if len(captured)==1 else dict(edit="KEEP")
                return envelope(value,model)
            record=runner.run_arm(original,arm,repetition,manifest(),dispatch,model=model,engine=cases)
            self.assertEqual(record['status'],'complete')
            self.assertEqual(len(captured),3)
            self.assertEqual(record['final_program'],original['program'])
            self.assertEqual(record['provisional_output'],cases.execute_public(original,'KEEP'))
            for request in captured:
                task=json.loads(request['input'][0]['content'])['task']
                self.assertEqual(set(task),{'spec','inputs','program','allowed_edits','original_output'})
                self.assertNotIn('probes',task)
                self.assertNotIn('defective',task)

    def test_order_is_complete_and_counterbalances_methods_and_models(self):
        packet=[case(), dict(case(),id="PUBLIC_SMOKE_2")]
        for phase in ("smoke","evaluation"):
            order=runner.assignment_order(packet,manifest(),phase)
            keys=[(c["id"],model,arm,rep) for c,model,arm,rep in order]
            self.assertEqual(len(keys),16)
            self.assertEqual(len(set(keys)),16)
            self.assertEqual([arm for _,_,arm,_ in order[:8:2]],list(runner.ARMS))
            self.assertEqual([arm for _,_,arm,_ in order[8::2]],list(runner.ARMS[1:]+runner.ARMS[:1]))
            self.assertEqual([model for _,model,_,_ in order[:4]],
                             ["gpt-6-luna","gpt-6.2-sol","gpt-6.2-sol","gpt-6-luna"])
            self.assertEqual([arm for _,_,arm,_ in order[:2]],["direct","direct"])
        with self.assertRaisesRegex(ValueError,"duplicate_case"):
            runner.assignment_order([case(),case()],manifest(),"evaluation")

    def test_less_than_qualified_output_allowance_rejected(self):
        m=manifest()
        m['models']['gpt-6-luna']['max_output_tokens']=256
        with self.assertRaisesRegex(ValueError,'output_allowance'):
            runner.run_arm(case(),'direct',1,m,lambda *_:None,engine=FixtureEngine)


if __name__=='__main__':
    unittest.main()
