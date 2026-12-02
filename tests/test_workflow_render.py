"""Two synthetic rendering fixtures independent of the declared research roster."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest

from workflow_lab import controller, grading, render as renderer


def dummy():
    rows = []
    for key, program in [('WF05',{'execution':'adverse','charge':'omit'}),
                         ('DUMMY-CONTROL',{'execution':'adverse','charge':'once'})]:
        inputs = dict(cash='300',holdings='0',qty='2',quote='80',slip='1',fee='5',mark='85')
        initial = controller.execute(inputs,program)
        conditions = {'direct':dict(status='complete',program=program,feedback=None,actions=[],observed=initial,final=initial)}
        for method in ('masked','verifier'):
            result = controller.step(inputs,program,method)
            result.update(status='complete',final=controller.execute(inputs,result['program']))
            conditions[method] = result
        rows.append(dict(id=key,family='dummy-purchase',inputs=inputs,provisional=program,initial=initial,
                         conditions=conditions,diagnostics={m:controller.diagnose(inputs,initial,m) for m in ('final','intermediate')}))
    scores = [dict(id=row['id'],reference=grading.reference(row['inputs']),
                   grades={m:grading.grade(c['program'],row['inputs'],controller.execute) for m,c in row['conditions'].items()}) for row in rows]
    return rows,scores


class RenderDummyTests(unittest.TestCase):
    def test_counts_denominators_identity_and_separate_timing(self):
        rows,scores = dummy()
        with TemporaryDirectory() as a,TemporaryDirectory() as b:
            times={r['id']:{m:10 for m in renderer.METHODS} for r in rows}
            identity=dict(protocol_sha256='1'*64,source_sha256='2'*64,roster_sha256='3'*64,implementation_commit='4'*40)
            renderer.render(Path(a),rows,scores,times,identity)
            identity['implementation_commit']='5'*40
            renderer.render(Path(b),rows,scores,{r['id']:{m:30 for m in renderer.METHODS} for r in rows},identity)
            for name in ('README.md','matrix.svg','summary.json','public.json'):
                self.assertEqual((Path(a)/name).read_bytes(),(Path(b)/name).read_bytes())
            self.assertNotEqual((Path(a)/'timing-public.json').read_bytes(),(Path(b)/'timing-public.json').read_bytes())
            summary=json.loads((Path(a)/'summary.json').read_bytes())
            self.assertEqual(summary['conditions']['direct']['whole'],1)
            self.assertEqual(summary['conditions']['verifier']['exact_repairs'],1)
            self.assertEqual(summary['conditions']['masked']['exact_repairs'],0)
            self.assertEqual(summary['conditions']['verifier']['damage_on_controls'],0)
            self.assertEqual(summary['conditions']['verifier']['checks_total'],144)
            self.assertEqual(summary['paired']['verifier_vs_masked']['verifier_only'],1)
            self.assertEqual(summary['diagnostics']['intermediate']['exact'],2)
            self.assertIsNone(summary['conditions']['verifier']['verified_correct_per_dollar'])
            self.assertEqual(len(json.loads((Path(a)/'public.json').read_bytes())['tasks']),2)

    def test_stopped_assignment_retains_failure_denominators(self):
        rows,scores = dummy()
        rows[0]['conditions']['verifier'].update(status='stopped',program=None)
        with TemporaryDirectory() as td:
            renderer.render(Path(td),rows,scores,{r['id']:{m:0 for m in renderer.METHODS} for r in rows},
                            dict(protocol_sha256='1',source_sha256='2',roster_sha256='3'))
            summary=json.loads((Path(td)/'summary.json').read_bytes())
            r=summary['conditions']['verifier']
            self.assertEqual((r['assigned'],r['completed'],r['whole'],r['failed_or_unrun']),(2,1,1,1))
            self.assertEqual(r['checks_total'],144)

    def test_initial_execution_failure_retains_slots_and_readable_trajectory(self):
        rows,scores = dummy()
        row=rows[0]
        row["initial"] = None
        row["initial_error"] = "ValueError"
        row["conditions"] = {m:dict(status="not_run",reason="initial execution failed") for m in renderer.METHODS}
        row["diagnostics"] = {m:dict(diagnosis="not_run",checks=[],feedback=None) for m in ("final","intermediate")}
        scores[0]["grades"] = {m:grading.grade(None,row["inputs"],controller.execute) for m in renderer.METHODS}
        with TemporaryDirectory() as td:
            out=Path(td)
            renderer.render(out,rows,scores,{r['id']:{m:0 for m in renderer.METHODS} for r in rows},
                            dict(protocol_sha256='1',source_sha256='2',roster_sha256='3'))
            summary=json.loads((out/'summary.json').read_bytes())
            self.assertEqual(summary['initial_failure_categories']['execution_or_schema'],1)
            self.assertEqual(summary['diagnostics']['final']['missing'],1)
            self.assertEqual(summary['diagnostics']['intermediate']['incorrect'],0)
            for method in renderer.METHODS:
                result=summary['conditions'][method]
                self.assertEqual((result['assigned'],result['completed'],result['whole'],result['failed_or_unrun']),(2,1,1,1))
                self.assertEqual(result['checks_total'],144)
            public=json.loads((out/'public.json').read_bytes())
            self.assertIsNone(public['trajectory']['initial'])
            self.assertEqual(public['trajectory']['initial_error'],'ValueError')
            self.assertIn('The initial execution failed',(out/'README.md').read_text())

if __name__=='__main__': unittest.main()
