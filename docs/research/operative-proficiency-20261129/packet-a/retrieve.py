"""Refetch official source documents and verify frozen raw/normalized identities.
Write only missing or matching snapshots to an explicit directory. Nonmatching downloads
are reported and never substituted for the sealed files. The existing receipt is read only.
"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse
import hashlib
import json
import requests
import xml.etree.ElementTree as ET
from bs4 import BeautifulSoup,Comment

def visible_text(raw,xml):
    if xml:
        return ' '.join(' '.join(ET.fromstring(raw).itertext()).split())
    doc=BeautifulSoup(raw,'html.parser')
    for node in doc.find_all(['script','style','noscript','svg']):
        node.decompose()
    nodes=[str(node) for node in doc.find_all(string=True) if not isinstance(node,Comment)]
    return ' '.join(' '.join(nodes).split())

HERE=Path(__file__).resolve().parent
sha=lambda b:hashlib.sha256(b).hexdigest()
SRC=json.loads((HERE/'sources.json').read_bytes())
EXPECTED=json.loads((HERE/'observed_receipt.json').read_bytes())

def retrieve(item,output):
    sid,info=item
    try:
        response=requests.get(info['url'],timeout=25,headers={'User-Agent':'LAIF document-research reproducibility/1.0'})
        response.raise_for_status()
        raw=response.content
        canonical=visible_text(raw,info['url'].endswith('.xml')).encode()
        raw_match=sha(raw)==EXPECTED[sid]['raw_sha256']
        normalized_match=sha(canonical)==EXPECTED[sid]['text_sha256']
        if output and normalized_match:
            output.mkdir(exist_ok=True,parents=True)
            (output/f'{sid}.txt').write_bytes(canonical)
            if raw_match: (output/f'{sid}.bin').write_bytes(raw)
        return sid,{'http':response.status_code,'raw_match':raw_match,'normalized_match':normalized_match}
    except requests.RequestException as e:
        return sid,{'error':str(e),'normalized_match':False,'raw_match':False}

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',type=Path,help='optional directory for verified snapshots; omit to verify only')
    args=parser.parse_args()
    with ThreadPoolExecutor(max_workers=5) as workers:
        result=dict(workers.map(lambda item:retrieve(item,args.output),SRC.items()))
    print(json.dumps(result,indent=2))
    raise SystemExit(0 if all(v['normalized_match'] for v in result.values()) else 1)
