"""Data-only audit of the three rejected 2015 dates. No portfolio computation."""
if not __debug__:
    raise RuntimeError("Verification requires assertions; optimized Python is refused")

import argparse,csv,gzip,json,hashlib,math
from datetime import datetime,timezone
from pathlib import Path
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--source',type=Path,required=True,help='Original pinned historical minute gzip')
parser.add_argument('--out',type=Path,required=True,help='Fresh output receipt filename')
args=parser.parse_args()
source=args.source.resolve(strict=True)
assert not args.out.exists(), 'Use a fresh output receipt'

sha=hashlib.sha256()
with source.open('rb') as f:
    for b in iter(lambda:f.read(1024*1024),b''):sha.update(b)
assert sha.hexdigest()=='1be152060b39327b669cbed236eeb283191fadaf3862f76c1e974be54ceb1a20'
start=int(datetime(2015,1,6,tzinfo=timezone.utc).timestamp());stop=start+3*86400
by={start+i*86400:dict(labels=[],positive=0,nonflat_zero=0,invalid=0) for i in range(3)}
with gzip.open(source,'rt',newline='') as file:
    reader=csv.reader(file);assert next(reader)==['timestamp','open','high','low','close','volume']
    for row in reader:
        stamp=int(row[0])
        if stamp<start:continue
        if stamp>=stop:break
        d=stamp//86400*86400;entry=by[d]
        o,h,l,c,v=map(float,row[1:])
        entry['labels'].append(stamp)
        entry['positive']+=int(v>0)
        entry['nonflat_zero']+=int(v==0 and not o==h==l==c)
        entry['invalid']+=int(not all(math.isfinite(x) for x in (o,h,l,c,v)) or min(o,h,l,c)<=0 or v<0 or not l<=min(o,c)<=max(o,c)<=h)
result={}
for day,v in by.items():
    assert v['labels']==list(range(day,day+86400,60))
    assert v['positive']==v['nonflat_zero']==v['invalid']==0
    result[datetime.fromtimestamp(day,timezone.utc).date().isoformat()]=dict(labels=1440,positive_trade_minutes=0,invalid_ohlcv=0,nonflat_zero_volume=0,positive_close=False,positive_delayed_5_or_30_proxy=False)
receipt=dict(passed=True,scope='Raw-minute data quality only on three rejected dates; no strategy outcomes.',source_sha256=sha.hexdigest(),days=result,verifier_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),original_private_verifier_sha256='5e27500208c3fe10e538b0744717b3c35fa57157a29d4da819a771c2cd95f8c7',original_private_receipt_sha256='2da9fa21b61e1ce3f0c30d4f35fb38b8d07445dbe5adaeff6807e07d94119ec3')
receipt["data_attribution"]={'derived_data_license': 'CC BY-SA 4.0', 'historical_attribution': 'Zielak (mczielinski), Bitcoin Historical Data, Kaggle v706; normalized by ff137/bitstamp-btcusd-minute-data.', 'api_updates_attribution': 'Bitstamp BTC/USD minute data, github.com/ff137/bitstamp-btcusd-minute-data; API-only portion CC BY 4.0.', 'terms_url': 'https://github.com/ff137/bitstamp-btcusd-minute-data/blob/caba5c3966a578d42ccd2fb71a0d65af830b118a/DATA_LICENSE', 'transformations': 'Daily positive-volume UTC close and delayed opening proxies, combined source portions, fixed transfer accounting and independent verification; preserve original credits and change notices.'}
p=args.out;p.write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n');print(json.dumps(receipt,indent=2))
