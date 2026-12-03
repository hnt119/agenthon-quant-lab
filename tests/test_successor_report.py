"""Only a verified closed evaluation can produce the empirical report."""
from copy import deepcopy
import gzip
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from matched_v2 import analysis,audit,cases,reference,runner
from scripts import report_successor_repair as reporting


def configuration():
    model=dict(max_input_tokens=3584,max_output_tokens=2048,reasoning=dict(effort='low'),
        prices=dict(ordinary_input_nanousd_per_token=100,cached_input_nanousd_per_token=10,
            short_cache_write_nanousd_per_token=125,long_cache_write_nanousd_per_token=250,
            output_nanousd_per_token=500,input_count_nanousd_per_request=0))
    return dict(study_id='matched-financial-repair-v2',models={name:deepcopy(model) for name in ('gpt-6-luna','gpt-6.2-sol')},
        arms=list(runner.ARMS),repetitions=1,limits=dict(calls_per_arm=3,seconds_per_arm=120,request_seconds=30),
        analysis=dict(primary_model='gpt-6-luna',draws=100,seed=61427,minimum_gain_pp=10,
            minimum_preservation=.95,maximum_regression=.05),prior_exposure_nanousd=404750,
        allocation_nanousd=20000000000)


class SuccessorReportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # These invented live-shaped claims exist only in temporary unit fixtures.
        # They prove the renderer's checks and never form research observations.
        cls.manifest=configuration()
        packets=dict(smoke=cases.smoke_packet(),evaluation=cases.make_packet(b'public-report-test-data-only-v2!!'.ljust(32,b'.')))
        cls.manifest['packet_sha256']={phase:audit.digest(packet) for phase,packet in packets.items()}
        cls.manifest['order_sha256']={phase:audit.digest([(case['id'],model,arm,rep) for case,model,arm,rep
            in runner.assignment_order(packet,cls.manifest,phase)]) for phase,packet in packets.items()}
        cls.reports={};serial=0;cumulative=0
        first=next(case for case in packets['evaluation'] if case['defective'])
        cls.first_defect=first['id']
        for phase,packet in packets.items():
            records=[]
            for case,model,arm,rep in runner.assignment_order(packet,cls.manifest,phase):
                def dispatch(request,context):
                    nonlocal serial
                    serial+=1
                    schema=request['text']['format']['schema'];key=schema['required'][0]
                    value=schema['properties'][key]['enum'][0] if key=='stage' else 'KEEP'
                    # A negative inspection/direct difference tests neutral example selection.
                    if key=='edit' and phase=='evaluation' and case['id']==cls.first_defect and arm=='direct':
                        value=next(edit for edit in case['allowed_edits'] if reference.grade(case,edit)['correct'])
                    body=dict(id='resp_report_test_'+str(serial),model=model,status='completed',service_tier='default',tools=[],
                        output=[dict(type='message',role='assistant',status='completed',content=[dict(type='output_text',text=json.dumps({key:value}))])],
                        usage=dict(input_tokens=10,output_tokens=2,total_tokens=12,input_tokens_details=dict(cached_tokens=0),
                            output_tokens_details=dict(reasoning_tokens=1)))
                    _,usage,cost=audit.billed(audit.canonical(body),200,model,cls.manifest['models'][model],10)
                    return dict(body,_dispatch=dict(mode='live',status='complete',model_calls=1,simulated_model_calls=0,
                        operation_id=context['operation_id'],phase=phase,model=model,request_sha256=audit.digest(request),
                        usage=usage,counted_input=10,reserved_nanousd=2000000,settled_nanousd=cost,latency_seconds=.01))
                records.append(runner.run_arm(case,arm,rep,cls.manifest,dispatch,engine=cases,model=model,phase=phase,clock=lambda:0))
            phase_cost=sum(turn['response']['_dispatch']['settled_nanousd'] for row in records for turn in row['turns'])
            cumulative+=phase_cost
            checked=dict(status='passed',mode='live',phase=phase,authenticated_records=True,
                records_sha256=audit.digest(records),manifest_sha256=audit.digest(cls.manifest),held_nanousd=0,
                settled_nanousd=cumulative)
            cls.reports[phase]=analysis.score(packet,records,cls.manifest,audit_result=checked,phase=phase)
        cls.closure=dict(status='closed',mode='live',phase_scores={phase:audit.digest(report) for phase,report in cls.reports.items()},
            totals=dict(mode='live',settled_nanousd=cumulative,held_nanousd=0,actual_model_calls=serial,
                prior_exposure_nanousd=404750,total_exposure_nanousd=404750+cumulative))

    def setUp(self):
        self.temp=TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);self.package=self.root/'package';self.package.mkdir()
        for phase,report in self.reports.items():
            (self.package/(phase+'.json.gz')).write_bytes(gzip.compress(audit.canonical(report),mtime=0))
        (self.package/'closure.json').write_bytes(audit.canonical(self.closure))
        self.manifest_path=self.root/'manifest.json';self.manifest_path.write_bytes(audit.canonical(self.manifest))

    def test_closed_gzip_package_produces_eight_rows_and_replayable_evidence(self):
        out=self.root/'report'
        receipt=reporting.render(self.package,out,self.manifest_path,'a'*40)
        self.assertEqual(receipt['status'],'passed')
        public=reporting.read(out/'public.json')
        self.assertEqual(len(public['rows']),8)
        self.assertEqual(len(public['secondary']),7)
        self.assertEqual(public['worked_example']['case_id'],self.first_defect)
        self.assertEqual(len(public['worked_example']['methods']),8)
        self.assertLess(public['primary']['repair_difference_pp'],0)
        self.assertEqual(public['invoice_usd'],None)
        self.assertTrue((out/'evaluation.json.gz').is_file())
        self.assertIn('did not meet every registered benefit criterion',(out/'README.md').read_text())
        self.assertNotIn('resp_report_test',(out/'public.json').read_text())
        self.assertNotIn(str(self.root),(out/'public.json').read_text())

    def test_mock_and_wrong_phase_exports_cannot_be_reported_as_evaluation(self):
        for field,value in [('mode','scripted_mock'),('phase','smoke')]:
            report=deepcopy(self.reports['evaluation']);report[field]=value
            (self.package/'evaluation.json.gz').write_bytes(gzip.compress(audit.canonical(report),mtime=0))
            with self.assertRaises(ValueError):
                reporting.render(self.package,self.root/('rejected-'+field),self.manifest_path)

    def test_corrupt_final_score_and_closure_are_rejected_before_output(self):
        report=deepcopy(self.reports['evaluation']);report['methods'][0]['repair']+=1
        (self.package/'evaluation.json.gz').write_bytes(gzip.compress(audit.canonical(report),mtime=0))
        with self.assertRaises(ValueError):
            reporting.render(self.package,self.root/'corrupt',self.manifest_path)
        self.assertFalse((self.root/'corrupt').exists())
        (self.package/'evaluation.json.gz').write_bytes(gzip.compress(audit.canonical(self.reports['evaluation']),mtime=0))
        closure=deepcopy(self.closure);closure['phase_scores']['evaluation']='0'*64
        (self.package/'closure.json').write_bytes(audit.canonical(closure))
        with self.assertRaisesRegex(ValueError,'closed_phase_identity'):
            reporting.render(self.package,self.root/'closure-corrupt',self.manifest_path)

    def test_configuration_mismatch_and_existing_destination_preserve_output(self):
        manifest=deepcopy(self.manifest);manifest['analysis']['seed']+=1
        self.manifest_path.write_bytes(audit.canonical(manifest))
        with self.assertRaisesRegex(ValueError,'manifest_commitment'):
            reporting.render(self.package,self.root/'config',self.manifest_path)
        out=self.root/'existing';out.mkdir();(out/'owner.txt').write_text('preserve')
        with self.assertRaisesRegex(ValueError,'new_output_required'):
            reporting.render(self.package,out,self.manifest_path)
        self.assertEqual((out/'owner.txt').read_text(),'preserve')

    def test_example_fallback_uses_first_registered_defect_and_does_not_choose_a_win(self):
        report=deepcopy(self.reports['evaluation'])
        for row in report['assignments']:
            row['final_correct']=False
        example=reporting.worked_example(report)
        self.assertEqual(example['case_id'],self.first_defect)
        self.assertEqual([row['arm'] for row in example['methods'][:4]],list(audit.ARMS))


if __name__=='__main__':unittest.main()
