import model from './laif_instruction_weights.mjs';

const table = Int8Array.from(atob(model.data), c=>c.charCodeAt(0));
if(table.length!==model.width*model.size)throw Error('Instruction detector weights are incomplete.');

function* features(text){
  const words=(text.toLowerCase().match(/[a-z]+|[0-9]+|[?!,:.]/g)||[]).slice(0,12);
  yield 'bias';
  for(const [i,w] of words.entries()){
    yield Math.min(i,4)+'='+w;
    yield Math.min(i,3)+':'+w.slice(-2);
    yield Math.min(i,3)+';'+w.slice(-3);
    if(i<3)yield i+'/'+w.slice(0,2);
    if(i)yield words[i-1]+'_'+w;
  }
  yield 'n'+Math.min(words.length,6);
}

export function imperative(text){
  const hidden=new Float64Array(model.width);
  for(const f of features(text)){
    let k=2166136261;
    for(const c of f)k=Math.imul(k^c.charCodeAt(0),16777619)>>>0;
    const offset=(k%model.size)*model.width;
    for(let i=0;i<model.width;i++)hidden[i]+=table[offset+i];
  }
  const margin=hidden.reduce((s,x,i)=>s+Math.tanh(x*model.scale)*model.head[i],model.bias);
  // Keep a separate review band just below the selected threshold.
  return margin>=model.cut?'instruction':margin>=model.cut-2?'review':null;
}
