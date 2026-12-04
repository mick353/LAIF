"""Score the fixed CLI predictions for D, or the prior, exposed C corroboration.
Only hashes and source locations are emitted, not quoted source text or unconstrained model prose.
"""
import argparse,collections,json
from pathlib import Path
from score_predictions import HERE,SEAL,aggregate,digest,jl,read_frozen,score_one
C_ANCHOR_SHA='d62dada92adc8729fc2bcfa7d68b3464c6809504bb25401927d5df7dd9943aca'
DIRECTIONS={'EXPLICIT':'support','CONTRARY':'contrary'}

def metadata_and_prediction(row,source):
    """Preserve error/abstention distinction and verify the actual CLI source identity."""
    out={'id':row.get('id'),'component':row.get('component'),'error':row.get('error')}
    if 'result' not in row: return out,{}
    result=row['result'];reading=result.get('reading',{});meta=result.get('source',{});model=result.get('reader',result.get('method',result.get('model',{})))
    notes=[]
    if result.get('component_id')!=row.get('component'):notes.append('component identifier mismatch')
    for field in ['passage_sha256','extracted_text_sha256']:
        if meta.get(field)!=digest(source.encode()):notes.append(field+' mismatch')
    # File may carry a trailing newline; the exact extraction/passage identity is mandatory.
    if meta.get('start_offset')!=0:notes.append('unexpected passage offset')
    witnesses=[]
    for w in reading.get('witnesses',[]):
        q=w.get('exact_quote')
        if not isinstance(q,str) or digest(q.encode())!=w.get('quote_sha256'):notes.append('quote hash mismatch')
        witnesses.append(dict(polarity=DIRECTIONS.get(w.get('direction'),'unrecognized'),
                            start=w.get('start_offset'),end=w.get('end_offset'),quote=q))
    out.update(input_sha256=meta.get('passage_sha256'),label=reading.get('label'),witnesses=witnesses)
    if notes:out['error']='; '.join(notes)
    # Preserve the official provenance separately from the judge's label.
    audit=dict(source_file_sha256=meta.get('source_sha256'),passage_sha256=meta.get('passage_sha256'),extracted_text_sha256=meta.get('extracted_text_sha256'),
        reading_status=result.get('status'),raw_record_sha256=digest(json.dumps(row,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()))
    for name in ('reader','method','model'):
        if isinstance(result.get(name),dict):audit[name]={k:v for k,v in result[name].items() if k.endswith('sha256') or k in ('name','digest','model_digest','options')}
    return out,audit

def read_c(anchor_path,input_path):
    assert digest(anchor_path.read_bytes())==C_ANCHOR_SHA
    a=json.loads(anchor_path.read_bytes());cases=a['rows']
    assert digest(input_path.read_bytes())==a['input_sha256']
    inp=jl(input_path)
    assert len(cases)==len(inp)==22
    for r,i in zip(cases,inp):
        assert (r['id'],r['component'],r['input_sha256'])==(i['id'],i['component'],digest(i['text'].encode()))
        for q in [x for g in r['gold'].values() for alt in g for x in alt]:
            assert digest(i['text'][q['start']:q['end']].encode())==q['sha256']
    return cases,inp

def score(cases,inp,predictions):
    pred=jl(predictions);group=collections.defaultdict(list)
    for p in pred:group[p.get('id')].append(p)
    output=[]
    for gold,i in zip(cases,inp):
        key=gold['id'];items=group.get(key,[])
        if len(items)==1:n,m=metadata_and_prediction(items[0],i['text'])
        else:n,m={'error':'missing or duplicate id'},{}
        row=score_one(gold,i,n);row['source_provenance']=m
        if n.get('error'):
            row['error_sha256']=digest(str(n['error']).encode());row['no_reading']=True
        output.append(row)
    return dict(raw_predictions_sha256=digest(predictions.read_bytes()),summary=aggregate(output),rows=output,
                extras=sorted(str(k) for k in set(group)-{p['id'] for p in cases}))
if __name__=='__main__':
    pa=argparse.ArgumentParser();pa.add_argument('predictions',type=Path);pa.add_argument('output',type=Path)
    pa.add_argument('--c-anchors',type=Path);pa.add_argument('--c-inputs',type=Path)
    a=pa.parse_args()
    if bool(a.c_anchors)!=bool(a.c_inputs):pa.error('both C inputs required')
    cases,inp=read_c(a.c_anchors,a.c_inputs) if a.c_anchors else read_frozen()
    result=score(cases,inp,a.predictions);result['gold_reference']=C_ANCHOR_SHA if a.c_anchors else SEAL
    a.output.write_bytes((json.dumps(result,ensure_ascii=False,indent=2)+'\n').encode());print(json.dumps(result['summary']))
