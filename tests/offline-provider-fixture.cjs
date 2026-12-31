// Offline boundary test. One browser request per process. Never read credentials
// or contact a provider. Only the auth service and Claude response are simulated.
const assert=require('node:assert/strict');
const {readFileSync}=require('node:fs');
const {body,outage}=JSON.parse(readFileSync(0,'utf8'));
Object.assign(process.env,{
  STUDIO_BETA_DRAFTS:'1',STUDIO_ADMIN_EMAILS:'fixture@example.test',
  STUDIO_ALLOWED_EMAILS:'',ANTHROPIC_API_KEY:'fixture'
});
const analyze=require('../api/studio-analyze.js');
let calls=0,reply;
global.fetch=async(url,options)=>{
  if(url.endsWith('/auth/v1/user'))return {ok:true,json:async()=>({
    id:'fixture',email:'fixture@example.test',email_confirmed_at:'verified'
  })};
  if(url.endsWith('/auth/v1/settings'))return {ok:true,json:async()=>({
    disable_signup:true,external:{email:true}
  })};
  assert.equal(url,'https://api.anthropic.com/v1/messages');
  assert.equal(options.method,'POST');
  assert.equal(options.headers['x-api-key'],'fixture');
  const request=JSON.parse(options.body);
  assert.equal(request.messages.length,1);
  const content=request.messages[0].content;
  assert.ok(content[0].text.includes('#'+body.player.number));
  assert.ok(content[0].text.includes(body.player.colour));
  const images=content.filter(block=>block.type==='image');
  if(body.mode==='moment'){
    assert.equal(images.length,6);
    assert.equal(request.max_tokens,1100);
    assert.match(content[0].text,/identity_supported/);
    for(const [i,image] of images.entries()){
      const source=image.source;
      assert.equal(source.media_type,'image/jpeg');
      assert.equal(source.data,body.frames[i].img.replace(/^data:image\/jpeg;base64,/, ''));
      assert.equal(Buffer.from(source.data,'base64').readUInt16BE(),0xffd8);
      const label=content[content.indexOf(image)-1].text;
      assert.ok(label.startsWith('Frame '+(i+1)+' '));
      assert.ok(label.includes('source frame '+body.frames[i].frame));
    }
    assert.doesNotMatch(JSON.stringify(content.filter(b=>b.type==='text')), /candidate jersey read|numberReadFrames|numberReadCount/);
    const identity_frame=1+body.frames.findIndex(f=>body.context.evidence.numberReadFrames.includes(f.frame));
    assert.ok(identity_frame>0);
    reply={identity_supported:true,identity_frame,frame_refs:[1,6],confidence:'high',what_he_does:'Test fixture'};
  }else{
    assert.equal(body.mode,'evidence_report');
    assert.equal(images.length,0);
    assert.equal(request.max_tokens,1600);
    const notes=JSON.parse(content[0].text.split('\n').at(-1));
    assert.equal(notes.length,body.moments.length);
    for(const [i,note] of notes.entries()){
      assert.equal(note.id,i+1);
      assert.equal(note.basis,'frame-linked draft');
      for(const key of ['start','end','clip','text','citedSeconds'])
        assert.deepEqual(note[key],body.moments[i][key]);
    }
    reply={claims:[{kind:'summary',text:'Test fixture',refs:notes.map(n=>n.id)}]};
  }
  calls++;
  if(outage)return {ok:false,status:529,json:async()=>({error:{message:'Private fixture error'}})};
  return {ok:true,json:async()=>({content:[{type:'text',text:JSON.stringify(reply)}]})};
};
let response;
const res={setHeader(){},end(value){response=JSON.parse(value)}};
(async()=>{
  await analyze({method:'POST',headers:{authorization:'Bearer fixture'},body},res);
  assert.equal(calls,1,response?.error?.slice(0,160));
  assert.equal(res.statusCode,outage?502:200);
  if(outage)assert.equal(response.code,'draft_failed');
  process.stdout.write(JSON.stringify({status:res.statusCode,json:response}));
})().catch(err=>{console.error(err.message.slice(0,200));process.exitCode=1});
