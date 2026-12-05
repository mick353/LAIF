"""Recover the exact held-out round 1 passages from local snapshots and check every hash.

Publisher text is never committed. Snapshots come from ``retrieve.py`` and live
in the caller's local evidence folder. This script slices each passage out of
its normalized snapshot, checks the normalized-source hash, the passage hash and
every gold evidence atom, and writes ``{id, component, text}`` JSONL.

When ``seal.json`` exists it is verified first (its digest and every committed
file it lists), and the output JSONL must match the sealed ``inputs.jsonl``
digest. Before sealing, pass ``--unsealed``.

python3 materialize_inputs.py --snapshots DIR --output TEXTS.jsonl [--unsealed]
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


def materialize(snapshots, output, unsealed=False):
    files = None if unsealed else check_seal()
    packet = json.loads((HERE / 'packet-source.json').read_bytes())
    records = []
    for r in packet['rows']:
        raw = (snapshots / (r['source'] + '.txt')).read_bytes()
        if sha(raw) != r['normalized_source_sha256']:
            raise ValueError(f"{r['id']}: normalized source hash mismatch for {r['source']}")
        text = raw.decode('utf-8')[r['source_start']:r['source_end']]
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
    print(len(records), sha(data))


if __name__ == '__main__':
    a = argparse.ArgumentParser()
    a.add_argument('--snapshots', required=True, type=Path)
    a.add_argument('--output', required=True, type=Path)
    a.add_argument('--unsealed', action='store_true', help='skip seal checks (only before seal.json exists)')
    opt = a.parse_args()
    materialize(opt.snapshots, opt.output, opt.unsealed)
