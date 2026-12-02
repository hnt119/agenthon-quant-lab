"""Public synthetic tests for post-run grading, missingness and substitutions.

All values come from the developer fixtures in test_feedback_reference_audit.
No private study packet, answer file or model response is loaded by these tests.
"""
from copy import deepcopy
from hashlib import sha256
import base64
import json
import sqlite3
import tempfile
import importlib.util
from pathlib import Path
from unittest import TestCase

from test_feedback_reference_audit import toy_roster

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("feedback_scoring",ROOT/"scripts/score_feedback_pilot.py")
score=importlib.util.module_from_spec(spec)
spec.loader.exec_module(score)


def fixture():
    cases,refs=toy_roster()
    manifest=dict(study_id="public-scoring-fixture",repetitions=3,max_response_bytes=131072,
                  model=dict(id="fixture-model"),
                  prices=dict(ordinary_input_nanousd_per_token=100,cached_input_nanousd_per_token=10,
                              output_nanousd_per_token=500,reservation_input_nanousd_per_token=250),
                  analysis=dict(draws=10000,seed=602001,resampled_clusters=10,
                                rng="Python standard library random.Random"))
    rows=[]
    for slot in score.assignment(cases):
        case=next(c for c in cases if c['id']==slot['case_id'])
        program=refs[case['id']]['expected_program'] if slot['condition']=='verifier' else case['program']
        rows.append({**slot,'status':'complete','decision':{**program,'classification':case['classification'],'abstain':False},
                     'usage':dict(input_tokens=1,output_tokens=1,cached_input_tokens=0),
                     'settled_nanousd':600,'reserved_nanousd':256250,'counted_input':1,
                     'latency_seconds':0.25,'model_calls':0,'simulated_model_calls':1,'count_requests':1,'error':None,'response_id':'fixture-response',
                     'request_sha256':'a'*64,'response_sha256':None,'billing_tier':'default'})
    return cases,refs,rows,manifest


def missing(row,status):
    row.update(status=status,decision=None,usage=None,settled_nanousd=None,latency_seconds=None,billing_tier=None)
    if status=='not_run':
        row.update(model_calls=0,simulated_model_calls=0,count_requests=0,reserved_nanousd=0,counted_input=None)


class FeedbackScoringTests(TestCase):
    def test_known_exact_repairs_denominators_and_cluster_interval(self):
        cases,refs,rows,m=fixture()
        result=score.analyze(cases,refs,rows,m,mode='scripted_mock')
        self.assertEqual(result['assigned_slots'],120)
        self.assertEqual(result['primary']['difference_pp'],100)
        self.assertEqual(result['primary']['conditional_family_interval_pp'],[100,100])
        self.assertEqual(result['primary']['assigned_pairs'],30)
        self.assertEqual(result['primary']['complete_pairs'],30)
        self.assertEqual(result['primary']['discordances'],{'verifier_only':30})
        self.assertEqual(result['secondary_paired']['whole_task_difference_pp'],50)
        b,c=(result['conditions'][k] for k in ('masked','verifier'))
        self.assertEqual((b['repair'],c['repair'],b['final_correct'],c['final_correct']),(0,30,30,60))
        self.assertEqual((b['initial_defects'],b['initial_controls'],b['regression'],c['regression']),(30,30,0,0))
        self.assertEqual((b['model_calls'],c['model_calls'],result['actual_paid_usd']),(0,0,0))
        self.assertEqual(c['synthetic_resource_metrics']['model_calls'],60)
        self.assertIsNone(c['verified_correct_per_settled_list_dollar'])
        self.assertNotIn('developer-',str(result))
        self.assertNotIn('expected_output',str(result))

    def test_abstention_preserves_original_even_with_an_unused_rule(self):
        cases,refs,rows,m=fixture()
        for row in rows:
            row['decision']['abstain']=True
            row['decision']['classification']='unresolved'
        result=score.analyze(cases,refs,rows,m,mode='scripted_mock')
        self.assertEqual(result['primary']['difference_pp'],0)
        for arm in result['conditions'].values():
            self.assertEqual((arm['abstention'],arm['repair'],arm['regression'],arm['changed'],arm['final_correct']),
                             (60,0,0,0,30))
            self.assertEqual(arm['classification_correct'],0)

    def test_missing_outcomes_retain_slots_and_bounds(self):
        cases,refs,rows,m=fixture()
        defective=next(c['id'] for c in cases if c['classification']=='defective')
        for row in rows:
            if row['case_id']==defective and row['repetition']==0:
                missing(row,'unknown' if row['condition']=='verifier' else 'not_run')
        result=score.analyze(cases,refs,rows,m,mode='scripted_mock')
        self.assertEqual(result['primary']['complete_pairs'],29)
        self.assertAlmostEqual(result['primary']['difference_pp'],100*29/30)
        lower,upper=result['primary']['missing_outcome_bounds_pp']
        self.assertAlmostEqual(lower,100*28/30)
        self.assertEqual(upper,100)
        self.assertEqual(result['conditions']['verifier']['missing'],1)
        self.assertEqual(result['conditions']['verifier']['synthetic_resource_metrics']['held_nanousd'],256250)
        self.assertEqual(result['conditions']['verifier']['synthetic_resource_metrics']['unknown_usage_slots'],1)
        self.assertEqual(result['assigned_slots'],120)

    def test_invalid_reply_is_an_observed_failure_without_induced_clean_damage(self):
        cases,refs,rows,m=fixture()
        clean=next(c['id'] for c in cases if c['classification']=='clean')
        for row in rows:
            if row['case_id']==clean and row['condition']=='verifier' and row['repetition']==0:
                row.update(status='invalid_response',decision=None,error='malformed_json')
        result=score.analyze(cases,refs,rows,m,mode='scripted_mock')
        arm=result['conditions']['verifier']
        self.assertEqual((arm['assigned'],arm['complete'],arm['final_correct'],arm['regression'],arm['missing']),
                         (60,59,59,0,0))
        self.assertEqual(arm['status_counts']['invalid_response'],1)

    def test_clean_damage_and_false_alarm_are_separate_from_repairs(self):
        cases,refs,rows,m=fixture()
        case=next(c for c in cases if c['classification']=='clean')
        sibling=next(c for c in cases if c['family']==case['family'] and c['classification']=='defective')
        for row in rows:
            if row['case_id']==case['id'] and row['condition']=='verifier':
                row['decision']={**sibling['program'],'classification':'defective','abstain':False}
        result=score.analyze(cases,refs,rows,m,mode='scripted_mock')
        arm=result['conditions']['verifier']
        self.assertEqual((arm['regression'],arm['false_alarm'],arm['unnecessary_change']),(3,3,3))
        self.assertEqual(arm['repair'],30)
        self.assertAlmostEqual(result['secondary_paired']['clean_damage_difference_pp'],10)

    def test_source_identity_status_and_financial_corruption_are_rejected(self):
        for mutation in ('duplicate','missing','wrong_id','invalid_complete','nonfinal_decision','cost','usage','analysis','mock_live_call'):
            cases,refs,rows,m=fixture()
            if mutation=='duplicate': rows[1]=deepcopy(rows[0])
            elif mutation=='missing': rows.pop()
            elif mutation=='wrong_id': rows[0]['request_id']='b'*24
            elif mutation=='invalid_complete': rows[0]['decision']['operation']='shell'
            elif mutation=='nonfinal_decision': rows[0]['status']='unknown'
            elif mutation=='cost': rows[0]['settled_nanousd']=1
            elif mutation=='usage': rows[0]['usage']['cached_input_tokens']=2
            elif mutation=='analysis': m['analysis']['seed']=1
            elif mutation=='mock_live_call': rows[0]['model_calls']=1
            with self.subTest(mutation=mutation),self.assertRaises(ValueError):
                score.analyze(cases,refs,rows,m,mode='scripted_mock')

    def test_raw_response_cannot_be_replaced_with_a_different_final_or_usage(self):
        cases,refs,rows,m=fixture()
        row=rows[0]
        case=next(c for c in cases if c['id']==row['case_id'])
        envelope=dict(id='fixture-response',model='fixture-model',status='completed',service_tier='default',
                      output=[dict(type='message',role='assistant',status='completed',
                                   content=[dict(type='output_text',text=score.canonical(row['decision']).decode())])],
                      usage=dict(input_tokens=1,output_tokens=1,total_tokens=2,
                                 input_tokens_details=dict(cached_tokens=0),output_tokens_details=dict(reasoning_tokens=1)))
        raw=score.canonical(envelope)
        row['response_sha256']=sha256(raw).hexdigest()
        score.response_decision(raw,row,case,m)
        bad=deepcopy(row);bad['decision']['classification']='unresolved'
        with self.assertRaisesRegex(ValueError,'record_decision_substitution'):
            score.response_decision(raw,bad,case,m)
        bad=deepcopy(row);bad['usage']['output_tokens']=2
        with self.assertRaisesRegex(ValueError,'record_usage_substitution'):
            score.response_decision(raw,bad,case,m)
        bad=deepcopy(row);bad['response_sha256']='f'*64
        with self.assertRaisesRegex(ValueError,'response_commitment'):
            score.response_decision(raw,bad,case,m)
        envelope['status']='incomplete'
        raw=score.canonical(envelope);row['response_sha256']=sha256(raw).hexdigest()
        with self.assertRaisesRegex(ValueError,'incomplete_response_claim'):
            score.response_decision(raw,row,case,m)


class CapturedReplayTests(TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name).resolve()
        self.private=self.root/"private"
        self.capture=self.root/"capture"
        self.private.mkdir(mode=0o700)
        self.capture.mkdir(mode=0o700)
        (self.capture/"requests").mkdir(mode=0o700)
        self.cases,self.refs,rows,_=fixture()
        production=ROOT/"experiments/feedback-pilot-v1"
        spec=importlib.util.spec_from_file_location("offline_pilot_request_fixture",production/"pilot.py")
        pilot=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(pilot)
        self.manifest=json.loads((production/"manifest.json").read_bytes())
        salt="0123456789abcdef"*4
        self.write(self.private/"cases.json",dict(schema_version=1,commitment_salt=salt,cases=self.cases))
        self.write(self.private/"references.json",dict(schema_version=1,references=list(self.refs.values())))
        self.manifest['private_commitments']=dict(
            cases_sha256=sha256((self.private/"cases.json").read_bytes()).hexdigest(),
            references_sha256=sha256((self.private/"references.json").read_bytes()).hexdigest(),
            case_commitments=[dict(id=c['id'],sha256=sha256(bytes.fromhex(salt)+score.canonical(c)).hexdigest()) for c in self.cases])
        self.manifest_path=production/"manifest.json"
        # The audit binds the real public gateway next to the manifest. The
        # temporary manifest is passed via a separate adjacent public-code copy.
        self.code=self.root/"public-code"
        self.code.mkdir()
        for name in ("gateway.py","prompt.txt"):
            (self.code/name).write_bytes((production/name).read_bytes())
        self.manifest_path=self.code/"manifest.json"
        self.write(self.manifest_path,self.manifest)
        mh=sha256(self.manifest_path.read_bytes()).hexdigest()
        slots=[]
        self.rows=rows
        for row in self.rows:
            case=next(c for c in self.cases if c['id']==row['case_id'])
            request=pilot.request(case,row['condition'])
            row['request_sha256']=sha256(score.canonical(request)).hexdigest()
            filename=row['request_id']+'.json'
            self.write(self.capture/"requests"/filename,request)
            slots.append({k:row[k] for k in ('request_id','case_id','repetition','condition','index','request_sha256')})
            slots[-1]['filename']=filename
            slots[-1]['request_bytes']=len(score.canonical(request))
            folder=self.capture/(f"{row['index']:03d}-"+row['request_id'])
            folder.mkdir(mode=0o700)
            self.write(folder/"count.json",dict(object="response.input_tokens",input_tokens=1))
            self.envelope(row)
        self.write(self.capture/"campaign.json",dict(manifest_sha256=mh,slots=slots,mode='scripted_mock'))
        with sqlite3.connect(self.capture/"reservations.sqlite") as db:
            db.execute("CREATE TABLE calls(id TEXT PRIMARY KEY,reserved INTEGER,counted_input INTEGER,settled INTEGER)")
            db.executemany("INSERT INTO calls VALUES (?,?,?,?)",[(r['request_id'],r['reserved_nanousd'],r['counted_input'],r['settled_nanousd']) for r in self.rows])
        self.snapshot(mode='scripted_mock')

    def write(self,path,value):
        path.write_bytes(score.canonical(value))
        path.chmod(0o600)

    def envelope(self,row,override=None):
        folder=self.capture/(f"{row['index']:03d}-"+row['request_id'])
        row['response_id']='resp_fixture_'+str(row['index'])
        row['provider_request_id']='req_fixture_'+str(row['index'])
        body=dict(id=row['response_id'],model=self.manifest['model']['id'],service_tier='default',status='completed',
                  output=[dict(type='message',role='assistant',status='completed',
                               content=[dict(type='output_text',text=score.canonical(row['decision']).decode())])],
                  usage=dict(input_tokens=1,output_tokens=1,total_tokens=2,
                             input_tokens_details=dict(cached_tokens=0),output_tokens_details=dict(reasoning_tokens=0)))
        if override:
            body.update(override)
        raw=score.canonical(body)
        row['response_sha256']=sha256(raw).hexdigest()
        (folder/"response.bin").write_bytes(raw)
        self.write(folder/"transport.json",dict(status=200,request_id=row['provider_request_id'],
                  raw=base64.b64encode(raw).decode(),fault=None,latency_seconds=row['latency_seconds']))
        self.write(folder/"final.json",row)

    def snapshot(self,mode='scripted_mock'):
        header=json.loads((self.capture/'campaign.json').read_bytes())
        header['mode']=mode
        self.write(self.capture/'campaign.json',header)
        for row in self.rows:
            logical=int(row['reserved_nanousd']>0)
            row['model_calls']=logical if mode=='live' else 0
            row['simulated_model_calls']=logical if mode=='scripted_mock' else 0
            folder=self.capture/(f"{row['index']:03d}-"+row['request_id'])
            self.write(folder/"final.json",row)
        self.write(self.capture/"records.json",dict(mode=mode,ledger_kind='simulated' if mode=='scripted_mock' else 'provider_list_price',actual_paid_usd=0 if mode=='scripted_mock' else None,actual_model_calls=0 if mode=='scripted_mock' else 120,manifest_sha256=sha256(self.manifest_path.read_bytes()).hexdigest(),
                   records=self.rows,ledger=dict(settled_nanousd=sum(r['settled_nanousd'] or 0 for r in self.rows),
                   held_nanousd=sum(r['reserved_nanousd'] for r in self.rows if r['settled_nanousd'] is None),requests_reserved=120)))

    def score(self):
        return score.score_files(self.private,self.capture,self.manifest_path)

    def test_all_120_raw_slots_replay_against_independent_references(self):
        result=self.score()
        self.assertEqual(result['mode'],'scripted_mock')
        self.assertEqual(result['primary']['difference_pp'],100)
        self.assertEqual(result['primary']['conditional_family_interval_pp'],[100,100])
        self.assertEqual(result['conditions']['verifier']['model_calls'],0)
        self.assertEqual(result['conditions']['verifier']['synthetic_resource_metrics']['model_calls'],60)
        self.assertEqual(result['reference_qualification'],'passed')
        self.assertNotIn('developer-',str(result))

    def test_raw_final_snapshot_and_ledger_substitutions_are_detected(self):
        row=self.rows[0]
        folder=self.capture/(f"{row['index']:03d}-"+row['request_id'])
        changed=deepcopy(row)
        changed['decision']['classification']='unresolved'
        self.write(folder/"final.json",changed)
        with self.assertRaisesRegex(ValueError,'final_snapshot_substitution'):
            self.score()
        self.write(folder/"final.json",row)
        with sqlite3.connect(self.capture/"reservations.sqlite") as db:
            db.execute("UPDATE calls SET settled=1 WHERE id=?",(row['request_id'],))
        with self.assertRaisesRegex(ValueError,'persistent_ledger_substitution'):
            self.score()

    def test_changed_visible_request_and_count_record_are_detected(self):
        row=self.rows[0]
        folder=self.capture/(f"{row['index']:03d}-"+row['request_id'])
        self.write(folder/'count.json',dict(object='response.input_tokens',input_tokens=2))
        with self.assertRaisesRegex(ValueError,'count_record_substitution'):
            self.score()
        self.write(folder/'count.json',dict(object='response.input_tokens',input_tokens=1))
        path=self.capture/'requests'/(row['request_id']+'.json')
        request=json.loads(path.read_bytes())
        request['input'][0]['content'][0]['text']='private substituted input'
        self.write(path,request)
        with self.assertRaisesRegex(ValueError,'request_commitment'):
            self.score()

    def test_live_billing_tier_absence_or_nonzero_premium_cannot_settle(self):
        row=self.rows[0]
        self.envelope(row,dict(service_tier='flex'))
        self.snapshot(mode='live')
        with self.assertRaisesRegex(ValueError,'unpriced_billing_provenance'):
            self.score()

    def test_duplicate_raw_identity_is_rejected_if_settled_and_retained_if_held(self):
        original,row=self.rows[0],self.rows[1]
        self.envelope(row,dict(id=original['response_id']))
        row['response_id']=original['response_id']
        self.snapshot(mode='live')
        with self.assertRaisesRegex(ValueError,'duplicate_identity_settled'):
            self.score()
        missing(row,'unknown')
        row['latency_seconds']=0.25
        self.snapshot(mode='live')
        with sqlite3.connect(self.capture/'reservations.sqlite') as db:
            db.execute('UPDATE calls SET settled=NULL WHERE id=?',(row['request_id'],))
        result=self.score()
        self.assertEqual(result['identity_conflicts_with_held_reservations'],1)
        self.assertEqual(result['conditions'][row['condition']]['held_nanousd'],256250)
        self.assertEqual(result['conditions'][row['condition']]['missing'],1)


    def test_duplicate_generation_request_header_cannot_settle_twice(self):
        first,row=self.rows[0],self.rows[1]
        folder=self.capture/(f"{row['index']:03d}-"+row['request_id'])
        transport=json.loads((folder/'transport.json').read_bytes())
        transport['request_id']=first['provider_request_id']
        row['provider_request_id']=first['provider_request_id']
        self.write(folder/'transport.json',transport)
        self.snapshot(mode='live')
        with self.assertRaisesRegex(ValueError,'duplicate_identity_settled'):
            self.score()

    def test_unpriced_reply_keeps_unknown_outcome_and_held_reservation(self):
        row=self.rows[0]
        self.envelope(row,dict(service_tier='flex'))
        missing(row,'unknown')
        row['latency_seconds']=0.25
        self.snapshot(mode='live')
        with sqlite3.connect(self.capture/'reservations.sqlite') as db:
            db.execute('UPDATE calls SET settled=NULL WHERE id=?',(row['request_id'],))
        result=self.score()
        arm=result['conditions'][row['condition']]
        self.assertEqual(arm['status_counts']['unknown'],1)
        self.assertEqual(arm['held_nanousd'],256250)
        self.assertEqual(arm['unknown_usage_slots'],1)
        self.assertIsNone(arm['verified_correct_per_settled_list_dollar'])


    def test_canonical_mock_uses_strict_provenance_and_cannot_claim_live_dispatch(self):
        row=self.rows[0]
        self.envelope(row,dict(service_tier=None))
        self.snapshot(mode='scripted_mock')
        with self.assertRaisesRegex(ValueError,'unpriced_billing_provenance'):
            self.score()
        self.envelope(row,dict(service_tier='default'))
        self.snapshot(mode='scripted_mock')
        header=json.loads((self.capture/'campaign.json').read_bytes())
        header['mode']='live'
        self.write(self.capture/'campaign.json',header)
        with self.assertRaisesRegex(ValueError,'campaign_manifest'):
            self.score()
