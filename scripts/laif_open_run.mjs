// node scripts/laif_open_run.mjs NEW_OUTPUT_DIR INPUT.txt [...]
import {readDocument} from './laif_open_reading.mjs';
import {readFileSync,writeFileSync,mkdirSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {basename,join} from 'node:path';
const hash=s=>createHash('sha256').update(s).digest('hex');
const [, ,out,...files]=process.argv;
if(!out||!files.length)throw Error('Supply an unused output directory and UTF-8 text files.');
const method=hash(['laif_open_reading','laif_instruction','laif_instruction_weights','laif_context','laif_context_weights']
  .map(name=>hash(readFileSync(new URL('./'+name+'.mjs',import.meta.url),'utf8').replaceAll('\r\n','\n'))).join(':'));
mkdirSync(out);
for(const file of files){
  const bytes=readFileSync(file);
  const text=new TextDecoder('utf-8',{fatal:true,ignoreBOM:true}).decode(bytes);
  const data={sha256:hash(bytes),method,...readDocument(text)};
  writeFileSync(join(out,basename(file)+'.json'),JSON.stringify(data,null,2),{flag:'wx'});
  console.log(basename(file),data.sha256,data.rows.length,data.skipped.length);
}
