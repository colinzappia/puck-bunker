import { generateKeyPairSync, sign } from 'node:crypto';
import test from 'node:test';
import assert from 'node:assert/strict';
import {readPilot,audience} from './handler.mjs';
test('short-lived, object-specific pilot access',async()=>{
  const {privateKey,publicKey}=generateKeyPairSync('ed25519');
  const time=Math.floor(Date.now()/1000);
  const config={prefix:'Fixture_',publicKey:publicKey.export({format:'der',type:'spki'}).subarray(-32).toString('base64'),expires:time+600};
  const headers=(clip,stamp=time)=>({'x-clip':clip,'x-time':String(stamp),
    'x-signature':sign(null,Buffer.from([audience,clip,stamp].join('\n')),privateKey).toString('base64')});
  let calls=0;
  const get=(h,c=config)=>readPilot(new Request('https://example.invalid',{method:'POST',headers:h}),c,
    async name=>{calls++;assert.equal(name,'Fixture_001.mp4');return new Response('fixture')});
  for (const h of [{},headers('012'),headers('../'),headers('001',time-100),{...headers('001'),'x-clip':'002'}]){
    assert.equal((await get(h)).status,403);
  }
  assert.equal((await get(headers('001'),{...config,expires:time})).status,403);
  assert.equal((await get(headers('001'),{...config,prefix:'../'})).status,403);
  assert.equal(calls,0);
  const result=await get(headers('001'));
  assert.equal(result.status,200);
  assert.equal(await result.text(),'fixture');
  assert.match(result.headers.get('cache-control'),/no-store/);
  assert.equal(calls,1);
});
