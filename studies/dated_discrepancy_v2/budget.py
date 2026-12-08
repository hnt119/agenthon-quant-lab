"""Read-only reconstruction of the complete carried exposure; no corpus reads.

Original wire receipts are independently repriced with the frozen v1 checker.
Only aggregate values and content digests enter the public projection.
"""
from hashlib import sha256
import json
from pathlib import Path

from studies.authored_failure_feedback import risk
from studies.dated_discrepancy import campaign as v1_campaign, receipt as v1_receipt

BASELINE = "reports/dated-discrepancy-v1/development.json"
LEDGER = "dated-discrepancy-v1/live/development/gateway/calls.sqlite3"


def check(ok, message):
    if not ok:
        raise ValueError("dated_v2_budget/" + message)


def load(path):
    return json.loads(Path(path).read_bytes())


def file_hash(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def audit_v1(path, assignments):
    """Audit only saved requests/responses, never sealed programs or held paths."""
    expected = {a["slot"]: a for a in assignments if a["scope"] == "development"}
    held = settled = dispatched = rows = 0
    response_ids, request_ids = set(), set()
    with risk.readonly(path) as db:
        db.execute("BEGIN")
        header = json.loads(db.execute("SELECT body FROM header WHERE id=1").fetchone()[0])
        check(header["mode"] == "live" and header["stage"] == "development"
              and header["slots"] == list(expected), "v1_header")
        for slot, reserved, amount, generated, state, raw in db.execute(
                "SELECT slot,reserved,settled,generated,state,record FROM calls ORDER BY rowid"):
            check(slot in expected, "unregistered_v1_slot")
            info = json.loads(raw)
            result = v1_receipt.check_record(info, expected[slot], reserved, amount, generated, state)
            for identity, seen in ((result["response_id"], response_ids),
                                   ((info.get("transport") or {}).get("request_id"), request_ids)):
                if identity:
                    check(identity not in seen, "duplicate_v1_provider_identity")
                    seen.add(identity)
            held += result["held_nanousd"]
            settled += result["settled_nanousd"] or 0
            dispatched += generated
            rows += 1
    return dict(settled_nanousd=settled, held_nanousd=held, dispatched=dispatched,
                rows=rows, project_id=header["qualification"]["project_id"])


def combine(base, audited, baseline):
    check(audited["settled_nanousd"] == baseline["stage_settled_nanousd"]
          and audited["held_nanousd"] == baseline["stage_held_nanousd"]
          and audited["dispatched"] == baseline["dispatched"]
          and audited["rows"] == 5, "v1_public_receipt_totals")
    total = base["total_exposure_nanousd"] + audited["settled_nanousd"] + audited["held_nanousd"]
    held = base["historical_held_nanousd"] + audited["held_nanousd"]
    check(total == baseline["cumulative_exposure_nanousd"]
          and held == baseline["cumulative_held_nanousd"], "v1_cumulative_totals")
    return total, held


def reconstruct(repo, root=None):
    """Reconcile known history and current inventory without a provider request."""
    repo = Path(repo).resolve(strict=True)
    root = Path(root or Path.home()/".local/share/agenthon-quant-lab").resolve(strict=True)
    # Existing v1 spine checks the older independent audits and exact inventory.
    check(root == v1_campaign.VAULT.parent.resolve(), "canonical_historical_root_required")
    before = risk.inventory(root)
    baseline = load(repo/BASELINE)
    check(file_hash(root/LEDGER) == baseline["ledger_sha256"], "v1_ledger_digest")
    closure = root/"dated-discrepancy-v1/live/development/closure.json"
    check(file_hash(closure) == baseline["closure_sha256"], "v1_closure_digest")
    registration = load(repo/"studies/dated_discrepancy/registration.json")
    check(file_hash(repo/"studies/dated_discrepancy/registration.json") == baseline["registration_sha256"], "v1_registration_digest")
    with risk.readonly(root/LEDGER) as db:
        header = json.loads(db.execute("SELECT body FROM header WHERE id=1").fetchone()[0])
        check(header["manifest_sha256"] == baseline["registration_sha256"], "v1_manifest_binding")
    audited = audit_v1(root/LEDGER, registration["assignments"])
    base = v1_campaign.spending("development", audited["project_id"], active_stage=True)
    total, held = combine(base, audited, baseline)
    check(risk.inventory(root) == before, "inventory_changed_during_read")
    common = dict(total_exposure_nanousd=total, prior_held_nanousd=held,
                  inventory_sha256=risk.inventory_digest(before))
    private = dict(passed=True, project_id=audited["project_id"], inventory=before,
                   unaccounted_local_live_ledgers=0, **common)
    public = dict(schema="dated-discrepancy-v2-prior-exposure/v1", passed=True,
                  baseline_receipt_sha256=file_hash(repo/BASELINE),
                  prior_inventory_sha256=base["inventory_sha256"],
                  prior_independent_billing_sha256=file_hash(repo/"reports/authored-failure-feedback-v1/independent-billing.json"),
                  v1_registration_sha256=baseline["registration_sha256"],
                  v1_settled_nanousd=audited["settled_nanousd"],v1_held_nanousd=audited["held_nanousd"],
                  v1_rows_reconciled=audited["rows"],v1_ledger_sha256=baseline["ledger_sha256"],
                  v1_closure_sha256=baseline["closure_sha256"],
                  project_sha256=sha256(audited["project_id"].encode()).hexdigest(),
                  actual_invoice_paid_usd=None,
                  limitations=["Canonical local exposure only; unrelated remote or unlogged spend is not observable.",
                               "Historical holds remain included once; invoice payment is unknown."], **common)
    return private, public
