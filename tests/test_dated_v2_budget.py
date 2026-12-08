"""Read-only prior exposure reconstruction, independent of sealed corpus data."""
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from studies.dated_discrepancy_v2 import budget
from test_dated_receipt import record


class BudgetTests(unittest.TestCase):
    def fixture(self, root):
        path=Path(root)/"calls.sqlite3"
        assignments=[]
        with sqlite3.connect(path) as db:
            db.execute("CREATE TABLE header (id INTEGER PRIMARY KEY, body BLOB)")
            db.execute("CREATE TABLE calls (slot TEXT, reserved INTEGER, settled INTEGER, generated INTEGER, state TEXT, record BLOB)")
            for n in range(5):
                info, slot=record()
                slot["slot"]="case"+str(n)+".verdict"
                slot["scope"]="development"
                info["slot"]=slot["slot"]
                # Fixture wire identity must be unique and bound consistently.
                from hashlib import sha256
                import base64
                info["response"]["id"]="resp_original"+str(n)
                info["response_id"]=info["response"]["id"]
                raw=json.dumps(info["response"],sort_keys=True,separators=(",",":")).encode()
                info["response_raw_base64"]=base64.b64encode(raw).decode()
                info["response_sha256"]=sha256(raw).hexdigest()
                info["transport"]["request_id"]="req_original"+str(n)
                db.execute("INSERT INTO calls VALUES (?,?,?,?,?,?)",(info["slot"],info["reserved_nanousd"],info["settled_nanousd"],1,info["state"],json.dumps(info)))
                assignments.append(slot)
            header=dict(mode="live",stage="development",slots=[a["slot"] for a in assignments],qualification={"project_id":"proj_test"})
            db.execute("INSERT INTO header VALUES (1,?)",(json.dumps(header),))
        return path,assignments

    def test_original_wire_audit_is_readonly_and_does_not_need_corpus(self):
        with tempfile.TemporaryDirectory() as root:
            path, assignments=self.fixture(root)
            before=budget.file_hash(path)
            result=budget.audit_v1(path,assignments)
            self.assertEqual(result,dict(settled_nanousd=100000,held_nanousd=0,dispatched=5,rows=5,project_id="proj_test"))
            self.assertEqual(before,budget.file_hash(path))
            self.assertEqual(list(Path(root).iterdir()),[path])

    def test_forged_wire_assertions_are_rejected(self):
        with tempfile.TemporaryDirectory() as root:
            path,assignments=self.fixture(root)
            with sqlite3.connect(path) as db:
                raw=db.execute("SELECT record FROM calls LIMIT 1").fetchone()[0]
                info=json.loads(raw)
                info["usage"]["output_tokens"]=1
                db.execute("UPDATE calls SET record=? WHERE slot=?",(json.dumps(info),info["slot"]))
            with self.assertRaisesRegex(ValueError,"independent_settlement"):
                budget.audit_v1(path,assignments)

    def test_carried_holds_count_once_and_public_totals_bind(self):
        base=dict(total_exposure_nanousd=1841925875,historical_held_nanousd=20669950)
        v1=dict(settled_nanousd=4438375,held_nanousd=0,dispatched=5,rows=5)
        baseline=dict(stage_settled_nanousd=4438375,stage_held_nanousd=0,dispatched=5,
                      cumulative_exposure_nanousd=1846364250,cumulative_held_nanousd=20669950)
        self.assertEqual(budget.combine(base,v1,baseline),(1846364250,20669950))
        with self.assertRaisesRegex(ValueError,"v1_public_receipt_totals"):
            budget.combine(base,v1|{"settled_nanousd":0},baseline)
        with self.assertRaisesRegex(ValueError,"v1_cumulative_totals"):
            budget.combine(base|{"total_exposure_nanousd":0},v1,baseline)
        # An unresolved v1 reserve is added to both cumulative exposure and held.
        pending=v1|{"held_nanousd":500}
        frozen=baseline|{"stage_held_nanousd":500,"cumulative_exposure_nanousd":1846364750,"cumulative_held_nanousd":20670450}
        self.assertEqual(budget.combine(base,pending,frozen),(1846364750,20670450))
