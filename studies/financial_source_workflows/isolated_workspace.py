"""Bounded Docker capability for named synthetic financial projects; no host mounts."""
import ast
import json
import math
import os
from pathlib import Path
import selectors
import subprocess
import sys
import tempfile
import time
import uuid

from methods import ToolResult

HERE = Path(__file__).resolve().parent
IMAGE = 'python@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016'
FLAGS = ('--pull','never','--network','none','--read-only','--cap-drop','ALL',
         '--security-opt','no-new-privileges=true','--pids-limit','30','--memory','128m',
         '--memory-swap','128m','--cpus','0.5','--user','65534:65534',
         '--tmpfs','/workspace:rw,nosuid,nodev,noexec,size=4m,mode=1777',
         '--tmpfs','/tmp:rw,nosuid,nodev,noexec,size=12m,mode=1777','--workdir','/workspace')
EDITABLE = ('finproj/__init__.py', 'finproj/core.py', 'finproj/conventions.py','finproj/models.py')
PROTECTED = ('finproj/__main__.py','tests/test_examples.py')
IMPORTS = {
    'math': set('ceil floor erf erfc exp expm1 log log1p log2 sqrt fsum prod isfinite isclose fabs copysign inf pi e nan'.split()),
    'dataclasses': {'dataclass','asdict','replace','field'},
    'datetime': {'date','timedelta'},
    'decimal': {'Decimal','ROUND_HALF_EVEN'},
    'statistics': {'mean','fmean','median','NormalDist'},
    'fractions': {'Fraction'}, 'typing': {'Optional','Iterable','Sequence','Mapping','NamedTuple'},
}
LOCAL = {'core','models','conventions',''}
ATTRIBUTES = set('days fromisoformat cdf inv_cdf items keys values get append extend sort count index copy reverse sum quantize total_seconds'.split())
ATTRIBUTES.update(set().union(*IMPORTS.values()))
ATTRIBUTES.update('cash quantity notional fee execution_price gross_assets liabilities nav unit_price call put accrued_interest dirty_price cash_consideration var expected_shortfall tail_mass forward_rate domestic_present_value monthly_payment remaining_balance interest_paid closing_cash'.split())
class SourceRejected(ValueError):
    """A model proposal outside the finite financial code interface."""


def validate(files):
    if set(files) != set(EDITABLE) or not all(isinstance(x,str) for x in files.values()) or sum(len(x.encode()) for x in files.values())>40000:
        raise SourceRejected('unexpected source set or length')
    forbidden = {'eval','exec','compile','open','input','getattr','setattr','delattr',
                 'globals','locals','vars','breakpoint','help','exit','quit'}
    for source in files.values():
        try:
            tree = ast.parse(source)
        except (SyntaxError,ValueError,RecursionError) as exc:
            raise SourceRejected('invalid financial Python syntax') from exc
        for node in ast.walk(tree):
            if isinstance(node,ast.Import) and any(a.name not in IMPORTS for a in node.names):
                raise SourceRejected('module outside financial interface')
            if isinstance(node,ast.ImportFrom):
                mod=node.module or ''
                if node.level:
                    allowed=node.level==1 and mod in LOCAL and all(a.name!='*' and not a.name.startswith('_') for a in node.names)
                else:
                    allowed=mod in IMPORTS and all(a.name in IMPORTS[mod] for a in node.names)
                if not allowed:
                    raise SourceRejected('import outside financial interface')
            if isinstance(node,ast.Attribute) and (node.attr not in ATTRIBUTES or not isinstance(node.ctx,ast.Load)):
                raise SourceRejected('attribute outside financial interface')
            if isinstance(node,ast.Name) and (node.id in forbidden or (node.id.startswith('__') and node.id not in {'__all__','__name__'})):
                raise SourceRejected('name outside financial interface')



def isolated(payload, *, job, image=IMAGE):
    if image != IMAGE or job not in {'editor','test','grade'}:
        raise ValueError('unregistered worker')
    path = HERE/'upstream/editor_worker.py' if job=='editor' else HERE/'docker_worker.py'
    body=json.dumps(dict(payload,job=job),allow_nan=False).encode()
    if len(body)>160000:
        raise ValueError('input exceeds worker limit')
    name='aq-fin-'+uuid.uuid4().hex
    args=['docker','run','-i','--rm','--name',name,'--log-driver','none',*FLAGS,image,
          'python','-I','-B','-c',path.read_text()]
    with tempfile.TemporaryFile() as source, selectors.DefaultSelector() as poll:
        source.write(body); source.seek(0)
        proc=subprocess.Popen(args,stdin=source,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        stdout=bytearray(); stderr=bytearray()
        try:
            poll.register(proc.stdout,selectors.EVENT_READ,stdout)
            poll.register(proc.stderr,selectors.EVENT_READ,stderr)
            deadline=time.monotonic()+35
            while poll.get_map():
                remain=deadline-time.monotonic()
                if remain <= 0:
                    raise TimeoutError('isolated worker timeout')
                for key,_ in poll.select(remain):
                    buf=os.read(key.fd,16384)
                    if not buf:
                        poll.unregister(key.fileobj)
                    else:
                        key.data.extend(buf)
                        if len(key.data)>131072:
                            raise ValueError('isolated worker output limit')
            if proc.wait(timeout=max(.1,deadline-time.monotonic())):
                raise RuntimeError('isolated worker unavailable: '+stderr[:350].decode(errors='replace'))
            return json.loads(stdout)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=5)
                subprocess.run(['docker','rm','-f',name],stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL,timeout=8)
            proc.stdout.close()
            proc.stderr.close()


class Workspace:
    def __init__(self,project_dir,image=IMAGE):
        if image!=IMAGE: raise ValueError('incorrect image digest')
        self.project_dir=Path(project_dir)
        self.image=image
        self.files={p:(self.project_dir/p).read_text() for p in EDITABLE}
        self.protected={p:(self.project_dir/p).read_text() for p in PROTECTED}
        validate(self.files)

    def snapshot(self):
        return dict(self.files)

    def inspect(self,path,files):
        if path not in EDITABLE: raise ValueError('unknown editable path')
        return files[path]

    def isolated(self,payload,*,job):
        return isolated(payload,job=job,image=self.image)

    def native_editor(self,argv):
        from official_bridge import call_native_editor
        result=call_native_editor(self,self.files,argv)
        if result['returncode']==0:
            self.files.update(result['files'])
        return result['text']

    def test(self,files):
        try:
            validate(files)
        except SourceRejected as exc:
            return ToolResult(str(exc),False)
        result=self.isolated({'files':{**self.protected,**files}},job='test')
        checks_path=self.project_dir/'case_spec.json'
        checks=json.loads(checks_path.read_text()).get('public_statement_check') if checks_path.exists() else None
        if checks:
            row=self.isolated({'files':{**self.protected,**files},'inputs':[checks['inputs']]},job='grade')['observations'][0]
            actual=row.get('output',{}).get(checks['field'])
            try:
                good=type(actual) in (float,int) and math.isclose(actual,checks['value'],abs_tol=1e-8,rel_tol=1e-8)
            except OverflowError:
                good=False
            return ToolResult(result['text']+'\nExternal statement check: '+('PASS' if good else 'FAIL'),result['passed'] and good)
        return ToolResult(result['text'],result['passed'])

    def grade(self,family,files,clean):
        sys.path.insert(0,str(HERE/'grading')) if str(HERE/'grading') not in sys.path else None
        from hidden_cases import cases
        from grade_observations import grade_observations
        inputs=cases(family)
        try:
            validate(files)
            rows=self.isolated({'files':{**self.protected,**files},'inputs':[i['kwargs'] for i in inputs]},job='grade')['observations']
            if len(rows)!=len(inputs): raise RuntimeError('hidden observation count')
        except SourceRejected:
            rows=[{'error':'source_policy_or_syntax'} for i in inputs]
        return grade_observations(family,[dict(row,id=i['id']) for row,i in zip(rows,inputs,strict=True)],is_clean_control=clean)
