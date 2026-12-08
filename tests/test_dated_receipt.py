"""Saved receipts must retain their frozen request and original wire meaning."""
import base64
from hashlib import sha256
import json
from unittest import TestCase

from studies.dated_discrepancy import receipt


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def record(state="complete"):
    answer = dict(action="unchanged", program=None, conclusions={"sharpe":"active", "wealth":"passive"})
    request = {"model":"gpt-6-luna", "input":"public packet", "max_output_tokens":1024}
    count_raw = canonical({"object":"response.input_tokens", "input_tokens":100})
    body = dict(id="resp_original",model="gpt-6-luna",status="completed",service_tier="default",tools=[],
                output=[dict(type="message",role="assistant",status="completed",
                             content=[dict(type="output_text",text=canonical(answer).decode())])],
                usage=dict(input_tokens=100,output_tokens=20,total_tokens=120,
                           input_tokens_details={"cached_tokens":0},output_tokens_details={"reasoning_tokens":5}))
    raw = canonical(body)
    info = dict(slot="case.verdict", model="gpt-6-luna", state=state,
                reserved_nanousd=537000,settled_nanousd=20000,generation_dispatched=True,
                request=request,request_sha256=sha256(canonical(request)).hexdigest(),
                counted_input=100,count_transport={"status":200,"fault":None},
                count_raw_sha256=sha256(count_raw).hexdigest(),
                count_raw_base64=base64.b64encode(count_raw).decode(),
                transport={"status":200,"fault":None,"request_id":"req_original"},
                response_sha256=sha256(raw).hexdigest(),response_raw_base64=base64.b64encode(raw).decode(),
                response_id="resp_original",response=body,
                usage=dict(input_tokens=100,ordinary_input_tokens=100,cached_input_tokens=0,
                           short_cache_write_tokens=0,long_cache_write_tokens=0,output_tokens=20,
                           reasoning_tokens=5,total_tokens=120))
    if state == "complete":
        info["answer"] = answer
    slot = dict(slot=info["slot"],request_sha256=info["request_sha256"])
    return info, slot


def check(info, slot):
    return receipt.check_record(info,slot,info["reserved_nanousd"],info["settled_nanousd"],
                                int(info["generation_dispatched"]),info["state"])


class ReceiptTests(TestCase):
    def test_complete_and_interrupted_after_settlement_are_accepted(self):
        for state in ("complete", "settled", "invalid_response"):
            info, slot = record(state)
            result = check(info,slot)
            self.assertEqual(result,dict(settled_nanousd=20000,held_nanousd=0,response_id="resp_original"))

    def test_answer_edit_is_rejected_even_with_correct_request_and_usage(self):
        info, slot = record()
        info["answer"]["conclusions"]["sharpe"] = "passive"
        with self.assertRaisesRegex(ValueError,"answer_binding"):
            check(info,slot)

    def test_usage_and_settled_cost_cannot_be_consistently_forged(self):
        info, slot = record()
        info["usage"]["ordinary_input_tokens"] = 50
        info["settled_nanousd"] = 15000
        with self.assertRaisesRegex(ValueError,"independent_settlement"):
            check(info,slot)
        info, slot = record()
        info["usage"]["total_tokens"] = 130
        with self.assertRaisesRegex(ValueError,"independent_settlement"):
            check(info,slot)

    def test_wire_and_response_identity_are_bound(self):
        for field,value in (("response_sha256","0"*64),("response_raw_base64","bad!"),
                            ("response_id","resp_different")):
            info, slot = record()
            info[field] = value
            with self.subTest(field=field),self.assertRaises(ValueError):
                check(info,slot)
        info, slot = record()
        info["response"]["usage"]["output_tokens"] = 99
        with self.assertRaisesRegex(ValueError,"response_identity"):
            check(info,slot)

    def test_request_slot_sql_and_token_reservation_corruption(self):
        info, slot = record()
        info["request"]["input"] = "different problem"
        with self.assertRaisesRegex(ValueError,"frozen_request"):
            check(info,slot)
        info, slot = record()
        info["slot"] = "another.verdict"
        with self.assertRaisesRegex(ValueError,"sql_binding"):
            check(info,slot)
        info, slot = record()
        with self.assertRaisesRegex(ValueError,"sql_binding"):
            receipt.check_record(info,slot,info["reserved_nanousd"],20001,1,"complete")
        info, slot = record()
        info["counted_input"] = 101
        with self.assertRaisesRegex(ValueError,"counted_reservation"):
            check(info,slot)

    def test_unknown_and_count_intent_preserve_hold(self):
        for state,generated in (("unknown",True),("dispatched",True),("count_intent",False)):
            info, slot = record()
            for key in ("response", "response_id", "usage", "answer", "response_raw_base64", "response_sha256"):
                info.pop(key, None)
            info.update(state=state,settled_nanousd=None,generation_dispatched=generated)
            result = check(info,slot)
            self.assertEqual(result["held_nanousd"],537000)
        info, slot = record()
        for key in ("response", "response_id", "usage", "answer"):
            info.pop(key,None)
        info.update(state="unknown",settled_nanousd=None)
        info["response_raw_base64"] = base64.b64encode(b"{truncated").decode()
        info["response_sha256"] = sha256(b"{truncated").hexdigest()
        self.assertEqual(check(info,slot)["held_nanousd"],537000)

    def test_confirmed_unsent_has_zero_charge_and_no_response(self):
        info, slot = record()
        for key in ("response", "response_id", "usage", "answer", "response_raw_base64", "response_sha256"):
            info.pop(key,None)
        info.update(state="confirmed_unsent",settled_nanousd=0,generation_dispatched=False)
        self.assertEqual(check(info,slot)["settled_nanousd"],0)
        info["settled_nanousd"] = 1
        with self.assertRaisesRegex(ValueError,"confirmed_unsent"):
            check(info,slot)

    def test_incomplete_response_is_billed_but_has_no_completed_answer(self):
        info, slot = record("invalid_response")
        info["response"]["status"] = "incomplete"
        raw = canonical(info["response"])
        info["response_sha256"] = sha256(raw).hexdigest()
        info["response_raw_base64"] = base64.b64encode(raw).decode()
        self.assertEqual(check(info,slot)["settled_nanousd"],20000)
        with self.assertRaisesRegex(ValueError,"incomplete_response"):
            receipt.completed_answer(info["response"])

    def test_missing_wire_and_duplicate_keys_are_rejected(self):
        info, slot = record()
        info.pop("response_raw_base64")
        with self.assertRaisesRegex(ValueError,"wire_missing"):
            check(info,slot)
        info, slot = record()
        raw = b'{"model":"gpt-6-luna","model":"gpt-6-luna"}'
        info["response_sha256"] = sha256(raw).hexdigest()
        info["response_raw_base64"] = base64.b64encode(raw).decode()
        with self.assertRaisesRegex(ValueError,"duplicate_key"):
            check(info,slot)
