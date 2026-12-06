"""Recover the exact held-out round 1 passages from local snapshots and check every hash.

Publisher text is never committed. Snapshots come from ``retrieve.py`` and live
in the caller's local evidence folder. This script slices each passage out of
its normalized snapshot, checks the normalized-source hash, the passage hash and
every gold evidence atom, and writes ``{id, component, text}`` JSONL.

When ``seal.json`` exists it is verified first (its digest and every committed
file it lists), and the output JSONL must match the sealed ``inputs.jsonl``
digest. Before sealing, pass ``--unsealed``.

python3 materialize_inputs.py --snapshots DIR --output TEXTS.jsonl [--unsealed] [--allow-source-drift]

``--allow-source-drift`` (added 6 December 2026): when a snapshot's
normalized hash differs from the sealed one (for example a page-level date
banner changed), each of that source's passages must still occur in it
exactly: exactly one span of the passage's length must have the sealed
passage SHA-256. Sealed offsets are tried first. Passage text is never edited
or reconstructed, and the output must still equal the sealed inputs.jsonl
digest. Every drifted source and offset shift is printed and written to
``drift-report.json`` next to the output.
"""
import argparse, hashlib, json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def sha(b): return hashlib.sha256(b).hexdigest()


def check_seal():
    seal = json.loads((HERE / 'seal.json').read_bytes())
    files = seal['files']
    if seal['digest_sha256'] != sha(json.dumps(files, sort_keys=True, separators=(',', ':')).encode()):
        raise ValueError('seal digest mismatch')
    for name, digest in files.items():
        if name == 'inputs.jsonl':
            continue
        if sha((HERE / name).read_bytes()) != digest:
            raise ValueError(f'sealed file changed: {name}')
    return files


def locate(text, r):
    n = r['source_end'] - r['source_start']
    if sha(text[r['source_start']:r['source_end']].encode('utf-8')) == r['input_sha256']:
        return r['source_start']
    hits = [i for i in range(0, len(text) - n + 1) if sha(text[i:i + n].encode('utf-8')) == r['input_sha256']]
    if len(hits) != 1:
        raise ValueError(f"{r['id']}: sealed passage found {len(hits)} times in the drifted source; stop")
    return hits[0]


def materialize(snapshots, output, unsealed=False, allow_drift=False):
    files = None if unsealed else check_seal()
    packet = json.loads((HERE / 'packet-source.json').read_bytes())
    records, drift = [], {}
    for r in packet['rows']:
        raw = (snapshots / (r['source'] + '.txt')).read_bytes()
        start = r['source_start']
        if sha(raw) != r['normalized_source_sha256']:
            if not allow_drift:
                raise ValueError(f"{r['id']}: normalized source hash mismatch for {r['source']}")
            start = locate(raw.decode('utf-8'), r)
            d = drift.setdefault(r['source'], {'sealed_text_sha256': r['normalized_source_sha256'], 'observed_text_sha256': sha(raw), 'rows': {}})
            d['rows'][r['id']] = {'sealed_start': r['source_start'], 'observed_start': start}
        text = raw.decode('utf-8')[start:start + r['source_end'] - r['source_start']]
        if sha(text.encode('utf-8')) != r['input_sha256']:
            raise ValueError(f"{r['id']}: passage hash mismatch")
        for alternatives in r['gold'].values():
            for alternative in alternatives:
                for atom in alternative:
                    if sha(text[atom['start']:atom['end']].encode('utf-8')) != atom['sha256']:
                        raise ValueError(f"{r['id']}: evidence atom hash mismatch")
        records.append(dict(id=r['id'], component=r['component'], text=text))
    data = ('\n'.join(json.dumps(x, ensure_ascii=False, separators=(',', ':')) for x in records) + '\n').encode('utf-8')
    if files is not None and sha(data) != files['inputs.jsonl']:
        raise ValueError('materialized inputs differ from the sealed inputs.jsonl digest')
    if output.exists() and output.read_bytes() != data:
        raise ValueError('Existing file differs; refusing to replace it')
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(data)
    if drift:
        (output.parent / 'drift-report.json').write_bytes((json.dumps(drift, indent=2, sort_keys=True) + '\n').encode())
        for src, d in sorted(drift.items()):
            print(f"DRIFTED SOURCE {src}: all {len(d['rows'])} sealed passages verified byte for byte; offset shifts",
                  {k: v['observed_start'] - v['sealed_start'] for k, v in d['rows'].items()})
    print(len(records), sha(data))


if __name__ == '__main__':
    a = argparse.ArgumentParser()
    a.add_argument('--snapshots', required=True, type=Path)
    a.add_argument('--output', required=True, type=Path)
    a.add_argument('--unsealed', action='store_true', help='skip seal checks (only before seal.json exists)')
    a.add_argument('--allow-source-drift', action='store_true', help='accept a drifted source only if every sealed passage occurs in it exactly')
    opt = a.parse_args()
    materialize(opt.snapshots, opt.output, opt.unsealed, opt.allow_source_drift)
