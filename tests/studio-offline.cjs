const assert=require('node:assert/strict');
const source=require('node:fs').readFileSync('ai-scouting.js','utf8');
const build=Function(source.slice(source.indexOf('function playOfflineReport('),source.indexOf('let exporting='))+'return offlineDocument')();
const untrusted='</script><script>throw new Error("Injected")</script>';
const data={title:untrusted,notes:[{label:'one',text:untrusted}],videos:['Zml4dHVyZQ==']};
const html=build(data);
assert.equal(html.includes(untrusted),false);
assert.equal(html.match(/<script/g).length,2);
assert.deepEqual(JSON.parse(html.match(/id="data">(.+?)<\/script>/)[1]),data);
assert.match(html,/default-src 'none'; media-src data:/);
assert.doesNotMatch(html,/supabase|access_token|ANTHROPIC_API_KEY/);
assert.match(html,/Approved observations only/);
const measured=build({...data,measured:true});
assert.match(measured,/Unverified tracking only/);
assert.doesNotMatch(measured,/Approved observations only/);
assert.equal(measured.includes(untrusted),false);

// A late callback from the previous clip must not pause the new interval or paint its marker.
const pending=[],buttons=[],marker={style:{}};
const video={readyState:1,paused:true,requestVideoFrameCallback(fn){pending.push(fn)},
  play(){this.paused=false;this.onplay();return Promise.resolve()},pause(){this.paused=true}};
const notes=[4,0].map((start,source)=>({source,start,end:start+1,fps:10,refs:[],
  points:{[10*start]:[.25,.5,false],[10*start+1]:[.3,.6,true]}}));
const document={
  getElementById:()=>({textContent:JSON.stringify({...data,notes})}),
  querySelector:tag=>tag==='video'?video:tag==='i'?marker:{append(){}},
  createElement(tag){const e={append(){}};if(tag==='button')buttons.push(e);return e}
};
Function('document',source.slice(source.indexOf('function playOfflineReport('),
  source.indexOf('function offlineDocument('))+'playOfflineReport()')(document);
buttons[0].onclick();
buttons[1].onclick();
pending.shift()(0,{mediaTime:4.3});
assert.ok(!video.paused&&marker.hidden);
pending.shift()(0,{mediaTime:.1});
assert.equal(marker.style.borderStyle,'dashed');
assert.equal(marker.style.left,'30%');
video.onseeking();
video.currentTime=0;
video.onseeked();
pending.shift()(0,{mediaTime:.1});
assert.equal(marker.style.left,'25%');
pending.shift()(0,{mediaTime:.2});
assert.ok(marker.hidden);
pending.shift()(0,{mediaTime:1});
assert.ok(video.paused&&marker.hidden);

const tracking=Function(
  source.slice(source.indexOf('function gapsOf('),source.indexOf('function trackingBreakdown('))+
  source.slice(source.indexOf('function offlineTracking('),source.indexOf('function saveOffline('))+
  'return offlineTracking')();
const clip=(frame,extra={})=>({points:[{frame,x:.2,y:.3,source:'detector'}],...extra});
const full=tracking([clip(0),clip(1,{state:'Rejected'}),clip(2,{markerChanged:true}),
  clip(3,{points:[{frame:3,source:'scout_mark'}]}),clip(4)],{frames:6,fps:10});
assert.deepEqual(Object.keys(full.points),['0','4']);
assert.deepEqual(full.gaps,[[1,4],[5,6]]);
