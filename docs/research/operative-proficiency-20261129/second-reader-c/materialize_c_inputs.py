"""Materialize packet C without labels, context hints or source titles."""
import hashlib,json
from pathlib import Path
HERE=Path(__file__).resolve().parent
def load(source,output):
    def sh(b):return hashlib.sha256(b).hexdigest()
    sealed=json.loads((source/'seal.json').read_bytes())
    assert sh(json.dumps(sealed['files'],sort_keys=True,separators=(',',':')).encode())==sealed['digest_sha256']=='1052d5ea7086f862403ad5c6e105e01d7b649665503750b892c093b64d1b4253'
    for f,sha in sealed['files'].items():assert sh((source/f).read_bytes())==sha
    result=[]
    for r in json.loads((source/'packet.json').read_bytes())['rows']:
        raw=(source/'observed'/(r['source']+'.txt')).read_bytes();assert sh(raw)==r['normalized_source_sha256']
        text=raw.decode()[r['start']:r['end']];assert sh(text.encode())==r['input_sha256']
        for j in r['judgments']:
            cid=r['id']+'.'+j['component'] if len(r['judgments'])>1 else r['id']
            result.append(dict(id=cid,component=j['component'],text=text))
    assert len(result)==len({x['id'] for x in result})==22
    raw=('\n'.join(json.dumps(x,ensure_ascii=False,separators=(',',':')) for x in result)+'\n').encode()
    if output.exists() and output.read_bytes()!=raw:raise ValueError('A different output exists')
    output.write_bytes(raw);print(len(result),sh(raw))
if __name__=='__main__':
    import argparse
    a=argparse.ArgumentParser();a.add_argument('--source',required=True,type=Path);a.add_argument('--output',required=True,type=Path);o=a.parse_args();load(o.source,o.output)
