const assert=require('node:assert/strict');
const src=require('node:fs').readFileSync('ai-scouting.js','utf8');
const section=(from,to)=>src.slice(src.indexOf('function '+from+'('),src.indexOf('function '+to+'('));
const {buildClips,draftBarrier}=Function('archive',
  section('buildClips','showRinkCues')+section('directRead','support')+
  section('draftBarrier','autoCandidates')+'return {buildClips,draftBarrier}')(null);
const sample={stride:2,frames:24,fps:10,ocr_frames:[4,16],
  points:Array.from({length:12},(_,i)=>({frame:i*2,x:.4,y:.5,track_id:7}))};
assert.equal(draftBarrier(buildClips(sample)[0]),'');
for(const cut of [11,12]){
  const clips=buildClips({...sample,cut_frames:[cut,0,cut]});
  assert.deepEqual(clips.map(c=>c.points[0].frame),[0,12]);
  assert.ok(clips.every(c=>draftBarrier(c).includes('two jersey reads')));
}
const stopped={start_frame:11,end_frame:11,clock:'clock_stopped'};
const withClock=interval=>buildClips({...sample,review_groups:[interval]})[0];
assert.match(draftBarrier(withClock(stopped)),/clock was stopped/);
assert.equal(draftBarrier(withClock({...stopped,start_frame:23,end_frame:23})),'');

// Keep report citations in original video time while seeking the local trim.
const file={}, origins=new WeakMap([[file,{name:'period.mp4',offset:73.5}]]);
const reportSource=Function('file','trimOrigins',section('reportSource','appendEvidence')+'return reportSource')(file,origins);
const entry={name:'trim.mp4',clip:{start:1,end:3.25}};
assert.deepEqual(reportSource(entry),{clip:'period.mp4',start:74.5,end:76.75});
assert.deepEqual(reportSource({...entry,item:{}}),{clip:'trim.mp4',start:1,end:3.25});
assert.equal(entry.clip.start,1);

const breakdown=Function(section('gapsOf','markGap')+'return trackingBreakdown')();
assert.deepEqual(breakdown({fps:10,frames:10,points:[1,2,5,8].map(frame=>({frame}))}),
  {label:'AI positions on 4 of 10 frames',intervals:['0s–0.1s','0.3s–0.5s','0.6s–0.8s','0.9s–1s']});

const edgeGap=Function(section('edgeGap','replayReturn')+'return edgeGap')();
const gap={start:1,end:3};
const edge={fps:10,points:[7,8,9,30,31,32].map((frame,i)=>({
  frame,track_id:i<3?1:2,x:[.16,.1,.04,.04,.07,.09][i],source:'detector'
}))};
assert.equal(edgeGap(edge,gap),'left');
assert.equal(edgeGap({...edge,points:edge.points.map(p=>({...p,x:1-p.x}))},gap),'right');
for(const change of [{manual:true},{cut_frames:[20]},{points:edge.points.slice(1)},
  ...[{source:'scout_mark'},{track_id:5},{x:.01}].map(p=>({points:edge.points.map((q,i)=>i===1?{...q,...p}:q)}))]){
  assert.equal(edgeGap({...edge,...change},gap),'');
}

// A break that prevents one continuous draft must leave both valid sides usable.
const interrupted={frames:27,fps:10,ocr_frames:[1,8,15,24],
  points:Array.from({length:24},(_,i)=>({frame:i<12?i:i+3,x:.4,y:.5,track_id:7}))};
const sides=buildClips(interrupted);
assert.deepEqual(sides.map(c=>[c.start,c.end,draftBarrier(c)]),[[0,1.2,''],[1.5,2.7,'']]);
assert.deepEqual(buildClips({...interrupted,ocr_frames:[8,15]}).map(c=>draftBarrier(c).includes('two jersey reads')),[true,true]);

const ending=Function(section('untrackedEnding','drawOverview')+'return untrackedEnding')();
const finish={frames:220,fps:10,points:[{frame:211},{frame:200}]};
assert.equal(ending(finish),21.2);
assert.equal(ending({...finish,manual:true}),null);
assert.equal(ending({...finish,points:[]}),null);
assert.equal(ending({...finish,frames:214}),null);

const observation=Function('file','trimOrigins',section('reportSource','appendEvidence')+'return reportObservation')(file,origins);
const draft={...entry.clip,modelDraft:true,text:'Draft',fps:10,citations:[10,30],
  points:[{frame:10},{frame:20,source:'repeated_frame'},{frame:30}]};
assert.deepEqual(observation({...entry,clip:draft}).citedSeconds,[74.5,76.5]);
assert.deepEqual(observation({...entry,item:{},clip:draft}).citedSeconds,[1,3]);
for(const citations of [[10],[10,10],[30,10],[10,20],[10,25],null])
  assert.throws(()=>observation({...entry,clip:{...draft,citations}}));
for(const edit of [{fromDescription:true},{modelDraft:false}])
  assert.ok(!('citedSeconds' in observation({...entry,clip:{...draft,...edit}})));

const indices=Function(section('directRead','support')+section('evidenceIndices','capture').replace(/async\s*$/,'')+'return evidenceIndices')();
const crossing=(a,b,prev)=>({kind:'possible_blue_line_crossing',track_id:2,start_frame:a,end_frame:b,previous_crossing_frame:prev});
const sequence={frames:70,fps:10,ocr_frames:[50,55],
  points:Array.from({length:70},(_,frame)=>({frame,track_id:2,x:.3,y:.5,source:'detector'})),
  review_cues:[crossing(10,11),crossing(29,31,11)]};
const play=buildClips(sequence)[0];
assert.deepEqual(play.transition,[10,11,29,31]);
assert.deepEqual(indices(play,true,6),[10,11,29,31,50,55]);
for(const changed of [
  {cut_frames:[22]},
  {review_groups:[{start_frame:20,end_frame:30,clock:'clock_stopped'}]},
  {review_cues:[crossing(10,11),crossing(29,31,12)]},
  {points:sequence.points.map(p=>p.frame===18?{...p,source:'bidirectional_gap'}:p)}
])assert.ok(buildClips({...sequence,...changed}).every(c=>!c.transition));

const repeats=Function(section('repeatedSources','reportGuard')+'return repeatedSources')();
const original={}, copy={similarTo:original}, another={similarTo:original};
assert.equal(repeats([{item:original},{item:original}]),false);
assert.equal(repeats([{item:original},{item:{}}]),false);
assert.equal(repeats([{item:copy},{item:another}]),true);
assert.equal(repeats([{item:copy},{item:original}]),true);
const compare=Function(section('similarFootage','prepareItem').replace(/async\s*$/,'')+'return similarFootage')();
const still={duration:4,samples:Array(6).fill([120])};
assert.equal(compare(still,still),false);
const moving={duration:4,samples:[[0],[25],[50],[75],[100],[125]]};
assert.equal(compare(moving,moving),true);
assert.equal(compare(moving,{...moving,duration:5}),false);
assert.equal(compare(moving,{...moving,samples:[...moving.samples].reverse()}),false);

// One missing 30 fps frame can separate two otherwise plausible jersey reads.
const handoff={frames:90,fps:30,ocr_frames:[12,72],
  points:Array.from({length:90},(_,frame)=>({frame,x:.5,y:.5,track_id:1})).filter(p=>p.frame!==45)};
const parts=buildClips(handoff);
assert.deepEqual(parts.map(c=>c.points.length),[45,44]);
assert.ok(parts.every(c=>draftBarrier(c).includes('two jersey reads')));
assert.match(draftBarrier({...parts[0],points:parts.flatMap(c=>c.points)}),/continuous track/);

const slow={...edge,points:[...edge.points.slice(0,3),...[.018,.027,.042,.064].map((x,i)=>({
  frame:30+i,x,track_id:2,source:'bidirectional_gap'
}))]};
assert.equal(edgeGap(slow,gap),'left');
assert.equal(edgeGap({...slow,cut_frames:[33]},gap),'');
assert.equal(edgeGap({...slow,points:slow.points.slice(0,-1)},gap),'');
