"""Trusted entry: execute ONLY inside a qualified no-network ephemeral container.
It runs the hash-pinned official editor, never the candidate project source.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import subprocess
import sys

HASHES = {'editor_code':'bb36c0d244c820b31d92ed46ced6ba2588a52b482058a71321175dfaba1b0ff3',
          'registry_code':'b0353815467e2f5562995e96039c4e1604475fe27b31daa51b064070df56e130'}

def handle(payload):
    files, argv = payload['files'], payload['argv']
    if not isinstance(files, dict) or not files or len(files)>20:
        raise ValueError('Invalid source set')
    for path, text in files.items():
        p=PurePosixPath(path)
        if (not isinstance(text,str) or p.is_absolute() or '..' in p.parts or str(p)!=path
            or '\\' in path or p.suffix!='.py' or len(text)>40000):
            raise ValueError('Only frozen relative Python source files accepted')
    if sum(map(len,files.values()))>40000:
        raise ValueError('Source byte limit')
    if not isinstance(argv,list) or not all(isinstance(a,str) for a in argv) or len(argv)>12 or sum(map(len,argv))>24000:
        raise ValueError('Invalid argv')
    parser=argparse.ArgumentParser(exit_on_error=False)
    parser.add_argument('tool',choices=['str_replace_editor'])
    parser.add_argument('command',choices=['view','str_replace'])
    parser.add_argument('path')
    parser.add_argument('--view_range',type=int,nargs=2)
    parser.add_argument('--old_str')
    parser.add_argument('--new_str')
    try:
        args=parser.parse_args(argv)
    except (SystemExit, argparse.ArgumentError) as exc:
        raise ValueError('Editor arguments rejected') from exc
    if args.path not in {'/workspace/'+p for p in files}:
        raise ValueError('Editor path is outside editable source set')
    for key,digest in HASHES.items():
        if hashlib.sha256(payload[key].encode()).hexdigest()!=digest:
            raise ValueError('Unqualified official editor source')
    root=Path('/workspace')
    trusted=Path('/tmp/official-editor')
    trusted.mkdir(parents=True,exist_ok=False)
    for path,text in files.items():
        dest=root/path
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_text(text)
    (trusted/'editor').write_text(payload['editor_code'])
    (trusted/'registry.py').write_text(payload['registry_code'])
    (trusted/'state.json').write_text('{}')
    env={'PATH':'/usr/local/bin:/usr/bin:/bin','PYTHONPATH':str(trusted),
         'SWE_AGENT_ENV_FILE':str(trusted/'state.json'),
         'USE_LINTER':'false','USE_FILEMAP':'false','PYTHONIOENCODING':'utf-8',
         'PYTHONDONTWRITEBYTECODE':'1'}
    completed=subprocess.run([sys.executable,str(trusted/'editor'),*argv[1:]],
                             capture_output=True,text=True,env=env,cwd=root,timeout=5)
    result={p:(root/p).read_text() for p in files}
    if sum(map(len,result.values()))>40000:
        raise ValueError('Editor output exceeds source limit')
    return {'text':(completed.stdout+completed.stderr)[:16000],
            'returncode':completed.returncode,'files':result}

if __name__=='__main__':
    try:
        result=handle(json.load(sys.stdin))
    except Exception as exc:
        result={'error':type(exc).__name__+': '+str(exc)}
    print(json.dumps(result))
