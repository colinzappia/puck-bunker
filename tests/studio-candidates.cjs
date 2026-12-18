const fs = require('node:fs');
const assert = require('node:assert/strict');
const source = fs.readFileSync('studio.html','utf8');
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
