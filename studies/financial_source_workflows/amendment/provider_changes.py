"""Reviewed single-action syntax amendment to frozen source version 7d7a20d.

This module has no network/provider dependency and does not mutate old ledgers.
The accompanying patch changes request syntax only for the exact registered
native assignments; scientific cases, limits and financial tests stay fixed.
"""
from copy import deepcopy
import hashlib
import json
from pathlib import Path

from amendment.native_contract import response_format as _native_response_format

HISTORICAL_SOURCE_COMMIT = '7d7a20d'
HISTORICAL_GATEWAY_SHA256 = '08d44b33a0c5898e8b2acc707c90406313540fbd3b177159c3cce91a75eaf22f'
CLOSURE_AUDIT_SHA256 = 'bd67ea0fc5305a6acd01d28b6b13f7fe279b13a6e7b5c3ead2fcd5fe3550c78a'
CLOSED_SMOKE_NANOUSD = 1_115_150
CARRIED_PRIOR_NANOUSD = 1_095_540_775
REMAINING_NEW_CAP_NANOUSD = 18_449_316_850
AMENDED_SCHEMA = 'engineering-single-action-amendment/v1'
# Exact registered scheduler IDs, not guessed from prompt content/caller labels.
NATIVE_ASSIGNMENTS = (
    ('gpt-6-luna', '05d420eb06a600299696'),
    ('gpt-6-luna', '08a648cc01481fd2818d'),
    ('gpt-6-luna', '14c0eaadcc3631ee8cb7'),
    ('gpt-6-luna', '159114e81d5f1306b3b8'),
    ('gpt-6-luna', '1a581d7caae9d0ee6b33'),
    ('gpt-6-luna', '1ccdcd806a4ad046dc31'),
    ('gpt-6-luna', '7280f3102bdca7777e9e'),
    ('gpt-6-luna', '72f23d253aaf744d2896'),
    ('gpt-6-luna', '818a61bd79a1f93b297b'),
    ('gpt-6-luna', '9149c49cedd195ac9e8f'),
    ('gpt-6-luna', '9daffe737e86e88d5649'),
    ('gpt-6-luna', 'd80bb0b00ee6a5314bee'),
    ('gpt-6-luna', 'e7d74828442d5af4c3a6'),
    ('gpt-6.2-sol', '0ff9ed1da771db06b687'),
    ('gpt-6.2-sol', '25cb0ff4263cb345a8da'),
    ('gpt-6.2-sol', '482bb3411ef69612abf0'),
    ('gpt-6.2-sol', '5093fbf861f8f5178078'),
    ('gpt-6.2-sol', '6496753d43734066ebf6'),
    ('gpt-6.2-sol', '87ecc3a8fda83794c7c3'),
    ('gpt-6.2-sol', '92efc2d2516339a17cc6'),
    ('gpt-6.2-sol', 'a86c615ce0c6a17151d9'),
    ('gpt-6.2-sol', 'b3e17f2762762b37d838'),
    ('gpt-6.2-sol', 'c39275873c67233d9854'),
    ('gpt-6.2-sol', 'c608b1ee4b29be432223'),
    ('gpt-6.2-sol', 'd2378275a2034a12258a'),
    ('gpt-6.2-sol', 'd69f604fc6ab817e57a8'),
)
SINGLE_ACTION_FORMAT = _native_response_format()


def response_format(model, assignment):
    """Only declared native slots use schema; every other request stays text."""
    return deepcopy(SINGLE_ACTION_FORMAT if (model, assignment) in NATIVE_ASSIGNMENTS else {'type': 'text'})


def identity():
    """Bind the public closure, exact allowlist and this amendment source."""
    canonical = lambda value: json.dumps(value, sort_keys=True, separators=(',', ':')).encode()
    return dict(historical_source_commit=HISTORICAL_SOURCE_COMMIT,
                historical_gateway_sha256=HISTORICAL_GATEWAY_SHA256,
                amendment_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                native_contract_sha256=hashlib.sha256(Path(_native_response_format.__code__.co_filename).read_bytes()).hexdigest(),
                closure_audit_sha256=CLOSURE_AUDIT_SHA256,
                closed_smoke_nanousd=CLOSED_SMOKE_NANOUSD,
                native_assignments_sha256=hashlib.sha256(canonical(NATIVE_ASSIGNMENTS)).hexdigest(),
                response_format_sha256=hashlib.sha256(canonical(SINGLE_ACTION_FORMAT)).hexdigest())


def verify_closure(root, receipt=None, *, mode='live'):
    """Validate closed-v1 carry and demand an explicitly separate v2 ledger."""
    # Explicit naming is an operational boundary in addition to schema identity.
    parts = Path(root).expanduser().resolve().parts
    if 'financial-source-workflows-v1' in parts or (mode == 'live' and 'financial-source-workflows-v2' not in parts):
        raise ValueError('separate_financial_source_workflows_v2_ledger_required')
    path = Path(receipt) if receipt else Path(__file__).resolve().parents[1]/'operations'/'development-stop'/'billing.json'
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != CLOSURE_AUDIT_SHA256:
        raise ValueError('closed_v1_receipt_digest')
    audit = json.loads(raw)
    totals = audit['totals']
    if not (audit.get('passed') is True and audit.get('database_bytes_unchanged') is True
            and totals['settled_nanousd'] == CLOSED_SMOKE_NANOUSD and totals['held_nanousd'] == 0
            and totals['total_exposure_nanousd'] == CARRIED_PRIOR_NANOUSD
            and audit['closure']['exact_settlement_matches'] is True):
        raise ValueError('closed_v1_receipt_accounting')
