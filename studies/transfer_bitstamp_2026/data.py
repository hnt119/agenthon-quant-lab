"""Admit one immutable combined Bitstamp source chain; no performance calculation."""
import csv
from datetime import date
import gzip
import hashlib
import io
import json
from pathlib import Path

from studies.transfer_bitstamp_pre2017.admission import scan, canonical, SCHEMA

ROOT=Path(__file__).resolve().parents[2]
PROTOCOL=ROOT/'studies/transfer_bitstamp_2026/protocol.json'
COLUMNS=['date','open','close','close_minute','minute_5','price_5','minute_30','price_30','positive_minutes','volume_btc']


def verify_sources(history,updates):
    p=json.loads(PROTOCOL.read_text())
    with history.open('rb') as f: h=hashlib.file_digest(f,'sha256').hexdigest()
    if h!=p['sources'][0]['sha256'] or history.stat().st_size!=p['sources'][0]['bytes']:
        raise ValueError('Historical source fingerprint mismatch')
    raw=updates.read_bytes()
    blob=hashlib.sha1(f'blob {len(raw)}\0'.encode()+raw).hexdigest()
    if blob!=p['sources'][1]['git_blob_sha1'] or len(raw)!=p['sources'][1]['bytes']:
        raise ValueError('Update Git object identity mismatch')
    return {'historical_sha256':h,'updates_sha256':hashlib.sha256(raw).hexdigest(),
            'updates_git_blob_sha1':blob,'updates_bytes':len(raw)}


def combined(history,updates):
    with gzip.open(history,'rt',encoding='ascii',newline='') as h:
        last=None
        for line in h:
            last=line
            yield line
    if last is None or int(last.split(',')[0])!=1736208000:
        raise ValueError('Historical endpoint changed')
    with updates.open(encoding='ascii',newline='') as u:
        if next(csv.reader([next(u)]))!=SCHEMA:
            raise ValueError('Update schema changed')
        first=next(u)
        if int(first.split(',')[0])!=1736208060:
            raise ValueError('Source seam has gap or overlap')
        yield first
        yield from u


def extract_sessions(history,updates):
    days={}
    for r in csv.DictReader(combined(history,updates)):
        stamp=int(r['timestamp'])
        if not 1483228800<=stamp<1795910400:  # 2017-01-01 through2026-11-28 inclusive
            continue
        op,high,low,cl,vol=[float(r[k]) for k in ('open','high','low','close','volume')]
        if vol==0:
            continue
        day,minute=stamp-stamp%86400,stamp%86400//60
        d=days.setdefault(day,{'positive_minutes':0,'volume_btc':0.})
        d.setdefault('open',r['open'])
        d['close'],d['close_minute']=r['close'],minute
        d['positive_minutes']+=1
        d['volume_btc']+=vol
        for delay in (5,30):
            if minute>=delay and f'minute_{delay}' not in d:
                d[f'minute_{delay}'],d[f'price_{delay}']=minute,r['open']
    out=io.StringIO(); w=csv.DictWriter(out,fieldnames=COLUMNS,lineterminator='\n');w.writeheader()
    for day,d in days.items():
        d['date']=str(date.fromordinal(date(1970,1,1).toordinal()+day//86400))
        w.writerow({k:d[k] for k in COLUMNS})
    return out.getvalue().encode()


def admit(history,updates,out):
    if out.exists(): raise FileExistsError('Use a new output directory')
    identities=verify_sources(history,updates)
    report,daily=scan(combined(history,updates),date(2017,1,1),date(2026,11,28))
    report.update(study='transfer-bitstamp-octnov2026-v1',source_chain=identities,
                  protocol_sha256=hashlib.sha256(PROTOCOL.read_bytes()).hexdigest(),
                  admission_code_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  base_admission_code_sha256=hashlib.sha256((ROOT/'studies/transfer_bitstamp_pre2017/admission.py').read_bytes()).hexdigest())
    # Independent byte-identical original extract is an admission invariant, not a performance comparison.
    sessions=None
    if report['status']=='ADMITTED':
        sessions=extract_sessions(history,updates)
        lines=sessions.splitlines(keepends=True)
        prefix=b''.join([lines[0]]+[r for r in lines[1:] if r[:10]<=b'2024-12-31'])
        original=(ROOT/'experiments/btc-financial-v1/sessions.csv').read_bytes()
        if prefix!=original: raise ValueError('Original2017-2024 session prefix differs')
        report['sessions_sha256']=hashlib.sha256(sessions).hexdigest()
        report['original_prefix_sha256']=hashlib.sha256(prefix).hexdigest()
    out.mkdir(parents=True)
    (out/'admission.json').write_bytes(canonical(report))
    buf=io.StringIO();w=csv.DictWriter(buf,fieldnames=list(daily[0]),lineterminator='\n');w.writeheader();w.writerows(daily)
    (out/'daily-quality.csv').write_text(buf.getvalue())
    if sessions is not None:(out/'sessions.csv').write_bytes(sessions)
    return report


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('history',type=Path);p.add_argument('updates',type=Path);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();r=admit(a.history,a.updates,a.out)
    print(json.dumps({'status':r['status'],'days':r['days'],'violations':r['violations']},sort_keys=True))
