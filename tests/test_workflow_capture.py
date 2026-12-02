"""Boundary checks on invented controls, independent of the frozen study roster."""
import subprocess
import sys
import unittest
from unittest.mock import patch

from workflow_lab.capture import capture


class CaptureBoundaryTests(unittest.TestCase):
    def test_capture_dependencies_exclude_trusted_grade_and_renderer(self):
        code = ("import sys; from workflow_lab.capture import capture; "
                "assert not {'workflow_lab.grading','workflow_lab.render','workflow_lab.check'}.intersection(sys.modules)")
        subprocess.run([sys.executable, "-B", "-c", code], check=True, timeout=10)

    def test_timeout_preserves_denominator_and_other_revision(self):
        import workflow_lab.capture as module
        original = module.step

        def injected(inputs, program, mode):
            if mode == "masked":
                raise TimeoutError
            return original(inputs, program, mode)

        fixture = dict(id="boundary", family="synthetic", provisional=dict(execution="adverse", charge="once"),
                       inputs=dict(cash="80", holdings="0", qty="1", quote="30", slip="1", fee="2", mark="30"))
        with patch.object(module, "step", injected):
            rows, times = capture([fixture])
        result = rows[0]["conditions"]
        self.assertEqual(result["masked"]["status"], "timeout")
        self.assertEqual(result["verifier"]["status"], "complete")
        self.assertEqual(set(times["boundary"]), set(result))
