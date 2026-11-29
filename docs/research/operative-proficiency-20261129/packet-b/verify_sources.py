"""Check only the federal text used in the frozen packet. --online also rechecks the pinned House response."""
import argparse
import hashlib
import json
from pathlib import Path
from urllib.request import Request, urlopen

from bs4 import BeautifulSoup

ROOT=Path(__file__).resolve().parent

def check(online=False):
    packet=json.loads((ROOT/'packet.json').read_text(encoding='utf-8'))
    results=[]
    for row in packet['rows']:
        if online:
            request=Request(row['source_url'],headers={'User-Agent':'LAIF source replay'})
            with urlopen(request,timeout=30) as response:
                raw=response.read()
        else:
            raw=(ROOT/'sources'/(row['source_key']+'.html')).read_bytes()
        source_hash=hashlib.sha256(raw).hexdigest()
        if source_hash!=row['source_html_sha256']:
            raise ValueError('Source HTML differs: '+row['id'])
        paras=BeautifulSoup(raw,'html.parser',from_encoding='utf-8').select('div.statutory-body-container > p')
        start,end=row['paragraph_indexes']
        chosen=paras[start:end]
        if [p.get('id') for p in chosen]!=row['paragraph_ids']:
            raise ValueError('Paragraph location differs: '+row['id'])
        text='\n\n'.join(p.get_text().strip('\r\n') for p in chosen)
        if text!=row['text'] or hashlib.sha256(text.encode('utf-8')).hexdigest()!=row['text_sha256']:
            raise ValueError('Passage bytes differ: '+row['id'])
        for t in row['targets']:
            for w in t['witnesses']:
                if text[w['start']:w['end']]!=w['quote'] or text.count(w['quote'])!=1:
                    raise ValueError('Reference anchor differs: '+row['id'])
        results.append(row['id'])
    return {'verified_sections':len(results),'mode':'retrieved release' if online else 'retained raw HTML','all_exact':True}
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--online',action='store_true')
    print(json.dumps(check(ap.parse_args().online),indent=2))
