from copy import deepcopy
import unittest
from unittest.mock import patch
from studies.deterministic_repair_reference import benchmark as b
from studies.dated_discrepancy import finance


class DeterministicReferenceTests(unittest.TestCase):
    def test_all_rule_variants_translate_from_contract_without_answer_labels(self):
        cases=b.fixtures()
        for c in cases[:24]:
            p=c["packet"]
            program=b.reconstruct(p["contract"],p["path"])
            self.assertEqual(finance.discrepancy(finance.simulate(program,p["path"]),finance.independent(p["path"])),None)
        self.assertEqual(len(cases),28)
        self.assertEqual(b.fixtures(),cases)

    def test_incomplete_unsupported_contradictory_rules_abstain(self):
        for c in b.fixtures()[24:]:
            self.assertEqual(b.propose("contract-reconstruction",c["packet"])["action"],"abstain")
        p=deepcopy(b.fixtures()[0]["packet"])
        p["contract"]["lookback_sessions"]=3
        self.assertEqual(b.propose("contract-reconstruction",p)["action"],"abstain")

    def test_method_does_not_invoke_independent_scorer_or_use_starting_rules(self):
        packet=deepcopy(b.fixtures()[2]["packet"])
        packet["starting_program"]={"not":"a valid program"}
        with patch.object(finance,"independent",side_effect=AssertionError("scorer leaked")),patch.object(finance,"independent_winners",side_effect=AssertionError("labels leaked")):
            proposal=b.propose("contract-reconstruction",packet)
        self.assertEqual(proposal["action"],"submit")
        self.assertEqual(proposal["ledger_replays"],1)

    def test_scoring_detects_damage_and_keeps_abstention_nondelivery_separate(self):
        case=b.fixtures()[0]
        def damaged(method,packet):
            result=b.propose(method,packet)
            if method=="contract-reconstruction":result["program"]["mark"]="open"
            return result
        result=b.score([case],policy=damaged)
        tally=result["totals"]["contract-reconstruction"]
        self.assertEqual(tally["clean_damaged"],1)
        self.assertEqual(tally["final_ledger_correct"],0)
        abstain=result["totals"]["always-abstain"]
        self.assertEqual(abstain["clean_damaged"],0)
        self.assertEqual(abstain["abstentions_supported"],1)
        self.assertEqual(abstain["clean_preserved"],0)

    def test_scorer_rejects_fabricated_claims_and_method_costs_are_explicit(self):
        case=b.fixtures()[0]
        def wrong(method,packet):
            result=b.propose(method,packet)
            if method=="contract-reconstruction":result["claims"]={"sharpe":"undefined","wealth":"tie"}
            return result
        result=b.score([case],policy=wrong)
        self.assertEqual(result["totals"]["contract-reconstruction"]["joint_claims_correct"],0)
        self.assertEqual(result["totals"]["always-active"]["ledger_replays"],0)
        self.assertEqual(result["totals"]["starting-ledger"]["ledger_replays"],1)
        self.assertEqual(result["scoring_ledger_replays"],6)
