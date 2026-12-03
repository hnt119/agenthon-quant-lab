"""Qualified once-only launcher; status and check never contact a provider."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

from comparison import ROOT, ORIGINAL, REPO, Workspace, action_contract, read, run_case
from isolated_workspace import IMAGE
from runner.campaign import save
from matched_v2 import transport
from studies.failed_proposal_feedback.provider import audit, gateway, policy

PRIOR = Path.home()/'.local/share/agenthon-quant-lab/financial-source-workflows-v3'
VAULT = PRIOR.with_name(policy.STUDY_ID)
TARIFF = REPO/'experiments/matched-financial-repair-v2/tariff.json'
REG = ROOT/'registration.json'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verified(expected):
    if not expected or digest(REG) != expected:
        raise ValueError('registration digest mismatch')
    reg = read(REG)
    for relative, pin in reg['files'].items():
        path = REPO/relative
        if path.is_symlink() or digest(path) != pin:
            raise ValueError('registered file changed: '+relative)
    cases = read(ROOT/'tasks/roster.json')['cases']
    order = sorted(cases,key=lambda c:(c['scope']!='development',c['case_id']))
    if [(c['scope'],c['case_id']) for c in order] != [(s,n) for s in ('development','scored') for n in policy.CASES[s]]:
        raise ValueError('roster mismatch')
    if reg['image'] != IMAGE:
        raise ValueError('registered image differs from the execution worker')
    limits = read(ROOT/'protocol.json')['resource_limits']
    from decimal import Decimal
    if (Decimal(limits['new_max_usd'])*10**9 != policy.MAX_RESOURCE_RESERVATION_NANOUSD
            or Decimal(limits['historical_exposure_usd'])*10**9 != policy.PRIOR_EXPOSURE_NANOUSD
            or Decimal(limits['owner_cumulative_ceiling_usd'])*10**9 != policy.CUMULATIVE_CAP_NANOUSD
            or limits['max_development_generations']+limits['max_scored_generations'] != len(policy.SLOTS)):
        raise ValueError('protocol resource arithmetic mismatch')
    qualification = read(ROOT/'qualification.json')
    if qualification['passed'] is not True or qualification['live_generations'] != 0:
        raise ValueError('offline qualification missing')
    subprocess.run(['docker','image','inspect',reg['image'],'--format','{{.Id}}'],stdout=subprocess.DEVNULL,check=True,timeout=20)
    return reg, order


def reconcile(reg):
    reference = REPO/'reports/financial-source-workflows-v3'
    if read(reference/'closure.json') != read(PRIOR/'closure.json'):
        raise ValueError('the closed prior campaign changed')
    return audit.audit_prior_v3(PRIOR/'gateway/gateway.sqlite3', expected_database_sha256=reg['prior_database_sha256'],
                                public_billing=reference/'billing.json',public_closure=reference/'closure.json')


def start(reg, cases, expected):
    if VAULT.exists():
        raise ValueError('campaign exists; inspect status. No redispatch.')
    before = reconcile(reg)
    project = os.environ.get('OPENAI_PROJECT_ID')
    if not project or read(PRIOR/'access.json')['project_id'] != project:
        raise ValueError('configure the original authorized project')
    q = gateway.check_access(frozen=transport, project_id=project, tariff_path=TARIFF, key_env='OPENAI_API_KEY')
    os.umask(0o077)
    VAULT.mkdir(mode=0o700, exist_ok=False)
    save(VAULT/'prior.json',before)
    save(VAULT/'access.json',q)
    save(VAULT/'authorization.json',dict(registration=expected,owner_cumulative_usd='20',model_allocation_usd='2.483712'))
    g = gateway.make_live_gateway(VAULT/'gateway',frozen=transport,contract=action_contract,qualification=q,
                                  registration_sha256=expected)
    status, reason, completed = 'stopped', 'interrupted', 0
    try:
        for case in cases:
            for model in policy.MODELS:
                destination = VAULT/case['scope']/case['case_id']/(model+'.json')
                state = run_case(case,model,g,lambda record:save(destination,record))
                completed += 1
                if datetime.now(timezone.utc) >= min(g.deadline_utc, datetime.fromisoformat(q['valid_until_utc'])):
                    raise ValueError('campaign deadline reached; preserve completed evidence')
                print(case['scope'],case['case_id'],model,'received',len(state['attempts']),flush=True)
                if case['scope']=='development' and any(a['grade']['whole_correct'] is None for a in state['attempts']):
                    raise ValueError('development did not deliver an evaluable source; scored phase closed')
        status, reason = 'complete', None
    except (Exception,KeyboardInterrupt) as error:
        reason = str(error)[:180] if isinstance(error,ValueError) else type(error).__name__
    finally:
        try:
            g.finalize(status)
        except gateway.GatewayStop as error:
            status, reason = 'stopped', str(error)
            g.finalize(status)
        closure = dict(status=status,reason=reason,registration=expected,terminal_initials=completed,ledger=g.totals())
        save(VAULT/'closure.json',closure)
        g.close()
        print(json.dumps(closure,indent=2),flush=True)
    return 0 if status=='complete' else 2


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('command',choices=['check','run','status'])
    p.add_argument('--registration-sha256');p.add_argument('--cumulative-usd')
    a = p.parse_args()
    if a.command=='status':
        print(json.dumps(read(VAULT/'closure.json') if (VAULT/'closure.json').exists()
                         else {'status':'opened' if VAULT.exists() else 'not_started'},indent=2))
        return 0
    reg, cases = verified(a.registration_sha256)
    if a.command=='check':
        print(json.dumps({'passed':True,'prior':reconcile(reg),'fixed_cases':len(cases),'new_requests':0},indent=2))
        return 0
    if a.cumulative_usd!='20':
        raise ValueError('the registered cumulative ceiling is 20 USD')
    return start(reg,cases,a.registration_sha256)


if __name__=='__main__':
    try:
        sys.exit(main())
    except (OSError,ValueError,subprocess.SubprocessError) as error:
        sys.exit('Stopped: '+str(error))
