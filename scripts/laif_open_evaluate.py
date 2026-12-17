"""Evaluate already frozen development predictions. No detection or model calls."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import sys


def evaluate(sources, predictions):
    counts = Counter()
    methods = set()
    for name, record in json.loads((sources/'key.json').read_bytes()).items():
        if not name.endswith('.txt') or '/' in name or '\\' in name or ':' in name:
            raise ValueError('Expected local file name')
        text = (sources/name).read_bytes().decode('utf8')
        data = json.loads((predictions/(name+'.json')).read_bytes())
        if not sha256(text.encode()).hexdigest() == record['sha256'] == data['sha256']:
            raise ValueError('Identity mismatch')
        methods.add(data['method'])
        rows = data['rows']
        used = set()
        local = Counter(documents=1, skipped=len(data['skipped']))
        for row in rows:
            for span in [row.get(k) for k in ('context', 'cue', 'subject', 'action', 'agent', 'lead', 'following', 'attribution')] + row['qualifiers']:
                if span and not (0 <= row['context']['start'] <= span['start'] < span['end'] <= row['context']['end'] <= len(text)
                                 and text[span['start']:span['end']] == span['text']):
                    raise ValueError('Invalid source offset')
            local['reviews' if row['label'] == 'review' else 'classified'] += 1
        for expected in record['expected']:
            a, b = expected['start'], expected['end']
            if not 0 <= a < b <= len(text):
                raise ValueError('Invalid label')
            candidates = [(i, r) for i, r in enumerate(rows) if i not in used
                          and a <= r['cue']['start'] < b]
            if expected['label'] == 'review':
                local['controls'] += 1
                local['control_alerts'] += any(r['label'] != 'review' for _, r in candidates)
                continue
            local['targets'] += 1
            local['located'] += bool(candidates)
            matches = []
            for i, row in candidates:
                if row['label'] != expected['label']:
                    continue
                def has(key, fields):
                    phrase = expected[key]
                    return not phrase or any(f and phrase in f['text'] for f in fields)
                full = row['context']['start'] <= a and row['context']['end'] >= b
                roles = (has('actor', [row['agent'] if row['passive'] else row['subject']])
                         and has('action', [row['action']]) and has('qualifier', row['qualifiers']))
                matches.append((full and roles, full, i))
            if matches:
                complete, covered, chosen = max(matches)
                used.add(chosen)
                local.update(direction=1, full_span=covered, all_fields=complete)
        local['unmatched_classified'] += local['classified'] - local['direction']
        print(name, dict(local))
        counts.update(local)
    if len(methods) != 1:
        raise ValueError('Missing or mixed versions')
    print(methods.pop(), dict(counts))


if __name__ == '__main__':
    evaluate(Path(sys.argv[1]), Path(sys.argv[2]))
