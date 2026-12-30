const fs = require('node:fs');
const assert = require('node:assert/strict');
const source = fs.readFileSync('studio-editor.html','utf8');
const functions = source.slice(source.indexOf('function interp('),source.indexOf("$('candidateFile').onchange"));
const {candidateReview,interp} = Function('uid','GAP', functions+'; return {candidateReview,interp}')(()=>1,1);
const clip = {name:'game',size:42,w:100,h:100,duration:1};
const player = {number:'19',colour:'white'};
const result = {method:'white_blue_v1',coordinate:'box_center',video:'game',size:42,width:100,height:100,
  fps:10,frames:10,stride:1,number:'19',points:[0,1,4].map(frame=>({frame,x:.5,y:.6,track_id:7}))};
const {points,moments} = candidateReview(result,clip,player);
assert.equal(moments.length,2);
assert.ok(moments.every(m=>!m.approved));
assert.equal(interp(points,.21),null);
assert.equal(interp(points,.5),null);
assert.equal(interp(points,.42).x,.5);
assert.equal(interp([{t:0,x:0,y:0},{t:1,x:1,y:1}],.5).x,.5);
for(const edit of [{number:'9'},{video:'other'},{size:43},{points:result.points.slice().reverse()}])
  assert.throws(()=>candidateReview({...result,...edit},clip,player));
const digest = 'a'.repeat(64);
const jersey = {...result,method:'blue_white_19',coordinate:'digit_center',video:'renamed.mp4',sha256:digest};
assert.throws(()=>candidateReview(jersey,clip,player));
assert.throws(()=>candidateReview(jersey,clip,player,'b'.repeat(64)));
assert.ok(candidateReview(jersey,clip,player,digest).moments.every(m=>!m.approved));
const bound = {...result,source_key:digest};
assert.throws(()=>candidateReview(bound,clip,player,'b'.repeat(64)));
assert.equal(candidateReview(bound,clip,player,digest).points.length,3);
const grouping=source.slice(source.indexOf('function evidenceGroups('),source.indexOf('function showShiftReview('));
const evidenceGroups=Function(grouping+'; return evidenceGroups')();
const groups=evidenceGroups(moments,clip.id);
assert.equal(groups.length,1);
assert.ok(Math.abs(groups[0].seconds-.3)<1e-9);
assert.equal(groups[0].end,.5);
const {webcrypto,createHash}=require('node:crypto');
const sourceKey=Function('crypto',functions+';return sourceKey')(webcrypto);
const file = new Blob([new Uint8Array(4194305)]);
const hash = data=>createHash('sha256').update(data).digest();
const expected=hash(Buffer.concat([hash(Buffer.alloc(4194304)),hash(Buffer.alloc(1))])).toString('hex');
sourceKey(file).then(actual=>assert.equal(actual,expected)).catch(err=>{console.error(err);process.exitCode=1;});

// Adaptive samples describe observed frames only, even within one review interval.
const adaptive={...bound,method:'adaptive_white_v1',fps:30,frames:30,stride:5,
  video:'source.mp4',points:[0,5,15,25].map(frame=>({frame,x:.4,y:.6,track_id:2}))};
const review=candidateReview(adaptive,clip,player,digest);
assert.deepEqual(review.moments.map(m=>m.sampleFrames),[[0,5,15,25]]);
assert.equal(interp(review.points,.25),null);
assert.equal(interp(review.points,15.5/30).x,.4);
assert.equal(review.moments[0].approved,false);
assert.throws(()=>candidateReview({...adaptive,source_key:undefined},clip,player,digest));
assert.throws(()=>candidateReview({...adaptive,stride:1},clip,player,digest));
assert.throws(()=>candidateReview(adaptive,clip,player,'c'.repeat(64)));

const dark={...bound,method:'broadcast_maroon_v1',colour:'maroon',number:'9'};
const target={number:'9',colour:'maroon'};
assert.equal(candidateReview(dark,clip,target,digest).points.length,3);
for (const colour of ['white','white maroon','red',''])
  assert.throws(()=>candidateReview(dark,clip,{...target,colour},digest));
for (const number of ['12','19'])
  assert.equal(candidateReview({...dark,number},clip,{...target,number},digest).points.length,3);
for (const number of ['1','123','1a'])
  assert.throws(()=>candidateReview({...dark,number},clip,{...target,number},digest));
assert.throws(()=>candidateReview({...dark,number:'19'},clip,{...target,number:'12'},digest));
assert.throws(()=>candidateReview({...dark,colour:'white'},clip,target,digest));
assert.throws(()=>candidateReview(dark,clip,target,'b'.repeat(64)));

const blackGold={...bound,method:'black_gold_v1',colour:'black',number:'12'};
const goldTarget={number:'12',colour:'black and gold'};
assert.equal(candidateReview(blackGold,clip,goldTarget,digest).points.length,3);
for (const colour of ['white','maroon','black and white',''])
  assert.throws(()=>candidateReview(blackGold,clip,{...goldTarget,colour},digest));
assert.throws(()=>candidateReview({...blackGold,colour:'white'},clip,goldTarget,digest));
