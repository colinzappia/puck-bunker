const assert=require('node:assert/strict');
const analyze=require('../api/studio-analyze.js');
process.env.ANTHROPIC_API_KEY='fixture';
process.env.STUDIO_ALLOWED_EMAILS='';
process.env.STUDIO_BETA_DRAFTS='1';
process.env.STUDIO_ADMIN_EMAILS='admin@example.test';
async function check(refs,status,closed=true) {
  global.fetch=async url=>({ok:true,json:async()=>url.endsWith('/settings')?{disable_signup:closed,external:{email:true}}:url.includes('/auth/')?{id:'fixture',email:'admin@example.test',email_confirmed_at:'verified'}:{
    content:[{type:'text',text:JSON.stringify({claims:[{kind:'summary',text:'Example.',refs}]})}]
  }});
  let data;
  const res={setHeader(){},end(value){data=JSON.parse(value)}};
  await analyze({method:'POST',headers:{authorization:'Bearer test'},body:{
    mode:'evidence_report',moments:[{start:1,end:2,clip:'clip',text:'Example.'}]
  }},res);
  assert.equal(res.statusCode,status,JSON.stringify(data));
  if(status===200)assert.deepEqual(data.result.claims[0].refs,[1]);
}
(async()=>{
  process.env.STUDIO_ADMIN_EMAILS='';
  await check([1],200);
  await check([1],403,false);
  process.env.STUDIO_ADMIN_EMAILS='other@example.test';
  await check([1],403);
  process.env.STUDIO_ADMIN_EMAILS='admin@example.test';
  process.env.STUDIO_BETA_DRAFTS='0';
  await check([1],403);
  process.env.STUDIO_BETA_DRAFTS='1';
  await check([1,1],200);
  for(const refs of [[],[0],[2],['1'],[-1],[1.1],null])await check(refs,502);
})().catch(e=>{console.error(e);process.exitCode=1});
