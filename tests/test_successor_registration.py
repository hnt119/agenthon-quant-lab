"""Admission, spending and the one-way smoke-to-evaluation transition."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts import successor_financial_repair as cli


class SuccessorRegistrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.packets={"smoke":cli.cases.smoke_packet(),"evaluation":cli.cases.make_packet(bytes(32))}
        cls.manifest=cli.manifest_for(cls.packets)

    def test_worst_case_counts_existing_hold_once(self):
        m=self.manifest
        self.assertEqual(sum(m["maximum_new_by_model_nanousd"].values()),18_385_920_000)
        self.assertEqual(m["allocation_nanousd"]-sum(m["maximum_new_by_model_nanousd"].values())
                         -m["prior_exposure_nanousd"],1_457_841_050)
        for name in cli.MODELS:
            self.assertEqual(m["phase_limits"]["smoke"][name],24)
            self.assertEqual(m["phase_limits"]["evaluation"][name],432)

    def test_frozen_order_covers_every_model_arm_start_once(self):
        for phase,packet in self.packets.items():
            schedule=cli.runner.assignment_order(packet,self.manifest,phase)
            slots={(c["id"],m,a,rep) for c,m,a,rep in schedule}
            self.assertEqual(len(schedule),8*len(packet))
            self.assertEqual(len(slots),len(schedule))
        self.assertTrue({c["family"] for c in self.packets["smoke"]}.isdisjoint(
            c["family"] for c in self.packets["evaluation"]))

    def test_smoke_failure_does_not_open_evaluation(self):
        with TemporaryDirectory() as tmp:
            live=Path(tmp)/"fixture"
            with patch.object(cli,"collect_phase",return_value=[]) as gather, patch.object(
                    cli,"phase_score",return_value=({},{"status":"passed","held_nanousd":0})):
                # Supply only the expected phase directory, as the mocked collector has no IO.
                def stopped(folder, phase, packet, manifest, dispatch):
                    (folder/phase).mkdir()
                    return []
                gather.side_effect=stopped
                with self.assertRaisesRegex(ValueError,"development_final_answer_gate"):
                    cli.run_campaign(live,self.packets,self.manifest,"proj_fixture",mock=True)
            self.assertEqual(gather.call_count,1)
            self.assertFalse((live/"evaluation").exists())
            self.assertFalse((live/"smoke-admission.json").exists())

    def test_incorrect_but_valid_smoke_choices_can_qualify(self):
        rows=[]
        for case,model,arm,rep in cli.runner.assignment_order(self.packets["smoke"],self.manifest,"smoke"):
            rows.append(dict(status="complete",arm=arm,
                stage_delivery={"status":"delivered" if arm in ("inspection","combined") else "masked_noop"},
                execution_delivery={"status":"delivered" if arm in ("execution","combined") else "masked_noop"}))
        checked={"status":"passed","held_nanousd":0}
        self.assertEqual(cli.qualify_smoke(rows,checked,{"all_repairs_correct":False},self.manifest)["status"],"passed")
        wrong=deepcopy(rows)
        wrong[0]["execution_delivery"]["status"]="prepared"
        with self.assertRaisesRegex(ValueError,"delivery"):
            cli.qualify_smoke(wrong,checked,{},self.manifest)
        with self.assertRaisesRegex(ValueError,"usage_audit"):
            cli.qualify_smoke(rows,dict(checked,held_nanousd=1),{},self.manifest)
