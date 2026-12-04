"""Replay evaluation B on a named Git commit; never pass annotations to either engine entry point."""
import argparse
from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
DENIALS_WITH_SCOPE = {'B07','B08','B11','B14','B17'}

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def dump(path, value):
    path.write_bytes((json.dumps(value, indent=2, ensure_ascii=False) + '\n').encode('utf-8'))

def load(path):
    return json.loads(path.read_text(encoding='utf-8'))

def load_packet():
    freeze=load(HERE/'freeze.json')
    for file, name in [('packet.json','packet_sha256'),('protocol.md','protocol_sha256')]:
        if digest((HERE/file).read_bytes())!=freeze[name]:
            raise ValueError('Frozen input differs: '+file)
    return load(HERE/'packet.json')['rows']

def one_worker(runtime, workspace, inbox, out):
    sys.path.insert(0,str(runtime))
    from scripts import laif_auto_criteria as auto
    from scripts import laif_process_document as doc
    table=[]
    for item in load(inbox):
        case_id=item['id']
        case_dir=workspace/case_id
        case_dir.mkdir()
        source=case_dir/'passage.txt'
        source.write_bytes(item['text'].encode('utf-8'))
        if digest(source.read_bytes())!=item['text_sha256']:
            raise ValueError('Changed case bytes')
        captured=io.StringIO()
        row={'id':case_id}
        for mode in ('natural','direct'):
            try:
                with redirect_stdout(captured), redirect_stderr(captured):
                    text=doc.extract_document(source).text if mode=='natural' else item['text']
                    if mode=='natural':
                        dest=case_dir/'processed'
                        code=doc.main([str(source),'--output-dir',str(dest)])
                        if code:
                            raise ValueError(f'Processor exit {code}')
                        structured=load(dest/'passage.laif.json')
                        payload=structured['assessment_result']
                        method=payload['automatic_criteria']
                        info={'document_type':payload.get('document_type'),'source_sha256':structured['processing_metadata'].get('source_sha256'),
                              'toolchain_fingerprint':structured['processing_metadata'].get('toolchain_fingerprint')}
                        if info['source_sha256']!=item['text_sha256']:
                            raise ValueError('Wrong natural processor source hash')
                    else:
                        method=auto.judge(text,evidence_eligible=True)
                        info={}
                    if method['extracted_text_sha256']!=digest(text.encode()):
                        raise ValueError('Wrong extracted text identity')
                    row[mode]={'extracted_text':text,'extracted_text_sha256':method['extracted_text_sha256'],
                               'method_sha256':method['method_sha256'],'evidence_eligible':method['evidence_eligible'],
                               'criteria':method['criteria'],**info}
            except Exception as exc:
                row[mode]={'error':f'{type(exc).__name__}: {exc}'}
        row['log']=captured.getvalue().replace(str(workspace),'[REPLAY_SCRATCH]')
        table.append(row)
    dump(out,table)

def anchor_span(anchor,text,raw):
    a,b=anchor['start'],anchor['end']
    if raw[a:b]!=anchor['quote']:raise ValueError('Invalid frozen anchor')
    if text==raw:return a,b
    positions=[m.start() for m in re.finditer(re.escape(anchor['quote']),text)]
    if len(positions)==1:
        a=positions[0]
        return a,a+len(anchor['quote'])
    compact=lambda t:''.join(ch for ch in t if not ch.isspace())
    if compact(raw)!=compact(text):raise ValueError('Ambiguous extraction mapping')
    nonblank=[i for i,ch in enumerate(text) if not ch.isspace()]
    start=len(compact(raw[:a])); length=len(compact(raw[a:b]))
    if not length:raise ValueError('Empty anchor')
    return nonblank[start],1+nonblank[start+length-1]

def predicted(row,target,raw):
    if 'error' in row:
        raise ValueError(row['error'])
    criterion=next(c for c in row['criteria'] if c['criterion_id']==target['criterion_id'])
    part=next(c for c in criterion['components'] if c['component']==target['component'])
    selected=part['witnesses']
    if type(row['evidence_eligible']) is not bool:raise ValueError('Unrecorded extraction gate')
    if not row['evidence_eligible']:
        direction='GATED'
    elif type(part['supported']) is not bool or type(part['contrary']) is not bool:
        raise ValueError('Unrecorded component polarity')
    elif part['supported'] and part['contrary']:
        direction='MIXED'
    elif part['supported']:direction='EXPLICIT'
    elif part['contrary']:direction='CONTRARY'
    else:direction='UNRESOLVED'
    result={'actual':direction,'eligible':row['evidence_eligible'],'determination':criterion['determination'],
            'witnesses':selected,'document_type':row.get('document_type')}
    if direction==target['expected'] and direction in ('EXPLICIT','CONTRARY'):
        text=row['extracted_text']; expected='EXPLICIT_REQUIREMENT' if direction=='EXPLICIT' else 'CONTRARY_REQUIREMENT'
        fractions=[]
        anchors=[anchor_span(x,text,raw) for x in target['witnesses']]
        exact=0;invalid=0
        for w in selected:
            if w.get('polarity')!=expected:continue
            start,end=w.get('start_char'),w.get('end_char')
            if type(start) is not int or type(end) is not int or not 0<=start<end<=len(text) or text[start:end]!=w.get('exact_quote'):
                invalid+=1;continue
            exact+=1
            for a,b in anchors:
                overlap=sum(not c.isspace() for c in text[max(a,start):min(b,end)]) if max(a,start)<min(b,end) else 0
                fractions.append(overlap/sum(not c.isspace() for c in text[a:b]))
        result.update(aligned_anchors=anchors,valid_direction_witnesses=exact,invalid_direction_witnesses=invalid,
                      strongest_anchor_fraction=max(fractions,default=0))
    return result

def summarize(rows):
    confusion=Counter((row['expected'],row['actual']) for row in rows)
    errors=sum(count for (expected,actual),count in confusion.items() if actual=='ERROR')
    return {'total':len(rows),'correct':sum(count for (a,b),count in confusion.items() if a==b),
            'eligible':sum(row.get('eligible') is True for row in rows),'gated':sum(r['actual']=='GATED' for r in rows),'errors':errors,
            'mixed':sum(r['actual']=='MIXED' for r in rows),
            'class_results':{key:{'correct':confusion[key,key],'total':sum(n for (e,_),n in confusion.items() if e==key)} for key in ('EXPLICIT','CONTRARY','UNRESOLVED')},
            'confusion':{e:{a:n for (b,a),n in confusion.items() if b==e} for e in sorted(set(e for e,_ in confusion))},
            'directional_targets':sum(r['expected']!='UNRESOLVED' for r in rows),
            'direction_matched':sum('strongest_anchor_fraction' in r for r in rows),
            'any_anchor_overlap':sum(r.get('strongest_anchor_fraction',0)>0 for r in rows),
            'half_anchor_overlap':sum(r.get('strongest_anchor_fraction',0)>=0.5 for r in rows),
            'scoped_denial_matches':sum(r['actual']=='CONTRARY' for r in rows if r['id'] in DENIALS_WITH_SCOPE and r['expected']=='CONTRARY')}

def run(repo,sha):
    if not re.fullmatch('[0-9a-f]{40}',sha) or subprocess.check_output(['git','-C',repo,'rev-parse',sha+'^{commit}'],text=True).strip()!=sha:
        raise ValueError('Exact existing commit required')
    packet=load_packet()
    dest=HERE/'results'/sha
    if dest.exists():raise ValueError('Existing replay; choose another output copy for replication')
    dest.mkdir(parents=True)
    temp=HERE/'scratch';temp.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=temp) as tmp:
        work=Path(tmp);archive=work/'runtime.zip'
        subprocess.run(['git','-C',repo,'archive','--format=zip','--output',archive,sha],check=True)
        archive_sha=digest(archive.read_bytes())
        runtime=work/'runtime'
        with ZipFile(archive) as bundle:
            if any(not (runtime/name).resolve().is_relative_to(runtime.resolve()) for name in bundle.namelist()):
                raise ValueError('Invalid archive path')
            bundle.extractall(runtime)
        public_inputs=work/'inputs.json'
        dump(public_inputs,[{k:r[k] for k in ('id','text','text_sha256')} for r in packet])
        outputs=work/'raw.json'
        env={**os.environ,'TEMP':tmp,'TMP':tmp,'PYTHONDONTWRITEBYTECODE':'1','PYTHONUTF8':'1','PYTHONIOENCODING':'utf-8','GIT_CEILING_DIRECTORIES':str(work)}
        args=[sys.executable,'-X','utf8',__file__,'--worker',str(runtime),str(work),str(public_inputs),str(outputs)]
        subprocess.run(args,cwd=runtime,env=env,check=True)
        data=load(outputs)
    scores={'natural':[],'direct':[]}
    for record,row in zip(data,packet,strict=True):
        if record['id']!=row['id']:raise ValueError('Row order mismatch')
        for mode in scores:
            for target in row['targets']:
                base={k:target[k] for k in ('criterion_id','component','expected')}
                try: result=predicted(record[mode],target,row['text'])
                except (ValueError,KeyError,StopIteration,TypeError) as exc:
                    result={'actual':'ERROR','error':f'{type(exc).__name__}: {exc}'}
                scores[mode].append({'id':row['id'],**base,**result})
    receipt={'commit':sha,'packet_sha256':digest((HERE/'packet.json').read_bytes()),'protocol_sha256':digest((HERE/'protocol.md').read_bytes()),
             'runner_sha256':digest(Path(__file__).read_bytes()),'python':platform.python_version(),'archive_sha256':archive_sha,
             'run_command':'py -3 -X utf8 replay.py --repo [canonical checkout] --revision '+sha,
             'normalized_extractions':sum(r['natural'].get('extracted_text_sha256')!=row['text_sha256'] for r,row in zip(data,packet)),'modes':{m:summarize(r) for m,r in scores.items()}}
    dump(dest/'outputs.json',data)
    dump(dest/'target-scores.json',scores)
    dump(dest/'receipt.json',receipt)
    print(json.dumps(receipt))
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--worker',nargs=4);parser.add_argument('--repo',type=Path);parser.add_argument('--revision')
    args=parser.parse_args()
    if args.worker:one_worker(*(Path(p) for p in args.worker))
    else:run(args.repo.resolve(),args.revision)
