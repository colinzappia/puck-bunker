// Exercise Studio's status-only retry path with no network or real timers.
const assert=require('node:assert/strict');
const src=require('node:fs').readFileSync('ai-scouting.js','utf8');
const make=new Function('queue','setTimeout',src.slice(src.indexOf('async function pollSubmission('),
  src.indexOf('async function queue('))+';return pollSubmission;');

async function run(errors,cancel=false){
  const waits=[],messages=[];
  let current=true,calls=0;
  const poll=make(async(mode,payload)=>{
    assert.equal(mode,'queue_status');
    assert.deepEqual(payload,{job:'original'});
    calls++;
    if(errors.length)throw errors.shift();
    return {status:'COMPLETED'};
  },(done,ms)=>{waits.push(ms);if(cancel)current=false;done();});
  let status,error;
  try{status=(await poll('original',()=>current,m=>messages.push(m)))?.status;}
  catch(e){error=e;}
  assert.equal(messages.length,waits.length);
  return {status,error,calls,waits};
}

(async()=>{
  const outage=Object.assign(Error('temporary'),{status:502});
  const failed=await run(Array(4).fill(outage));
  assert.equal(failed.error,outage);
  assert.equal(failed.calls,4);
  assert.deepEqual(failed.waits,[1000,2000,4000]);
  for(const status of [400,401,403,404,413]){
    const blocked=await run([Object.assign(Error(),{status})]);
    assert.equal(blocked.error.status,status);
    assert.equal(blocked.calls,1);
  }
  const interrupted=await run([outage],true);
  assert.equal(interrupted.calls,1);
  assert.equal(interrupted.status,undefined);
  const resumed=await run([new TypeError('offline'),new DOMException('slow','TimeoutError')]);
  assert.equal(resumed.status,'COMPLETED');
  assert.equal(resumed.calls,3);
  console.log('Status retries, retry limits, access errors and cancellation passed');
})().catch(e=>{console.error(e);process.exitCode=1;});

{
  const memory=new Map();
  const storage={
    getItem:key=>memory.get(key)??null,
    setItem:(key,value)=>memory.set(key,value),
    removeItem:key=>memory.delete(key)
  };
  const create=new Function('sessionStorage','colour','$',
    src.slice(src.indexOf('let sessionOwner;'),src.indexOf('async function request('))+
    ';return {rememberJob,pendingJob,forgetJob,login:id=>sessionOwner=id};');
  const api=create(storage,()=> 'white',()=>({value:'19'}));
  api.login('admin-one');
  api.rememberJob('source','signed');
  assert.equal(api.pendingJob('source'),'signed');
  assert.equal(api.pendingJob('different'),null);
  api.login('admin-two');
  assert.equal(api.pendingJob('source'),null);
  api.login('admin-one');
  api.forgetJob('source','older-ticket');
  assert.equal(api.pendingJob('source'),'signed');
  const [key]=memory.keys();
  storage.setItem(key,JSON.stringify({job:'signed',until:Date.now()-1}));
  assert.equal(api.pendingJob('source'),null);
  assert.equal(memory.size,0);
  storage.setItem=storage.getItem=()=>{throw Error('Storage disabled');};
  api.rememberJob('source','signed');
  assert.equal(api.pendingJob('source'),null);
  console.log('Owner, source, expiration and disabled storage checks passed');
}

const usage=new Function(src.slice(src.indexOf('function jobUsage('),src.indexOf('function drawBatch('))+';return jobUsage')();
const job={seconds:90,attempt:2,cost:null,state:'failed'};
assert.match(usage(job),/cost unavailable/);
assert.match(usage({...job,recorded_cost:.025}),/partial estimate US\$0.0250 across 2 attempts/);
assert.match(usage({...job,cost:.01,recorded_cost:.025,state:'running'}),/partial estimate US\$0.0250/);
assert.match(usage({...job,cost:0,state:'done'}),/estimate US\$0.0000/);
assert.equal(usage({}),"");
