const assert=require('node:assert/strict');
const analyze=require('../api/studio-analyze.js');
process.env.ANTHROPIC_API_KEY='fixture';
process.env.STUDIO_ALLOWED_EMAILS='';
process.env.STUDIO_BETA_DRAFTS='1';
process.env.STUDIO_ADMIN_EMAILS='admin@example.test';
async function check(refs,status,closed=true,claim={kind:'summary',text:'Example.'},verify=null,extra={}) {
  const prompts=[];
  global.fetch=async (url,opts)=>{
    if(url.endsWith('/settings'))return {ok:true,json:async()=>({disable_signup:closed,external:{email:true}})};
    if(url.includes('/auth/'))return {ok:true,json:async()=>({id:'fixture',email:'admin@example.test',email_confirmed_at:'verified'})};
    prompts.push(opts.body);
    const claims=[{...claim,refs}];
    if(claim.kind!=='summary')claims.unshift({kind:'summary',text:'Example.',refs});
    return {ok:true,json:async()=>({content:[{type:'text',text:JSON.stringify({claims})}]})};
  };
  let data;
  const res={setHeader(){},end(value){data=JSON.parse(value)}};
  await analyze({method:'POST',headers:{authorization:'Bearer test'},body:{
    mode:'evidence_report',moments:[{start:1,end:2,clip:'clip',text:'Example.',...extra}]
  }},res);
  assert.equal(res.statusCode,status,JSON.stringify(data));
  if(status===400)assert.equal(prompts.length,0);
  if(status===200&&'footageGroup' in extra){
    const prompt=JSON.parse(prompts[0]).messages[0].content[0].text;
    assert.match(prompt,/Never count these as independent/);
    assert.equal(prompt.includes('"footageGroup":2'),extra.footageGroup===2);
  }
  if(status===200&&extra.citedSeconds){
    const content=JSON.parse(prompts[0]).messages[0].content[0].text;
    assert.match(content,/frame-linked draft/);
    assert.ok(content.includes(JSON.stringify(extra.citedSeconds)));
  }
  if(status===200)assert.deepEqual(data.result.claims[0].refs,[1]);
  if(status===200&&verify)verify(data.result.claims[data.result.claims.length-1]);
}
async function verifiedDraft() {
  const prompts=[];
  global.fetch=async (url,options)=>{
    if(url.endsWith('/settings'))return {ok:true,json:async()=>({disable_signup:true,external:{email:true}})};
    if(url.includes('/auth/'))return {ok:true,json:async()=>({id:'fixture',email:'admin@example.test',email_confirmed_at:'verified'})};
    prompts.push(options.body);
    return {ok:true,json:async()=>({content:[{type:'text',text:JSON.stringify({what_he_does:'Draft.',frame_refs:[1,2]})}]})};
  };
  const frame={img:'data:image/jpeg;base64,'+'a'.repeat(120)};
  for(const valid of [false,true]){
    let data;
    const res={setHeader(){},end(value){data=JSON.parse(value)}};
    await analyze({method:'POST',headers:{authorization:'Bearer test'},body:{
      mode:'moment',context:{evidence:{identity:'Scout verified'}},frames:[frame,valid?frame:{}]
    }},res);
    assert.equal(res.statusCode,valid?200:400,JSON.stringify(data));
    if(valid)assert.deepEqual(data.result.frame_refs,[1,2]);
  }
  assert.equal(prompts.length,1);
  assert.match(prompts[0],/Include frame_refs/);
}
(async()=>{
  process.env.STUDIO_ADMIN_EMAILS='';
  await check([1],200);
  for(const footageGroup of [2,"2",2.5])await check([1],200,true,undefined,null,{footageGroup});
  await check([1],403,false);
  process.env.STUDIO_ADMIN_EMAILS='other@example.test';
  await check([1],403);
  process.env.STUDIO_ADMIN_EMAILS='admin@example.test';
  process.env.STUDIO_BETA_DRAFTS='0';
  await check([1],403);
  process.env.STUDIO_BETA_DRAFTS='1';
  await verifiedDraft();
  for (const [status, message, expected] of [
    [400,'credit balance is too low',/credit balance/],
    [400,'invalid format',/evidence format/],
    [401,'bad key',/authentication/],
    [404,'model not found',/model/],
    [403,'forbidden',/permissions/],
    [429,'slow down',/usage limit/],
    [413,'payload',/too large/],
    [529,'overloaded',/temporarily/]
  ]) {
    const previous=global.fetch;
    let attempts=0, response;
    global.fetch=async (url,options)=>{
      if(!url.startsWith('https://api.anthropic.com/'))return previous(url,options);
      attempts++;
      return {ok:false,status,json:async()=>({error:{message:message+' PRIVATE_FIXTURE'}})};
    };
    const res={setHeader(){},end(value){response=JSON.parse(value)}};
    await analyze({method:'POST',headers:{authorization:'Bearer test'},body:{
      mode:'evidence_report',moments:[{start:1,end:2,clip:'clip',text:'Example.'}]
    }},res);
    global.fetch=previous;
    assert.equal(res.statusCode,502);
    assert.equal(attempts,1);
    assert.equal(response.code,'draft_failed');
    assert.match(response.error,expected);
    const source=require('node:fs').readFileSync('ai-scouting.js','utf8');
    const body=source.slice(source.indexOf('async function request('),source.indexOf('function button('));
    const request=Function('sb','fetch','let sessionOwner;'+body+';return request')(
      {auth:{getSession:async()=>({data:{session:{access_token:'test'}}})}},
      async()=>({ok:false,status:502,json:async()=>response}));
    await assert.rejects(request('/api/studio-analyze'),expected);
    await assert.rejects(request('/other'),/Request failed/);
    delete response.code;
    await assert.rejects(request('/api/studio-analyze'),/Request failed/);
    assert.doesNotMatch(JSON.stringify(response),/PRIVATE_FIXTURE/);
  }
  await check([1,1],200);
  await check([1],200,true,undefined,null,{citedSeconds:[1,1.75]});
  for(const citedSeconds of [null,[],[1],[1,2],[.99,1.2],[1,1],[1.8,1.2],['1',1.5],Array(7).fill(1)])
    await check([1],400,true,undefined,null,{citedSeconds});
  await check([1],400,true,undefined,null,{fromDescription:true,citedSeconds:[1,1.5]});
  await check([1],200,true,{kind:'development',area:'Skating',text:'Edgework could be cleaner in this sample.'},c=>{assert.equal(c.kind,'development');assert.equal(c.area,'Skating')});
  await check([1],200,true,{kind:'strength',area:'Made up area',text:'x'},c=>assert.equal(c.area,'Overall'));
  await check([1],502,true,{kind:'grade',text:'9/10'});
  await check([1],200,true,{kind:'strength',text:'No area given.'},c=>assert.equal(c.area,'Overall'));
  for(const refs of [[],[0],[2],['1'],[-1],[1.1],null])await check(refs,502);
})().catch(e=>{console.error(e);process.exitCode=1});
