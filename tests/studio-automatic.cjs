const assert=require('node:assert/strict');
const analyze=require('../api/studio-analyze.js');
Object.assign(process.env,{STUDIO_ALLOWED_EMAILS:'',STUDIO_ADMIN_EMAILS:'admin@example.test',
  STUDIO_BETA_DRAFTS:'1',ANTHROPIC_API_KEY:'fixture'});
let calls=0,reply={identity_supported:false},prompt;
global.fetch=async (url,opts)=>{
  if(url.endsWith('/auth/v1/user'))return {ok:true,json:async()=>({
    email:'admin@example.test',id:'admin',email_confirmed_at:'verified'})};
  if(url.endsWith('/auth/v1/settings'))return {ok:true,json:async()=>({
    external:{email:true},disable_signup:true})};
  calls++;
  prompt=JSON.parse(opts.body).messages[0].content.filter(b=>b.type==='text').map(b=>b.text).join(' ');
  return {ok:true,json:async()=>({content:[{type:'text',text:JSON.stringify(reply)}]})};
};
const sample={
  mode:'moment',player:{number:'19',colour:'white'},
  frames:[0,7,12].map(frame=>({frame,img:'a'.repeat(120)})),
  context:{start:'0.000',end:'1.300',evidence:{
    identity:'Automated candidate, not scout verified',fps:10,team:'White',jersey:'19',
    time_normalizedXY:[[0,.4,.5],[.7,.4,.5],[1.2,.4,.5]],numberReadFrames:[0,12]
  }}
};
async function check(change,valid=false){
  const body=structuredClone(sample);
  change(body,body.context.evidence);
  const start=calls;
  let data;const res={setHeader(){},end(v){data=JSON.parse(v)}};
  await analyze({method:'POST',headers:{authorization:'Bearer fixture'},body},res);
  assert.equal(res.statusCode,valid?200:400,String(change));
  assert.equal(calls-start,valid?1:0);
  return data.result;
}
(async()=>{
  for(const index of [undefined,0,-1,1.5,"1",2,4,1,3]){
    reply={identity_supported:true,identity_frame:index,what_he_does:'Skates through the middle.'};
    const result=await check(b=>{
      b.player.context='SCOUT_PREDICTION';
      b.context.evidence.note='SCOUT_PREDICTION';
      b.context.evidence.motionFrames='SCOUT_PREDICTION';
      for(const field of ['clip','note','about','tag','category'])b.context[field]='SCOUT_PREDICTION';
      b.frames[0].label='candidate jersey read';
    },true);
    assert.doesNotMatch(prompt,/SCOUT_PREDICTION|candidate jersey read|numberReadCount|numberReadFrames/);
    assert.match(prompt,/Do not credit a goal or assist/);
    assert.match(prompt,/identity_frame/);
    if(index===1||index===3)assert.deepEqual(result.what_he_does,reply.what_he_does);
    else assert.deepEqual(result,{identity_supported:false});
  }
  for(const change of [
    b=>b.player.colour='maroon', b=>b.player.number='12', b=>b.context.described=true,
    b=>b.context.end='1.200', b=>b.frames.reverse(), b=>b.frames[2].frame=7,
    (_,e)=>e.fps=0, (_,e)=>e.clock='clock_stopped', (_,e)=>e.numberReadFrames=[0,6],
    (_,e)=>e.time_normalizedXY[1][0]=1.2, (_,e)=>e.time_normalizedXY[1][1]=1.2,
    (_,e)=>e.time_normalizedXY.pop(), (b,e)=>{b.frames[1].frame=1;
      e.time_normalizedXY[1][0]=.1;e.numberReadFrames=[0,1];}
  ])await check(change);
  console.log('Automatic evidence consistency and pre-request rejection passed');
})().catch(error=>{console.error(error);process.exitCode=1;});
