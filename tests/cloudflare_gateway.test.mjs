import test from 'node:test';
import assert from 'node:assert/strict';
import {gateway, originURL} from '../infra/cloudflare-gateway/worker.mjs';

test('passes authenticated API mutations to the configured origin without caching', async()=>{
  let sent;
  const worker=gateway(async request=>{sent=request;return new Response('{"saved":true}',{headers:{'Content-Type':'application/json'}});});
  const response=await worker.fetch(new Request('https://chef.example.workers.dev/v1/action-log/mutations?q=1',{method:'POST',headers:{Authorization:'Bearer test-token',Cookie:'unrelated=cookie'},body:'{"value":1}'}),{CHEF_ORIGIN:'https://test-origin.trycloudflare.com'});
  assert.equal(sent.url,'https://test-origin.trycloudflare.com/v1/action-log/mutations?q=1');
  assert.equal(sent.headers.get('Authorization'),'Bearer test-token');
  assert.equal(sent.headers.get('Cookie'),null);
  assert.equal(await sent.text(),'{"value":1}');
  assert.equal(response.headers.get('Cache-Control'),'no-store');
});

test('does not permit a request path to override the configured origin',async()=>{
  let sent;
  const worker=gateway(async request=>{sent=request;return new Response('ok');});
  await worker.fetch(new Request('https://chef.example.workers.dev//evil.example/secret'),{CHEF_ORIGIN:'https://test-origin.trycloudflare.com'});
  assert.equal(new URL(sent.url).host,'test-origin.trycloudflare.com');
});

test('preserves only Chef login cookies in both directions',async()=>{
  let sent;
  const worker=gateway(async request=>{sent=request;const headers=new Headers();headers.append('Set-Cookie','chef_login=session; HttpOnly; Secure; SameSite=Lax; Path=/');headers.append('Set-Cookie','chef_google_state=; Max-Age=0; Path=/');headers.append('Set-Cookie','unrelated=discard');return new Response('ok',{headers});});
  const response=await worker.fetch(new Request('https://chef.example.workers.dev/v1/session',{headers:{Cookie:'unrelated=secret; chef_login=session; chef_google_state=nonce'}}),{CHEF_ORIGIN:'https://test-origin.trycloudflare.com'});
  assert.equal(sent.headers.get('Cookie'),'chef_login=session; chef_google_state=nonce');
  assert.equal(sent.headers.get('x-forwarded-proto'),'https');
  assert.equal(response.headers.getSetCookie().length,2);
  assert.ok(response.headers.getSetCookie().every(value=>!value.startsWith('unrelated=')));
});

test('rewrites origin redirects back to the permanent address and preserves SW responses',async()=>{
  const worker=gateway(async()=>new Response('',{status:307,headers:{Location:'https://test-origin.trycloudflare.com/report/'}}));
  const response=await worker.fetch(new Request('https://chef.example.workers.dev/report'),{CHEF_ORIGIN:'https://test-origin.trycloudflare.com'});
  assert.equal(response.headers.get('Location'),'https://chef.example.workers.dev/report/');
});

test('unconfigured or unsafe origins fail closed',async()=>{
  for(const origin of ['http://localhost:8800','https://example.com','https://a.trycloudflare.com/path','https://secret@a.trycloudflare.com'])assert.throws(()=>originURL(origin));
  const worker=gateway(()=>{throw Error('must not fetch');});
  assert.equal((await worker.fetch(new Request('https://chef.example.workers.dev'),{})).status,503);
});

test('tunnel DNS failure shows a recoverable page without retrying writes',async()=>{
  const worker=gateway(async()=>new Response('Origin DNS error 1016',{status:530}));
  const env={CHEF_ORIGIN:'https://test-origin.trycloudflare.com'};
  const page=await worker.fetch(new Request('https://chef.example.workers.dev/',{headers:{Accept:'text/html'}}),env);
  assert.equal(page.status,503);
  assert.equal(page.headers.get('Cache-Control'),'no-store');
  assert.match(await page.text(),/http-equiv="refresh"/);
  const write=await worker.fetch(new Request('https://chef.example.workers.dev/v1/action-log/mutations',{method:'POST',body:'{}'}),env);
  assert.equal((await write.json()).error,'kitchen_unavailable');
});

test('retries a transient read failure but never repeats a mutation',async()=>{
  const env={CHEF_ORIGIN:'https://test-origin.trycloudflare.com'};
  let reads=0;
  const read=gateway(async()=>++reads===1?new Response('temporary',{status:502}):new Response('recovered'));
  const response=await read.fetch(new Request('https://chef.example.workers.dev/'),env);
  assert.equal(await response.text(),'recovered');
  assert.equal(reads,2);
  let writes=0;
  const write=gateway(async()=>{writes++;throw new Error('disconnected');});
  assert.equal((await write.fetch(new Request('https://chef.example.workers.dev/v1/recipes/library',{
    method:'POST',body:'{}'
  }),env)).status,503);
  assert.equal(writes,1);
});
