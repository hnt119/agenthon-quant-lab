"""Synthetic/mock fixtures only. No model, provider or host candidate execution."""
import copy
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import tempfile
import unittest
from summaries import MODELS,group_summary,regressions,summarize,value
from replay import EDITABLE,Runtime,PublicRuntime,apply_action,capture,compact,decode_answer,identity,public_base,replay,pending_status,main


def grade(correct=True,eligible=False):
    return {'status':'graded','eligible':eligible,'whole_correct':correct,'protected_passed':True,
            'rows':[{'id':'public:1','group':'public','valid':True,'passed':not eligible,'errors':['v'] if eligible else []},
                    {'id':'public:2','group':'public','valid':True,'passed':True,'errors':[]},
                    {'id':'hidden:1','group':'hidden','valid':True,'passed':correct,'errors':[] if correct else ['v']}]}

def phase(graded=None,answer=True):
    return {'status':'keep' if answer else 'not_run','answer_available':answer,'grade':graded}

def synthetic_pairs():
    result=[]
    for scope,cases in [('development',['dev01','dev02']),('scored',['p%02d'%i for i in range(1,13)])]:
        for case in cases:
            for model in MODELS:
                result.append({'scope':scope,'case_id':case,'family':'synthetic','model':model,
                    'phases':{'initial':phase(grade()),'masked':phase(None,False),'feedback':phase(None,False)}})
    return result


class SummaryTests(unittest.TestCase):
    def test_registered_summary_bytes_are_preserved(self):
        self.assertEqual(hashlib.sha256(Path(__file__).with_name('summaries.py').read_bytes()).hexdigest(),'8935fc38d7c0e29e58df622e383ab9676d36ad3a41c06fe017905d7ddd38f6e8')

    def test_not_run_is_not_observed_zero_failures(self):
        pairs=synthetic_pairs()
        for p in pairs:p['phases']['initial']=phase(None,False)
        report=summarize(pairs,generation_count=0,closed_complete=False,audit_passed=True)
        self.assertEqual(report['capture_status'],'NOT_RUN')
        self.assertIsNone(report['scopes']['scored']['pooled']['initial_whole_correct'])
        self.assertIsNone(report['scopes']['scored']['pooled']['eligible_failed_initials'])
        self.assertIsNone(report['registered_primary']['bounds_cases'])
        observed=summarize(synthetic_pairs(),generation_count=28,closed_complete=True,audit_passed=True)
        self.assertEqual(observed['registered_primary']['status'],'NO_ELIGIBLE_FAILURES')
        self.assertEqual(observed['scopes']['scored']['pooled']['initial_whole_correct'],24)

    def test_pooled_equal_pair_weight_not_equal_model_average(self):
        pairs=synthetic_pairs()
        eligible=[p for p in pairs if p['scope']=='scored' and (p['model']==MODELS[0] and p['case_id'] in ('p01','p02') or p['model']==MODELS[1] and p['case_id']=='p01')]
        for p in eligible:
            p['phases']['initial']=phase(grade(False,True))
            p['phases']['feedback']=phase(grade(p['model']==MODELS[0]))
            p['phases']['masked']=phase(grade(p['model']==MODELS[1]))
        r=summarize(pairs,generation_count=34,closed_complete=True,audit_passed=True)
        primary=r['registered_primary']
        self.assertEqual(primary['point_difference_cases'],1)
        self.assertEqual(primary['point_percentage_points']['numerator'],100)
        self.assertEqual(primary['point_percentage_points']['denominator'],3)
        self.assertEqual(primary['discordant_left_only'],2)
        self.assertEqual(primary['discordant_right_only'],1)

    def test_missing_each_arm_gets_sharp_paired_bounds_and_no_point(self):
        for missing in ('masked','feedback'):
            pairs=synthetic_pairs();p=next(x for x in pairs if x['scope']=='scored')
            p['phases']['initial']=phase(grade(False,True))
            p['phases']['feedback']=phase(grade(True));p['phases']['masked']=phase(grade(False))
            p['phases'][missing]=phase(None,False)
            r=summarize(pairs,generation_count=29,closed_complete=False,audit_passed=True)
            self.assertEqual(r['registered_primary']['bounds_cases'],[0,1])
            self.assertIsNone(r['registered_primary']['point_difference_cases'])
        p['phases']['feedback']=phase(None,False);p['phases']['masked']=phase(None,False)
        self.assertEqual(summarize(pairs,generation_count=28,closed_complete=False,audit_passed=True)['registered_primary']['bounds_cases'],[-1,1])

    def test_partial_initial_roster_blocks_complete_experiment_estimate(self):
        pairs=synthetic_pairs();pairs[-1]['phases']['initial']=phase(None,False)
        p=next(x for x in pairs if x['scope']=='scored')
        p['phases']['initial']=phase(grade(False,True));p['phases']['masked']=phase(grade(False));p['phases']['feedback']=phase(grade(True))
        report=summarize(pairs,generation_count=28,closed_complete=True,audit_passed=True)
        self.assertEqual(report['registered_primary']['status'],'PARTIAL_INITIAL_ROSTER')
        self.assertIsNone(report['registered_primary']['point_percentage_points'])
        self.assertEqual(report['registered_primary']['bounds_cases'],[1,1])

    def test_regressions_only_previously_passing_probes_and_protected(self):
        first=phase(grade(False,True));last=phase(grade(False))
        last['grade']['rows'][1]['passed']=False
        last['grade']['protected_passed']=False
        self.assertEqual(regressions(first,last),['public:2','protected_suite'])
        self.assertIsNone(regressions(first,phase(None,False)))
        self.assertIsNone(value(phase({'whole_correct':1})))


class ActionTests(unittest.TestCase):
    def test_rebuild_typed_actual_actions_independently_and_preserve_unicode(self):
        before={p:'' for p in EDITABLE};before['finproj/core.py']='value = 10\n'
        raw=compact({'step':{'action':'patch','edits':[{'path':'finproj/core.py','old':'10','new':'11'}]}})
        self.assertEqual(apply_action(decode_answer(raw),before)['finproj/core.py'],'value = 11\n')
        raw=compact({'step':{'action':'replace','files':[{'path':'finproj/core.py','source':'# '+'界'*4100+'\n'}]}})
        self.assertEqual(apply_action(decode_answer(raw),before)['finproj/core.py'],'# '+'界'*4100+'\n')
        with self.assertRaises(ValueError):decode_answer(raw+'}')
        with self.assertRaises(ValueError):decode_answer('{"step":{"action":"keep"},"step":{"action":"keep"}}')
        with self.assertRaises(ValueError):apply_action({'action':'patch','edits':[{'path':'other.py','old':'10','new':'11'}]},before)


STUDY=os.environ.get('FAILED_STUDY_ROOT')
MOCK=os.environ.get('FAILED_MOCK_VAULT')
@unittest.skipUnless(STUDY and MOCK,'Set frozen study and completed offline fixture locations')
class PrivateReadbackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.runtime=Runtime(Path(STUDY))
    def test_zero_generation_public_not_run_replay_never_opens_oracle(self):
        result=pending_status(Path(STUDY))
        self.assertNotIn('cases',result)
        self.assertIsNone(result['outcome_counts'])
        self.assertIsNone(result['registered_primary']['bounds'])
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);(root/'pending.json').write_text(json.dumps(result))
            self.assertEqual(main(['--study-root',str(root/'nonexistent-public-study'),'replay','--projection',str(root/'pending.json'),'--output',str(root/'receipt.json')]),0)
            self.assertTrue(json.loads((root/'receipt.json').read_text())['passed'])
    def test_empty_sql_capture_is_not_run_without_candidate_execution(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);(root/'gateway').mkdir()
            shutil.copy2(Path(MOCK)/'gateway/gateway.sqlite3',root/'gateway/gateway.sqlite3')
            connection=sqlite3.connect(root/'gateway/gateway.sqlite3')
            connection.execute('DELETE FROM calls');connection.execute('DELETE FROM eligibility');connection.commit();connection.close()
            closure=json.loads((Path(MOCK)/'closure.json').read_text())
            closure['ledger'].update(calls_reserved=0,settled_nanousd=0,held_nanousd=0)
            (root/'closure.json').write_text(json.dumps(closure))
            old=self.runtime.assess;self.runtime.assess=lambda *_:self.fail('Empty SQL capture may not execute candidates')
            try:result=capture(self.runtime,root,allow_mock=True)
            finally:self.runtime.assess=old
            self.assertEqual(result['generation_count'],0)
            self.assertEqual(result['summary']['capture_status'],'NOT_RUN')
            self.assertIsNone(result['summary']['scopes']['scored']['pooled']['initial_whole_correct'])
            self.assertTrue(all(c['reference_rows'] is None and c['project_files'] is None for c in result['cases']))

    def test_provider_uncertain_initial_without_state_file_is_retained(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);(root/'gateway').mkdir()
            shutil.copy2(Path(MOCK)/'gateway/gateway.sqlite3',root/'gateway/gateway.sqlite3')
            c=sqlite3.connect(root/'gateway/gateway.sqlite3')
            record=json.loads(c.execute('SELECT record FROM calls ORDER BY rowid LIMIT 1').fetchone()[0])
            record.update(state='unknown',settled_nanousd=None,raw_response_base64=None,raw_response_sha256=None,answer=None,usage=None,usage_known=False)
            c.execute('DELETE FROM calls WHERE rowid NOT IN (SELECT MIN(rowid) FROM calls)')
            c.execute('UPDATE calls SET state=?,settled=NULL,record=?',('unknown',compact(record)))
            c.execute('DELETE FROM eligibility');c.commit();c.close()
            closure=json.loads((Path(MOCK)/'closure.json').read_text());closure['status']='stopped'
            closure['ledger'].update(calls_reserved=1,settled_nanousd=0,held_nanousd=record['reserved_nanousd'])
            (root/'closure.json').write_text(json.dumps(closure))
            result=capture(self.runtime,root,allow_mock=True)
            self.assertEqual(result['generation_count'],1)
            observed=[p for p in result['pairs'] if p['phases']['initial']['generation_dispatched']]
            self.assertEqual(len(observed),1)
            self.assertEqual(observed[0]['phases']['initial']['status'],'provider_uncertain')
            self.assertFalse(observed[0]['phases']['initial']['answer_available'])
            self.assertIsNone(result['summary']['registered_primary']['point_percentage_points'])
            self.assertNotEqual(result['summary']['capture_status'],'NOT_RUN')

if __name__=='__main__':unittest.main()
