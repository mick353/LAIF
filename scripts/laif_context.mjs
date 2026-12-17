// CPU-only companion to laif_train_context.py. Every prediction is local to the supplied text.
import model from './laif_context_weights.mjs';

const table=Int8Array.from(atob(model.data),c=>c.charCodeAt(0));
if(table.length!==model.width*model.size)throw Error('Incomplete syntax table.');
const layers=model.layers.map(({weight,bias})=>{
  const window=weight[0][0].length;
  const kernel=Float32Array.from(weight.flatMap(block=>
    Array.from({length:window},(_,i)=>block.map(channel=>channel[i])).flat()));
  return {kernel,bias,window};
});

function bucket(s){
  let n=2166136261;
  for(const c of s)n=Math.imul(n^c.codePointAt(0),16777619)>>>0;
  return n%model.size;
}

function embedding(words){
  const values=new Float32Array(words.length*model.width);
  words.forEach((word,i)=>{
    const w=word.toLowerCase(), shape=/^\p{Lu}/u.test(word)?'A':/^\p{Ll}/u.test(word)?'a':'0';
    const chars=Array.from(w);
    for(const key of ['w'+w,'p'+chars.slice(0,2).join(''),'t'+chars.slice(-2).join(''),
      's'+chars.slice(-3).join(''),'x'+shape+Math.min(chars.length,7),'i'+Math.min(i,4)]){
      const at=bucket(key)*model.width;
      for(let j=0;j<model.width;j++)values[i*model.width+j]+=table[at+j]*model.scale;
    }
  });
  return values;
}

export function tag(words){
  if(!words.length)return [];
  let input=embedding(words);
  for(const {bias,kernel,window} of layers){
    const width=input.length/words.length;
    const out=new Float32Array(words.length*bias.length);
    for(let i=0;i<words.length;i++){
      const offset=(i-(window>>1))*width;
      const lo=Math.max(0,offset),hi=Math.min(input.length,offset+window*width);
      for(let j=0;j<bias.length;j++){
        let sum=bias[j];
        const k=j*width*window-offset;
        for(let p=lo;p<hi;p++)sum+=input[p]*kernel[k+p];
        out[i*bias.length+j]=bias.length===model.labels.length?sum:Math.tanh(sum);
      }
    }
    input=out;
  }
  const n=model.labels.length;
  return words.map((word,i)=>{
    const scores=input.subarray(i*n,(i+1)*n);
    const best=Math.max(...scores);
    const total=scores.reduce((sum,x)=>sum+Math.exp(x-best),0);
    return {word,role:model.labels[scores.indexOf(best)],command:Math.exp(scores[6]-best)/total};
  });
}

export function syntax(text){
  const words=[];
  for(const m of text.matchAll(/[\p{L}\p{M}]+|[0-9]+|[^\s]/gu)){
    words.push(m[0]);
    if(words.length>=16)break;
  }
  return tag(words);
}

export const commandThreshold=model.cut;
