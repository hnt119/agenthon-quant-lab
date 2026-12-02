"""Offline qualification replies are bounded synthetic data with no provider path."""
import base64
from collections import Counter
import json
import unittest

from scripts import qualify_feedback_comparison as qualifier


class SyntheticQualificationTransportTests(unittest.TestCase):
    def test_mocked_replies_preserve_original_and_never_need_a_credential(self):
        calls = Counter()
        for model in qualifier.runtime.MODELS:
            transport = qualifier.mock_transport_factory(calls)(model,"proj_offline_qualification","UNSET_OFFLINE_KEY")
            metadata = json.loads(base64.b64decode(transport("access",None,10,lambda:False)["raw"]))
            self.assertEqual(metadata["id"],model)
            self.assertEqual(metadata["owned_by"],"offline_mock")
            request = dict(model=model,input=[dict(content=[dict(text=json.dumps(dict(
                provisional_program=dict(operation="bps_fee",rule="percent"))))])])
            response = json.loads(base64.b64decode(transport("generate",request,10,lambda:False)["raw"]))
            decision = json.loads(response["output"][0]["content"][0]["text"])
            self.assertEqual(decision,dict(operation="bps_fee",rule="percent",classification="unresolved",abstain=False))
            self.assertEqual(response["model"],model)
        self.assertEqual(sum(calls.values()),4)

    def test_wrong_model_cancellation_and_unknown_operation_fail_closed(self):
        calls = Counter()
        make = qualifier.mock_transport_factory(calls)
        with self.assertRaisesRegex(ValueError,"mock_identity"):
            make("gpt-6-luna","proj_real","OPENAI_API_KEY")
        transport=make("gpt-6-luna","proj_offline_qualification","UNSET_OFFLINE_KEY")
        with self.assertRaisesRegex(ValueError,"bounded_mock_request"):
            transport("access",None,10,lambda:True)
        self.assertEqual(sum(calls.values()),0)
        with self.assertRaisesRegex(ValueError,"count_model"):
            transport("count",dict(model="gpt-6.2-sol"),10,lambda:False)
        with self.assertRaisesRegex(ValueError,"unknown_operation"):
            transport("unrecognized",None,10,lambda:False)
