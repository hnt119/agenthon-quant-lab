"""Synthetic dispatches verify treatment delivery and bounded financial actions."""
from copy import deepcopy
from hashlib import sha256
import json
import unittest
from unittest.mock import patch

from workflow_lab import matched_cases as tasks
from workflow_lab import matched_runner as runner


def manifest():
    return dict(study_id="matched-financial-repair-v1",model="gpt-6-luna",
        limits=dict(calls_per_arm=3,input_tokens_per_call=3000,output_tokens_per_call=256,
                    seconds_per_arm=90,arm_assignments=192,generation_slots=576),
        arms=list(runner.ARMS),repetitions=2,families=8)


def case():
    # Fixed public test fixture generation, unrelated to the steward packet.
    return tasks.make_packet(b"public developer example only!!"+b"x"*8)[0]


def answer(declaration, *, status="completed", mode="scripted_mock"):
    return dict(id="resp_public",model="gpt-6-luna",status=status,
        output=[dict(type="message",role="assistant",status="completed",
                     content=[dict(type="output_text",text=json.dumps(declaration))])],
        _dispatch=dict(mode=mode,status="complete",model_calls=int(mode=="live"),
                       counted_input_tokens=100,reserved_nanousd=100,settled_nanousd=25,
                       latency_seconds=.1))


def edit_for(stage,index):
    expression = tasks.EXPRESSIONS[stage][index]
    return next(key for key,value in tasks.EDIT_RULES.items() if value == dict(stage=stage,expression=expression))


def dispatches(arm, edits=("KEEP","KEEP"), first_stage="cash_after_fees", responses=None):
    calls = []
    def dispatch(payload, context):
        calls.append((deepcopy(payload),deepcopy(context)))
        index = len(calls)-1
        if responses is not None:
            return deepcopy(responses[index])
        declaration = dict(stage=first_stage if arm in ("inspection","combined") else "NOOP") if index == 0 else dict(edit=edits[index-1])
        return answer(declaration)
    return calls,dispatch


class MatchedRunnerTests(unittest.TestCase):
    def test_all_four_arms_deliver_the_declared_observations_in_three_disjoint_turns(self):
        original = case()
        records = []
        for arm in runner.ARMS:
            calls,dispatch = dispatches(arm)
            events = []
            record = runner.run_arm(original,arm,1,manifest(),dispatch,persist=events.append)
            records.append(record)
            self.assertEqual(record["status"],"complete")
            self.assertEqual(len(calls),3)
            self.assertEqual(len({context["operation_id"] for _,context in calls}),3)
            self.assertTrue(all(0 < context["remaining_seconds"] <= 30 for _,context in calls))
            self.assertEqual(record["lifecycle"],events)
            self.assertEqual(record["mode"],"scripted_mock")
            stage = record["stage_delivery"]
            execution = record["execution_delivery"]
            self.assertEqual(stage["status"],"delivered" if arm in ("inspection","combined") else "masked_noop")
            self.assertEqual(execution["status"],"delivered" if arm in ("execution","combined") else "masked_noop")
            self.assertEqual((stage["delivered_on_turn"],execution["delivered_on_turn"]),(2,3))
            self.assertEqual(stage["request_sha256"],record["turns"][1]["request_sha256"])
            self.assertEqual(execution["request_sha256"],record["turns"][2]["request_sha256"])
            for offset,receipt in enumerate((stage["receipt"],execution["receipt"]),start=1):
                self.assertEqual(len(receipt.encode()),runner.RECEIPT_BYTES)
                delivered = record["turns"][offset]["delivered_receipts"][offset-1]
                self.assertEqual(delivered,receipt)
                messages = record["turns"][offset]["request"]["input"]
                visible = json.loads(messages[-1]["content"])["observation"]
                self.assertEqual(visible,receipt)
            self.assertEqual(execution["actual"],tasks.execute_public(original,"KEEP"))
            self.assertFalse(record["receipt_padding"]["token_equality"])
            self.assertEqual([r["turn"] for r in record["turns"]],[1,2,3])
        self.assertEqual(len({r["session_id"] for r in records}),4)
        self.assertEqual(len({r["turns"][0]["operation_id"] for r in records}),4)
        self.assertEqual(original,case())

    def test_three_turn_requests_use_the_real_accounting_adapter_with_mocked_provider(self):
        import base64
        from datetime import datetime, timedelta, timezone
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from workflow_lab import matched_transport
        calls = []
        at = datetime(2026,12,3,tzinfo=timezone.utc)
        def provider(kind,body,timeout,cancelled):
            calls.append((kind,deepcopy(body)))
            if kind == "count":
                envelope = dict(object="response.input_tokens",input_tokens=500)
            else:
                key = body["text"]["format"]["schema"]["required"][0]
                declaration = {key:"cash_after_fees" if key == "stage" else "KEEP"}
                envelope = answer(declaration)
                envelope.pop("_dispatch")
                envelope.update(id="resp_integrated_"+str(len(calls)),service_tier="default",
                    usage=dict(input_tokens=500,output_tokens=20,total_tokens=520,
                               input_tokens_details=dict(cached_tokens=0),output_tokens_details=dict(reasoning_tokens=0)))
            raw = runner.canonical(envelope)
            return dict(status=200,request_id="req_integrated_"+str(len(calls)),
                        raw=base64.b64encode(raw).decode(),fault=None,latency_seconds=.01)
        with TemporaryDirectory() as folder:
            adapter = matched_transport.make_mock_dispatch(Path(folder),provider,project_id="proj_public_fixture",
                allocation_nanousd=505728000,deadline_utc=(at+timedelta(hours=1)).isoformat(),
                manifest_sha256="a"*64,price_receipt_sha256="b"*64,clock=lambda:at)
            try:
                record = runner.run_arm(case(),"combined",1,manifest(),adapter)
                self.assertEqual(record["status"],"complete")
                self.assertEqual(record["stage_delivery"]["status"],"delivered")
                self.assertEqual(record["execution_delivery"]["status"],"delivered")
                self.assertEqual([kind for kind,_ in calls],["count","generate"]*3)
                self.assertEqual(len(adapter.audit_records()),3)
                self.assertEqual(sum(row["response"]["_dispatch"]["model_calls"] for row in record["turns"]),0)
                self.assertEqual(adapter.totals()["held_nanousd"],0)
                for row in record["turns"]:
                    self.assertTrue(all(isinstance(message["content"],str) for message in row["request"]["input"]))
                    self.assertLessEqual(len(runner.canonical(row["request"])),16000)
            finally:
                adapter.close()

    def test_final_keep_restores_original_and_replacement_is_never_cumulative(self):
        original = case()
        for edits in ((edit_for("fill_price",0),"KEEP"),(edit_for("fill_price",0),edit_for("fee",1)),(edit_for("fee",0),edit_for("fee",0))):
            calls,dispatch = dispatches("combined",edits=edits)
            record = runner.run_arm(original,"combined",1,manifest(),dispatch)
            self.assertEqual(record["provisional_program"],tasks.program_for_edit(original,edits[0]))
            self.assertEqual(record["final_program"],tasks.program_for_edit(original,edits[1]))
            self.assertEqual(record["final_action"],edits[1])
            self.assertEqual(record["turns"][2]["request"]["max_output_tokens"],256)
            self.assertIn("KEEP restores the original",record["turns"][2]["request"]["instructions"])

    def test_every_valid_provisional_executes_once_even_without_feedback(self):
        for arm in runner.ARMS:
            calls,dispatch = dispatches(arm)
            with patch.object(tasks,"execute_public",wraps=tasks.execute_public) as execute:
                record = runner.run_arm(case(),arm,1,manifest(),dispatch)
                self.assertEqual(execute.call_count,1)
            visible = json.loads(record["execution_delivery"]["receipt"])["data"]
            self.assertEqual(bool(visible),arm in ("execution","combined"))
            if arm in ("execution","combined"):
                self.assertEqual(set(visible),{"closing_cash","residual"})

    def test_stage_selection_is_delivered_once_on_original_only(self):
        for arm in runner.ARMS:
            calls,dispatch = dispatches(arm,edits=(edit_for("fee",1),"KEEP"),first_stage="cash_after_fees")
            with patch.object(tasks,"inspect_case",wraps=tasks.inspect_case) as inspect:
                record = runner.run_arm(case(),arm,1,manifest(),dispatch)
                self.assertEqual(inspect.call_count,int(arm in ("inspection","combined")))
            data = json.loads(record["stage_delivery"]["receipt"])["data"]
            if data:
                self.assertEqual(data,tasks.inspect_case(case(),"cash_after_fees"))
                self.assertNotIn("residual",data)

    def test_private_labels_and_other_sessions_never_enter_requests(self):
        public = case()
        changed = deepcopy(public)
        changed.update(family="PRIVATE_FAMILY_PROBE",classification="PRIVATE_LABEL_PROBE",
                       economic_template="PRIVATE_CAUSE_PROBE",hidden_inputs=[{"PRIVATE_INPUT_PROBE":"secret"}],
                       expected_program={"PRIVATE_PROGRAM_PROBE":"secret"})
        a = runner.build_request(public,"direct",1,[],[],manifest(),engine=tasks)
        b = runner.build_request(changed,"direct",1,[],[],manifest(),engine=tasks)
        self.assertEqual(a,b)
        self.assertNotIn("PRIVATE_",json.dumps(b))
        self.assertNotIn("previous_response_id",b)
        for arm in runner.ARMS:
            calls,dispatch = dispatches(arm)
            record = runner.run_arm(changed,arm,1,manifest(),dispatch)
            self.assertNotIn("PRIVATE_",json.dumps([r["request"] for r in record["turns"]]))

    def test_schema_rejects_unavailable_inspection_malformed_or_incomplete_outputs(self):
        malformed = answer(dict(stage="cash_after_fees"))
        for turn,responses in ((1,[malformed]),(2,[answer(dict(stage="NOOP")),answer(dict(edit="NOT_AN_EDIT"))]),
                               (2,[answer(dict(stage="NOOP")),answer(dict(edit="KEEP"),status="incomplete")])):
            calls,dispatch = dispatches("direct",responses=responses)
            record = runner.run_arm(case(),"direct",1,manifest(),dispatch)
            self.assertEqual(record["status"],"invalid_response")
            self.assertEqual(len(calls),turn)
            self.assertIsNone(record["final_program"])
            self.assertFalse(record["stop_dispatch"])
        schema = runner.schema(2,"combined",tasks.INSPECTION_STAGES,tasks.EDITS)
        for raw in ('{"edit":"KEEP","edit":"fee_1"}','{"edit":"KEEP","extra":"x"}'):
            malformed = answer({})
            malformed["output"][0]["content"][0]["text"] = raw
            with self.assertRaises(ValueError): runner.parse_response(malformed,schema,"gpt-6-luna")

    def test_uncertain_dispatch_ends_arm_without_retry_and_retains_receipt(self):
        class DispatchStop(ValueError):
            code = "usage_unknown"
            receipt = {"held_nanousd":123,"model_calls":1}
        calls = []
        def dispatch(payload,context):
            calls.append(context)
            raise DispatchStop()
        record = runner.run_arm(case(),"execution",1,manifest(),dispatch)
        self.assertEqual(len(calls),1)
        self.assertTrue(record["stop_dispatch"])
        self.assertEqual(record["status"],"unknown")
        self.assertEqual(record["turns"][0]["response"]["receipt"],DispatchStop.receipt)
        self.assertEqual([r["status"] for r in record["turns"]],["unknown","not_run","not_run"])

    def test_selected_stage_is_not_credited_until_a_confirmed_following_response(self):
        original = case()
        cancelled = [False]
        calls, normal = dispatches("inspection")
        def first_only(payload, context):
            result = normal(payload,context)
            cancelled[0] = True
            return result
        record = runner.run_arm(original,"inspection",1,manifest(),first_only,cancelled=lambda:cancelled[0])
        self.assertEqual(len(calls),1)
        self.assertEqual(record["stage_delivery"]["status"],"prepared")
        self.assertIsNone(record["stage_delivery"]["delivered_on_turn"])
        def second_uncertain(payload,context):
            if context["operation_id"].endswith("-t1"):
                return answer(dict(stage="cash_after_fees"))
            raise TimeoutError("uncertain second request")
        record = runner.run_arm(original,"inspection",1,manifest(),second_uncertain)
        self.assertEqual(record["stage_delivery"]["status"],"dispatch_attempted")
        self.assertIsNone(record["stage_delivery"]["delivered_on_turn"])
        self.assertTrue(record["stop_dispatch"])

    def test_missing_unknown_or_changed_accounting_stops_aggregate_dispatch(self):
        for mutation in ("missing","unknown","mode"):
            first = answer(dict(stage="NOOP"))
            if mutation == "missing":del first["_dispatch"]
            elif mutation == "unknown":first["_dispatch"]["status"] = "unknown"
            else:first["_dispatch"]["mode"] = "fabricated"
            calls,dispatch = dispatches("direct",responses=[first])
            record = runner.run_arm(case(),"direct",1,manifest(),dispatch)
            self.assertEqual(record["status"],"unknown")
            self.assertTrue(record["stop_dispatch"])
            self.assertEqual(len(calls),1)

    def test_expired_or_cancelled_arm_dispatches_nothing_and_late_response_is_recorded(self):
        calls,dispatch = dispatches("direct")
        times = iter((0,91,91))
        record = runner.run_arm(case(),"direct",1,manifest(),dispatch,clock=lambda:next(times))
        self.assertEqual(record["status"],"timeout")
        self.assertEqual(calls,[])
        record = runner.run_arm(case(),"direct",1,manifest(),dispatch,cancelled=lambda:True)
        self.assertEqual(record["status"],"cancelled")
        self.assertEqual(calls,[])
        times = iter((0,0,91,91))
        record = runner.run_arm(case(),"direct",1,manifest(),dispatch,clock=lambda:next(times))
        self.assertEqual(record["status"],"timeout")
        self.assertEqual(len(calls),1)
        self.assertIsNotNone(record["turns"][0]["response"])

    def test_operation_identity_is_stable_and_resource_configuration_is_fixed(self):
        records = []
        for _ in range(2):
            _,dispatch = dispatches("direct")
            records.append(runner.run_arm(case(),"direct",1,manifest(),dispatch))
        self.assertEqual([r["operation_id"] for r in records[0]["turns"]],
                         [r["operation_id"] for r in records[1]["turns"]])
        for key,value in (("calls_per_arm",4),("input_tokens_per_call",3001),("output_tokens_per_call",257)):
            changed = manifest();changed["limits"][key] = value
            with self.assertRaises(ValueError): runner.run_arm(case(),"direct",1,changed,lambda *a:None)
        with self.assertRaises(ValueError): runner.padded_receipt("original_stage","delivered",{"value":"x"*2000})
