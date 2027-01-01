const assert=require('node:assert/strict');
const src=require('node:fs').readFileSync('ai-scouting.js','utf8');
const make=Function('sessionStorage','colour','$','queue','confirm','preparationKeys',
  src.slice(src.indexOf('let sessionOwner;'),src.indexOf('async function request('))+
  src.slice(src.indexOf('const uncertainStarts='),src.indexOf('let gpuJob, gpuReel'))+
  'return {startOnce,login:id=>sessionOwner=id}');
async function run(){
  const storage=new Map(),keys=new WeakMap();
  let calls=0,warnings=0,number='19',accept=false,reply;
  const session={
    getItem:k=>storage.get(k),setItem:(k,v)=>storage.set(k,v),removeItem:k=>storage.delete(k)
  };
  function load(owner='a'){
    const page=make(session,()=> 'white',()=>({value:number}),async mode=>{
      assert.equal(mode,'queue_start');
      calls++;
      if(reply instanceof Error)throw reply;
      return reply;
    },()=>{warnings++;return accept},keys);
    page.login(owner);
    return (copy,digest)=>page.startOnce(copy,digest,'private-video-data');
  }
  const a={},b={};
  keys.set(a,'same-original-trim');keys.set(b,'same-original-trim');
  let start=load();
  await assert.rejects(start(a,'copy1'),/No job receipt/);
  assert.equal(storage.size,2);
  assert.ok(!JSON.stringify([...storage]).includes('private-video-data'));
  start=load();
  await assert.rejects(start(b,'copy2'),/No additional job/);
  assert.equal(calls,1);
  reply={job:'signed-ticket'};
  assert.equal(await load('other')(b,'copy2'),'signed-ticket');
  number='20';
  assert.equal(await start(a,'copy1'),'signed-ticket');
  number='19';
  assert.equal(warnings,1);
  accept=true;
  assert.equal(await start(b,'copy2'),'signed-ticket');
  assert.equal(await load()(b,'copy2'),'signed-ticket');
  assert.equal(warnings,2);
  assert.equal(calls,4);
  accept=false;
  reply=Object.assign(Error('bad input'),{status:400});
  await assert.rejects(start({},'bad'),/bad input/);
  await assert.rejects(start({},'bad'),/bad input/);
  reply=Error('network');
  await assert.rejects(start({},'expired'),/No job receipt/);
  for(const k of storage.keys())if(k.includes('expired'))storage.set(k,String(Date.now()-1));
  await assert.rejects(load()({},'expired'),/No job receipt/);
  session.getItem=session.setItem=()=>{throw Error('storage unavailable')};
  await assert.rejects(start({},'blocked'),/No job receipt/);
  await assert.rejects(start({},'blocked'),/No additional job/);
  assert.equal(warnings,3);
  console.log('Lost receipts, re-encoded trims, expiry, owner isolation and disabled storage passed');
}
run().catch(e=>{console.error(e);process.exitCode=1});
