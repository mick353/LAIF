import assert from 'node:assert/strict';
import {readDocument} from './laif_open_reading.mjs';
const read=text=>{
 const points=Array.from(text),out=readDocument(text);
 assert.equal(out.characters,points.length);
 for(const r of out.rows){
  for(const s of [r.context,r.subject,r.agent,r.cue,r.action,...r.qualifiers].filter(Boolean)){
   assert.equal(points.slice(s.start,s.end).join(''),s.text);
   assert.ok(r.context.start<=s.start&&r.context.end>=s.end);
  }
 }
 return out.rows;
};
for(const subject of ['The curator','A caver','A qxntal','🎋 La forêt','Māia','Λάμδα','G7-12']){
 for(const verb of ['rewind','zorp','sort','archive']){
  const [first,second]=read('If needed, '+subject+' shall '+verb+' the object but must not touch it unless released.');
  assert.equal(first.label,'duty');
  assert.equal(first.subject.text,subject);
  assert.equal(first.qualifiers[0].text,'If needed');
  assert.equal(second.subject.text,subject);
  assert.equal(second.inherited,true);
  assert.equal(second.label,'review');
  assert.equal(second.qualifiers[0].text,'unless released.');
  const [a,b]=read(subject+' must '+verb+' it and the other party must not move it.');
  assert.equal(b.label,'prohibition');
  assert.equal(b.subject.text,'the other party');
  assert.equal(a.action.text,verb+' it');
 }
}
const list=read('🐙\r\n\r\nWhen ready, the clerk must:\r\n(a) send it;\r\n(b) mark it; and\r\n(c) lock it.\r\n\r\nThe judge should verify this.');
assert.equal(list.length,2);
assert.ok(list[0].action.text.includes('(c) lock it.'));
assert.equal(list[1].label,'recommendation');
const [passive]=read('The rolls must be inspected by the baker before noon.');
assert.equal(passive.agent.text,'the baker');
assert.ok(passive.passive);
assert.equal(read('The rolls must be inspected by 6 pm.')[0].agent,null);
assert.equal(read('Parts must be kept dry.')[0].agent,null);
assert.equal(read('A director is not required to attend.')[0].label,'exemption');
assert.equal(read('No supplier may charge a fee.')[0].label,'prohibition');
assert.equal(read('Readers are free to leave.').length,0);
assert.equal(read('Readers are permitted to leave.')[0].label,'permission');
assert.equal(read('It must be a mirage.')[0].label,'review');
assert.equal(read('The window may crack.')[0].label,'review');
assert.equal(read('The wall can move.')[0].label,'review');
assert.equal(read('The article claimed that users must pay.')[0].label,'review');
assert.equal(read('“You must leave.”')[0].label,'review');
assert.equal(read('As of May 2026 the change was complete.').length,0);
assert.equal(read('Violets are blue.').length,0);
assert.equal(readDocument('x'.repeat(12001)).skipped.length,1);
assert.throws(()=>readDocument(' '));
const sequence='Unless interrupted, the crew shall:\n\nremove the ballast\n\ninspect every seal\n\nretain the old bolts.';
assert.equal(read(sequence)[0].context.text,sequence);
assert.equal(read('Check the seal before leaving.')[0].label,'instruction');
assert.equal(read('Keep your receipt.')[0].label,'review');
assert.equal(read('You may observe a change when it cools.')[0].label,'review');
assert.equal(read('Samples are stable and must be cold.')[0].label,'review');
assert.equal(read('The room was empty.').length,0);
assert.equal(read('The panel is allowed to proceed.')[0].label,'permission');
assert.equal(read('The patient must not only rest but also eat.')[0].label,'review');
assert.equal(read('Boards are not permitted in the cabin.')[0].label,'prohibition');
assert.equal(read('Boards are not prohibited.')[0].label,'review');
assert.equal(read('An order prohibits changes except on Tuesday.')[0].label,'prohibition');
assert.equal(read('You must apply three weeks before departure.')[0].qualifiers[0].text,'three weeks before departure.');
assert.equal(read('This device allows fast operation.')[0].label,'review');
console.log('PASS open reading, arbitrary subjects, mixed directions, source positions, scope and abstention');
