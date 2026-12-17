import assert from 'node:assert/strict';
import {readDocument} from './laif_open_reading.mjs';
const read=text=>{
 const points=Array.from(text),out=readDocument(text);
 assert.equal(out.characters,points.length);
 for(const r of out.rows){
  for(const s of [r.context,r.subject,r.agent,r.attribution,r.following,r.lead,r.cue,r.action,...r.qualifiers].filter(Boolean)){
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
// The older detector alone was unsure. The new tagger recognises the command.
assert.equal(read('Keep your receipt.')[0].label,'instruction');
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
const [order]=read('The procedures require all entrants to remove their shoes before entry.');
assert.equal(order.subject.text,'all entrants');
assert.equal(order.attribution.text,'The procedures');
assert.equal(order.label,'duty');
assert.equal(order.action.text,'remove their shoes before entry.');
assert.equal(read('The rules do not require anyone to notify the panel.')[0].label,'review');
const [restriction]=read('The code prohibits clients from advertising without approval.');
assert.equal(restriction.label,'prohibition');
assert.equal(restriction.subject.text,'clients');
assert.equal(restriction.attribution.text,'The code');
assert.equal(read('It is illegal for a passenger to open the hatch.')[0].subject.text,'a passenger');
const [later]=read('🐙 A request must be signed by an officer. This requirement does not apply on holidays.');
assert.equal(later.agent.text,'an officer');
assert.equal(later.following.text,'This requirement does not apply on holidays.');
assert.equal(later.context.text.endsWith('holidays.'),true);
assert.equal(read('The keys must be returned by Friday.')[0].agent,null);
assert.equal(read('The contents must be tested by the end of the month.')[0].agent,null);
assert.equal(read('A customer must call. If it rains, the guide may cancel.')[0].following,undefined);
assert.equal(read('You must read the instructions.\n\nThis rule applies in spring.')[0].following,undefined);
assert.equal(read('The poet, unless away, must answer.')[0].subject.text,'The poet');
assert.equal(read('The device may overheat.')[0].label,'review');
assert.equal(read('A visitor may only enter if invited.')[0].label,'permission');
assert.equal(read('You must retain the last object which can be rebuilt.')[0].label,'duty');
assert.equal(read('Turn off the lights.')[0].label,'instruction');
assert.equal(read('Due to pressure, the liquid changes state.').length,0);
const [verify,noCopy]=read('Check the seal and do not copy the key unless authorised.');
assert.equal(verify.action.text,'Check the seal');
assert.equal(noCopy.label,'prohibition');
assert.equal(noCopy.qualifiers[0].text,'unless authorised.');
const [bounded]=read('The rule prohibits visitors from entering after 7 p.m. This rule does not apply to staff.');
assert.equal(bounded.following.text,'This rule does not apply to staff.');
assert.ok(!bounded.action.text.includes('This rule'));
assert.equal(read('The hub may only overheat when blocked.')[0].label,'review');
assert.equal(read('The seal must be checked by a runner and signed by a judge.')[0].agent,null);
const [admit]=read('The notice permits any holder to board after noon.');
assert.equal(admit.subject.text,'any holder');
assert.equal(admit.attribution.text,'The notice');
assert.equal(admit.label,'permission');
const nested=read('3.1 If it rains:\n\n3.1.1 Guides shall close the path.\n\n3.1.2 Guests must wait.\n\n3.2 Tickets must show a date.');
assert.equal(nested[1].lead.text,'3.1 If it rains:');
assert.equal(nested[2].lead,undefined);
assert.equal(read('The engine may fail at altitude.')[0].label,'review');
for(const op of ["don't have to","doesn’t need to","needn't","do not have to"]){
  assert.equal(read('They '+op+' return.')[0].label,'exemption');
}
assert.equal(read('You must avoid disclosure.')[0].label,'prohibition');
assert.equal(read('You mustn’t post the code.')[0].label,'prohibition');
assert.equal(read('You should avoid unnecessary contact.')[0].label,'recommendation');
assert.equal(read('The results showed that it must be drifting.')[0].label,'review');
// Weak lexical support after an introductory clause warrants inspection only.
const [weak]=read('Under the menu, navigate to options.');
assert.equal(weak.label,'review');
assert.equal(weak.qualifiers[0].text,'Under the menu,');
assert.equal(weak.action.text,'navigate to options.');
assert.equal(read('Before departure, Turn off the lights.')[0].label,'instruction');
assert.equal(read('Enter the label')[0].label,'review');
for(const [one,two] of [['(i)','(ii)'],['(1)','(2)'],['•','•'],['a)','b)'],['1.','2.']]){
 for(const sep of [' ','\n','\r\n\r\n']){
  for(const [cue,label] of [['must not','prohibition'],['shall','duty'],['should','recommendation']]){
   const body='Unless recalled, members '+cue+' do any of the following:'+sep+one+' Change a setting.'+sep+two+' Remove an attachment.';
   const rows=read(body+'\n\nA visitor must register.');
   assert.equal(rows.length,2,body);
   assert.equal(rows[0].label,label);
   assert.equal(rows[0].context.text,body);
   assert.ok(rows[0].action.text.endsWith('Remove an attachment.'));
   assert.equal(rows[1].subject.text,'A visitor');
  }
 }
}
const nestedList=read('Site rules\n\nExcept on request, users must not attempt these actions: (a) Replace any:\n\nCable,\n\nSocket, or\n\nLight.\n\n(b) Move the desk. (c) Open the door. A clerk must sign.');
assert.deepEqual(nestedList.map(r=>r.label),['prohibition','duty']);
assert.ok(nestedList[0].action.text.endsWith('Open the door.'));
assert.equal(read('Never lose your ticket.')[0].label,'prohibition');
assert.equal(read('Never before have we seen this.')[0].label,'review');
console.log('PASS open reading, arbitrary subjects, mixed directions, source positions, scope and abstention');
