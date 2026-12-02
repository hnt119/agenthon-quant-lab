"""Offline examples cover new model grouping, paired analysis and aggregate costs."""
from copy import deepcopy
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from test_feedback_reference_audit import toy_roster

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("comparison_score_test", ROOT / "scripts/score_feedback_comparison.py")
score = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(score)


def fixture(mode="scripted_mock"):
    cases, refs = toy_roster()
    manifest = json.loads((ROOT / "experiments/feedback-comparison-v2/manifest.json").read_bytes())
    records = []
    for slot in score.expected_inventory(cases):
        case = next(c for c in cases if c["id"] == slot["case_id"])
        # The first model benefits from feedback; the other preserves every start.
        repaired = slot["model"] == "gpt-6-luna" and slot["condition"] == "verifier"
        program = refs[case["id"]]["expected_program"] if repaired else case["program"]
        prices = score.model_view(manifest,slot["model"])["prices"]
        reserved = prices["reservation_input_nanousd_per_token"] + 512*prices["output_nanousd_per_token"]
        settled = prices["ordinary_input_nanousd_per_token"] + prices["output_nanousd_per_token"]
        records.append({**slot,"request_sha256":"a"*64,"status":"complete",
                        "decision":{**program,"classification":case["classification"],"abstain":False},
                        "usage":dict(input_tokens=1,output_tokens=1,cached_input_tokens=0),
                        "counted_input":1,"reserved_nanousd":reserved,"settled_nanousd":settled,
                        "latency_seconds":.25,"model_calls":int(mode=="live"),
                        "simulated_model_calls":int(mode=="scripted_mock"),"count_requests":1,
                        "mode":mode,"billing_tier":"default","response_sha256":None,
                        "response_id":None,"provider_request_id":None,"error":None})
    return cases,refs,records,manifest


class ComparisonScoringTests(TestCase):
    def test_four_rows_with_correct_denominators_and_separate_deterministic_reference(self):
        cases,refs,records,manifest = fixture()
        result = score.analyze(cases,refs,records,manifest,mode="scripted_mock")
        self.assertEqual(len(result["comparison_table"]),4)
        self.assertEqual([r["successful_repairs"] for r in result["comparison_table"]],[0,30,0,0])
        for row in result["comparison_table"]:
            self.assertEqual((row["defective_assignments"],row["correct_control_assignments"]),(30,30))
            self.assertEqual((row["correct_controls_preserved"],row["new_errors"]),(30,0))
        self.assertEqual(result["deterministic_reference"]["repetitions"],1)
        self.assertEqual(result["deterministic_reference"]["exact_repairs"],10)
        self.assertEqual(result["models"]["gpt-6-luna"]["primary"]["difference_pp"],100)
        self.assertEqual(result["models"]["gpt-6.2-sol"]["primary"]["difference_pp"],0)
        contrast=result["secondary_model_comparison"]
        self.assertEqual(contrast["difference_pp"],-100)
        self.assertEqual(contrast["conditional_family_interval_pp"],[-100,-100])
        self.assertNotIn("developer-",json.dumps(result))

    def test_mocked_resource_metrics_cannot_be_reported_as_live_cost_or_latency(self):
        cases,refs,records,manifest = fixture()
        result=score.analyze(cases,refs,records,manifest,mode="scripted_mock")
        self.assertEqual(result["actual_model_calls"],0)
        self.assertEqual(result["settled_list_cost_usd"],0)
        self.assertEqual(result["unresolved_exposure_usd"],0)
        self.assertEqual(result["unused_authorization_usd"],20)
        for row in result["comparison_table"]:
            self.assertEqual(row["known_generation_latency_seconds"],0)
            self.assertIsNone(row["mean_known_generation_latency_seconds"])
        self.assertIn("Offline qualification",score.markdown(result))
        records[0]["model_calls"]=1
        with self.assertRaisesRegex(ValueError,"mock_claims_real_model_call"):
            score.analyze(cases,refs,records,manifest,mode="scripted_mock")

    def test_model_prices_and_known_latency_reconcile_with_aggregate_exposure(self):
        cases,refs,records,manifest = fixture("live")
        result=score.analyze(cases,refs,records,manifest,mode="live")
        expected=sum(r["settled_nanousd"] for r in records)
        self.assertAlmostEqual(result["settled_list_cost_usd"],expected/1e9)
        self.assertAlmostEqual(result["unused_authorization_usd"],20-expected/1e9)
        self.assertEqual(result["actual_model_calls"],240)
        for row in result["comparison_table"]:
            self.assertEqual(row["latency_observations"],60)
            self.assertEqual(row["mean_known_generation_latency_seconds"],.25)
            self.assertEqual(row["median_known_generation_latency_seconds"],.25)
        self.assertNotEqual(result["comparison_table"][0]["known_list_cost_usd"],result["comparison_table"][2]["known_list_cost_usd"])

    def test_missing_and_invalid_results_remain_in_their_assignments(self):
        cases,refs,records,manifest=fixture("live")
        defect=next(c["id"] for c in cases if c["classification"]=="defective")
        unknown=next(r for r in records if r["case_id"]==defect and r["condition"]=="verifier" and r["model"]=="gpt-6-luna")
        unknown.update(status="unknown",decision=None,usage=None,settled_nanousd=None,latency_seconds=None,billing_tier=None)
        missing=next(r for r in records if r["case_id"]==defect and r["condition"]=="masked" and r["model"]=="gpt-6-luna")
        missing.update(status="not_run",decision=None,usage=None,settled_nanousd=None,latency_seconds=None,billing_tier=None,
                       model_calls=0,reserved_nanousd=0,counted_input=None,count_requests=0)
        invalid=next(r for r in records if r["model"]=="gpt-6.2-sol")
        invalid.update(status="invalid_response",decision=None)
        result=score.analyze(cases,refs,records,manifest,mode="live")
        luna=result["models"]["gpt-6-luna"]
        self.assertEqual(luna["primary"]["complete_pairs"],29)
        self.assertEqual(luna["conditions"]["masked"]["missing"],1)
        self.assertEqual(luna["conditions"]["verifier"]["missing"],1)
        self.assertEqual(sum(row["invalid_outcomes"] for row in result["comparison_table"]),1)
        self.assertGreater(result["unresolved_exposure_usd"],0)
        self.assertEqual(luna["assigned_slots"],120)

    def test_wrong_model_duplicate_slot_and_fabricated_usage_are_rejected(self):
        for mutation in ("model","duplicate","usage","cost","roster","parameters"):
            cases,refs,records,manifest=fixture("live")
            if mutation=="model":records[0]["model"]="unqualified-model"
            elif mutation=="duplicate":records[1]=deepcopy(records[0])
            elif mutation=="usage":records[0]["usage"]["cached_input_tokens"]=5
            elif mutation=="cost":records[0]["settled_nanousd"]=1
            elif mutation=="roster":records.pop()
            else:manifest["parameters"]["reasoning"]["effort"]="high"
            with self.subTest(mutation=mutation),self.assertRaises(ValueError):
                score.analyze(cases,refs,records,manifest,mode="live")

    def test_independent_inventory_matches_renderer_in_both_arm_orders(self):
        cases,_,_,manifest=fixture()
        spec=importlib.util.spec_from_file_location("comparison_inventory_renderer",ROOT/"scripts/prepare_feedback_comparison.py")
        producer=importlib.util.module_from_spec(spec);spec.loader.exec_module(producer)
        rendered=producer.expected_slots(cases,manifest)
        independently=score.expected_inventory(cases)
        self.assertEqual([{key:row[key] for key in independently[0]} for row in rendered],independently)
        self.assertEqual([row["condition"] for row in independently[:4]],["masked","masked","verifier","verifier"])
        self.assertEqual([row["condition"] for row in independently[4:8]],["verifier","verifier","masked","masked"])
        self.assertEqual(len({r["request_id"] for r in independently}),240)


class CapturedRowTests(TestCase):
    """Inspect raw mocked provider records independently of the launcher."""
    def setUp(self):
        from scripts import run_feedback_comparison as runtime
        self.runtime=runtime
        self.temp=TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        (self.root/"requests").mkdir();(self.root/"slots").mkdir()
        self.manifest=runtime.protocol.load_manifest()
        cases,self.references=toy_roster()
        self.case=cases[0]
        self.slot=runtime.protocol.expected_slots(cases,self.manifest)[0]
        self.request=runtime.protocol.request(self.case,self.slot["condition"],self.slot["model"])
        (self.root/"requests"/self.slot["filename"]).write_bytes(score.canonical(self.request))
        self.ledger=runtime.AggregateLedger(self.root/"ledger.sqlite",20_000_000_000,self.manifest)
        self.addCleanup(self.ledger.close)
        self.folder=self.root/"slots"/(f'{self.slot["index"]:03d}-'+self.slot["request_id"])

    def run_row(self, kind="valid"):
        import base64
        answer={**self.references[self.case["id"]]["expected_program"],"classification":self.case["classification"],"abstain":False}
        envelope=dict(id="resp_public_row",model=self.slot["model"],status="completed",service_tier="default",
                      output=[dict(type="message",role="assistant",status="completed",
                                   content=[dict(type="output_text",text=json.dumps(answer))])],
                      usage=dict(input_tokens=600,output_tokens=40,total_tokens=640,
                                 input_tokens_details=dict(cached_tokens=0),output_tokens_details=dict(reasoning_tokens=0)))
        def transport(operation,*args):
            if operation=="count":
                raw=score.canonical(dict(object="response.input_tokens",input_tokens=600));fault=None
            elif kind=="interrupted":
                raise TimeoutError("recorded interruption")
            elif kind=="oversized":
                raw=b"x"*(131072+1);fault="response_too_large"
            else:
                if kind=="missing_usage":envelope.pop("usage",None)
                raw=score.canonical(envelope);fault=None
            return dict(status=200,request_id="req_public_row",raw=base64.b64encode(raw).decode(),fault=fault,latency_seconds=.01)
        return self.runtime.run_slot(self.slot,self.request,self.case["program"]["operation"],self.root,
                                     self.ledger,transport,lambda:10,lambda:False,"scripted_mock")

    def verify(self,row):
        gateway=self.runtime.p
        score.validate_row(self.root,row,self.slot,self.case,self.manifest,gateway,
                           {"response":{},"request":{}},"scripted_mock")

    def test_valid_capture_and_altered_raw_usage_are_distinguished(self):
        import base64
        row=self.run_row();self.verify(row)
        response=self.folder/"response.bin"
        envelope=json.loads(response.read_bytes());envelope["usage"]["output_tokens"]=41;envelope["usage"]["total_tokens"]=641
        raw=score.canonical(envelope);response.write_bytes(raw)
        meta=json.loads((self.folder/"transport.json").read_bytes());meta["raw"]=base64.b64encode(raw).decode()
        (self.folder/"transport.json").write_bytes(score.canonical(meta))
        row["response_sha256"]=sha256(raw).hexdigest()
        (self.folder/"final.json").write_bytes(score.canonical(row))
        with self.assertRaisesRegex(ValueError,"record_usage_substitution"):
            self.verify(row)

    def test_count_response_and_count_projection_must_agree(self):
        row=self.run_row();self.verify(row)
        path=self.folder/"count.json"
        path.write_bytes(score.canonical(dict(object="response.input_tokens",input_tokens=601)))
        with self.assertRaisesRegex(ValueError,"count_substitution"):
            self.verify(row)

    def test_changed_request_and_final_projection_are_rejected(self):
        row=self.run_row();self.verify(row)
        changed=deepcopy(row);changed["decision"]["classification"]="unresolved"
        with self.assertRaisesRegex(ValueError,"final_substitution"):
            self.verify(changed)
        path=self.root/"requests"/self.slot["filename"]
        request=json.loads(path.read_bytes());request["model"]="gpt-unapproved"
        path.write_bytes(score.canonical(request))
        with self.assertRaises(ValueError):
            self.verify(row)

    def test_missing_usage_is_held_without_financial_claim(self):
        row=self.run_row("missing_usage");self.verify(row)
        self.assertEqual(row["status"],"unknown")
        self.assertIsNone(row["decision"])
        self.assertIsNone(row["settled_nanousd"])
        self.assertGreater(self.ledger.totals()["held_nanousd"],0)

    def test_oversized_and_interrupted_requests_retain_unknown_outcomes(self):
        row=self.run_row("oversized");self.verify(row)
        self.assertEqual(row["status"],"unknown")
        self.assertEqual((self.folder/"response.bin").stat().st_size,131073)
        self.assertIsNone(row["settled_nanousd"])

    def test_interrupted_request_keeps_reservation_without_fabricated_reply(self):
        row=self.run_row("interrupted");self.verify(row)
        self.assertEqual(row["status"],"unknown")
        self.assertFalse((self.folder/"response.bin").exists())
        self.assertGreater(row["reserved_nanousd"],0)
