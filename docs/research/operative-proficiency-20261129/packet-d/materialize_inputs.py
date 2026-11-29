"""Recover the exact frozen inputs into the caller's local evidence folder."""
import argparse,hashlib,json
from pathlib import Path
HERE=Path(__file__).resolve().parent
SEAL='2d27f13ddcd056807a0be1fb851f773a3f8c4eaa1024cfa967263086082ad14a'
def sha(x):return hashlib.sha256(x).hexdigest()
def materialize(snapshots,output):
    receipt=json.loads((HERE/'seal.json').read_bytes())
    assert receipt['digest_sha256']==sha(json.dumps(receipt['files'],sort_keys=True,separators=(',',':')).encode())==SEAL
    for f,digest in receipt['files'].items():
        if f!='inputs.jsonl':assert sha((HERE/f).read_bytes())==digest
    packet=json.loads((HERE/'packet.json').read_bytes())
    records=[]
    for r in packet['rows']:
        raw=(snapshots/(r['source']+'.txt')).read_bytes()
        assert sha(raw)==r['normalized_source_sha256']
        text=raw.decode()[r['source_start']:r['source_end']]
        assert sha(text.encode())==r['input_sha256']
        records.append(dict(id=r['id'],component=r['component'],text=text))
    raw=('\n'.join(json.dumps(x,ensure_ascii=False,separators=(',',':')) for x in records)+'\n').encode()
    assert sha(raw)==receipt['files']['inputs.jsonl']
    if output.exists() and output.read_bytes()!=raw:raise ValueError('Existing file differs; refusing to replace it')
    output.parent.mkdir(parents=True,exist_ok=True);output.write_bytes(raw)
    print(len(records),sha(raw))
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--snapshots',required=True,type=Path);a.add_argument('--output',required=True,type=Path)
    opt=a.parse_args();materialize(opt.snapshots,opt.output)
