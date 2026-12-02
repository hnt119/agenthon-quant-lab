"""Post-hoc settlement arithmetic and one-edit bound, using saved evidence only."""
from copy import deepcopy
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts.settlement_supplement import ROOT, analyse, produce, write


class SettlementSupplementTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base=ROOT/'reports/workflow-lab-v1'
        cls.observations,cls.scores,cls.summary=[json.loads((cls.base/name).read_text())
            for name in ('observations.json','scores.json','summary.json')]

    def test_diagnostic_error_and_clean_denominators_preserve_transfer_failures(self):
        result=analyse(self.observations,self.scores,self.summary)['diagnostics']
        bad,clean=result['faulty_trace'],result['clean_trace']
        self.assertEqual((bad['assigned'],bad['final_exact'],bad['intermediate_exact']),(8,4,8))
        self.assertEqual(bad['ids'],['WF02','WF03','WF05','WF06','WF07','WF08','WF11','WF12'])
        self.assertEqual((clean['assigned'],clean['final_exact'],clean['intermediate_exact']),(4,4,4))
        self.assertEqual(clean['ids'],['WF01','WF04','WF09','WF10'])
        self.assertEqual(clean['transfer_failures'],['WF09','WF10'])
        self.assertEqual(clean['whole_correct'],2)
        # WF12 has a correct visible final result but the first fill stage is wrong.
        case=next(row for row in self.scores if row['id']=='WF12')
        self.assertTrue(case['grades']['direct']['visible_output_correct'])
        self.assertEqual(case['grades']['direct']['first_material_divergence'],'fill')

    def test_one_edit_bound_follows_both_wrong_fields_and_transfer_witnesses(self):
        result,_=produce()
        bound=result['one_edit_limit']
        self.assertEqual((bound['assigned'],bound['maximum_whole_correct']),(12,10))
        self.assertEqual(bound['unreachable_ids'],['WF11','WF12'])
        distances=[row['minimum_changed_fields'] for row in bound['per_case']]
        self.assertEqual([distances.count(i) for i in (0,1,2)],[2,8,2])
        for row in bound['per_case'][-2:]:
            self.assertEqual(set(row['wrong_fields']),{'execution','charge'})
        for inputs in result['proof']['transfer_witnesses'].values():
            self.assertGreater(Decimal(inputs['fee']),0)
            self.assertGreater(Decimal(inputs['slip']),0)
        self.assertEqual(result['model_calls'],0)

    def test_wf05_chart_has_only_cash_usd_stages_and_an_unpaid_two_dollar_fee(self):
        trajectory=analyse(self.observations,self.scores,self.summary)['trajectory']
        self.assertEqual(trajectory['units'],'USD cash balance')
        series={row['id']:row['values'] for row in trajectory['series']}
        self.assertEqual(series,{'observed':['1000','598','598'],'reference':['1000','598','596']})
        self.assertEqual(trajectory['fee_usd'],trajectory['cash_error_usd'])
        self.assertEqual(trajectory['cash_error_usd'],'2')
        self.assertEqual(set(trajectory['final_recorded_cash_by_method'].values()),{'598'})
        self.assertNotIn('equity',[row['id'] for row in trajectory['stages']])
        bad=deepcopy(self.scores)
        row=next(row for row in bad if row['id']=='WF05')
        next(value for value in row['reference']['trace'] if value['stage']=='cash')['value']='599'
        with self.assertRaisesRegex(ValueError,'fee discrepancy'):
            analyse(self.observations,bad,self.summary)

    def test_wrong_diagnostic_summary_and_changed_source_are_rejected(self):
        summary=deepcopy(self.summary)
        summary['diagnostics']['final']['exact']=9
        with self.assertRaisesRegex(ValueError,'Diagnostic totals'):
            analyse(self.observations,self.scores,summary)
        with TemporaryDirectory() as td:
            root=Path(td)
            source=root/'reports/workflow-lab-v1'
            target=root/'reports/workflow-lab-supplement-v1'
            source.mkdir(parents=True);target.mkdir()
            spec=json.loads((ROOT/'reports/workflow-lab-supplement-v1/spec.json').read_text())
            for name in spec['inputs_sha256']:
                (source/name).write_bytes((self.base/name).read_bytes())
            (target/'spec.json').write_text(json.dumps(spec))
            (source/'observations.json').write_text('[]')
            with self.assertRaisesRegex(ValueError,'Original evidence differs'):
                produce(root)

    def test_supplement_regenerates_without_changing_original_artifacts(self):
        before={path.name:sha256(path.read_bytes()).hexdigest() for path in self.base.iterdir() if path.is_file()}
        receipt=write(check_only=True)
        self.assertEqual(receipt['status'],'passed')
        self.assertEqual(receipt['maximum_whole_correct'],10)
        self.assertEqual(before,{path.name:sha256(path.read_bytes()).hexdigest() for path in self.base.iterdir() if path.is_file()})


if __name__=='__main__':
    unittest.main()
