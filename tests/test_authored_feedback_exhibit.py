"""Public evidence checks read data only."""

from pathlib import Path
import shutil
import tempfile
import unittest

from scripts import authored_feedback_exhibit as e

ROOT = Path(__file__).resolve().parents[1]


class SelectionTests(unittest.TestCase):
    def outcomes(self):
        return {i: {a: ("graded", True) for a in e.ARMS} for i in e.SCORED}

    def test_first_evaluable_discordance(self):
        x = self.outcomes()
        x["a03"]["notice"] = ("graded", False)
        x["b01"]["execution"] = ("graded", False)
        self.assertEqual(e.choose_example(x), ("a03", True))

    def test_invalid_delivery_is_not_evaluable_discordance(self):
        x = self.outcomes()
        x["b13"]["notice"] = ("invalid", False)
        self.assertEqual(e.choose_example(x), ("a01", False))

    def test_fallback_skips_unevaluable_first_case(self):
        outcomes = self.outcomes()
        outcomes["a01"]["notice"] = ("invalid", False)
        self.assertEqual(e.choose_example(outcomes), ("a02", False))

    def test_numeric_tamper(self):
        rows = []
        for group, count in [("public", 2), ("withheld", 4)]:
            for n in range(count):
                rows.append(
                    dict(
                        id=f"{group}-{n}",
                        group=group,
                        inputs={"x": n},
                        expected={"v": n},
                        observed={"v": n},
                        valid=True,
                        errors=[],
                        passed=True,
                    )
                )
        grade = dict(status="graded", rows=rows, whole_correct=True)
        self.assertEqual(e.verdict(grade), ("graded", True))
        grade["rows"][0]["observed"]["v"] = 999
        with self.assertRaisesRegex(e.ExhibitError, "row_verdict_changed"):
            e.verdict(grade)


class PublicInputTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.report = Path(self.temp.name)
        original = ROOT / "reports/authored-failure-feedback-v1"
        for name in (
            "closed.json.gz",
            "capture.json",
            "closed.json",
            "analysis.json",
            "billing.json",
            "replay.json",
            "inapplicable-edit.json",
        ):
            if (original / name).exists():
                shutil.copyfile(original / name, self.report / name)
        self.study = ROOT / "studies/authored_failure_feedback"

    def build(self):
        return e.build(self.report, self.study)

    def test_real_closed_inputs_and_determinism(self):
        first = self.build()
        self.assertEqual(first, self.build())
        self.assertEqual(first["arms"]["notice"]["fully_correct"], 35)
        self.assertEqual(first["arms"]["execution"]["fully_correct"], 36)
        self.assertEqual(first["selected_example"]["case_id"], "a01")
        self.assertFalse(first["selected_example"]["evaluable_discordance"])
        self.assertEqual(
            first["a01_trace"]["worked_calculation"]["initial_base_units"], 776
        )
        self.assertEqual(
            first["a01_trace"]["worked_calculation"]["notice_base_units"], 784
        )
        self.assertEqual(
            first["a01_trace"]["worked_calculation"]["execution_base_units"], 784
        )
        self.assertEqual(
            first["delivery_details"][0]["requested_old_text_occurrences"], 0
        )
        self.assertIsNone(first["delivery_details"][0]["financial_grade"])
        raw = e.canonical(first)
        for private in (
            b"raw_response_base64",
            b"request_id",
            b"slot_sha256",
            b"def calculate",
            b"withheld-1",
            b"/private/tmp",
        ):
            self.assertNotIn(private, raw)
        self.assertLess(len(raw), 10000)

    def test_supplement_tamper(self):
        p = self.report / "inapplicable-edit.json"
        value = e.read(p)
        value["step"]["edits"][0]["old"] += "x"
        p.write_bytes(e.canonical(value))
        with self.assertRaisesRegex(e.ExhibitError, "inapplicable_answer_binding"):
            self.build()

    def test_analysis_tamper(self):
        p = self.report / "analysis.json"
        value = e.read(p)
        value["primary"]["registered_point_pp"] = 9
        p.write_bytes(e.canonical(value))
        with self.assertRaisesRegex(e.ExhibitError, "primary_mismatch"):
            self.build()

    def test_unverified_replay_rejected(self):
        p = self.report / "replay.json"
        value = e.read(p)
        value["passed"] = False
        p.write_bytes(e.canonical(value))
        with self.assertRaisesRegex(e.ExhibitError, "replay_unverified"):
            self.build()


if __name__ == "__main__":
    unittest.main()
