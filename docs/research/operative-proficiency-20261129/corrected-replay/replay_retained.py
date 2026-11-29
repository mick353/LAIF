"""Verify comparison against the frozen 22-run CLI receipt using Git objects without modifying the checkout."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys

HERE=Path(__file__).resolve().parent
STUDY=Path("docs/research/coherence-proficiency-20261129")
LOCK="1634ce7a8cd825bc3ce1a36882cc78fbe0e26a877ca545323ee06f481d252ef4"
MODES=("external_framework","laif_native")

def sha(data):
    return hashlib.sha256(data).hexdigest()

def read(path):
    return json.loads(path.read_bytes())

def dump(path,data):
    path.write_bytes((json.dumps(data,indent=2,ensure_ascii=False)+"\n").encode("utf-8"))

def load_inputs(repo):
    proto=repo/STUDY/"transparency-cli-protocol.json"
    if sha(proto.read_bytes())!=LOCK:raise ValueError("Unexpected test case bytes")
    p=read(proto); recorded=read(repo/STUDY/"cli-results.json")
    if recorded["protocol_sha256"]!=LOCK or recorded["engine_commit"]!=p["revision"]:raise ValueError("Wrong retained baseline receipt")
    return p,recorded

def sources(root,repo,scratch,p):
    catalog=read(repo/"docs/research/overhaul-current/predictions.json")
    out={}; variants={}
    for item in p["cases"]:
        lines=([line.replace(*item["replace"]) for line in variants[item["derive"]]] if "derive" in item else item["lines"])
        variants[item["id"]]=lines
        path=scratch/(item["id"]+".txt")
        path.write_bytes((p["common"]+"\n".join(lines)+"\n").encode())
        out[item["id"]]=path
    for name in p["real_replay"]:
        src=next(x for x in catalog["documents"] if x["id"]==name);path=root/src["path"]
        if sha(path.read_bytes())!=src["sha256"]:raise ValueError("Wrong retained source "+name)
        out[name]=path
    return out

def number(value):
    return type(value) is int

def check_witness(w,text):
    a,b,quote=w["start_char"],w["end_char"],w["exact_quote"]
    if not(number(a) and number(b) and 0<=a<b<=len(text) and text[a:b]==quote and w["quote_sha256"]==sha(quote.encode())):
        raise ValueError("Inexact engine quotation")
    if not number(w["extracted_line"]) or w["extracted_line"]!=text.count("\n",0,a)+1:raise ValueError("Incorrect quote line")
    slots=w.get("operative_wording",{})
    if slots:
        if not isinstance(slots,dict) or set(slots) not in ({"subject","force","act"},{"subject","force","act","condition"}):
            raise ValueError("Unrecognised operative fields")
        last=a
        for field in ("subject","force","act","condition"):
            if field not in slots: continue
            s=slots[field];left,right=s["start_char"],s["end_char"]
            if not(number(left) and number(right) and last<=left<right<=b and text[left:right]==s["text"]):
                raise ValueError("Incorrect or overlapping operative "+field+" offsets")
            last=right
    listed=w.get("evidence_scope")=="governing_list"
    if listed or "head_end_char" in w or "item_start_char" in w:
        head,item=w["head_end_char"],w["item_start_char"]
        if not(listed and number(head) and number(item) and a<head<item<b):
            raise ValueError("List source offsets out of order")
        if not re.search(r'[:—–-]\s*$',text[a:head]) or not text[item:b].strip() or '\n' not in text[head:item]:
            raise ValueError("List fields cannot locate the source lead and item")
    return len(slots),int(listed),int(w.get("evidence_scope")=="linked_clauses")

def execute(job):
    root,work,path,label,mode,p,target_title,baseline,env=job
    out=work/(label+'-'+mode)
    cmd=[sys.executable,'-X','utf8',str(root/'scripts/laif_process_document.py'),str(path),'--mode',mode,'--sector','general_ai_governance','--output-dir',str(out)]
    if label not in p["real_replay"]:cmd.extend(['--document-name',target_title])
    proc=subprocess.run(cmd,cwd=root,env=env,capture_output=True)
    if proc.returncode:raise RuntimeError(f"{label}/{mode}: "+proc.stderr.decode('utf-8',errors='replace')[-1000:])
    pkg=read(next(out.glob('*.laif.json')));r=pkg['assessment_result'];method=r['automatic_criteria']
    raw=path.read_bytes();orig=sha(raw)
    text=raw.decode('utf-8').replace('\r\n','\n').replace('\r','\n').strip()
    extracted=sha(text.encode())
    if orig!=pkg['processing_metadata']['source_sha256'] or orig!=baseline['source_sha256']:raise ValueError('Wrong original '+label)
    if extracted!=r['assessed_text_sha256'] or extracted!=method['extracted_text_sha256']:raise ValueError('Wrong extracted source '+label)
    keys={c['criterion_id'] for c in method['criteria']}
    if len(method['criteria'])!=8 or keys!=set(baseline['criteria']):raise ValueError('Incorrect criterion inventory')
    sig={};counts={'witnesses':0,'operative_subspans':0,'governing_lists':0,'linked_clauses':0}
    components={};witnesses={}
    for c in method['criteria']:
        key=c['criterion_id']
        sig[key]=[c['determination'],c['supported_component_count']]
        parts=c['components']; supported=sum(f['supported'] is True for f in parts)
        expected_count=supported if method['evidence_eligible'] else None
        if expected_count!=c['supported_component_count'] or len(parts)!=c['required_component_count']:raise ValueError('Inconsistent component count')
        components[key]={f['component']:{'supported':f['supported'],'contrary':f['contrary']} for f in parts}
        for f in parts:
            vals=[]
            for w in f['witnesses']:
                count,list_count,linked_count=check_witness(w,text)
                counts['witnesses']+=1;counts['operative_subspans']+=count;counts['governing_lists']+=list_count;counts['linked_clauses']+=linked_count
                vals.append({k:w[k] for k in ('start_char','end_char','quote_sha256','polarity','extracted_line')})
            witnesses[key+' '+f['component']]=vals
    bad=[]
    if not method['evidence_eligible']:
        for c in method['criteria']:
            if c['determination']=='PROVISIONALLY_SUPPORTED' or any(f['supported'] is True for f in c['components']) or any(
                    w['polarity'] in ('EXPLICIT_REQUIREMENT','CONTRARY_REQUIREMENT') for f in c['components'] for w in f['witnesses']):
                bad.append(c['criterion_id'])
    return {'source':label,'mode':mode,'original_sha256':orig,'extracted_sha256':extracted,'method_sha256':method['method_sha256'],
            'raw_rubric_score':r['overall_readiness_score'],'formal_laif_compliance':r.get('formal_laif_compliance'),
            'evidence_eligible':method['evidence_eligible'],'closed_source_promotions':bad,'criteria':sig,'component_states':components,
            'counts':counts,'witness_identities':witnesses}

def replay(repo,revision,out):
    if not re.fullmatch('[0-9a-f]{40}',revision) or subprocess.check_output(['git','-C',repo,'rev-parse',revision+'^{commit}'],text=True).strip()!=revision:raise ValueError('Exact existing Git commit required')
    p,receipt=load_inputs(repo); baseline={(r['source'],r['mode']):r for r in receipt['runs']}
    out.mkdir(parents=True,exist_ok=True);scratch=out/'scratch';scratch.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=scratch,prefix='retained-') as tmp:
        work=Path(tmp);archive=work/'source.zip'
        subprocess.run(['git','-C',str(repo),'archive','--format=zip','--output',str(archive),revision],check=True)
        root=work/'engine'
        with ZipFile(archive) as z:
            if any(not (root/n).resolve().is_relative_to(root.resolve()) for n in z.namelist()):raise ValueError('Uncontained Git member')
            z.extractall(root)
        env={**os.environ,'TEMP':str(work),'TMP':str(work),'PYTHONDONTWRITEBYTECODE':'1','PYTHONUTF8':'1','GIT_CEILING_DIRECTORIES':str(work)}
        inputs=sources(root,repo,work,p)
        jobs=[(root,work,path,n,m,p,p['document_name'],baseline[n,m],env) for n,path in inputs.items() for m in MODES]
        with ThreadPoolExecutor(max_workers=2) as pool:rows=list(pool.map(execute,jobs))
    result={'commit':revision,'protocol_sha256':LOCK,'cli_receipt_sha256':sha((repo/STUDY/'cli-results.json').read_bytes()),
            'signed_baseline_revision':p['revision'],'source_catalog_sha256':sha((repo/'docs/research/overhaul-current/predictions.json').read_bytes()),
            'retained_sources':p['real_replay'],'verification_counts':{k:sum(r['counts'][k] for r in rows) for k in rows[0]['counts']},'rows':rows}
    dump(out/(revision+'.json'),result);return result

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--repo',type=Path,required=True);ap.add_argument('--revision',required=True);ap.add_argument('--output',type=Path,required=True)
    a=ap.parse_args();r=replay(a.repo.resolve(),a.revision,a.output.resolve());print(r['commit'],len(r['rows']),r['verification_counts'])
