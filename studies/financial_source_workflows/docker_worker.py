"""Trusted container supervisor. Only the fixed child process imports candidate code."""
import json
import os
from pathlib import Path
import fcntl
import zipfile
import resource
import subprocess
import sys
import tempfile

ROOT = Path('/workspace')
EDITABLE = ('finproj/__init__.py', 'finproj/core.py', 'finproj/models.py', 'finproj/conventions.py')
PROTECTED = ('finproj/__main__.py', 'tests/test_examples.py')


def run_child(entry, archive, data=None):
    def limits():
        resource.setrlimit(resource.RLIMIT_FSIZE, (65536, 65536))
        resource.setrlimit(resource.RLIMIT_CPU, (2, 2))
        resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        try:
            child = subprocess.run([sys.executable, '-I', '-B', '-c', entry, str(archive)], cwd=ROOT,
                                   pass_fds=(archive,),
                                   input=data, stdout=out, stderr=err, timeout=4,
                                   env={'PATH':'/usr/local/bin:/usr/bin:/bin','LC_ALL':'C.UTF-8',
                                        'PYTHONDONTWRITEBYTECODE':'1'}, preexec_fn=limits)
        except subprocess.TimeoutExpired:
            return 124, '', 'execution time limit'
        out.seek(0); err.seek(0)
        return child.returncode, out.read(8192).decode(errors='replace'), err.read(4096).decode(errors='replace')


def main():
    request = json.load(sys.stdin)
    files = request['files']
    if set(files) != set(EDITABLE + PROTECTED):
        raise ValueError('unexpected workspace paths')
    # The evaluated interpreter can read the in-memory project archive through
    # its inherited descriptor. Linux seals forbid changing or resizing it.
    fd = os.memfd_create('financial-source', os.MFD_ALLOW_SEALING)
    with os.fdopen(os.dup(fd), 'w+b') as stream, zipfile.ZipFile(stream,'w') as archive:
        for name, source in files.items():
            archive.writestr(name,source)
        archive.writestr('tests/__init__.py','')
    seals = fcntl.F_SEAL_WRITE | fcntl.F_SEAL_GROW | fcntl.F_SEAL_SHRINK | fcntl.F_SEAL_SEAL
    fcntl.fcntl(fd, fcntl.F_ADD_SEALS, seals)
    if fcntl.fcntl(fd, fcntl.F_GET_SEALS) != seals:
        raise RuntimeError('immutable input required')
    path = "import sys; sys.path.insert(0, '/proc/self/fd/'+sys.argv[1]); "
    if request['job'] == 'test':
        entry = path + ("import unittest; suite=unittest.defaultTestLoader.loadTestsFromName('tests.test_examples'); "
                        "result=unittest.TextTestRunner(verbosity=2).run(suite); sys.exit(0 if result.wasSuccessful() and result.testsRun>0 else 1)")
        code, out, err = run_child(entry, fd)
        return {'passed':code == 0,'text':(out+err)[:5000], 'returncode':code}
    if request['job'] != 'grade' or len(request['inputs']) > 16:
        raise ValueError('invalid evaluation plan')
    observations = []
    for kwargs in request['inputs']:
        code, out, err = run_child(path + "import runpy; runpy.run_module('finproj',run_name='__main__')", fd, json.dumps(kwargs).encode())
        try:
            result = json.loads(out) if code == 0 else None
            if not isinstance(result,dict):
                raise ValueError()
            observations.append({'output':result})
        except (json.JSONDecodeError, ValueError):
            observations.append({'error':'execution_or_output_failure'})
    return {'observations':observations}


if __name__ == '__main__':
    print(json.dumps(main(), allow_nan=False))
