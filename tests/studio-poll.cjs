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
