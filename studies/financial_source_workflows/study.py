"""Registered financial source-repair campaign. No action on import."""
import argparse
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import http.client
import json
import os
from pathlib import Path
import re
import ssl
import subprocess
import sys

HERE=Path(__file__).resolve().parent
REPO=HERE.parents[1]
REGISTER=HERE/'final_wire/registration.json'
PREVIOUS=Path.home()/'.local/share/agenthon-quant-lab/financial-source-workflows-v1'
SECOND=PREVIOUS.with_name('financial-source-workflows-v2')
VAULT=PREVIOUS.with_name('financial-source-workflows-v3')
sys.path[:0]=[str(HERE),str(HERE/'upstream'),str(REPO)]


def read(p):
    return json.loads(Path(p).read_bytes())


def digest(p):
    return sha256(Path(p).read_bytes()).hexdigest()


def fail(message):
    raise ValueError(message)


def verify(expected):
    reg=read(REGISTER)
    if digest(REGISTER)!=expected:
        fail('registration digest mismatch')
    for relative,required in reg['files'].items():
        if digest(REPO/relative)!=required:
            fail('registered source mismatch: '+relative)
    from provider.gateway import TOTAL_CAP, configs
    from final_wire.provider_policy import FINAL_PRIOR_NANOUSD, FINAL_NEW_CAP_NANOUSD, REGISTERED_SLOTS, verify_current_tariffs
    from isolated_workspace import IMAGE
    from official_bridge import UPSTREAM, REPO_ROOT, get_agent_commit_hash
    if get_agent_commit_hash()!=UPSTREAM or IMAGE!=reg['image']:
        fail('incorrect official dependency')
    subprocess.run(['git','-C',str(REPO_ROOT),'diff','--quiet','HEAD','--','sweagent','tools'],check=True)
    financial=read(REPO/'reports/matched-financial-repair-v2/billing-audit.json')['totals']
    stopped=read(HERE/'operations/development-stop/billing.json')
    invoice=read(HERE/'operations/invoice-smoke/billing.json')
    if (not stopped['passed'] or not invoice['passed']
        or stopped['totals']['prior_nanousd']!=financial['total_exposure_nanousd']
        or stopped['totals']['total_exposure_nanousd']!=invoice['totals']['prior_nanousd']
        or invoice['totals']['total_exposure_nanousd']!=FINAL_PRIOR_NANOUSD
        or FINAL_PRIOR_NANOUSD+FINAL_NEW_CAP_NANOUSD>TOTAL_CAP):
        fail('spending reconciliation')
    tariffs=read(REPO/'experiments/matched-financial-repair-v2/tariff.json')
    verify_current_tariffs(datetime.now(timezone.utc), configs())
    from runner.campaign import build_plan
    plan=build_plan(final=True)
    for old in (HERE/'registration.json', HERE/'amendment/registration.json'):
        old_order=read(old)['order']
        if reg['order']['scored_assignments']!=old_order['scored_assignments']:
            fail('scored design changed')
        if set(reg['order']['development_assignments']) & set(old_order['development_assignments']):
            fail('development cycle reused')
    slots={(x['model'],x['assignment_id'],x['method'])
           for group in ('development_assignments','scored_assignments') for x in plan[group]}
    if slots!=set(REGISTERED_SLOTS) or len(slots)!=104:
        fail('registered response formats differ from the assignment plan')
    order={phase:[x['assignment_id'] for x in plan[phase]] for phase in ('development_assignments','scored_assignments')}
    if order!=reg['order']: fail('assignment order changed')
    subprocess.run(['docker','image','inspect','--format','{{.Id}}',IMAGE],check=True,stdout=subprocess.DEVNULL,timeout=15)
    return plan,tariffs


def access(tariffs):
    """Fixed origin metadata only. Credentials, account IDs and raw errors stay private."""
    from provider.gateway import MODELS
    key=os.environ.get('OPENAI_API_KEY',''); project=os.environ.get('OPENAI_PROJECT_ID','')
    if not re.fullmatch(r'proj_[A-Za-z0-9_-]{1,100}',project) or not key or not key.isascii() or any(ch.isspace() for ch in key):
        fail('configure OPENAI_PROJECT_ID and OPENAI_API_KEY in this terminal')
    ca=ssl.create_default_context()
    if Path('/etc/ssl/cert.pem').is_file():
        ca.load_verify_locations(cafile='/etc/ssl/cert.pem')
    verified=datetime.now(timezone.utc)
    q=dict(project_id=project,standard_global=True,unknown_premiums=[],evidence_kind='live_read_only',
           verified_utc=verified.isoformat(),valid_until_utc=min(verified+timedelta(hours=4),datetime.fromisoformat(tariffs['expires_utc'])).isoformat(),models={})
    for model in MODELS:
        conn=http.client.HTTPSConnection('api.openai.com',context=ca,timeout=12)
        try:
            conn.request('GET','/v1/models/'+model,headers={'Authorization':'Bearer '+key,'OpenAI-Project':project})
            result=conn.getresponse(); body=result.read(8193)
            if result.status!=200:
                fail(f'{model}: model access HTTP {result.status}; zero generations')
            if len(body)>8192 or json.loads(body).get('id')!=model:
                fail('model metadata mismatch')
            q['models'][model]=dict(available=True,access_http_status=200,metadata={'id':model},prices=tariffs['model_tariffs'][model])
        finally:
            conn.close()
    return q


def verify_previous():
    from provider.audit import audit_gateway
    for vault, directory, registration in (
        (PREVIOUS, 'development-stop', HERE/'registration.json'),
        (SECOND, 'invoice-smoke', HERE/'amendment/registration.json'),
    ):
        closure=read(vault/'closure.json')
        path=vault/'gateway/gateway.sqlite3'
        known=read(HERE/'operations'/directory/'billing.json')
        if 'database_sha256' in known and digest(path)!=known['database_sha256']:
            fail('historical billing database changed: '+directory)
        replay=audit_gateway(path,closure['ledger'])
        if (not replay['passed'] or any(value!=known.get(key) for key,value in replay.items())
            or closure['status']!='stopped' or closure['registration']!=digest(registration)
            or any((vault/'scored').glob('*/state.json'))):
            fail('historical receipt or cumulative spending changed: '+directory)
    if read(SECOND/'closure.json') != read(HERE/'operations/invoice-smoke/closure.json')['closure']:
        fail('second campaign closure changed')


def start(plan, tariffs, expected):
    from matched_v2 import transport
    from isolated_workspace import Workspace, IMAGE
    from provider.gateway import make_live_gateway
    from runner.campaign import run_assignment, save
    from methods import Budgets
    if VAULT.exists():
        fail('campaign directory already exists; inspect saved receipts. Automatic replay is disabled.')
    verify_previous()
    if any(read(vault/'access.json')['project_id']!=os.getenv('OPENAI_PROJECT_ID') for vault in (PREVIOUS,SECOND)):
        fail('the original authorized project is required')
    q=access(tariffs)
    # Only a successful metadata check can create this one campaign. Never use a
    # fresh campaign directory to continue a stopped or uncertain generation.
    os.umask(0o077)
    VAULT.mkdir(parents=True,exist_ok=False,mode=0o700)
    stop=datetime.fromisoformat(q['valid_until_utc'])
    save(VAULT/'authorization.json',dict(registration=expected,cumulative_ceiling_nanousd=20_000_000_000,
                                        deadline_utc=stop.isoformat(),source='owner-authorized terminal launcher'))
    save(VAULT/'access.json',q)
    g=make_live_gateway(VAULT/'gateway',frozen=transport,frozen_sha256=read(REGISTER)['files']['matched_v2/transport.py'],
                        qualification=q,final=True,cancelled=lambda:datetime.now(timezone.utc)>=stop)
    outcome='stopped'; reason='interrupted'; count=0
    try:
        for phase in ('development_assignments','scored_assignments'):
            for a in plan[phase]:
                if datetime.now(timezone.utc)>=stop:
                    fail('whole campaign deadline')
                state=run_assignment(a,VAULT,g,Workspace,IMAGE,budgets=Budgets(max_calls=6),final=True)
                count+=1
                print(phase,count,a['model'],a['method'],state['status'],flush=True)
                if state['status'] in ('unknown','failed') or g.totals()['held_nanousd']:
                    fail('operational or billing uncertainty; inspect receipts')
                if phase=='development_assignments' and state['status']!='completed':
                    fail('development smoke did not deliver a valid final; no scored dispatch')
        outcome='complete';reason=None
    except (Exception,KeyboardInterrupt) as exc:
        reason=str(exc) if type(exc) is ValueError else type(exc).__name__
    finally:
        closure=dict(status=outcome,reason=reason,terminal_assignments=count,ledger=g.totals(),registration=expected)
        save(VAULT/'closure.json',closure)
        print(json.dumps(closure,indent=2),flush=True)
        g.close()
    return 0 if outcome=='complete' else 2


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['check','run','status'])
    p.add_argument('--registration-sha256');p.add_argument('--cumulative-usd')
    args=p.parse_args()
    if args.action=='status':
        print(json.dumps(read(VAULT/'closure.json') if (VAULT/'closure.json').is_file() else
                         {'state':'started' if VAULT.exists() else 'not_started',
                          'assignment_receipts':len(list(VAULT.glob('*/*/state.json')))},indent=2))
        return 0
    plan,tariffs=verify(args.registration_sha256)
    if args.action=='check':
        print('Qualified inputs, pinned container, 8 development and 96 scored assignments. Zero requests.')
        return 0
    if args.cumulative_usd!='20': fail('registered cumulative allocation is USD 20')
    return start(plan,tariffs,args.registration_sha256)


if __name__=='__main__':
    try: sys.exit(main())
    except (OSError,ValueError,subprocess.SubprocessError) as exc: sys.exit('Stopped: '+str(exc))
