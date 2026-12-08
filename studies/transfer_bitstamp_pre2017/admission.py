"""Data-only admission audit; never computes signals, returns or portfolio outcomes."""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import date, timedelta
import gzip
import hashlib
import io
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROTOCOL = ROOT / 'studies/transfer_bitstamp_pre2017/protocol.json'
SCHEMA = ['timestamp', 'open', 'high', 'low', 'close', 'volume']
ORIGIN = date(1970, 1, 1)
FIELDS = ['date', 'labels', 'missing_labels', 'positive_minutes', 'minute_5', 'minute_30',
          'invalid_ohlcv', 'nonflat_zero_volume', 'duplicates', 'unordered', 'off_minute',
          'absent_day', 'coverage_failure', 'no_positive_close', 'no_proxy_5', 'no_proxy_30', 'eligible']
VIOLATIONS = ['invalid_ohlcv', 'nonflat_zero_volume', 'duplicates', 'unordered', 'off_minute',
              'absent_day', 'coverage_failure', 'no_positive_close', 'no_proxy_5', 'no_proxy_30']


def canonical(value):
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + '\n').encode()


def scan(stream, start, stop):
    """Audit a fixed inclusive date range without inspecting performance.

    Timestamp occupancy is a bitset, so duplicates cannot masquerade as coverage.
    A positive close means a finite, valid, positive-volume candle exists that day.
    Delayed proxies require such a candle at/after the given UTC minute.
    """
    start_ts = (start - ORIGIN).days * 86400
    stop_ts = (stop - ORIGIN).days * 86400 + 86400
    days = {}
    for day in range(start_ts, stop_ts, 86400):
        days[day] = Counter(labels=0, positive_minutes=0)
    occupied = bytearray((stop_ts-start_ts)//60)
    totals = Counter()
    examples = {key: [] for key in VIOLATIONS}
    previous_ts = None
    previous_positive_close = None
    reader = csv.reader(stream)
    if next(reader, None) != SCHEMA:
        raise ValueError('Unexpected schema; admission failed before data processing')
    for line, row in enumerate(reader, 2):
        if len(row) != 6:
            raise ValueError(f'Invalid row width at source line {line}')
        try:
            stamp = int(row[0])
        except ValueError as exc:
            raise ValueError(f'Invalid integral timestamp at source line {line}') from exc
        if not start_ts <= stamp < stop_ts:
            continue
        day = stamp - stamp % 86400
        d = days[day]
        counts = []
        if previous_ts is not None and stamp < previous_ts:
            counts.append('unordered')
        previous_ts = stamp
        if stamp % 60:
            counts.append('off_minute')
        else:
            slot = (stamp - start_ts)//60
            if occupied[slot]:
                counts.append('duplicates')
            else:
                occupied[slot] = 1
                d['labels'] += 1
        try:
            op, high, low, close, volume = map(float, row[1:])
            valid = (all(math.isfinite(v) for v in (op, high, low, close, volume))
                     and 0 < low <= min(op, close) <= max(op, close) <= high and volume >= 0)
        except ValueError:
            valid = False
        if not valid:
            counts.append('invalid_ohlcv')
        elif volume == 0:
            totals['zero_volume'] += 1
            if high != low:
                counts.append('nonflat_zero_volume')
        else:
            minute = stamp % 86400 // 60
            d['positive_minutes'] += 1
            for delay in (5, 30):
                if minute >= delay:
                    key = f'minute_{delay}'
                    d[key] = min(d.get(key, minute), minute)
            totals['minute_high_low_ratio_over_1.2'] += high / low > 1.2
            if previous_positive_close is not None:
                totals['successive_trade_bar_open_gap_over_20pct'] += abs(op / previous_positive_close - 1) > .2
            previous_positive_close = close
        for key in counts:
            d[key] += 1
            if len(examples[key]) < 8:
                examples[key].append({'source_line': line, 'timestamp': stamp, 'date': str(ORIGIN + timedelta(days=day//86400))})
        totals['rows'] += 1
    daily = []
    years = {}
    for day, d in days.items():
        text = str(ORIGIN + timedelta(days=day//86400))
        d['date'] = text
        d['missing_labels'] = 1440-d['labels']
        d['absent_day'] = int(d['labels'] == 0)
        d['coverage_failure'] = int(d['labels'] < .99*1440)
        d['no_positive_close'] = int(d['positive_minutes'] == 0)
        d['no_proxy_5'] = int('minute_5' not in d)
        d['no_proxy_30'] = int('minute_30' not in d)
        d['eligible'] = not any(d[k] for k in VIOLATIONS)
        record = {key: d.get(key) if key in ('minute_5', 'minute_30') else d[key] for key in FIELDS}
        daily.append(record)
        y = years.setdefault(text[:4], Counter(days=0, eligible_days=0, missing_labels=0))
        y['days'] += 1
        y['eligible_days'] += d['eligible']
        y['missing_labels'] += d['missing_labels']
        y['positive_minutes'] += d['positive_minutes']
        for delay in (5, 30):
            if f'minute_{delay}' in d:
                y[f'max_fill_minute_{delay}'] = max(y[f'max_fill_minute_{delay}'], d[f'minute_{delay}'])
        for key in VIOLATIONS:
            y[key] += d[key]
            if d[key] and len(examples[key]) < 8 and key in ('absent_day','coverage_failure','no_positive_close','no_proxy_5','no_proxy_30'):
                examples[key].append({'date': text, 'labels': d['labels'], 'positive_minutes': d['positive_minutes']})
    violations = {key: sum(r[key] for r in daily) for key in VIOLATIONS}
    admitted = not any(violations.values())
    report = {'status': 'ADMITTED' if admitted else 'BLOCKED', 'performance_computed': False,
              'start': str(start), 'stop': str(stop), 'days': len(daily), 'rows': totals['rows'],
              'violations': violations, 'years': years, 'examples': examples,
              'diagnostics': {key: value for key, value in totals.items() if key != 'rows'}}
    return report, daily


def audit(path):
    protocol = json.loads(PROTOCOL.read_text())
    with path.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    if digest != protocol['source']['sha256'] or path.stat().st_size != protocol['source']['bytes']:
        raise ValueError('Source fingerprint or byte count differs; data not admitted')
    start = date.fromisoformat(protocol['candidate']['calibration'][0])
    stop = date.fromisoformat(protocol['candidate']['evaluation'][1])
    with gzip.open(path, 'rt', encoding='ascii', newline='') as stream:
        report, daily = scan(stream, start, stop)
    report.update(study=protocol['study'], source_sha256=digest, source_bytes=path.stat().st_size,
                  protocol_sha256=hashlib.sha256(PROTOCOL.read_bytes()).hexdigest(),
                  admission_code_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  source=protocol['source'], candidate=protocol['candidate'])
    return report, daily


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        raise FileExistsError('Choose a fresh output directory')
    report, daily = audit(args.archive)
    csv_buffer = io.StringIO()
    writer = csv.DictWriter(csv_buffer, fieldnames=FIELDS, lineterminator='\n')
    writer.writeheader()
    writer.writerows(daily)
    csv_raw = csv_buffer.getvalue().encode()
    report['daily_quality_sha256'] = hashlib.sha256(csv_raw).hexdigest()
    args.out.mkdir(parents=True)
    (args.out/'daily-quality.csv').write_bytes(csv_raw)
    (args.out/'admission.json').write_bytes(canonical(report))
    print(json.dumps({'status':report['status'], 'days':report['days'], 'violations':report['violations']}, sort_keys=True))


if __name__ == '__main__':
    main()
