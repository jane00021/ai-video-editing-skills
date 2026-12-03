"""Audit independent native motion occurrences, never per-frame call counters."""
from __future__ import annotations
import argparse
import json
from collections import defaultdict
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from execution_policy import repetition


def audit(data):
    rows = []
    issues = []
    for raw in data['occurrences']:
        row = dict(raw)
        if row['kind'] == 'constant':
            continue
        if row['kind'] not in ('picture', 'subtitle'):
            raise ValueError('kind must be picture, subtitle or constant')
        row['start'], row['end'] = float(row['start']), float(row['end'])
        if not 0 <= row['start'] < row['end'] <= float(data['duration']):
            raise ValueError('Invalid occurrence time: ' + row['id'])
        if not row.get('mechanism') or not row.get('groupId'):
            raise ValueError('Actual group and normalized mechanism required: ' + row['id'])
        rows.append(row)
    # Only genuinely continuous occurrences from the same native instance merge.
    buckets = defaultdict(list)
    for row in rows:
        buckets[(row['kind'], row['mechanism'], row.get('instance') or row['id'],row.get('continuityTaskId') or row['id'],row['groupId'],row.get('silhouette'))].append(row)
    merged = []
    for bucket in buckets.values():
        current = None
        for row in sorted(bucket, key=lambda r: r['start']):
            if current and abs(row['start'] - current['end']) < 1e-6:
                current['end'] = row['end']
                current['sourceIds'].append(row['id'])
            else:
                current = {**row, 'sourceIds': [row['id']]}
                merged.append(current)
    merged.sort(key=lambda r: (r['start'], r['kind'], r['id']))
    totals = defaultdict(list)
    prior = {}
    previous = {}
    for row in merged:
        key = (row['kind'], row['mechanism'])
        totals[key].append(row)
        if not row.get('receipt'):
            issues.append({'id': row['id'], 'type': 'missing-native-receipt'})
        repeated = key in prior
        neighbor = previous.get(row['kind'])
        same_shape = bool(neighbor and row.get('silhouette') and
                          row['silhouette'] == neighbor.get('silhouette') and
                          neighbor['mechanism'] != row['mechanism'] and
                          0 <= row['start'] - neighbor['end'] <= 1e-6)
        prior[key] = row
        previous[row['kind']] = row
    issues.extend(repetition(merged,base=data.get('runRoot')))
    summary = [{'kind': k[0], 'mechanism': k[1], 'occurrences': len(items),
                'seconds': round(sum(r['end'] - r['start'] for r in items), 6),
                'items': [{'id': r['id'], 'groupId': r['groupId'], 'start': r['start'], 'end': r['end']} for r in items]}
               for k, items in totals.items()]
    summary.sort(key=lambda r: (-r['occurrences'], -r['seconds'], r['mechanism']))
    return {'scope': data['scope'], 'occurrenceCount': len(merged), 'summary': summary,
            'issues': issues, 'recordCheckPass': not issues,
            'wholeFilmRecordCheckPass': data['scope'] == 'whole-film' and not issues,
            'aestheticPass': None, 'meaning': 'Occurrence/necessity-record audit only; assess real alternative evidence and encoded silhouettes manually.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = audit(json.loads(args.input.read_text('utf8')))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf8')
    print(json.dumps({'scope': result['scope'], 'occurrences': result['occurrenceCount'],
                      'issues': len(result['issues']), 'recordCheckPass': result['recordCheckPass']}, ensure_ascii=False))
    return 0 if result['recordCheckPass'] else 2


if __name__ == '__main__':
    raise SystemExit(main())
