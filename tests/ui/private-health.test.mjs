import test from 'node:test';
import assert from 'node:assert/strict';
import {createApp, waitFor} from './helpers.mjs';

function statusResponse(status) {
  return async url => url.endsWith('/health') ?
    {ok:false,status,json:async()=>({detail:'Not found.'})} :
    {ok:false,status:401,json:async()=>({detail:'Sign in'})};
}

test('a deliberately private diagnostic does not claim a service outage', async t => {
  const app=createApp(statusResponse(404)); t.after(app.close);
  await waitFor(()=>app.id('health').hidden,'private diagnostic omitted');
  assert.equal(app.id('workspace').hidden,true);
});

test('an actual failed diagnostic continues to display service unavailability', async t => {
  const app=createApp(statusResponse(503)); t.after(app.close);
  await waitFor(()=>app.id('health').textContent==='Service unavailable','failed service status');
  assert.equal(app.id('health').hidden,false);
});
