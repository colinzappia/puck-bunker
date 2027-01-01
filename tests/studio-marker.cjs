// Run from the repository root with node tests/studio-marker.cjs
const src = require('node:fs').readFileSync('ai-scouting.js','utf8');
const text = console.log;
(src=>{
const body=src.slice(src.indexOf('function shortMarkerGap'),src.indexOf('let editorReady'));
const points=[0,6,12,18].map(frame=>({t:frame/30,x:.2+.005*frame,y:.4,track_id:1,frame}));
const selected={start:0,end:19/30,points,fps:30};
let video={currentTime:0,paused:true},marker={style:{}},index=0
const second={start:2,end:2.3,fps:30,points:[{t:2,frame:60,x:.7,y:.7,track_id:2}]}
let api=new Function('video','$','selected','clips','continuous',body+';function select(i){selected=clips[i]}return {overlay,shortMarkerGap};')(video,()=>marker,selected,[selected,second],true)
function check(cond,label){if(!cond)throw Error(label)}
const halves=[{...selected,points:points.slice(0,2),end:7/30},
              {...selected,points:points.slice(2),start:12/30,displayGap:true}];
const gap=new Function('video','$','selected','clips','continuous',body+';return overlay;')(video,()=>marker,halves[0],halves,true);
gap(.3);check(!marker.hidden&&marker.style.borderStyle==='dashed','display-only gap');
for(const patch of [{state:'Rejected'},{displayGap:false},{markerChanged:true}]){
  const saved=halves[1];
  halves[1]={...saved,...patch};
  gap(.3);check(marker.hidden,'unsafe split');
  halves[1]=saved;
}
api.overlay(.3);check(!marker.hidden&&marker.style.borderStyle==='dashed'&&Math.abs(parseFloat(marker.style.left)-24.5)<.001,'short')
api.overlay(.4);check(!marker.hidden&&!marker.style.borderStyle,'direct')
for(let prop of [{track_id:2},{source:'scout_mark'},{x:.7},{frame:14},{x:.279}]){
let altered=points.map((p,i)=>i===2?{...p,...prop}:p);check(!api.shortMarkerGap(altered,2,30),'guard '+JSON.stringify(prop))}
api.overlay(.5);check(marker.hidden,'missing flank')
api.overlay(1.3);check(marker.hidden,'long gap')
api.overlay(2);check(!marker.hidden&&marker.style.left==='70%','resumed')
check(points.length===4,'evidence changed')
text('short gap, direct observations, switches, manual taps, jump, duration, inconsistent motion, missing flank, long gap, resumed and evidence checks passed')
})(src);
(src=>{
const body=src.slice(src.indexOf('function shortMarkerGap'),src.indexOf('let editorReady'));
let pending=[],video={paused:false,currentTime:0.09,requestVideoFrameCallback:f=>pending.push(f),pause(){this.paused=true}},marker={style:{}};
let clip={fps:30,start:0,end:1,points:[0,1,2,6].map(frame=>({frame,t:frame/30,x:frame/10,y:.3,track_id:1}))}
let draw=new Function('video','$','selected','continuous','requestAnimationFrame',body+';return overlay;')(video,()=>marker,clip,false,f=>pending.push(f));
const assert=(cond)=>{if(!cond)throw Error(JSON.stringify(marker))}
video.onplay();pending.shift()(0,{mediaTime:.033333});assert(!marker.hidden&&marker.style.left==='10%')
video.onseeking();pending.shift()(0,{mediaTime:.066667});assert(marker.hidden)
video.currentTime=.13;video.onseeked();assert(marker.hidden)
pending.shift()(0,{mediaTime:.2});assert(!marker.hidden&&marker.style.left==='60%')
clip.state='Rejected';draw(.2);assert(marker.hidden)
clip.state='Pending';video.onemptied();pending.shift()(0,{mediaTime:0});assert(marker.hidden)
video.requestVideoFrameCallback=null;video.currentTime=2/30;video.onplay();pending.shift()();assert(marker.style.left==='20%')
text('displayed frame, seek, gap, reacquisition, rejection, stale frame and fallback passed')
})(src);
