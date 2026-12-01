"""Checker mutation tests on one independent synthetic capture, never a roster."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from workflow_lab.check import _read, independent_execute, verify_observations, verify_public, _diagnostics, _feedback
from workflow_lab.grading import grade, reference

INPUTS = dict(cash="1000", holdings="2", qty="3", quote="100", slip="2", fee="5", mark="110")
BAD = dict(execution="adverse", charge="omit")
GOOD = dict(execution="adverse", charge="once")


def synthetic():
    initial = independent_execute(INPUTS, BAD)
    conditions = {
        "direct": dict(status="complete", program=BAD, feedback=None, actions=[], observed=initial, final=initial),
        "masked": dict(status="complete", program=BAD, feedback=dict(check="masked",status="unavailable"),
                       actions=[dict(field="execution",value="adverse",changed=False)], observed=initial, final=initial),
        "verifier": dict(status="complete",program=GOOD,feedback=_feedback(INPUTS,initial),
                         actions=[dict(field="charge",value="once",changed=True)], observed=initial,
                         final=independent_execute(INPUTS,GOOD)),
    }
    row = dict(id="fixture-only", family="flat-fee", inputs=INPUTS, provisional=BAD, initial=initial,
               conditions=conditions, diagnostics={mode:_diagnostics(INPUTS,initial,mode)
                                                    for mode in ("final","intermediate")})
    scores = dict(id=row["id"], reference=reference(INPUTS),
                  grades={method:grade(value["program"],INPUTS,independent_execute)
                          for method,value in conditions.items()})
    return [deepcopy(row)], [scores]


class OfflineCheckerTests(TestCase):
    def test_independent_cash_transition_and_capture_reconciliation(self):
        self.assertEqual(independent_execute(INPUTS,GOOD)["output"],dict(cash="689",holdings="5",equity="1239"))
        observations,scores=synthetic()
        total=verify_observations(observations,scores)
        self.assertEqual(total["methods"]["verifier"]["whole"],1)
        self.assertEqual(total["methods"]["masked"]["whole"],0)
        self.assertEqual(total["counts"]["initial_defective"],1)
        self.assertEqual(total["methods"]["direct"]["checks_total"],72)

    def test_mutated_financial_and_grade_records_are_rejected(self):
        for field in ("initial","final","reference","grade","method","feedback","action","cost"):
            observations,scores=synthetic()
            with self.subTest(field=field):
                if field=="initial": observations[0]["initial"]["output"]["cash"]="999"
                if field=="final": observations[0]["conditions"]["verifier"]["final"]["output"]["equity"]="1244"
                if field=="reference": scores[0]["reference"]["output"]["equity"]="0"
                if field=="grade": scores[0]["grades"]["verifier"]["checks_passed"]=71
                if field=="method": scores[0]["grades"]["direct"],scores[0]["grades"]["verifier"]=scores[0]["grades"]["verifier"],scores[0]["grades"]["direct"]
                if field=="feedback": observations[0]["conditions"]["masked"]["feedback"]=observations[0]["conditions"]["verifier"]["feedback"]
                if field=="action": observations[0]["conditions"]["verifier"]["actions"][0]["changed"]=False
                if field=="cost": observations[0]["inputs"]["fee"]="0"
                with self.assertRaises(ValueError): verify_observations(observations,scores)

    def test_duplicate_missing_or_reordered_records_rejected(self):
        observations,scores=synthetic()
        with self.assertRaises(ValueError): verify_observations(observations+observations,scores+scores)
        with self.assertRaises(ValueError): verify_observations(observations,[])
        scores[0]["id"]="other-task"
        with self.assertRaises(ValueError): verify_observations(observations,scores)

    def test_readback_hashes_and_duplicate_json_keys(self):
        observations,scores=synthetic()
        with TemporaryDirectory() as td:
            folder=Path(td)
            for name,data in (("observations.json",observations),("scores.json",scores)):
                (folder/name).write_text(json.dumps(data))
            self.assertEqual(_read(folder/"observations.json"),observations)
            (folder/"observations.json").write_text('[{"id":"first","id":"second"}]')
            with self.assertRaisesRegex(ValueError,"Duplicate JSON key"):_read(folder/"observations.json")


    def test_generated_export_counts_units_and_method_swaps(self):
        # Render one synthetic test case; never open or execute the study roster.
        from workflow_lab.render import render
        observations,scores=synthetic()
        observations[0]["id"]=scores[0]["id"]="WF05"
        identity={key:"1"*64 for key in ("protocol_sha256","source_sha256","roster_sha256")}
        timings={"WF05":dict(direct=10,masked=20,verifier=30)}
        with TemporaryDirectory() as td:
            root=Path(td)
            render(root,observations,scores,timings,identity)
            summary,public,timing=[json.loads((root/name).read_text()) for name in ("summary.json","public.json","timing-public.json")]
            self.assertEqual(verify_public(observations,scores,summary,public,timings,timing,identity)["tasks"],1)
            for mutation in ("whole","method","cost","units","time","trajectory","reference"):
                a,b,c=deepcopy(summary),deepcopy(public),deepcopy(timing)
                if mutation=="whole":a["conditions"]["verifier"]["whole"]=2
                if mutation=="method":b["tasks"][0]["methods"]["direct"],b["tasks"][0]["methods"]["verifier"]=b["tasks"][0]["methods"]["verifier"],b["tasks"][0]["methods"]["direct"]
                if mutation=="cost":a["conditions"]["verifier"]["paid_usd"]=1
                if mutation=="units":b["units"]["slip"]="basis points"
                if mutation=="time":c["unit"]="milliseconds"
                if mutation=="trajectory":b["trajectory"]["inputs"]["fee"]="0"
                if mutation=="reference":b["trajectory"]["reference"]["output"]["equity"]="1000"
                with self.subTest(mutation=mutation):
                    with self.assertRaises(ValueError):verify_public(observations,scores,a,b,timings,c,identity)


    def test_retained_timeout_is_a_failed_assigned_case(self):
        observations,scores=synthetic()
        observations[0]["conditions"]["verifier"]={"status":"timeout","reason":"synthetic deadline"}
        scores[0]["grades"]["verifier"]=grade(None,INPUTS,independent_execute)
        total=verify_observations(observations,scores)
        self.assertEqual(total["methods"]["verifier"]["assigned"],1)
        self.assertEqual(total["methods"]["verifier"]["whole"],0)
        self.assertEqual(total["methods"]["verifier"]["checks_total"],72)

    def test_informative_edit_must_follow_frozen_residual_precedence(self):
        observations,scores=synthetic()
        condition=observations[0]["conditions"]["verifier"]
        condition.update(program=BAD,actions=[],final=condition["observed"])
        scores[0]["grades"]["verifier"]=grade(BAD,INPUTS,independent_execute)
        with self.assertRaisesRegex(ValueError,"residual rule"):
            verify_observations(observations,scores)


    def test_original_failure_remains_unrun_and_missing_diagnosis(self):
        observations,scores=synthetic()
        row=observations[0]
        row["initial"]=None
        row["initial_error"]="ValueError"
        for method in ("direct","masked","verifier"):
            row["conditions"][method]={"status":"not_run","reason":"initial execution failed"}
            scores[0]["grades"][method]=grade(None,INPUTS,independent_execute)
        row["diagnostics"]={mode:{"diagnosis":"not_run","checks":[],"feedback":None}
                            for mode in ("final","intermediate")}
        total=verify_observations(observations,scores)
        self.assertEqual(total["methods"]["direct"]["checks_total"],72)
        self.assertEqual(total["methods"]["direct"]["whole"],0)
        from workflow_lab.check import _diagnostic_totals
        diagnoses=_diagnostic_totals(observations,{scores[0]["id"]:scores[0]},"final")
        self.assertEqual((diagnoses["missing"],diagnoses["incorrect"]),(1,0))
