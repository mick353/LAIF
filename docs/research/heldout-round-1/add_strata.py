"""Post-process the imported eval packet: add domain, jurisdiction and document type strata.

``scripts/laif_reader_eval_import.py packet`` records only ``strata.source``.
This step copies ``strata`` from packet-source.json into each eval-packet row
(matched by id, component and input hash), keeping ``source``. It rewrites the
file in the importer's own JSON layout and prints the new SHA-256.

python3 add_strata.py packet-source.json eval-packet.json
"""
import hashlib, json, sys
from pathlib import Path


def main(source_path, packet_path):
    source = {r['id']: r for r in json.loads(Path(source_path).read_bytes())['rows']}
    packet = json.loads(Path(packet_path).read_bytes())
    if len(packet['rows']) != len(source):
        raise ValueError('row count differs between packet-source and eval packet')
    for row in packet['rows']:
        src = source[row['id']]
        if (row['component'], row['input_sha256']) != (src['component'], src['input_sha256']):
            raise ValueError(f"{row['id']}: component or input hash mismatch")
        row['strata'] = {**row.get('strata', {}), **src['strata']}
    data = (json.dumps(packet, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode('utf-8')
    Path(packet_path).write_bytes(data)
    print(hashlib.sha256(data).hexdigest())


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
