"""Read-only canonical local spending reconciliation; never consults a provider."""
from hashlib import sha256
import importlib
import json
from pathlib import Path
import sqlite3
import sys

from .policy import PRIOR_EXPOSURE_NANOUSD, PRIOR_HISTORICAL_HOLD_NANOUSD, STUDY_ID

LIVE = (
    'matched-financial-repair-v1/live/provider-dispatch/reservations.sqlite',
    'matched-financial-repair-v2/live/provider-dispatch/reservations.sqlite',
    'financial-source-workflows-v1/gateway/gateway.sqlite3',
    'financial-source-workflows-v2/gateway/gateway.sqlite3',
    'financial-source-workflows-v3/gateway/gateway.sqlite3',
    'failed-proposal-feedback-v1/gateway/gateway.sqlite3',
)
MOCK = tuple(f'controlled-v1/accepted-mock/{phase}/accounting.sqlite3'
             for phase in ('development', 'evaluation', 'validation'))


def require(ok, code):
    if not ok:
        raise ValueError('base_risk/' + code)


def read(path):
    return json.loads(Path(path).read_bytes())


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def readonly(path):
    db = sqlite3.connect(Path(path).resolve().as_uri() + '?mode=ro', uri=True)
    db.execute('PRAGMA query_only=ON')
    return db


def inventory(root, *, exclude_own=False):
    root = Path(root).resolve(strict=True)
    paths = sorted({p for pattern in ('*.sqlite', '*.sqlite3', '*.db') for p in root.rglob(pattern)})
    require(len(paths) <= 100, 'inventory_bound')
    result = {}
    own = f'{STUDY_ID}/gateway/gateway.sqlite3'
    for path in paths:
        require(not path.is_symlink() and path.resolve().is_relative_to(root), 'untrusted_ledger_path')
        relative = path.relative_to(root).as_posix()
        if exclude_own and relative == own:
            continue
        result[relative] = digest(path)
    return result


def inventory_digest(values):
    return sha256(json.dumps(values, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def snapshot_guard(root, expected):
    current = inventory(root, exclude_own=True)
    require(current == expected, 'local_spending_inventory_changed')


def scan_machine_risk(repo, *, root=None, project_id=None):
    repo = Path(repo).resolve(strict=True)
    root = Path(root or Path.home() / '.local/share/agenthon-quant-lab').resolve(strict=True)
    before = inventory(root)
    unknown = set(before) - set(LIVE) - set(MOCK)
    require(not unknown, 'unaccounted_local_ledger')
    require(set(before) == set(LIVE) | set(MOCK), 'missing_known_spending_evidence')
    for relative in MOCK:
        with readonly(root / relative) as db:
            require(db.execute('SELECT mode FROM campaign').fetchall() == [('mock',)], 'mock_classification_changed')
    projects = []
    oldest_public = read(repo / 'reports/matched-financial-repair-v1/public.json')['exposure']
    with readonly(root / LIVE[0]) as db:
        old_settled, old_held, old_count = db.execute(
            'SELECT COALESCE(SUM(settled),0),COALESCE(SUM(CASE WHEN settled IS NULL THEN reserved ELSE 0 END),0),COUNT(*) FROM calls'
        ).fetchone()
    require((old_settled, old_held, old_count) == (oldest_public['settled_nanousd'], oldest_public['held_nanousd'], 1), 'oldest_live_ledger_changed')
    projects.append(read((root / LIVE[0]).parent / 'header.json')['project_id'])
    carried = read(repo / 'experiments/matched-financial-repair-v2/prior-exposure.json')
    require(sum(row['settled'] + row['held'] for row in carried['records']) == 156_238_950, 'legacy_carry')
    historical_hold = sum(row['held'] for row in carried['records'])
    require(historical_hold == PRIOR_HISTORICAL_HOLD_NANOUSD, 'legacy_hold')
    previous = read(repo / 'reports/matched-financial-repair-v2/billing-audit.json')['totals']
    with readonly(root / LIVE[1]) as db:
        settled, held, count = db.execute(
            'SELECT COALESCE(SUM(settled),0),COALESCE(SUM(CASE WHEN settled IS NULL THEN reserved ELSE 0 END),0),COUNT(*) FROM operations'
        ).fetchone()
    require((settled, held, count) == (previous['current_settled_nanousd'], previous['current_held_nanousd'], 912), 'matched_successor_spend_changed')
    header = read((root / LIVE[1]).parent / 'header.json')
    require(header['prior_exposure_nanousd'] == carried['carried_nanousd'], 'matched_prior_changed')
    require(settled + held + carried['carried_nanousd'] == previous['total_exposure_nanousd'], 'matched_total')
    projects.append(header['project_id'])
    for source_path in (repo, repo / 'studies/financial_source_workflows'):
        if str(source_path) not in sys.path:
            sys.path.insert(0, str(source_path))
    audit = importlib.import_module('studies.financial_source_workflows.provider.audit')
    cumulative = previous['total_exposure_nanousd']
    source_calls = 0
    for version in ('v1', 'v2', 'v3'):
        vault = root / f'financial-source-workflows-{version}'
        closure = read(vault / 'closure.json')
        result = audit.audit_gateway(vault / 'gateway/gateway.sqlite3', closure['ledger'])
        require(result['passed'] and result['totals']['prior_nanousd'] == cumulative, 'source_workflow_spine_changed')
        cumulative = result['totals']['total_exposure_nanousd']
        source_calls += result['totals']['generation_dispatched']
        projects.append(read(vault / 'access.json')['project_id'])
    wrapper = importlib.import_module('studies.failed_proposal_feedback.analysis.billing')
    final_vault = root / 'failed-proposal-feedback-v1'
    latest = wrapper.build(final_vault)
    published = read(repo / 'reports/failed-proposal-feedback-v1/billing-audit.json')
    require(latest == published, 'latest_public_private_audit_changed')
    require(latest['totals']['prior_nanousd'] == cumulative, 'latest_prior_changed')
    cumulative = latest['totals']['total_exposure_nanousd']
    require(cumulative == PRIOR_EXPOSURE_NANOUSD, 'frozen_base_exposure_changed')
    projects.append(read(final_vault / 'access.json')['project_id'])
    require(len(set(projects)) == 1, 'historical_project_identity_mismatch')
    if project_id is not None:
        require(project_id == projects[-1], 'original_authorized_project_required')
    after = inventory(root)
    require(after == before, 'ledger_changed_during_read')
    public = dict(schema='authored-feedback-base-risk/v1', passed=True,
        total_exposure_nanousd=cumulative, historical_hold_nanousd=historical_hold,
        unaccounted_local_live_ledgers=0, local_sqlite_ledgers=len(before),
        known_live_ledgers=len(LIVE), verified_mock_ledgers=len(MOCK),
        project_identity_verified=project_id is not None, historical_projects_consistent=True,
        private_ledger_bytes_unchanged=True, inventory_sha256=inventory_digest(before),
        source_workflow_generations_reconciled=source_calls,
        latest_generations_reconciled=latest['totals']['generation_dispatched'],
        actual_invoice_paid_usd=None,
        limitations=['Canonical local ledgers and their frozen carried research are reconciled; unrelated remote or unlogged spend is not observable here.',
                     'The historical hold remains included once; invoice payment remains unknown.'])
    return public, before
