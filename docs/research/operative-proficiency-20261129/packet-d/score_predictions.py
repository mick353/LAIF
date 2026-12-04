"""Score immutable, already-run model predictions without running a model.
CLI input is JSONL of normalized {id, component, input_sha256, label, witnesses, ...}.
A witness has polarity support/contrary, integer start/end and the exact source quote.
Pass an explicit output path. Manual contextual review is separately required.
"""
import argparse
import collections
import hashlib
import json
from pathlib import Path
HERE=Path(__file__).resolve().parent
SEAL='2d27f13ddcd056807a0be1fb851f773a3f8c4eaa1024cfa967263086082ad14a'
POL={'EXPLICIT':{'support'},'CONTRARY':{'contrary'},'MIXED':{'support','contrary'},'UNRESOLVED':set()}

def digest(b):return hashlib.sha256(b).hexdigest()
def jl(path):return [json.loads(l) for l in path.read_bytes().splitlines() if l.strip()]
def read_frozen():
    manifest=json.loads((HERE/'seal.json').read_bytes())
    assert digest(json.dumps(manifest['files'],sort_keys=True,separators=(',',':')).encode())==manifest['digest_sha256']==SEAL
    for name,sha in manifest['files'].items():assert digest((HERE/name).read_bytes())==sha,name
    rows=json.loads((HERE/'packet.json').read_bytes())['rows'];inputs=jl(HERE/'inputs.jsonl')
    assert len(rows)==len(inputs)==18
    for r,i in zip(rows,inputs):
        assert (r['id'],r['component'],r['input_sha256'])==(i['id'],i['component'],digest(i['text'].encode()))
        for item in [v for vv in r['gold'].values() for alt in vv for v in alt]+r['context']:
            assert digest(i['text'][item['start']:item['end']].encode())==item['sha256']
    return rows,inputs

def merged(intervals):
    out=[]
    for a,b in sorted(intervals):
        if out and a<=out[-1][1]:out[-1][1]=max(b,out[-1][1])
        else:out.append([a,b])
    return out

def score_one(r,inf,pred):
    txt=inf['text']
    label=pred.get('label');issues=[]
    if pred.get('component')!=r['component']:issues.append('wrong/missing component identity')
    if pred.get('input_sha256')!=r['input_sha256']:issues.append('wrong/missing input hash')
    if label not in POL:issues.append('missing/unrecognised label')
    if pred.get('error'):issues.append('emitter/adapter error')
    spans=pred.get('witnesses',[])
    if not isinstance(spans,list):
        issues.append('witness list malformed');spans=[]
    out=[];ts={'support':[],'contrary':[]}
    for w in spans:
        if not isinstance(w,dict):
            out.append(dict(valid=False));continue
        p=w.get('polarity');a=w.get('start');b=w.get('end');q=w.get('quote')
        valid=p in ts and type(a) is int and type(b) is int and isinstance(q,str) and 0<=a<b<=len(txt) and txt[a:b]==q
        if valid:ts[p].append((a,b))
        out.append(dict(polarity=p,start=a,end=b,valid=valid,quote_sha256=digest(q.encode()) if isinstance(q,str) else None))
    coverage={}
    for p,alternatives in r['gold'].items():
        intervals=merged(ts[p])
        coverage[p]=any(all(any(a<=x['start'] and x['end']<=b for a,b in intervals) for x in alt) for alt in alternatives)
    ok=not issues
    gold=r['expected'];match=ok and label==gold
    actual=POL.get(label,set()) if ok else set()
    grounded=match and all(w['valid'] for w in out) and all(coverage[x] for x in POL[gold]) and {w.get('polarity') for w in out}==POL[gold]
    return dict(id=r['id'],component=r['component'],source=r['source'],expected=gold,actual=label if ok else 'UNAVAILABLE',
        label_match=match,grounded_exact=grounded,expected_anchor_covered=coverage,
        claim_polarities=sorted(actual),spurious_polarities=sorted(actual-POL[gold]),missed_polarities=sorted(POL[gold]-actual),
        strict_witnesses=out,issues=issues)

def aggregate(dec):
    n=len(dec)
    decisive=[d for d in dec if d['expected']!='UNRESOLVED']
    return dict(n=n,exact=sum(d['label_match'] for d in dec),available=sum(d['actual']!='UNAVAILABLE' for d in dec),
        fully_grounded_exact=sum(d['grounded_exact'] for d in dec),
        all_decisive_cases=len(decisive),correct_decisive_labels=sum(d['label_match'] for d in decisive),
        fully_grounded_decisive=sum(d['grounded_exact'] for d in decisive),
        true_class_by_prediction=dict(sorted(collections.Counter(d['expected']+'/'+d['actual'] for d in dec).items())),
        class_recall_counts={k:[sum(d['label_match'] for d in dec if d['expected']==k),sum(d['expected']==k for d in dec)] for k in POL},
        false_support=sum('support'in d['spurious_polarities'] for d in dec),false_denial=sum('contrary'in d['spurious_polarities'] for d in dec),
        missed_support=sum('support'in d['missed_polarities'] for d in dec),missed_denial=sum('contrary'in d['missed_polarities'] for d in dec),
        witnesses_emitted=sum(len(d['strict_witnesses']) for d in dec),
        witness_exact_span_matches=sum(w['valid'] for d in dec for w in d['strict_witnesses']))

def evaluate(path):
    gold,inputs=read_frozen();p=jl(path);byid=collections.defaultdict(list)
    for rec in p:byid[rec.get('id')].append(rec)
    rows=[score_one(r,i,byid[r['id']][0] if len(byid[r['id']])==1 else {'error':'missing or duplicate id'}) for r,i in zip(gold,inputs)]
    return dict(seal_sha256=SEAL,normalized_predictions_sha256=digest(path.read_bytes()),summary=aggregate(rows),rows=rows,unexpected_ids=sorted(str(k) for k in set(byid)-{r['id'] for r in gold}))

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('predictions',type=Path);ap.add_argument('output',type=Path)
    args=ap.parse_args();result=evaluate(args.predictions);args.output.write_bytes((json.dumps(result,ensure_ascii=False,indent=2)+'\n').encode())
    print(json.dumps(result['summary']))
