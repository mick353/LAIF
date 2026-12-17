// Experimental English wording analysis. No document metadata, domain prompts or rubric inputs.
// All public spans are half-open Unicode code point offsets into the *unaltered* source.
import {syntax,commandThreshold} from './laif_context.mjs';
import {imperative} from './laif_instruction.mjs';
const OP = /\b(?:(?:is|are)\s+(?:also\s+)?(?:responsible\s+for|under\s+(?:an?\s+)?(?:obligation|duty)\s+to|bound\s+to|entitled\s+to|restricted\s+to|limited\s+to|banned\s+from|not\s+to)|(?:have|has)\s+(?:an?|the)\s+(?:duty|obligation)\s+to|(?:it\s+is\s+(?:also\s+)?(?:an?\s+)?(?:offen[cs]e|unlawful|illegal|forbidden|prohibited|mandatory|required|compulsory|necessary|permissible|permitted|recommended)\s+(?:for\b.{1,95}?\s+)?to)|(?:is|are)\s+(?:not\s+)?(?:welcome|invited|required|obliged|expected|permitted|allowed|encouraged|authori[sz]ed|entitled|forbidden)\s+to|(?:is|are)\s+(?:strictly\s+)?(?:prohibited|forbidden|barred|prevented)\s+from|(?:have|has)\s+(?:the|a)\s+right\s+to|(?:do(?:es)?\s+not|do(?:es)?n['’]t)\s+(?:have|need)\s+to|needn['’]t|(?:must|shall|should)\s+(?:avoid|refrain\s+from)|(?:mustn|shouldn|shan|can|mayn)['’]t|(?:must|shall|should|may|can|need)\s+(?:not|never)|(?:must|shall)\s+(?:under\s+no\s+circumstances|in\s+no\s+case)|(?:must|shall|should|may|cannot|can|ought\s+to|(?:has|have|needs?)\s+to)|(?:is|are)\s+(?:not\s+)?(?:mandatory|compulsory|optional|prohibited|forbidden|permitted|allowed|recommended|encouraged|discouraged)|(?:prohibit|forbid|require|permit|allow)s|(?:prohibit|forbid|require)(?=\s+(?:[a-z-]+\s+){1,5}(?:to|from)\s)|(?:it\s+is\s+)?recommended\s+that)\b/giu;
const CONDITIONAL = /^(?:at|in|for|with|unless|if|when(?:ever)?|where(?:ver)?|except|subject to|without|until|upon|before|after|on receipt|provided|notwithstanding|in the event|in cases? (?:of|where)|only (?:if|when)|as (?:soon|long) as|during|following|within|once|under|despite)\b/iu;
const TAIL = /\b(?:prior to|excluding|other than|even if|in case|as long as|between|from the|at least|at most|up to|no more than|no less than|at the latest|in order to|in accordance with|using|on condition|despite|whenever|insofar as|to ensure|in the absence of|at all times|below|above|only\b|unless|if|except(?:ing)?|subject to|provided (?:that|however)|where(?:ver)?|when(?:ever)?|until|as (?:long|soon) as|only (?:after|with|upon|on|for|in)|before|after|within|without|in the event|notwithstanding|during|upon|no later than|otherwise)\b/giu;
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
  let list=false,governed=false;
  const introduction=/\b(?:must|shall|should|may|need not|do not|never|(?:not )?(?:permitted|allowed|required|forbidden|prohibited)|prohibits?|requires?|forbids?)\b/iu;
  const separators=/(?:[.!?](?:[”"’)]{0,2})(?=\s|$)|(?:\r?\n[ \t]*){2,}|\r?\n(?=[ \t]*(?:[•▪‣*–-]|\([a-z0-9]{1,5}\)|[a-z0-9]{1,4}[.)])\s))/giu;
  for(const m of text.matchAll(separators)){
    const end=m.index+m[0].length;
    const clockBoundary=/\b[ap]\.m\.$/iu.test(text.slice(Math.max(start,end-6),end))&&/^\s+[A-Z]/u.test(text.slice(end,end+15));
    if(!clockBoundary&&m[0]==='.'&&/(?:\b(?:a|p)\.m|\b[A-Za-z]|\b(?:Mr|Dr|Mrs|Ms|Prof|St|Art|Sec|No|etc|vs|Fig|para)|(?:^|\s)\d{1,3})\.$/iu.test(text.slice(Math.max(0,end-12),end)))continue;
    const gap=/^\s/u.test(m[0]);
    const front=text.slice(Math.max(start,m.index-130),m.index).trimEnd();
    // A colon can govern a whole list even when its items are complete sentences.
    // Keep numbered siblings and unfinished sublists with the governing clause.
    // Stop before a new unnumbered sentence or a non-list paragraph.
    const ahead=text.slice(end,end+120).trimStart();
    if(!governed&&end-start<=MAX_BLOCK){
      const prefix=text.slice(start,Math.min(end,start+1500));
      const colon=prefix.search(/:\s*(?=\([a-z0-9]{1,5}\)\s|[a-z0-9]{1,4}[.)]\s|[•▪‣*–-]\s)/iu);
      governed=colon>=0&&introduction.test(prefix.slice(0,colon))||
        gap&&front.endsWith(':')&&LIST.test(ahead)&&introduction.test(prefix);
    }
    if(governed&&ahead&&(LIST.test(ahead)||gap&&/(?:[:,;–—-]|[,;]\s*(?:or|and))$/iu.test(front)))continue;
    if(gap&&/\b(?:must|shall|may|should|ought to|have to|required to)(?:\s+(?:be|not|also|include|provide|contain|do|the|following)){0,5}\s*[:—–-]$/iu.test(front))list=true;
    if(gap&&list){
      if(ahead&&end-start<MAX_BLOCK&&(!/^\p{Lu}/u.test(ahead)||LIST.test(ahead))
          &&!/^.{0,50}\b(?:must|shall|should|may)\b/iu.test(ahead.split(/\r?\n/)[0]))continue;
    }
    if(gap&&/(?:[;—–-]|[;,]\s*(?:or|and))\s*$/iu.test(text.slice(Math.max(start,m.index-24),m.index)))continue;
    if(/^\s/u.test(m[0])&&LIST.test(text.slice(end,end+15).trimStart())&&
       /[:—–-]\s*(?:\r?\n|\s+[•▪‣])/u.test(text.slice(Math.max(start,m.index-MAX_BLOCK),m.index)))continue;
    if(/^\s/u.test(m[0])&&LIST.test(text.slice(end,end+15).trimStart())&&
       /(?:must|shall|may|should|following|to)\s*$/iu.test(text.slice(Math.max(start,m.index-24),m.index)))continue;
    if((!gap||/[.!?]$/u.test(front))&&/^\s*(?:except\b(?!ion)|unless\b|provided that\b)/iu.test(text.slice(end,end+85))&&end-start<MAX_BLOCK)continue;
    list=false;governed=false;
    if(end>start)yield [start,end];
    start=end;
  }
  if(start<text.length)yield [start,text.length];
}

function direction(subject, marker, action, snippet, ambiguous){
  const op=norm(marker).replace(/[’]/g,"'").replace(/^don't\b/,'do not')
    .replace(/^doesn't\b/,'does not').replace(/^needn't$/,'need not').replace(/^mustn't$/,'must not')
    .replace(/^shouldn't$/,'should not').replace(/^shan't$/,'shall not')
    .replace(/^can't$/,'cannot').replace(/^mayn't$/,'may not');
  const neg=NEG_SUBJECT.test(subject);
  const hold=reason=>['review',reason];
  if(/\b(?:and|or|but)\s*$/iu.test(subject))
    return hold('Check the missing subject or a description of necessity.');
  if(/^(?:how|what|why|whether|whose|which|who|where|when)\b/iu.test(subject)||/\b(?:who|that|which)\s*$/iu.test(subject))
    return hold('This may be a heading, question or dependent clause.');
  if(ambiguous||reported.test(snippet)||/[“”"]|\?\s*$/u.test(snippet)||/^\s*(?:if|unless|whether|should|can|may|must)\b[^,]*$/iu.test(subject))
    return hold('Check reported wording, attribution or clause boundaries.');
  if(/^(?:it|there|this|that)$/iu.test(subject)&&/^(?:be|have|seem|appear|mean|follow)\b/iu.test(action))
    return hold('Check whether this describes a fact, an inference or a duty.');
  if(/^(?:may|shall|must)$/iu.test(op)&&/^(?:also\s+)?(?:not|never)\b/iu.test(action))
    return hold('Check the negative wording across the clause.');
  if(/^(?:is|are) not (?:prohibited|forbidden|optional|discouraged|recommended|encouraged|mandatory|compulsory)$/u.test(op)||/\b(?:does not|do not|did not|never|not|cannot|to|nor)\s*$/iu.test(subject))
    return hold('Resolve the scope of the negation or embedded clause.');
  if(/^(?:requires?|allows|permits|prohibits?|forbids?)$/u.test(op)&&
      (/\b(?:that|which|who|what|if|because|as)\s*$/iu.test(subject)||!action||/^(?:it|this|that)$/iu.test(subject)))
    return hold('Check who is affected and whether this describes a capability.');
  if(/^permits$/u.test(op)&&/\bto\s+\p{L}/iu.test(snippet)&&!/\b(?:not|without|cannot|never)\b/iu.test(subject))
    return ['permission','Possible express permission. Check the authorising source.'];
  if(/^(?:allows|permits)$/u.test(op))return hold('Check whether this is permission or a technical capability.');
  if(/^it is /.test(op)&&/\bto$/u.test(op)){
    if(/\b(?:offen[cs]e|unlawful|illegal|forbidden|prohibited)\b/.test(op))return ['prohibition','Restriction stated impersonally. Check the affected party.'];
    if(/\b(?:permissible|permitted)\b/.test(op))return ['permission','Express grant. Check the affected party.'];
    if(/\b(?:recommended)\b/.test(op))return ['recommendation','Advisory wording.'];
    if(/\bnecessary\b/.test(op))return hold('Necessity can be descriptive.');
    return ['duty','Impersonal requirement wording.'];
  }
  if(!subject && !/recommended that/.test(op))return hold('No clear subject in this clause.');
  if(!action && !/ (?:mandatory|compulsory|optional|prohibited|forbidden|permitted|recommended|encouraged|discouraged)$/.test(op))
    return hold('The governing wording needs more context.');
  if(/^(?:may not|can not|cannot|can|may never|need never)$/.test(op)&&!neg)
    return hold('Possibility, capability and permission can differ.');
  if(/\b(?:show(?:s|ed)?|found|indicat(?:e|es|ed)|impl(?:y|ies|ied)|evidence|conclud(?:e|es|ed)|follows)\b.{0,80}\bthat\b/iu.test(subject)||
     (/^(?:must|should)$/u.test(op)&&/^be\s+\p{L}+ing\b/iu.test(action)))return hold('This may describe an inference or prediction.');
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
    return ['recommendation',/not|never|avoid|refrain|discouraged/.test(op)?'Advice against this action.':'Advisory wording.'];
  if(/avoid|refrain from|banned|forbids?|prohibits?|forbidden|prohibited|barred|prevented|never|no circumstances|no case|\bnot\b/.test(op))
    return ['prohibition','Restrictive wording. Check exceptions.'];
  if(/welcome|invited|permitted|allowed|authori[sz]ed|entitled|right to/.test(op))return ['permission','Express permission or entitlement wording.'];
  if(op==='may'){
    if((/^only\b/iu.test(subject)||/\b(?:only if|only with|only after|provided that|subject to)\b/iu.test(action)||
        (/^only\b/iu.test(action)&&/\b(?:if|with|between|for|after|before|under|unless)\b/iu.test(action)))&&
       !/^(?:it|there|this|that|which|what)\b/iu.test(subject)&&
       !/^(?:only\s+)?(?:have|be|appear|seem|become|occur|exist)\b/iu.test(action))
      return ['permission','Possible conditional grant. Confirm whether this allows an action or describes a possibility.'];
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
  let priorUnit=null;
  let introduction=null;
  const section=/^\s*(\d+(?:\.\d+)+)\.?(?=\s)/u;
  // Only explicit backward references join adjacent units. Never infer that a new
  // conditional paragraph belongs to the last party just because it follows it.
  const reference=/^(?:(?:however|but|nevertheless)\s*,?\s+)?(?:it(?=\s+(?:does not apply|applies only))|this|that|these|those|the (?:above|preceding|foregoing))\s+(?:(?:duty|duties|obligation|requirement|rule|prohibition|restriction|condition|limit|permission|exception|provision|procedure|time limit|deadline|instruction|right|section|paragraph)s?\s+)?(?:(?:does|do|shall|will|must|may|can)\s+(?:not\s+)?(?:apply|extend|cover|include|exclude|be waived|be extended|be required)|applies?\b|apply\b|includes?\b|excludes?\b|is (?:only|subject to|waived|not required|not necessary)|are (?:only|subject to|waived|not required|not necessary))/iu;
  const exception=/^(?:an? exception (?:to this )?(?:is|applies)|by way of exception|the (?:only )?exceptions? (?:are|is)|in that case|in such cases|if so,|otherwise,|unless\b|except (?:that|where|when|for)\b)/iu;
  let examined=0;
  for(const [base,end] of units(text)){
    if(!text.slice(base,end).trim())continue;
    examined++;
    const anchor=priorUnit;
    priorUnit=null;
    if(end-base>MAX_BLOCK){introduction=null;skipped.push([point(base),point(end)]);continue;}
    const body=text.slice(base,end);
    const number=section.exec(body);
    const child=introduction&&number&&number[1].startsWith(introduction.number+'.')&&end-introduction.base<=MAX_BLOCK;
    if(!child)introduction=null;
    if(number&&body.trimEnd().endsWith(':')&&CONDITIONAL.test(body.slice(number[0].length).trim())){
      introduction={number:number[1],base,span:span(base,end)};
    }
    const lead=child?introduction:null;
    const adjacent=anchor&&base===anchor.end&&end-anchor.base<=MAX_BLOCK&&
      !/(?:\r?\n[ \t]*){2,}/u.test(text.slice(anchor.end-1,base+body.length-body.trimStart().length));
    const linked=adjacent&&anchor.first<rows.length&&(reference.test(body.trim())||exception.test(body.trim()));
    if(linked){
      const condition=span(base,end);
      for(let j=anchor.first;j<rows.length;j++){
        const previous=rows[j];
        previous.context=span(anchor.lead?.base??anchor.base,end);
        previous.following=condition;
        previous.qualifiers.push(condition);
        previous.linkUncertain=rows.length-anchor.first>1||!reference.test(body.trim());
      }
      // A waiver of the preceding duty should not become a second invented actor.
      if(reference.test(body.trim())&&!/\b(?:and|but|;)\s+[^.;]*\b(?:must|shall|may|should)\b/iu.test(body))continue;
    }
    priorUnit={base,end,lead,first:rows.length};
    const candidates=[...body.matchAll(OP)];
    if(candidates.length>32){skipped.push([point(base),point(end)]);continue;}
    const matches=candidates.filter((m,i)=>{
      // Keep parenthetical conditions inside the main evidence. Never promote their modal to the main actor.
      const before=body.slice(0,m.index);
      return !i||before.lastIndexOf('(')<=before.lastIndexOf(')');
    }).filter(m=>!(/^can$/iu.test(m[0])&&/\b(?:a|an|the|each|every)\s*$/iu.test(body.slice(0,m.index))))
      .filter((m,i,arr)=>{
        // Embedded 'can' under a relative clause qualifies an action, e.g.
        // 'return the first item that can be repaired'. Preserve it verbatim.
        if(i===0||!/^can$/iu.test(m[0]))return true;
        const preceding=body.slice(arr[i-1].index+arr[i-1][0].length,m.index);
        return !/\b(?:which|that|who|whom)(?:\s+(?:it|they|he|she|you|we))?\s*$/iu.test(preceding);
      })
      .filter(m=>!(/^may$/iu.test(m[0])&&
      /^(?:\s+\d{1,4}\b|\s*,\s*\d{4})/u.test(body.slice(m.index+m[0].length))));
    if(!matches.length){
      const context=span(lead?.base??base,end);
      const leading=body.match(/^\s*(?:(?:\d+(?:\.\d+)+\.?|\([a-z0-9]{1,5}\)|[a-z0-9]{1,4}[.)]|[•▪‣*–-])\s+)*(?:(?:if|for|when|unless|before|after|in|using|on|with|at|once|from|to|above|below|under|over|without|during|upon)\b[^,\n]{1,130},\s*)?/iu)[0];
      const rest=body.slice(leading.length);
      const word=rest.match(/^[a-z]+/iu)?.[0];
      if(!word||/^(?:a|an|the|it|this|that|they|we|he|she|you|i|our|my|your|its|their|his|her|these|those|there)\s/iu.test(rest)||rest.trim().split(/\s+/u).length<2||/\?/.test(rest)||reported.test(rest))continue;
      const tags=syntax(rest);
      const direct=/^(?:please|do not|don['’]t|never)\s/iu.test(rest);
      const first=tags[0];
      if(!first)continue;
      // A cue from either network can suggest an instruction. Require syntactic
      // support for the fallback so descriptions and titles do not become orders.
      const lexical=imperative(rest);
      const command=first.command>=commandThreshold;
      const sentence=/[.!]\s*$/u.test(rest);
      const nominal=['subject','patient','modifier','preposition','auxiliary'].includes(first.role);
      const fallback=sentence&&!nominal&&lexical==='instruction'&&
        !tags.slice(1,4).some(t=>['subject','patient','auxiliary'].includes(t.role));
      const quoted=/[“”"]/.test(rest)&&!/\p{L}+\s+["“][\p{L}\p{N} -]{1,48}["”]/u.test(rest);
      const suggested=direct||command||fallback;
      const heading=!sentence&&!direct&&(rest.trim().split(/\s+/u).length<=3||/\d{4,}\s*$/u.test(rest));
      const candidate=suggested&&!heading&&!quoted?'instruction':
        suggested||(leading.includes(',')&&lexical)||first.command>=.10||(['base','verb'].includes(first.role)&&lexical)?'review':null;
      if(!candidate)continue;
      const at=base+leading.length;
      // A negative imperative is never an affirmative recommendation. Inverted
      // descriptive clauses ("Never before have ...") remain for review.
      const never=/^(?:please\s+)?never\s+/iu.test(rest);
      const inverted=never&&/^(?:please\s+)?never\s+(?:again\s+|before\s+|in\b.*?\s+)?(?:has|have|had|can|could|should|would|will|did|does|is|was|were|are)\s+(?:a|an|the|i|you|we|they|she|he|it|anyone|there)\b/iu.test(rest);
      const negative=!quoted&&!inverted&&/^(?:please\s+)?(?:do not|don['’]t|never)\s/iu.test(rest);
      const opposite=!negative&&!quoted&&/\s+(?:and|but)\s+(do not)\s+/iu.exec(rest);
      const actionEnd=opposite?at+opposite.index:end;
      const qualifier=text.slice(at,actionEnd).match(/\b(?:if|when|unless|except|only|before|after|within|until|using|prior to|to|once|as soon as|in|from|at|on|with|without|for|by|about|every|each)\b/iu);
      const qualifiers=[lead?.span,leading.includes(',')?span(base,at):null,qualifier?span(at+qualifier.index,actionEnd):null].filter(Boolean);
      rows.push({label:inverted?'review':negative?'prohibition':candidate,lead:lead?.span,reason:inverted||candidate==='review'?'Possible command. Check the sentence in context.':negative?'Direct negative instruction. Check its authority.':'Possible instruction. Strength and recipient need verification.',
        subject:null,agent:null,passive:false,cue:span(at,at+word.length),action:span(at,actionEnd),qualifiers,inherited:false,context});
      if(opposite){
        const cueStart=actionEnd+opposite[0].indexOf(opposite[1]);
        const second=actionEnd+opposite[0].length;
        const limits=text.slice(second,end).match(TAIL);
        const atLimit=limits?second+text.slice(second,end).indexOf(limits[0]):end;
        const scope=[lead?.span,leading.includes(',')?span(base,at):null,span(atLimit,end)].filter(Boolean);
        rows.push({label:'prohibition',reason:'Separate negative instruction. Check its scope.',
          subject:null,passive:false,agent:null,lead:lead?.span,cue:span(cueStart,cueStart+opposite[1].length),
          action:span(second,end),context,qualifiers:scope,inherited:false});
      }
      if(rows.length>5000)throw Error('Too many statements. Select a shorter excerpt.');
      continue;
    }
    const context=span(lead?.base??base,end);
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
      const finish=stop?after+stop.index:right;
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
      const marker=text.slice(begin,pos).match(/^\s*(?:(?:\d+(?:\.\d+)+\.?|\([a-z0-9]{1,5}\)|[a-z0-9]{1,4}[.)]|[•▪‣*–-])\s+)+/iu);
      if(marker)begin+=marker[0].length;
      const qualifiers=lead?[lead.span]:[];
      prefix=text.slice(begin,pos);
      if((lead&&prefix.includes(','))||(CONDITIONAL.test(prefix.trim())&&!/^(?:in|at|for)\b[^,]*$/iu.test(prefix.trim()))){
        const split=prefix.lastIndexOf(',');
        if(split>=0){qualifiers.push(span(begin,begin+split));begin+=split+1;}
        else uncertain=true;
      }
      if(/^(?:as a rule|generally|however|otherwise|therefore|in addition|in particular|for example),\s+/iu.test(text.slice(begin,pos).trim()))begin+=text.slice(begin,pos).indexOf(',')+1;
      let subject=span(begin,pos);
      // An interrupting qualification belongs in the evidence but is not part of the party name.
      const aside=/^([^,\n]+),\s*((?:unless|except|if|where|when|subject to|provided|after|before)\b[^,\n]+),\s*$/iu.exec(subject?.text||'');
      if(aside){
        const offset=begin+text.slice(begin,pos).indexOf(aside[1]);
        subject=span(offset,offset+aside[1].length);
        qualifiers.push(span(offset+aside[1].length+1,text.lastIndexOf(',',pos)));
      }
      const impersonal=/^it\s+is\b/iu.test(m[0])&&/\s+to$/iu.test(m[0]);
      let actionAt=after, attribution=null;
      if(impersonal){
        if(subject&&/\b(?:not|never)\b/iu.test(subject.text))uncertain=true;
        const forWhom=/\bfor\s+(.+?)\s+to$/iu.exec(m[0]);
        if(subject)qualifiers.push(subject);
        subject=null;
        if(forWhom){
          const first=pos+forWhom.index+forWhom[0].indexOf(forWhom[1],3);
          subject=span(first,first+forWhom[1].length);
        }
      }else if(/^(?:requires?|permits|forbids?|prohibits?)$/iu.test(m[0])){
        const object=/^\s*([^,;:.]{1,90}?)\s+(?:to|from)\s+/iu.exec(text.slice(after,finish));
        if(object&&!/\b(?:of|that|which|if|the following)\b/iu.test(object[1])&&
           (/^(?:requires?|permits)$/iu.test(m[0])?/\s+to\s+$/iu.test(object[0]):/\s+from\s+$/iu.test(object[0])&&/^\p{L}+ing\b/iu.test(text.slice(after+object[0].length,finish)))){
          if(/\b(?:and|or|not|never|cannot|nor|to)\s*$/iu.test(subject?.text||''))uncertain=true;
          const first=after+object[0].indexOf(object[1]);
          attribution=subject;
          subject=span(first,first+object[1].length);
          actionAt=after+object[0].length;
        }
      }
      const inherited=!impersonal&&!subject&&previous&&delim&&/^(and|but|or|yet)$/iu.test(delim[0].trim());
      if(inherited){
        subject=previous.subject;
        if(previous.qualifiers.length)uncertain=true;
      }
      if(subject&&(/^(?:who|which|that|whereas)\b/iu.test(subject.text)||subject.text.length>200))uncertain=true;
      if(delim&&/^(?:who|that|which|whose)$/iu.test(delim[0].trim()))uncertain=true;
      if(stop&&/^(?:who|that|which|whose)$/iu.test(stop[0].trim()))uncertain=true;
      const predicative=/^(?:is|are)\s+(?:not\s+)?(?:limited to|restricted to|mandatory|compulsory|optional|prohibited|forbidden|permitted|allowed|recommended|encouraged|discouraged)$/iu.test(m[0]);
      const action=predicative?span(begin,finish):span(actionAt,finish);
      for(const q of text.slice(actionAt,finish).matchAll(TAIL)){
        const priorTime=text.slice(actionAt,actionAt+q.index).match(/\b(?:\d+|[\p{L}]+)\s+(?:working |business |calendar )?(?:seconds?|minutes?|hours?|days?|weeks?|months?|years?)\s+$/iu);
        qualifiers.push(span(actionAt+q.index-(priorTime?.[0].length||0),finish));
        break;
      }
      // Keep distinct timing and exception cues even when there is already a leading trigger.
      const tail=text.slice(actionAt,finish);
      const timing=/\b(?:\d+(?:\.\d+)?|one|two|three|four|five|six|seven|eight|nine|ten|twelve|twenty|thirty|sixty|ninety)\s+(?:working |business |calendar )?(?:seconds?|minutes?|hours?|days?|weeks?|months?|years?)\b/iu.exec(tail);
      if(timing&&!qualifiers.some(q=>q&&q.start<=point(actionAt+timing.index)&&q.end>=point(finish-tail.match(/\s*$/u)[0].length)))
        qualifiers.push(span(actionAt+timing.index,finish));
      if(action){
        const modifier=/\b(?:every|each|in|on|to the extent|at|from|with|for|by|to)\s+/iu.exec(tail);
        if(modifier&&!qualifiers.some(q=>q&&q.start>=point(actionAt)&&q.start<=point(actionAt+modifier.index)))
          qualifiers.push(span(actionAt+modifier.index,finish));
      }
      if(/^permits$/iu.test(m[0])&&!attribution)uncertain=true;
      const [label,reason]=direction(subject?.text||'',m[0],action?.text||'',body.trim(),uncertain);
      const possiblePassive=!!action&&/^(?:also\s+)?(?:be|get)\s/iu.test(action.text);
      const passive=!predicative&&possiblePassive&&(PASSIVE.test(action.text)||
        syntax((subject?.text.split(/\s+/u).slice(-3).join(' ')||'')+' '+m[0]+' '+action.text)
          .some((t,j,seq)=>t.role==='participle'&&j>0&&/^(?:be|get)$/iu.test(seq[j-1].word)));
      const by=passive?BY.exec(tail):null;
      let agent=null;
      if(by){
        const at=actionAt+by.index+by[0].length-by[1].length;
        const part=by[1].split(/\s+(?:if|unless|before|after|within|when|during|at|on|until|except|no later|by|(?:and|or)\s+\w+(?:ed|en)\s+by)\s+/iu)[0];
        if(!/\bby\b/iu.test(by[1])&&!/^(?:(?:the )?(?:next|last|end|close|start|time|use|expiry|deadline|date|beginning|following)\b|noon\b|midnight\b|tomorrow\b|[a-z]+day\b|\w+ing\b)/iu.test(part))
          agent=span(at,at+part.length);
      }
      const row={label,reason,subject,passive,agent,attribution,lead:lead?.span,cue:span(pos,after),action,qualifiers:qualifiers.filter(Boolean),
        inherited:!!inherited,context};
      rows.push(row);
      previous=row;
      if(rows.length>5000)throw Error('Too many statements. Select a shorter excerpt.');
    }
  }
  return {schema:'laif.open-reading.v1',characters:point(text.length),examined,skipped,rows};
}
