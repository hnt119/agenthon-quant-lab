"""Explicit owner-run setup and no-key preflight. No request on import."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import importlib
import json
import os
from pathlib import Path
import sys

from .gateway import Gateway, check_access, configs
from .policy import MODEL, STUDY_ID, CONTRACT_SHA256, FROZEN_TRANSPORT_SHA256
from .pricing import refresh, validate_receipt
from .risk import inventory, scan_machine_risk, snapshot_guard


def now():
    return datetime.now(timezone.utc)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()


def require(ok, code):
    if not ok:
        raise ValueError('launch_safety/' + code)


def canonical_vault():
    return Path.home() / '.local/share/agenthon-quant-lab' / STUDY_ID


def dependencies(repo):
    repo = Path(repo).resolve(strict=True)
    for path in (repo, repo / 'studies/financial_source_workflows'):
        if str(path) not in sys.path:
            sys.path.insert(0, str(path))
    frozen = importlib.import_module('matched_v2.transport')
    contract = importlib.import_module('studies.financial_source_workflows.final_wire.action_contract')
    require(sha256(Path(frozen.__file__).read_bytes()).hexdigest() == FROZEN_TRANSPORT_SHA256, 'transport_changed')
    require(sha256(Path(contract.__file__).read_bytes()).hexdigest() == CONTRACT_SHA256, 'contract_changed')
    return frozen, contract


def preflight(*, repo, vault=None, fresh_tariff_receipt=None, no_key=False, clock=now):
    """Read-only/offline status: no metadata or docs fetch, no vault/ledger write."""
    vault = Path(vault or canonical_vault()).expanduser().resolve()
    blocked = []
    public = None
    try:
        dependencies(repo)
        public, _ = scan_machine_risk(repo)
    except (ValueError, OSError, KeyError):
        blocked.append('local_spending_or_dependency_check_failed')
    if vault != canonical_vault().resolve():
        blocked.append('canonical_new_vault_required')
    if (vault / 'gateway').exists() or (vault / 'answers').exists() or (vault / 'closure.json').exists():
        blocked.append('existing_campaign_no_resume')
    credentials = False if no_key else bool(os.environ.get('OPENAI_API_KEY') and os.environ.get('OPENAI_PROJECT_ID'))
    if not credentials:
        blocked.append('credentials_missing_or_deliberately_disabled')
    tariff_fresh = False
    if fresh_tariff_receipt is not None:
        try:
            receipt = json.loads(Path(fresh_tariff_receipt).read_bytes()) if isinstance(fresh_tariff_receipt, (str, Path)) else fresh_tariff_receipt
            validate_receipt(receipt, at=clock())
            tariff_fresh = True
        except (ValueError, KeyError, OSError, TypeError):
            blocked.append('fresh_official_tariff_not_valid')
    else:
        blocked.append('fresh_official_tariff_required')
    return dict(schema='authored-feedback-offline-preflight/v1', offline=True, no_network=True,
        paid_ledger_created=False, provider_metadata_checked=False, credentials_present=credentials,
        fresh_tariff_verified=tariff_fresh, base_risk=public, blockers=blocked,
        launch_ready=False,
        next_step='Owner explicitly invokes build_gateway for fresh public pricing if needed and one project-bound metadata check; this status never launches.')


def _save_private(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    path.parent.chmod(0o700)
    with path.open('x') as stream:
        json.dump(value, stream, sort_keys=True, indent=2)
        stream.write('\n')
    path.chmod(0o600)


def build_gateway(vault, registration_sha256, *, repo, transport=None,
                  fresh_tariff_receipt=None, clock=now, key_env='OPENAI_API_KEY',
                  project_env='OPENAI_PROJECT_ID'):
    """Owner's one explicit setup call; no generation is performed here.

    Loads qualified modules, checks canonical local spending and original project,
    refreshes official public prices when omitted, performs one metadata GET,
    then creates the one fresh ledger. All original raw paid responses are stored
    by the returned Gateway outside the repository. A 401 creates no paid ledger.
    """
    vault = Path(vault).expanduser().resolve()
    require(vault == canonical_vault().resolve() or transport is not None, 'canonical_new_vault_required')
    require(not any((vault / name).exists() for name in ('gateway','answers','closure.json')), 'existing_campaign_no_resume')
    repo = Path(repo).resolve(strict=True)
    registration = repo / 'studies/authored_failure_feedback/registration.json'
    require(registration.is_file() and sha256(registration.read_bytes()).hexdigest() == registration_sha256, 'registration_digest')
    document = json.loads(registration.read_bytes())
    for relative, expected in document['files'].items():
        path = repo / relative
        require(not path.is_symlink() and sha256(path.read_bytes()).hexdigest() == expected, 'registered_source_changed')
    project = os.environ.get(project_env)
    require(bool(project), 'original_project_environment_required')
    base, snapshot = scan_machine_risk(repo, project_id=project)
    frozen, contract = dependencies(repo)
    live = transport is None or type(transport) is frozen.LiveTransport
    if live:
        require(vault == canonical_vault().resolve(), 'canonical_new_vault_required')
    vault.mkdir(mode=0o700, parents=True, exist_ok=True)
    vault.chmod(0o700)
    if fresh_tariff_receipt is None:
        require(live, 'mock_requires_supplied_offline_tariff')
        tariff, tariff_path = refresh(vault / 'preflight', clock=clock)
    else:
        tariff = json.loads(Path(fresh_tariff_receipt).read_bytes()) if isinstance(fresh_tariff_receipt, (str, Path)) else fresh_tariff_receipt
        validate_receipt(tariff, at=clock())
        tariff_path = vault / 'preflight' / ('supplied-tariff-' + sha256(canonical(tariff)).hexdigest() + '.json')
        if not tariff_path.exists():
            _save_private(tariff_path, tariff)
        require(json.loads(tariff_path.read_bytes()) == tariff, 'retained_tariff_changed')
    q = check_access(frozen=frozen, project_id=project, fresh_tariff_receipt=tariff,
                     transport=transport, key_env=key_env, clock=clock)
    snapshot_guard(Path.home() / '.local/share/agenthon-quant-lab', snapshot)
    folder = vault / 'preflight' / ('access-' + clock().strftime('%Y%m%dT%H%M%S%fZ'))
    _save_private(folder / 'metadata.json', q)
    _save_private(folder / 'base-risk.json', base)
    if transport is None:
        transport = frozen.LiveTransport(configs(), project, key_env)
    guard = lambda: snapshot_guard(Path.home() / '.local/share/agenthon-quant-lab', snapshot)
    return Gateway(vault / 'gateway', frozen=frozen, contract=contract, transport=transport,
        qualification=q, registration_sha256=registration_sha256,
        fresh_tariff_receipt=tariff, base_receipt=base, risk_guard=guard,
        mode='live' if live else 'offline_mock', clock=clock)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    p = sub.add_parser('preflight')
    p.add_argument('--repo', required=True, type=Path)
    p.add_argument('--vault', type=Path)
    p.add_argument('--tariff-receipt', type=Path)
    p.add_argument('--no-key', action='store_true')
    p = sub.add_parser('refresh-prices')
    p.add_argument('--directory', required=True, type=Path)
    args = parser.parse_args()
    if args.command == 'preflight':
        result = preflight(repo=args.repo, vault=args.vault,
                           fresh_tariff_receipt=args.tariff_receipt, no_key=args.no_key)
        print(json.dumps(result, sort_keys=True, indent=2))
    else:
        receipt, path = refresh(args.directory)
        print(json.dumps(dict(passed=True, receipt_path=str(path), rates=receipt['rates'],
                              verified_at=receipt['verified_at'], expires_at=receipt['expires_at']), indent=2))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, KeyError, OSError):
        raise SystemExit('Preflight/refresh failed closed; no paid launch performed.') from None
