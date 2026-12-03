"""Public authored fixtures test independent settlement admission and scoring."""
from copy import deepcopy
from hashlib import sha256
import json
import unittest
from unittest.mock import patch

from workflow_lab import matched_cases as engine
from workflow_lab import matched_runner as runner
from workflow_lab import matched_score as score


def manifest():
    return dict(study_id="matched-financial-repair-v1",model="gpt-6-luna",arms=list(score.ARMS),repetitions=2,families=8,
                instructions_sha256=sha256(runner.INSTRUCTIONS.encode()).hexdigest(),
                limits=dict(calls_per_arm=3,input_tokens_per_call=3000,output_tokens_per_call=256,
                            seconds_per_arm=90,arm_assignments=192,generation_slots=576))


def packet():
    return engine.make_packet(b"separate public scoring fixtures"*2)


def correct_edit(case):
    return next(edit for edit in engine.EDITS if score.whole_correct(case,score.edit_program(case["program"],edit)))


def recorded(case,arm,rep=1,final=None,provisional="KEEP",fault=None):
    def dispatch(request,context):
        turn=int(context["operation_id"][-1])
        if turn==1:declaration=dict(stage="executed_unit_price" if arm in score.INSPECTION_ARMS else "NOOP")
        elif turn==2:declaration=dict(edit=provisional)
        else:declaration=dict(edit=final if final is not None else "KEEP")
        if fault=="timeout" and turn==3:
            error=TimeoutError("public test interruption")
            raise error
        if fault=="invalid" and turn==3:declaration={"unrecognized":"answer"}
        raw=dict(model="gpt-6-luna",id="resp_"+context["operation_id"].replace("-","_"),status="completed",service_tier="default",
                 output=[dict(type="message",role="assistant",status="completed",
                              content=[dict(type="output_text",text=json.dumps(declaration))])],
                 usage=dict(input_tokens=600,output_tokens=40,total_tokens=640,
                            input_tokens_details=dict(cached_tokens=0),output_tokens_details=dict(reasoning_tokens=0)))
        attachment=dict(mode="scripted_mock",operation_id=context["operation_id"],request_sha256=score.digest(request),
                        model="gpt-6-luna",status="complete",reserved_nanousd=278000,settled_nanousd=80000,counted_input=600,
                        model_calls=0,simulated_model_calls=1,usage=dict(input_tokens=600,output_tokens=40,cached_input_tokens=0),latency_seconds=.01)
        return dict(raw,_dispatch=attachment)
    return runner.run_arm(case,arm,rep,manifest(),dispatch,engine=engine)


def campaign(cases):
    return [recorded(case,arm,rep,final=correct_edit(case) if arm!="direct" else "KEEP")
            for case in cases for rep in (1,2) for arm in score.ARMS]


class ArithmeticAdmissionTests(unittest.TestCase):
    def test_good_direct_oracle_all_fields_and_every_hidden_input(self):
        cases=packet();receipt=score.qualify_private(cases,manifest())
        self.assertEqual((receipt["private_cases"],receipt["side_families"],receipt["economic_clusters"]),(24,8,4))
        self.assertEqual(receipt["terminal_collisions_verified"],8)
        self.assertEqual(receipt["production_output_crosschecks"],3240)
        for case in cases:
            correct=engine.contract_program(case["spec"])
            for values in [case["inputs"],*case["hidden_inputs"]]:
                self.assertEqual(score.declared_output(correct,values),score.settlement(values,case["spec"]))
        self.assertNotIn(cases[0]["id"],json.dumps(receipt))

    def test_bad_labels_broken_collision_and_duplicated_held_inputs_rejected(self):
        for mutation in ("label","collision","duplicates","group","malicious"):
            cases=packet()
            if mutation=="label":cases[0]["classification"]="clean" if cases[0]["classification"]=="defective" else "defective"
            elif mutation=="collision":cases[0]["inputs"]["slippage_bps"]="12"
            elif mutation=="duplicates":cases[0]["hidden_inputs"][1]=deepcopy(cases[0]["hidden_inputs"][0])
            elif mutation=="group":cases[0]["economic_template"]="unknown"
            else:cases[0]["program"]["fee"]="__import__('os').system('false')"
            with self.subTest(mutation=mutation),self.assertRaises(ValueError):score.qualify_private(cases)

    def test_economic_cluster_labels_must_match_the_actual_fault_template(self):
        cases=packet()
        for case in cases:
            if case["economic_template"]=="omission":case["economic_template"]="compounding"
            elif case["economic_template"]=="compounding":case["economic_template"]="omission"
        with self.assertRaisesRegex(ValueError,"template_source_differs"):
            score.qualify_private(cases)

    def test_independent_arithmetic_rejects_corrupt_production_output(self):
        real=engine.execute_inputs
        def corrupt(*args):return {**real(*args),"closing_wealth":"1"}
        with patch.object(engine,"execute_inputs",side_effect=corrupt):
            with self.assertRaisesRegex(ValueError,"production_arithmetic_differs"):score.qualify_private(packet())

    def test_only_a_permitted_checkpoint_can_establish_separation(self):
        with patch.object(engine,"INSPECTION_STAGES",("executed_quantity","cash_after_fees")):
            with self.assertRaisesRegex(ValueError,"checkpoint_does_not_distinguish"):
                score.qualify_private(packet())

    def test_scoring_held_inputs_does_not_add_an_unregistered_visible_gate(self):
        case=next(c for c in packet() if c["classification"]=="clean" and c["spec"]["fee_basis"]=="fill_notional")
        candidate=deepcopy(case["program"]);candidate["fee"]="fixed_fee"
        for values in case["hidden_inputs"]:
            values["fixed_fee"]=score._text(score.settlement(values,case["spec"])["fee"])
        case["inputs"]["fixed_fee"]="123.45"
        self.assertTrue(score.whole_correct(case,candidate))
        self.assertFalse(score.whole_correct(case,candidate,include_public=True))

    def test_edit_is_original_based_and_keep_restores_original(self):
        case=next(c for c in packet() if c["classification"]=="defective")
        self.assertEqual(score.edit_program(case["program"],"KEEP"),case["program"])
        for edit in engine.EDITS:
            candidate=score.edit_program(case["program"],edit)
            self.assertLessEqual(sum(candidate[k]!=case["program"][k] for k in score.STAGES),1)


class MatchedScoreTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases=packet();cls.records=campaign(cls.cases)

    def test_known_repair_effect_denominators_and_conditional_clusters(self):
        result=score.score_records(self.cases,self.records,manifest(),mode="scripted_mock")
        self.assertEqual(result["arms"]["direct"]["repairs"],0)
        self.assertEqual(result["arms"]["inspection"]["repairs"],32)
        self.assertTrue(all(row["clean_preserved"]==16 for row in result["arms"].values()))
        primary=result["analysis"]["primary_clusters"]["primary_inspection_vs_direct"]
        self.assertEqual(primary["difference_pp"],100)
        self.assertEqual(primary["conditional_family_interval_pp"],[100,100])
        self.assertEqual((primary["clusters"],primary["assigned_defect_pairs"]),(4,32))
        self.assertEqual(result["analysis"]["side_family_sensitivity"]["primary_inspection_vs_direct"]["difference_pp"],100)
        self.assertFalse(result["decision"]["primary_benefit_supported"])
        self.assertEqual(result["arms"]["inspection"]["resources"]["model_calls"],0)
        self.assertEqual(result["arms"]["inspection"]["synthetic_resources"]["simulated_model_calls"],144)
        self.assertNotIn(self.cases[0]["id"],json.dumps(result))
        self.assertEqual(score.verify_public(result)["status"],"passed")

    def test_duplicate_missing_assignment_and_changed_start_rejected(self):
        for mutation in ("duplicate","missing","start","context","feedback","schema"):
            records=deepcopy(self.records)
            if mutation=="duplicate":records[1]=deepcopy(records[0])
            elif mutation=="missing":records.pop()
            elif mutation=="start":records[0]["original_program"]["fee"]="0"
            elif mutation=="context":records[0]["turns"][1]["request"]["input"][0]["content"]="other task"
            elif mutation=="feedback":records[0]["execution_delivery"]["receipt"]=records[2]["execution_delivery"]["receipt"]
            else:records[0]["turns"][0]["request"]["text"]["format"]["schema"]["properties"]["stage"]["enum"]=list(engine.INSPECTION_STAGES)
            with self.subTest(mutation=mutation),self.assertRaises(ValueError):score.score_records(self.cases,records,manifest(),mode="scripted_mock")

    def test_invalid_and_unknown_outcomes_retain_denominators(self):
        cases=deepcopy(self.cases);records=deepcopy(self.records)
        defect=next(c for c in cases if c["classification"]=="defective")
        for i,r in enumerate(records):
            if r["case_id"]==defect["id"] and r["repetition"]==1 and r["arm"] in ("direct","inspection"):
                records[i]=recorded(defect,r["arm"],fault="invalid" if r["arm"]=="direct" else "timeout")
        result=score.score_records(cases,records,manifest(),mode="scripted_mock")
        self.assertEqual((result["arms"]["direct"]["invalid"],result["arms"]["inspection"]["missing"]),(1,1))
        self.assertEqual(result["arms"]["inspection"]["defective_assignments"],32)
        primary=result["analysis"]["primary_clusters"]["primary_inspection_vs_direct"]
        self.assertLess(primary["missing_outcome_bounds_pp"][0],primary["missing_outcome_bounds_pp"][1])
        self.assertFalse(result["decision"]["criteria"]["primary_treatment_delivery_verified"])

    def test_late_accounted_final_is_a_timeout_with_spend_preserved(self):
        records=deepcopy(self.records)
        row=records[0]
        row["elapsed_seconds"]=91
        row["clock_readings"][-1]["elapsed_seconds"]=91
        result=score.score_records(self.cases,records,manifest(),mode="scripted_mock")
        arm=result["arms"][row["arm"]]
        self.assertEqual(arm["status_counts"]["timeout"],1)
        self.assertEqual(arm["missing"],1)
        self.assertEqual(arm["synthetic_resources"]["settled_nanousd"],48*3*80000)

    def test_secondary_metrics_do_not_replace_primary_and_control_gate(self):
        result=score.score_records(self.cases,self.records,manifest(),mode="scripted_mock")
        arms=deepcopy(result["arms"]);analysis=deepcopy(result["analysis"])
        self.assertTrue(score._decision(arms,analysis,mode="live",caps_qualified=True)["primary_benefit_supported"])
        arms["inspection"]["clean_preserved"]=15
        self.assertFalse(score._decision(arms,analysis,mode="live",caps_qualified=True)["primary_benefit_supported"])
        arms["inspection"]["clean_preserved"]=16;arms["inspection"]["clean_damage"]=1
        self.assertFalse(score._decision(arms,analysis,mode="live",caps_qualified=True)["primary_benefit_supported"])
        arms["inspection"]["clean_damage"]=0;analysis["primary_clusters"]["primary_inspection_vs_direct"]["difference_pp"]=9.375
        self.assertFalse(score._decision(arms,analysis,mode="live",caps_qualified=True)["primary_benefit_supported"])

    def test_public_paired_marginals_cannot_disagree_with_repair_counts(self):
        result=score.score_records(self.cases,self.records,manifest(),mode="scripted_mock")
        pairs=result["family_sufficient_statistics"][0]["contrasts"]["primary_inspection_vs_direct"]
        pairs["treatment_only"]-=1;pairs["both_correct"]+=1
        pairs["missing_lower_numerator"]-=1;pairs["missing_upper_numerator"]-=1
        result["analysis"]=score.family_analysis(result["family_sufficient_statistics"])
        result["decision"]=score._decision(result["arms"],result["analysis"],mode="scripted_mock",caps_qualified=False)
        with self.assertRaisesRegex(ValueError,"public_paired_marginals"):score.verify_public(result)

    def test_public_resource_and_delivery_totals_are_recomputed(self):
        result=score.score_records(self.cases,self.records,manifest(),mode="scripted_mock")
        changed=deepcopy(result)
        changed["family_sufficient_statistics"][0]["arms"]["inspection"]["resources"]["input_tokens"]+=1
        with self.assertRaisesRegex(ValueError,"public_resource_sum"):score.verify_public(changed)
        changed=deepcopy(result)
        changed["family_sufficient_statistics"][0]["arms"]["inspection"]["stage_value_delivered"]-=1
        with self.assertRaisesRegex(ValueError,"public_aggregate_differs"):score.verify_public(changed)

    def test_public_sufficient_statistics_and_authentication_binding_reject_changes(self):
        result=score.score_records(self.cases,self.records,manifest(),mode="scripted_mock")
        changed=deepcopy(result);changed["family_sufficient_statistics"][0]["arms"]["inspection"]["repairs"]-=1
        with self.assertRaisesRegex(ValueError,"public_aggregate_differs"):score.verify_public(changed)
        audit=dict(status="passed",mode="scripted_mock",records_sha256="0"*64,manifest_sha256=score.digest(manifest()),authenticated_records=True,equivalent_caps=True)
        with self.assertRaisesRegex(ValueError,"dispatch_audit_binding"):
            score.score_records(self.cases,self.records,manifest(),mode="scripted_mock",dispatch_audit=audit)
