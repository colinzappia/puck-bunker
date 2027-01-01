const assert=require('node:assert/strict');
const analyze=require('../api/studio-analyze');
process.env.RUNPOD_API_KEY='test';
process.env.RUNPOD_ENDPOINT_ID='fixture012345';
process.env.STUDIO_ALLOWED_EMAILS='';
process.env.STUDIO_ADMIN_EMAILS='';
let owner='a', calls=0, simulated;
global.fetch=async (url,options)=>{
  const ok=json=>({ok:true,json:async()=>json});
  if(url.endsWith('/user')) return ok({id:owner,email:'admin@example.test',email_confirmed_at:'verified'});
  if(url.endsWith('/settings'))return ok({disable_signup:true,external:{email:true}});
  assert.equal(options.headers.Authorization,'Bearer test');
  calls++;
  if(simulated!==undefined)return ok(simulated);
  if(url.endsWith('/run'))return ok({id:'12345678-11-u1'});
  if(url.includes('/status/'))return ok({status:'COMPLETED',output:{analysis:{points:[]}}});
  return ok({status:'CANCELLED'});
};
async function send(body,status=200){
  let data;
  const res={setHeader(){},end(value){data=JSON.parse(value)}};
  await analyze({method:'POST',headers:{authorization:'Bearer mock'},body},res);
  assert.equal(res.statusCode,status);
  return data;
}
(async()=>{
  const payload={mode:'queue_start',video:Buffer.from('0000ftyp0000').toString('base64'),number:'12'};
  process.env.STUDIO_SERVERLESS='0';
  await send(payload,503);
  process.env.STUDIO_SERVERLESS='1';
  process.env.STUDIO_SERVERLESS_MAROON='0';
  await send({...payload,number:'9',colour:'maroon'},400);
  await send({...payload,colour:'unknown'},400);
  process.env.STUDIO_SERVERLESS_MAROON='1';
  await send({...payload,colour:'maroon',number:'1'},400);
  await send({...payload,number:'123'},400);
  await send({...payload,video:'unrelated'},400);
  const {job}=await send(payload,202);
  owner='b';
  await send({mode:'queue_status',job},403);
  await send({mode:'queue_cancel',job},403);
  assert.equal(calls,1);
  await send({...payload,colour:'maroon',number:'9'},202);
  assert.equal(calls,2);
  process.env.STUDIO_SERVERLESS_BLACK_GOLD='0';
  await send({...payload,colour:'black'},400);
  process.env.STUDIO_SERVERLESS_BLACK_GOLD='1';
  await send({...payload,colour:'black',number:'9'},400);
  await send({...payload,colour:'black'},202);
  assert.equal(calls,3);
  owner='a';
  assert.equal((await send({mode:'queue_status',job})).status,'COMPLETED');
  assert.equal((await send({mode:'queue_cancel',job})).status,'CANCELLED');
  for(const id of [undefined,null,12345678,'undefined',[],['12345678']]){
    simulated={id};
    assert.ok(!(await send(payload,502)).job);
  }
  for(const reply of [null,{}, {status:'UNKNOWN'}, {status:'FAILED',id:'different'}]){
    simulated=reply;
    await send({mode:'queue_status',job},502);
    await send({mode:'queue_cancel',job},502);
  }
  for(const status of ['TIMED_OUT','FAILED','IN_PROGRESS','IN_QUEUE']){
    simulated={status,id:'12345678-11-u1'};
    assert.equal((await send({mode:'queue_status',job})).status,status);
  }
})().catch(e=>{console.error(e);process.exitCode=1});
