const test = require('node:test')
const assert = require('node:assert/strict')
const handler = require('../api/prospect-directory')
const request = async (method='GET', authorization) => {
  let headers = {}
  const res = {
    setHeader(k,v){headers[k]=v},
    end(body){this.body=JSON.parse(body)}
  }
  await handler({method,headers:{authorization}},res)
  assert.equal(headers['Cache-Control'],'no-store')
  assert.equal(res.body.rows,undefined)
  return res.statusCode
}
test('directory fails closed before database access', async t=>{
  delete process.env.PB_DIRECTORY_DATABASE_URL
  delete process.env.PB_DIRECTORY_ENABLED
  assert.equal(await request('POST'),405)
  assert.equal(await request(),503)
  process.env.PB_DIRECTORY_ENABLED='yes'
  process.env.PB_DIRECTORY_ALLOWED_EMAILS='reader@example.invalid'
  assert.equal(await request(),401)
  t.mock.method(global,'fetch',async()=>({ok:false}))
  assert.equal(await request('GET','Bearer invalid'),401)
  global.fetch=async()=>({ok:true,json:async()=>({id:'1',email:'other@example.invalid'})})
  assert.equal(await request('GET','Bearer other'),403)
  global.fetch=async()=>({ok:true,json:async()=>({id:'1',email:'reader@example.invalid'})})
  assert.equal(await request('GET','Bearer allowed'),503)
})
