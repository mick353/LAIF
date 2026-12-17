// Experimental English wording analysis. No document metadata, domain prompts or rubric inputs.
// All public spans are half-open Unicode code point offsets into the *unaltered* source.
import {imperative} from './laif_instruction.mjs';
const OP = /\b(?:(?:is|are)\s+(?:not\s+)?(?:welcome|invited|required|obliged|expected|permitted|allowed|encouraged|authori[sz]ed|entitled|forbidden)\s+to|(?:is|are)\s+(?:strictly\s+)?(?:prohibited|forbidden|barred|prevented)\s+from|(?:have|has)\s+(?:the|a)\s+right\s+to|(?:does|do)\s+not\s+(?:have|need)\s+to|(?:must|shall|should|may|can|need)\s+(?:not|never)|(?:must|shall)\s+(?:under\s+no\s+circumstances|in\s+no\s+case)|(?:must|shall|should|may|cannot|can|ought\s+to|(?:has|have|needs?)\s+to)|(?:is|are)\s+(?:not\s+)?(?:mandatory|compulsory|optional|prohibited|forbidden|permitted|allowed|recommended|encouraged|discouraged)|(?:prohibit|forbid|require|permit|allow)s|(?:it\s+is\s+)?recommended\s+that)\b/giu;
const CONDITIONAL = /^(?:at|in|for|unless|if|when(?:ever)?|where(?:ver)?|except|subject to|without|until|upon|before|after|on receipt|provided|notwithstanding|in the event|in cases? (?:of|where)|only (?:if|when)|as (?:soon|long) as|during|following|within|once|under|despite)\b/iu;
const TAIL = /\b(?:at all times|below|above|only\b|unless|if|except(?:ing)?|subject to|provided (?:that|however)|where(?:ver)?|when(?:ever)?|until|as (?:long|soon) as|only (?:after|with|upon|on|for|in)|before|after|within|without|in the event|notwithstanding|during|upon|no later than|otherwise)\b/giu;
const PASSIVE=/^(?:also\s+)?(?:be|get)\s+(?:(?:\w+ly|not)\s+)*(?:[\p{L}-]+(?:ed|en)|set|sent|held|kept|made|paid|done|built|put|read|shown|brought|sold|met|run|lost|found|told|cut|left|given|known)\b/iu;
const BY=/\bby\s+(?!(?:no later|the end|the time|means|way|then|[0-9]|any means|using)\b)([^.,;:\n]+)/iu;
const NEG_SUBJECT = /^(?:no\b|nobody\b|neither\b|none\b)/iu;
const CONNECT = /(?:[;:—]|,\s*(?=(?:and|or|but)\b)|\b(?:and|or|but|yet|whereas|while|although|however|that|who|which|whose)\b)\s*/giu;
const LIST = /^(?:[•▪‣*–-]|\([a-z0-9]{1,5}\)|[a-z0-9]{1,4}[.)])\s+/iu;
const reported = /\b(?:for example|e\.g\.|claims?|claimed|alleged|denies|denied|whether|hypothetically|suppose|imagine|suggests? that|believe[sd]? that|proposal that|argu(?:e|es|ed) that|used to say|said that|says that)\b/iu;
const norm = s=>s.toLowerCase().replace(/\s+/gu,' ').trim();
const MAX_BLOCK=12000;

function* units(text) {
  let start=0;
  // Do not split enumerated requirements at a semicolon. Preserve lists and adjacent exception text.
  let list=false;
  const separators=/(?:[.!?](?:[”"’)]{0,2})(?=\s|$)|(?:\r?\n[ \t]*){2,}|\r?\n(?=[ \t]*(?:[•▪‣*–-]|\([a-z0-9]{1,5}\)|[a-z0-9]{1,4}[.)])\s))/giu;
  for(const m of text.matchAll(separators)){
    const end=m.index+m[0].length;
    if(m[0]==='.'&&/(?:\b[A-Za-z]|\b(?:Mr|Dr|Mrs|Ms|Prof|St|Art|Sec|No|etc|vs|Fig|para)|(?:^|\s)\d{1,3})\.$/iu.test(text.slice(Math.max(0,end-12),end)))continue;
    const gap=/^\s/u.test(m[0]);
    const front=text.slice(Math.max(start,m.index-130),m.index).trimEnd();
    if(gap&&/\b(?:must|shall|may|should|ought to|have to|required to)(?:\s+(?:be|not|also|include|provide|contain|do|the|following)){0,5}\s*[:—–-]$/iu.test(front))list=true;
    if(gap&&list){
      const ahead=text.slice(end,end+120).trimStart();
      if(ahead&&end-start<MAX_BLOCK&&(!/^\p{Lu}/u.test(ahead)||LIST.test(ahead))
          &&!/^.{0,50}\b(?:must|shall|should|may)\b/iu.test(ahead.split(/\r?\n/)[0]))continue;
    }
    if(gap&&/(?:[;—–-]|[;,]\s*(?:or|and))\s*$/iu.test(text.slice(Math.max(start,m.index-24),m.index)))continue;
    if(/^\s/u.test(m[0])&&LIST.test(text.slice(end,end+15).trimStart())&&
       /[:—–-]\s*(?:\r?\n|\s+[•▪‣])/u.test(text.slice(Math.max(start,m.index-MAX_BLOCK),m.index)))continue;
    if(/^\s/u.test(m[0])&&LIST.test(text.slice(end,end+15).trimStart())&&
       /(?:must|shall|may|should|following|to)\s*$/iu.test(text.slice(Math.max(start,m.index-24),m.index)))continue;
    if(/^\s*(?:except\b|unless\b|provided that\b|this (?:does not|shall not) apply\b)/iu.test(text.slice(end,end+85))&&end-start<MAX_BLOCK)continue;
    list=false;
    if(end>start)yield [start,end];
    start=end;
  }
  if(start<text.length)yield [start,text.length];
}

function direction(subject, marker, action, snippet, ambiguous){
  const op=norm(marker);
  const neg=NEG_SUBJECT.test(subject);
  const hold=reason=>['review',reason];
  if(/\b(?:and|or|but)\s*$/iu.test(subject))
    return hold('Check the missing subject or a description of necessity.');
  if(ambiguous||reported.test(snippet)||/[“”"]|\?\s*$/u.test(snippet)||/^\s*(?:if|unless|whether|should|can|may|must)\b[^,]*$/iu.test(subject))
    return hold('Check reported wording, attribution or clause boundaries.');
  if(/^(?:it|there|this|that)$/iu.test(subject)&&/^(?:be|have|seem|appear|mean|follow)\b/iu.test(action))
    return hold('Check whether this describes a fact, an inference or a duty.');
  if(/^(?:may|shall|must)$/iu.test(op)&&/^(?:also\s+)?(?:not|never)\b/iu.test(action))
    return hold('Check the negative wording across the clause.');
  if(/^(?:is|are) not (?:prohibited|forbidden|optional|discouraged|recommended|encouraged|mandatory|compulsory)$/u.test(op)||/\b(?:does not|do not|did not|never|not|cannot|to|nor)\s*$/iu.test(subject))
    return hold('Resolve the scope of the negation or embedded clause.');
  if(/^(?:requires|allows|permits|prohibits|forbids)$/u.test(op)&&
      (/\b(?:that|which|who|what|if|because|as)\s*$/iu.test(subject)||!action||/^(?:it|this|that)$/iu.test(subject)))
    return hold('Check who is affected and whether this describes a capability.');
  if(/^(?:allows|permits)$/u.test(op))return hold('Check whether this is permission or a technical capability.');
  if(!subject && !/recommended that/.test(op))return hold('No clear subject in this clause.');
  if(!action && !/ (?:mandatory|compulsory|optional|prohibited|forbidden|permitted|recommended|encouraged|discouraged)$/.test(op))
    return hold('The governing wording needs more context.');
  if(/^(?:may not|can not|cannot|can|may never|need never)$/.test(op)&&!neg)
    return hold('Possibility, capability and permission can differ.');
  if(/^(?:must|should|may) have (?:been|[a-z]+ed)\b|^(?:must|should) be (?:a|an|the|true|possible|likely|due)\b/iu.test(op+' '+action))
    return hold('This may be an inference or prediction.');
  if(/^(?:must|shall|should) not$/iu.test(op)&&/^only\b/iu.test(action))return hold('Check the scope of “not only”.');
  if(neg){
    if(/^(?:shall|may|can|is allowed to|is permitted to)$/.test(op))return ['prohibition','Negative subject governs the action.'];
    return hold('Check the scope of the negative subject.');
  }
  if(/need not|not (?:have|need) to|not (?:required|obliged) to| optional$/.test(op))
    return ['exemption','The wording removes a requirement.'];
  if(/^(?:should|ought)|expected|recommended|encouraged|discouraged/.test(op))
    return ['recommendation',/not|never|discouraged/.test(op)?'Advice against this action.':'Advisory wording.'];
  if(/forbids|prohibits|forbidden|prohibited|barred|prevented|never|no circumstances|no case|\bnot\b/.test(op))
    return ['prohibition','Restrictive wording. Check exceptions.'];
  if(/welcome|invited|permitted|allowed|authori[sz]ed|entitled|right to/.test(op))return ['permission','Express permission or entitlement wording.'];
  if(op==='may'){
    return hold('“May” can express permission or possibility.');
  }
  return ['duty','Requirement wording. Verify its scope and authority.'];
}

function points(text){
  const surrogates=[];
  for(let i=0;i<text.length;i++)if(text.codePointAt(i)>65535)surrogates.push(i++);
  return pos=>{
    let a=0,b=surrogates.length;
    while(a<b){const m=(a+b)>>>1;if(surrogates[m]<pos)a=m+1;else b=m;}
    return pos-a;
  };
}

export function readDocument(text){
  if(typeof text!=='string'||!text.trim())throw Error('No source text.');
  if(text.length>2000000)throw Error('Select an excerpt under two million characters.');
  const point=points(text);
  const span=(a,b)=>{
    const s=text.slice(a,b),value=s.trim();
    if(!value)return null;
    const start=a+s.length-s.trimStart().length;
    return {start:point(start),end:point(start+value.length),text:value};
  };
  const rows=[],skipped=[];
  let examined=0;
  for(const [base,end] of units(text)){
    if(!text.slice(base,end).trim())continue;
    examined++;
    if(end-base>MAX_BLOCK){skipped.push([point(base),point(end)]);continue;}
    const body=text.slice(base,end);
    const candidates=[...body.matchAll(OP)];
    if(candidates.length>32){skipped.push([point(base),point(end)]);continue;}
    const matches=candidates.filter((m,i)=>{
      // Keep parenthetical conditions inside the main evidence. Never promote their modal to the main actor.
      const before=body.slice(0,m.index);
      return !i||before.lastIndexOf('(')<=before.lastIndexOf(')');
    }).filter(m=>!(/^can$/iu.test(m[0])&&/\b(?:a|an|the|each|every)\s*$/iu.test(body.slice(0,m.index))))
      .filter(m=>!(/^may$/iu.test(m[0])&&
      /^(?:\s+\d{1,4}\b|\s*,\s*\d{4})/u.test(body.slice(m.index+m[0].length))));
    if(!matches.length){
      const context=span(base,end);
      const leading=body.match(/^\s*(?:(?:\([a-z0-9]{1,5}\)|[a-z0-9]{1,4}[.)]|[•▪‣*–-])\s+)*(?:(?:if|for|when|unless|before|after|in|using|on|with|at|once)\b[^,\n]{1,130},\s*)?/iu)[0];
      const rest=body.slice(leading.length);
      const word=rest.match(/^[a-z]+/iu)?.[0];
      if(!word||/^(?:a|an|the|it|this|that|they|we|he|she|you|i|our|my|your|its|their|his|her|these|those|there)\s/iu.test(rest)||rest.trim().split(/\s+/u).length<2||/[?”“"]/.test(rest)||reported.test(rest))continue;
      const candidate=/^(?:please|do not|never)\s/iu.test(rest)?'instruction':imperative(rest);
      if(!candidate)continue;
      const at=base+leading.length;
      const negative=/^(?:do not|never)\s/iu.test(rest);
      const qualifier=rest.match(/\b(?:if|when|unless|except|only|before|after|within|until|in|from|at|on|with|without)\b/iu);
      const qualifiers=[leading.includes(',')?span(base,at):null,qualifier?span(at+qualifier.index,end):null].filter(Boolean);
      rows.push({label:candidate,reason:candidate==='review'?'Possible command. Check the sentence in context.':negative?'Possible negative instruction. Check its authority.':'Possible instruction. Strength and recipient need verification.',
        subject:null,agent:null,passive:false,cue:span(at,at+word.length),action:span(at,end),qualifiers,inherited:false,context});
      if(rows.length>5000)throw Error('Too many statements. Select a shorter excerpt.');
      continue;
    }
    const context=span(base,end);
    let previous=null;
    for(const [i,m] of matches.entries()){
      const pos=base+m.index;
      const after=pos+m[0].length;
      const prev=matches[i-1],next=matches[i+1];
      const left=prev?base+prev.index+prev[0].length:base;
      const right=next?base+next.index:end;
      const prior=text.slice(left,pos),following=text.slice(after,right);
      const delim=prev?[...prior.matchAll(CONNECT)].at(-1):null;
      const stop=next?[...following.matchAll(CONNECT)].at(-1):null;
      let begin=delim?left+delim.index+delim[0].length:left;
      let finish=stop?after+stop.index:right;
      let uncertain=!!((prev&&!delim)||(next&&!stop));
      if(/\b(?:unless|if|when|except|before|after)\b/iu.test(prior)&&prev)uncertain=true;
      const lastComma=prior.lastIndexOf(',');
      if(prev&&lastComma>=0&&(!delim||lastComma>delim.index+delim[0].length)){
        begin=left+lastComma+1;
        uncertain=true;
      }
      let prefix=text.slice(begin,pos);
      // Exclude a standalone heading or item number from the subject.
      const heading=prefix.match(/^(?:[ \t]*[^\r\n]{1,100}\r?\n)(?=\s*\p{Lu})/u);
      if(heading&&!CONDITIONAL.test(heading[0].trim())&&!/[,;]\s*$/u.test(heading[0]))begin+=heading[0].length;
      const marker=text.slice(begin,pos).match(/^\s*(?:(?:\([a-z0-9]{1,5}\)|[a-z0-9]{1,4}[.)]|[•▪‣*–-])\s+)+/iu);
      if(marker)begin+=marker[0].length;
      const qualifiers=[];
      prefix=text.slice(begin,pos);
      if(CONDITIONAL.test(prefix.trim())){
        const split=prefix.lastIndexOf(',');
        if(split>=0){qualifiers.push(span(begin,begin+split));begin+=split+1;}
        else uncertain=true;
      }
      if(/^(?:as a rule|generally|however|otherwise|therefore|in addition|in particular|for example),\s+/iu.test(text.slice(begin,pos).trim()))begin+=text.slice(begin,pos).indexOf(',')+1;
      let subject=span(begin,pos);
      const inherited=!subject&&previous&&delim&&/^(and|but|or|yet)$/iu.test(delim[0].trim());
      if(inherited){
        subject=previous.subject;
        if(previous.qualifiers.length)uncertain=true;
      }
      if(subject&&(/^(?:who|which|that|whereas)\b/iu.test(subject.text)||subject.text.length>200))uncertain=true;
      if(delim&&/^(?:who|that|which|whose)$/iu.test(delim[0].trim()))uncertain=true;
      if(stop&&/^(?:who|that|which|whose)$/iu.test(stop[0].trim()))uncertain=true;
      const predicative=/^(?:is|are)\s+(?:not\s+)?(?:mandatory|compulsory|optional|prohibited|forbidden|permitted|allowed|recommended|encouraged|discouraged)$/iu.test(m[0]);
      const action=predicative?span(begin,finish):span(after,finish);
      for(const q of text.slice(after,finish).matchAll(TAIL)){
        const priorTime=text.slice(after,after+q.index).match(/\b(?:\d+|[\p{L}]+)\s+(?:working |business |calendar )?(?:seconds?|minutes?|hours?|days?|weeks?|months?|years?)\s+$/iu);
        qualifiers.push(span(after+q.index-(priorTime?.[0].length||0),finish));
        break;
      }
      if(qualifiers.length===0&&action){
        const modifier=/\b(?:in|on|to the extent|at|from|with|for|by)\s+/iu.exec(text.slice(after,finish));
        if(modifier)qualifiers.push(span(after+modifier.index,finish));
      }
      const [label,reason]=direction(subject?.text||'',m[0],action?.text||'',context.text,uncertain);
      const passive=!predicative&&!!action&&PASSIVE.test(action.text);
      const by=passive?BY.exec(text.slice(after,finish)):null;
      let agent=null;
      if(by){
        const at=after+by.index+by[0].length-by[1].length;
        const part=by[1].split(/\s+(?:if|unless|before|after|within|when|during|at|on|until|except|no later|by)\s+/iu)[0];
        agent=span(at,at+part.length);
      }
      const row={label,reason,subject,passive,agent,cue:span(pos,after),action,qualifiers:qualifiers.filter(Boolean),
        inherited:!!inherited,context};
      rows.push(row);
      previous=row;
      if(rows.length>5000)throw Error('Too many statements. Select a shorter excerpt.');
    }
  }
  return {schema:'laif.open-reading.v1',characters:point(text.length),examined,skipped,rows};
}
