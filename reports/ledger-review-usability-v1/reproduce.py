"""Regenerate the independently authored fixture and rerun its five checks.

Requires a fresh output directory; executes only the trusted author script and
public offline checker, never a candidate-submitted program.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CASES = [('candidate.initial', 1, 28), ('candidate.utc-z', 1, 16),
         ('candidate.decision', 1, 8), ('candidate', 0, 0),
         ('transcription-fault', 1, 1)]

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    out = parser.parse_args().output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    subprocess.run([sys.executable, str(HERE/'build_candidate.py'), '--output', str(out)], check=True)
    results = []
    for name, expected_exit, expected_count in CASES:
        command = [sys.executable, str(ROOT/'scripts/check_candidate_ledger.py'),
                   '--contract', str(out/'contract.json'), '--ledger', str(out/(name+'.json')),
                   '--output', str(out/(name+'.review.json'))]
        proc = subprocess.run(command, capture_output=True, text=True)
        if proc.returncode != expected_exit:
            raise RuntimeError(f'{name}: unexpected exit {proc.returncode}: {proc.stderr}')
        receipt = json.loads((out/(name+'.review.json')).read_text())
        assert receipt['mismatching_fields'] == expected_count, name
        assert receipt['coverage'] == dict(aligned_rows=16, expected_rows=16,
                                           supplied_rows=16, valid=True), name
        assert receipt['financial_conclusion']['status'] == ('reconciled' if expected_exit==0 else 'abstained')
        results.append(dict(case=name, exit=proc.returncode, verdict=receipt['verdict'],
                            mismatching_fields=receipt['mismatching_fields']))
    fault = json.loads((out/'transcription-fault.review.json').read_text())
    assert fault['first_discrepancy'] == dict(account='active', correct=0.0,
        date='2026-02-08', field='cash', observed=2.5, observed_present=True)
    assert fault['financial_conclusion']['leaders'] is None
    # Every replay input and receipt must match the retained first-run bytes.
    hashes = {}
    for file in sorted(out.glob('*.json')):
        original = HERE/file.name
        assert file.read_bytes() == original.read_bytes(), f'byte mismatch: {file.name}'
        hashes[file.name] = hashlib.sha256(file.read_bytes()).hexdigest()
    print(json.dumps(dict(source_revision='0800d693350c74cad524302d86ad589accda78d5',
                         python=sys.version.split()[0], cases=results,
                         byte_identical_files=len(hashes), sha256=hashes), indent=2))

if __name__ == '__main__':
    main()
