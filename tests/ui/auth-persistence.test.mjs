import test from 'node:test';
import assert from 'node:assert/strict';
import {createApp, login, waitFor} from './helpers.mjs';

test('a browser session restores on reload and in another tab, then logout revokes it', async t => {
  let valid = false, logoutCalls = 0;
  const fetcher = async (url, options = {}) => {
    const path = url.replace('/api/', '');
    if (path === 'auth/login') {
      assert.equal(options.headers['X-HawkerFlow-Browser-Session'], '1');
      valid = true;
      return {ok: true, status: 200, json: async () => ({role: 'staff'})};
    }
    if (path === 'auth/logout') { valid = false; logoutCalls++; return {ok: true, status: 204, json: async () => ({})}; }
    if (path === 'auth/me') return valid ?
      {ok: true, status: 200, json: async () => ({id: 1, role: 'staff', customer_id: null})} :
      {ok: false, status: 401, json: async () => ({detail: 'Sign in'})};
    return {ok: true, status: 200, json: async () => path === 'health' ?
      {sql: 'connected', mongo: 'connected'} : []};
  };
  const first = createApp(fetcher); t.after(first.close);
  await login(first);
  assert.equal(first.window.localStorage.length, 0);
  assert.equal(first.window.sessionStorage.length, 0);
  const reloaded = createApp(fetcher); t.after(reloaded.close);
  await waitFor(() => !reloaded.id('workspace').hidden, 'reload restoration');
  const otherTab = createApp(fetcher); t.after(otherTab.close);
  await waitFor(() => !otherTab.id('workspace').hidden, 'other tab restoration');
  reloaded.id('logout').click();
  assert.equal(reloaded.id('workspace').hidden, true);
  await waitFor(() => logoutCalls === 1, 'logout revocation');
  const expired = createApp(fetcher); t.after(expired.close);
  await waitFor(() => expired.id('login-card').hidden === false, 'expired session login');
  assert.equal(expired.id('workspace').hidden, true);
});
