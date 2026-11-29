import test from 'node:test';
import assert from 'node:assert/strict';
import {createApp, login, visible, waitFor} from './helpers.mjs';

function delayedSession(t) {
  let resolveSession, rejectSession;
  const session = new Promise((resolve, reject) => { resolveSession = resolve; rejectSession = reject; });
  const app = createApp(path => path === '/api/auth/me' ? session : Promise.resolve({ok: true, json: async () => {
    if (path === '/api/health') return {sql: 'connected', mongo: 'connected'};
    if (path === '/api/customers/me') return {id: 7, points: 25};
    return [];
  }}));
  t.after(async () => {
    resolveSession({ok: false, status: 401, json: async () => ({detail: 'Sign in'})});
    await new Promise(resolve => setImmediate(resolve));
    app.close();
  });
  return {app, resolveSession, rejectSession};
}

function assertPending(app) {
  assert.equal(visible(app.id('experience')), false, 'public homepage must stay hidden while auth/me is pending');
  assert.equal(visible(app.id('login-card')), false);
  assert.equal(visible(app.id('workspace')), false);
  assert.ok(visible(app.id('session-check')));
  assert.equal(app.document.querySelectorAll('.landing-link:not([hidden])').length, 0);
}

for (const role of ['customer', 'staff', 'admin']) {
  test(`refresh keeps public screens hidden while restoring the ${role} workspace`, async t => {
    const {app, resolveSession} = delayedSession(t);
    assertPending(app);
    resolveSession({ok: true, json: async () => ({id: 1, role, customer_id: role === 'customer' ? 7 : null})});
    await waitFor(() => visible(app.id('workspace')));
    assert.equal(app.id('workspace-role').textContent.toLowerCase(), role);
    assert.equal(visible(app.id('experience')), false);
    assert.equal(visible(app.id('login-card')), false);
    assert.equal(visible(app.id('session-check')), false);
  });
}

test('an anonymous session reveals the homepage and sign-in after validation', async t => {
  const {app, resolveSession} = delayedSession(t);
  assertPending(app);
  resolveSession({ok: false, status: 401, json: async () => ({detail: 'Sign in'})});
  await waitFor(() => visible(app.id('login-card')));
  assert.ok(visible(app.id('experience')));
  assert.equal(visible(app.id('session-check')), false);
  assert.equal(visible(app.id('workspace')), false);
});

test('a failed session check still makes sign-in available', async t => {
  const {app, rejectSession} = delayedSession(t);
  assertPending(app);
  rejectSession(new TypeError('Connection lost'));
  await waitFor(() => visible(app.id('login-card')));
  assert.ok(visible(app.id('experience')));
  assert.equal(visible(app.id('session-check')), false);
});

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
  assert.ok(visible(reloaded.id('login-card')));
  await waitFor(() => logoutCalls === 1, 'logout revocation');
  const expired = createApp(fetcher); t.after(expired.close);
  await waitFor(() => visible(expired.id('login-card')), 'expired session login');
  assert.equal(expired.id('workspace').hidden, true);
});
