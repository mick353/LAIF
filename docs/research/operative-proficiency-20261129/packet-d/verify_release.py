"""Independently recompute the published metrics from checked source inputs and redacted offsets."""
import argparse,json
from pathlib import Path
from score_predictions import HERE,aggregate,digest,read_frozen,score_one
from score_cli import read_c

def verify(scored,cases,inputs):
    pub=json.loads(scored.read_bytes());actual=pub['rows'];assert len(actual)==len(cases)==len(inputs)
    recalculated=[]
    for a,g,i in zip(actual,cases,inputs,strict=True):
        assert a['id']==g['id']==i['id']
        if a['actual']=='UNAVAILABLE':
            n=dict(id=a['id'],error='No valid reading',component=i['component'])
        else:
            n=dict(id=a['id'],component=i['component'],input_sha256=a['source_provenance']['passage_sha256'],label=a['actual'],witnesses=[])
            for w in a['strict_witnesses']:
                start=w['start'];end=w['end'];txt=i['text'][start:end]
                assert digest(txt.encode())==w['quote_sha256'] and w['valid']
                n['witnesses'].append(dict(polarity=w['polarity'],start=start,end=end,quote=txt))
        scored_row=score_one(g,i,n)
        for k in ['label_match','grounded_exact','expected_anchor_covered','claim_polarities','spurious_polarities','missed_polarities','strict_witnesses']:
            assert scored_row[k]==a[k],(g['id'],k)
        recalculated.append(scored_row)
    assert aggregate(recalculated)==pub['summary']
    print('Recomputed',len(actual),'records:',pub['summary']['exact'],'exact;',pub['summary']['fully_grounded_decisive'],'decisive with complete frozen anchor coverage.')
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('scored',type=Path);a.add_argument('--c-anchors',type=Path);a.add_argument('--c-inputs',type=Path);opt=a.parse_args()
    if bool(opt.c_anchors)!=bool(opt.c_inputs):a.error('both C files required')
    cases,inp=read_c(opt.c_anchors,opt.c_inputs) if opt.c_anchors else read_frozen()
    verify(opt.scored,cases,inp)
