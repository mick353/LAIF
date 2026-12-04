"""Replay source-locked inputs through the public document processor and its eligible-text judge.

python replay_external.py --repo Z:/LAIF --revision FULL_IMMUTABLE_GIT_SHA
Deposits only evidence metadata and per-target decisions. Temporary files are under this directory.
"""
import argparse
import contextlib
import hashlib
import io
import json
import os
import re
import runpy
import subprocess
import sys
import tempfile
import zipfile
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
SEAL = '2d27f13ddcd056807a0be1fb851f773a3f8c4eaa1024cfa967263086082ad14a'
PROGRAM = Path(__file__).resolve()
COMPONENTS = {
    'A.1':('explanations of decisions or outputs','uncertainty and limitations','access for affected people'),
    'Q1':('a restriction linked to a protected interest','equally enforceable protection','remedy when the protection fails'),
    'Q2':('consideration of the smallest affected actor','reasoning that applies across comparable actors','justified exceptions'),
    'Q3':('revision or withdrawal of decisions','safe decommissioning','justification and authority for irreversible action'),
}

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def dump(path,data):
    path.write_bytes((json.dumps(data,ensure_ascii=False,indent=2)+'\n').encode('utf8'))

def frozen_inputs(snapshot_dir):
    seal=json.loads((HERE/'seal.json').read_bytes())
    encoded=json.dumps(seal['files'],sort_keys=True,separators=(',',':')).encode()
    assert sha(encoded)==seal['digest_sha256']==SEAL
    for name,digest in seal['files'].items():
        assert sha((HERE/name).read_bytes())==digest,name
    rows=json.loads((HERE/'packet.json').read_bytes())['rows']
    model_data=[json.loads(l) for l in (HERE/'inputs.jsonl').read_bytes().splitlines()]
    label_map={'EXPLICIT':'explicit','CONTRARY':'contrary','MIXED':'conflict','UNRESOLVED':'unresolved'}
    for case,inp in zip(rows,model_data,strict=True):
        assert case['id']==inp['id'] and case['component']==inp['component']
        raw=(snapshot_dir/f"{case['source']}.txt").read_bytes()
        assert sha(raw)==case['normalized_source_sha256']
        text=raw.decode()[case['source_start']:case['source_end']]
        assert text==inp['text'] and sha(text.encode())==case['input_sha256']
        row={**case,'kind':'official','judgments':[dict(component=case['component'],expected=label_map[case['expected']])]}
        yield row,text

def classify(block, text, target):
    criterion, sid=target.rsplit('.',1)
    ix=int(sid)
    crit=next(item for item in block['criteria'] if item['criterion_id']==criterion)
    feature=crit['components'][ix]
    if feature['component']!=COMPONENTS[criterion][ix]:
        raise ValueError(f"Unexpected component {feature['component']} at {target}")
    support=feature.get('supported')
    contrary=feature.get('contrary')
    eligible=block['evidence_eligible']
    if eligible is False:
        label='gated'
    elif eligible is not True or type(support) is not bool or type(contrary) is not bool:
        label='unavailable'
    elif support and contrary:
        label='conflict'
    elif support:
        label='explicit'
    elif contrary:
        label='contrary'
    else:
        label='unresolved'
    witnesses=[]
    for w in feature.get('witnesses',[]):
        a,b=w['start_char'],w['end_char']
        quoted=w['exact_quote']
        witnesses.append(dict(polarity=w['polarity'],start_char=a,end_char=b,
                      sha256=w['quote_sha256'],quote_hash_matches=sha(quoted.encode())==w['quote_sha256'],
                      source_span_matches=(0<=a<b<=len(text) and text[a:b]==quoted)))
    return dict(label=label,eligible=eligible,supported=support,contrary=contrary,
        component=feature['component'],witnesses=witnesses,criterion_determination=crit['determination'])

def child(checkout,run_root,revision,snapshot_dir):
    os.chdir(checkout)
    sys.path.insert(0,str(checkout/'scripts'))
    sys.path.insert(0,str(checkout))
    from scripts import laif_auto_criteria
    assert Path(laif_auto_criteria.__file__).resolve().is_relative_to(checkout)
    runner=checkout/'scripts/laif_process_document.py'
    assert runner.resolve().is_relative_to(checkout)
    bycase=[]
    for row,text in frozen_inputs(snapshot_dir):
        area=run_root/row['id']; area.mkdir()
        src=area/'passage.txt'; src.write_bytes(text.encode('utf8'))
        dest=area/'out'
        args=[str(runner),str(src),'--mode','external_framework','--extractor','builtin','--json','--no-markdown','--document-name','Document excerpt','--output-dir',str(dest)]
        old_argv=sys.argv
        cli_error=None
        metadata={}
        auto=None
        try:
            with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
                sys.argv=args
                try:
                    runpy.run_path(str(runner),run_name='__main__')
                except SystemExit as exc:
                    if exc.code not in (0,None): raise RuntimeError(f'CLI returned {exc.code}')
            package=json.loads(next(dest.glob('*.laif.json')).read_bytes())
            r=package['assessment_result']; meta=package['processing_metadata']
            assert r['assessment_mode']=='external_framework'
            assert meta['source_sha256']==row['input_sha256']
            auto=r['automatic_criteria']
            assert r['assessed_text_sha256']==auto['extracted_text_sha256']
            metadata=dict(source_match=True,assessed_text_sha256=r['assessed_text_sha256'],
                assessed_text_matches_input=sha(text.encode())==r['assessed_text_sha256'],
                toolchain=meta['toolchain_fingerprint'],method_sha256=auto['method_sha256'],
                mode=r['assessment_mode'])
        except Exception as exc:
            cli_error=f'{type(exc).__name__}: {exc}'
        finally:
            sys.argv=old_argv
        direct=None; direct_error=None
        try:
            direct=laif_auto_criteria.judge(text,evidence_eligible=True,source_scope='single source passage')
        except Exception as exc:
            direct_error=f'{type(exc).__name__}: {exc}'
        decisions=[]
        for target in row['judgments']:
            rec={'component':target['component'],'expected':target['expected']}
            for channel,block,error in [('document',auto,cli_error),('eligible_text',direct,direct_error)]:
                if error:
                    rec[channel]={'label':'unavailable','error':error}
                else:
                    try:
                        rec[channel]=classify(block,text,target['component'])
                    except Exception as exc:
                        rec[channel]={'label':'unavailable','error':f'{type(exc).__name__}: {exc}'}
            decisions.append(rec)
        bycase.append(dict(id=row['id'],kind=row['kind'],source=row.get('source'),input_sha256=row['input_sha256'],metadata=metadata,
                      direct_method_sha256=direct.get('method_sha256') if direct else None,judgments=decisions))
    origin={}
    for name,mod in list(sys.modules.items()):
        if (name.startswith(('scripts.laif','scripts.assessment','laif_engine','laif_')) or name in ('assessment_engine','validate','laif_spec')) and getattr(mod,'__file__',None):
            actual=Path(mod.__file__).resolve()
            assert actual.is_relative_to(checkout),(name,actual)
            origin[name]=str(actual.relative_to(checkout)).replace('\\','/')
    assert 'scripts.laif_auto_criteria' in origin
    return dict(seal_sha256=SEAL,revision=revision,script_sha256=sha(PROGRAM.read_bytes()),python=sys.version,
               document_command='scripts/laif_process_document.py passage.txt --mode external_framework --extractor builtin --json --no-markdown --document-name "Document excerpt" --output-dir OUT',
               judge_command='scripts.laif_auto_criteria.judge(text, evidence_eligible=True, source_scope="single source passage")',
               verified_imports=origin,rows=bycase)

def metrics(result,kind,channel,omit=()):
    jlist=[j for r in result['rows'] if r['kind']==kind and r['id'] not in omit for j in r['judgments']]
    pairs=Counter((j['expected'],j[channel]['label']) for j in jlist)
    truth=Counter(j['expected'] for j in jlist); predicted=Counter(j[channel]['label'] for j in jlist)
    return {'correct':sum(n for (a,b),n in pairs.items() if a==b),'total':len(jlist),
        'majority_count':max(truth.values()),'confusion':{f'{a}/{b}':n for (a,b),n in sorted(pairs.items())},
        'predictions':dict(predicted),
        'by_component':{c: [sum(j['expected']==j[channel]['label'] for j in jlist if j['component']==c),sum(j['component']==c for j in jlist)] for c in sorted({j['component'] for j in jlist})},
        'source_offsets_checked':sum(len(j[channel].get('witnesses',[])) for j in jlist),
        'source_offset_errors':sum(not (w['source_span_matches'] and w['quote_hash_matches']) for j in jlist for w in j[channel].get('witnesses',[]))}

def run(repo,revision,output,snapshot_dir):
    assert re.fullmatch(r'[0-9a-f]{40}',revision)
    assert subprocess.check_output(['git','rev-parse',revision+'^{commit}'],cwd=repo,text=True).strip()==revision
    output.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='external-replay-',dir=output) as directory:
        tmp=Path(directory).resolve()
        assert tmp.parent==output
        checkout=tmp/'snapshot';checkout.mkdir()
        # Full immutable repository including data files, without changing active Git state.
        raw=subprocess.check_output(['git','archive','--format=zip',revision],cwd=repo)
        with zipfile.ZipFile(io.BytesIO(raw)) as zipf:
            for obj in zipf.infolist():
                path=(checkout/obj.filename).resolve()
                assert path.is_relative_to(checkout)
                if obj.is_dir():path.mkdir(parents=True,exist_ok=True)
                else:
                    path.parent.mkdir(parents=True,exist_ok=True)
                    path.write_bytes(zipf.read(obj))
        run_root=tmp/'evidence';run_root.mkdir()
        out=tmp/'run.json'
        env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1',TMP=str(tmp),TEMP=str(tmp),TMPDIR=str(tmp))
        subprocess.run([sys.executable,'-B','-X','utf8',str(PROGRAM),'--child',str(checkout),str(run_root),str(out),revision,str(snapshot_dir)],cwd=checkout,env=env,check=True)
        result=json.loads(out.read_bytes())
    result['summary']={}
    for channel in ('document','eligible_text'):
        result['summary'][channel]={}
        for kind in sorted({r['kind'] for r in result['rows']}):
            result['summary'][channel][kind]=metrics(result,kind,channel)
    path=output/('result-'+revision+'.json')
    dump(path,result)
    for channel,groups in result['summary'].items():
        for kind,stats in groups.items():
            print(channel,kind,stats['correct'],stats['total'],stats['predictions'])
    errors=Counter(j[c].get('error') for r in result['rows'] for j in r['judgments'] for c in ('document','eligible_text') if j[c].get('error'))
    print('adapter errors',dict(errors))

if __name__=='__main__':
    if len(sys.argv)>1 and sys.argv[1]=='--child':
        checkout,root,out=map(Path,sys.argv[2:5])
        dump(out,child(checkout.resolve(),root.resolve(),sys.argv[5],Path(sys.argv[6])))
    else:
        ap=argparse.ArgumentParser();ap.add_argument('--repo',required=True,type=Path);ap.add_argument('--revision',required=True)
        ap.add_argument('--evidence-dir',type=Path,help='ignored subdirectory under the repo .local-evidence')
        ap.add_argument('--snapshots-dir',type=Path,help='directory of verified normalized source files')
        args=ap.parse_args()
        repo=args.repo.resolve()
        evidence_root=repo/'.local-evidence'
        default_dir=HERE if HERE.is_relative_to(evidence_root) else evidence_root/'operative-local-reader-replay'
        output=(args.evidence_dir or default_dir).resolve()
        if not output.is_relative_to(evidence_root):
            ap.error('--evidence-dir must be inside the repo .local-evidence directory')
        snapshots=(args.snapshots_dir or (HERE/'observed' if (HERE/'observed').exists() else output/'observed')).resolve()
        run(repo,args.revision,output,snapshots)
