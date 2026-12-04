"""Collect distinct authored attempts, retaining every eligibility decision before assignment."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from .core import DEV, SCORED, ROOT, eligible, evaluate, file_sha, load, previous, sources, write_new


def inspect_case(case):
    public, withheld = case['public'], case['withheld']
    if len(public) < 2 or len(withheld) < 4 or case['entrypoint'] != 'calculate':
        raise ValueError('Incomplete financial specification: ' + case['id'])
    probes = public + withheld
    if len({previous.identity(row['input']) for row in probes}) != len(probes):
        raise ValueError('Repeated check input: ' + case['id'])
    for row in probes:
        if not row['expected'] or not all(previous.finite(x) for x in row['expected'].values()):
            raise ValueError('Invalid financial reference: ' + case['id'])
    baseline = evaluate(case, sources(case['source']))
    corrected = evaluate(case, sources(case['fixed_source']))
    ok = eligible(baseline) and corrected['whole_correct'] is True
    return dict(id=case['id'], family=case['family'], title=case['title'], scope='development' if case['id'] in DEV else 'scored',
                public_inputs=len(public), withheld_inputs=len(withheld), eligible=ok,
                baseline_passes={g:sum(r['passed'] for r in baseline['rows'] if r['group']==g) for g in ('public','withheld')},
                witness_passed=corrected['whole_correct'], baseline_hash=previous.identity(baseline),
                attempted_source_hash=previous.identity(sources(case['source'])), case_hash=previous.identity(case))


def qualify(cases, ids):
    if sorted(c['id'] for c in cases) != sorted(ids):
        raise ValueError('Unexpected attempted roster')
    if len({c['source'] for c in cases}) != len(cases) or len({c['contract'] for c in cases}) != len(cases):
        raise ValueError('Repeated source or contract')
    if tuple(ids) == SCORED:
        from collections import Counter
        counts = Counter(c['family'] for c in cases)
        if len(counts) != 12 or set(counts.values()) != {3}:
            raise ValueError('Family allocation differs from the protocol')
    by_id = {c['id']:c for c in cases}
    with ThreadPoolExecutor(max_workers=2) as workers:
        rows = list(workers.map(inspect_case, (by_id[i] for i in ids)))
    return dict(attempted=len(rows), eligible=sum(row['eligible'] for row in rows),
                passed=all(row['eligible'] for row in rows), rows=rows, provider_calls=0,
                protocol_sha256=file_sha(ROOT/'protocol.json'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('scope', choices=['development','scored'])
    parser.add_argument('--corpus', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    ids = DEV if args.scope == 'development' else SCORED
    corpus = load(args.corpus)
    result = qualify([c for c in corpus if c['id'] in ids], ids)
    write_new(args.output, result)
    print(args.scope, result['eligible'], '/', result['attempted'], 'eligible')
    raise SystemExit(0 if result['passed'] else 1)
