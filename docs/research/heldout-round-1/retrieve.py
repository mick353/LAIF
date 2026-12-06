"""Snapshot recovery for held-out round 1, modelled on packet D's retrieve.py.

Raw pages and normalized text are written only to the caller's local evidence
directory (for example ``.local-evidence/heldout-round-1/snapshots``), which is
not committed. Normalization is identical to packet D: the ``main``/``article``/
``[role=main]``/``body`` element, scripts, styles, navigation and similar nodes
removed, text nodes joined and whitespace collapsed.

First run:   python3 retrieve.py --output DIR --initial   (writes observed_receipt.json)
Later runs:  python3 retrieve.py --output DIR             (compares against the receipt)

``--keep-changed`` (added 6 December 2026): a page whose normalized text no
longer matches the receipt is still saved, unaltered, as ``{id}.txt`` and
listed in ``DIR/drift.json``. Nothing is edited or reconstructed. Use it only
with ``materialize_inputs.py --allow-source-drift``, which accepts a drifted
page only if every sealed passage is found in it byte for byte.
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
import argparse, hashlib, json
import requests
from bs4 import BeautifulSoup, Comment

HERE = Path(__file__).resolve().parent


def sha(b): return hashlib.sha256(b).hexdigest()
def read(p): return json.loads(p.read_bytes())
def dump(p, data): p.write_bytes((json.dumps(data, indent=2, ensure_ascii=False) + '\n').encode())


def normalize(raw):
    soup = BeautifulSoup(raw, 'html.parser')
    body = soup.select_one('main') or soup.select_one('article') or soup.select_one('[role=main]') or soup.body
    if body is None: raise ValueError('source missing body')
    for node in body.find_all(['script', 'style', 'noscript', 'svg', 'nav', 'template']):
        node.decompose()
    return ' '.join(' '.join(str(node) for node in body.find_all(string=True) if not isinstance(node, Comment)).split())


def get(src):
    sid, entry = src
    try:
        response = requests.get(entry['url'], timeout=30, headers={'User-Agent': 'Mozilla/5.0 (compatible; LAIF public source research/1.0)'})
        response.raise_for_status()
        raw = response.content; text = normalize(raw).encode()
        if len(text) < 1000: raise ValueError('empty or insufficient HTML')
        return sid, raw, text, {'utc': datetime.now(timezone.utc).isoformat(), 'http': response.status_code, 'final_url': response.url,
                                'bytes': len(raw), 'raw_sha256': sha(raw), 'text_sha256': sha(text)}
    except Exception as e: return sid, None, None, {'error': str(e)}


def collect(output, initial, keep_changed=False):
    src = read(HERE / 'sources.json'); f = HERE / 'observed_receipt.json'
    wanted = read(f) if f.exists() else {}
    if initial and wanted: raise ValueError('refusing to replace existing receipt')
    output.mkdir(exist_ok=True, parents=True)
    ret = {}
    with ThreadPoolExecutor(max_workers=7) as pool:
        for sid, raw, text, r in pool.map(get, src.items()):
            ret[sid] = r
            if 'error' in r: print(sid, 'unavailable', r['error']); continue
            r['raw_match'] = initial or r['raw_sha256'] == wanted[sid]['raw_sha256']
            r['normalized_match'] = initial or r['text_sha256'] == wanted[sid]['text_sha256']
            print(sid, r['http'], len(text), r['raw_match'], r['normalized_match'])
            if r['normalized_match'] or keep_changed: (output / f'{sid}.txt').write_bytes(text)
            if r['raw_match']: (output / f'{sid}.bin').write_bytes(raw)
    if initial: dump(f, ret)
    if keep_changed and not initial:
        drift = {sid: {'sealed_text_sha256': wanted[sid]['text_sha256'], 'observed_text_sha256': r['text_sha256'], 'utc': r['utc']}
                 for sid, r in ret.items() if 'error' not in r and not r['normalized_match']}
        dump(output / 'drift.json', drift)
        if drift: print('DRIFTED (saved unaltered, passage checks required):', ', '.join(sorted(drift)))
        return all('error' not in x for x in ret.values())
    return all(x.get('normalized_match') for x in ret.values())


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--output', required=True, type=Path); ap.add_argument('--initial', action='store_true')
    ap.add_argument('--keep-changed', action='store_true', help='save pages whose normalized text drifted; see module docstring')
    a = ap.parse_args(); raise SystemExit(0 if collect(a.output, a.initial, a.keep_changed) else 1)
