import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {JSDOM, VirtualConsole} from 'jsdom';
import * as THREE from '../../app/static/vendor/three.module.min.js';
import {waitFor, mockedApp, login} from './helpers.mjs';

const html = await readFile(new URL('../../app/static/index.html', import.meta.url), 'utf8');
const script = await readFile(new URL('../../app/static/experience.js', import.meta.url), 'utf8');

function experience(t, {reduced = false, short = false, saveData = false, webgl = false, mobile = false, cores = 8} = {}) {
  const virtualConsole = new VirtualConsole(), errors = [];
  virtualConsole.on('jsdomError', error => errors.push(error));
  const dom = new JSDOM(html, {url: 'http://localhost/', runScripts: 'outside-only', pretendToBeVisual: true, virtualConsole});
  t.after(() => { dom.window.close(); assert.deepEqual(errors, []); });
  const {window} = dom, root = window.document.getElementById('experience');
  root.hidden = false; // The session check has already resolved to signed out.
  let scroll = 0, hidden = false, nextId = 0, time = 0, intersection;
  const frames = new Map(), idles = new Map(), renders = [], settings = {};
  window.requestAnimationFrame = callback => { const id = ++nextId; frames.set(id, callback); return id; };
  window.cancelAnimationFrame = id => frames.delete(id);
  window.requestIdleCallback = callback => { const id = ++nextId; idles.set(id, callback); return id; };
  window.cancelIdleCallback = id => idles.delete(id);
  window.IntersectionObserver = class { constructor(callback) { intersection = callback; } observe() {} disconnect() {} };
  window.matchMedia = query => ({matches: query.includes('reduced') ? reduced : short, addEventListener() {}});
  Object.defineProperty(window, 'innerHeight', {value: short ? 600 : 800});
  Object.defineProperty(window, 'innerWidth', {value: mobile ? 390 : 1280});
  Object.defineProperty(window, 'devicePixelRatio', {value: 2});
  Object.defineProperty(window, 'scrollY', {get: () => scroll});
  Object.defineProperty(window.document, 'hidden', {get: () => hidden});
  Object.defineProperty(window.navigator, 'connection', {value: {saveData}});
  // Device capability is a fixture input, independent of the CI runner's CPU count.
  Object.defineProperty(window.navigator, 'hardwareConcurrency', {value: cores});
  Object.defineProperty(root, 'offsetHeight', {value: 2400});
  const visual = root.querySelector('.scene-visual');
  Object.defineProperty(visual, 'clientWidth', {value: mobile ? 340 : 600});
  Object.defineProperty(visual, 'clientHeight', {value: 420});
  root.getBoundingClientRect = () => ({top: -scroll});
  const scrollTo = [];
  window.scrollTo = ({top}) => { scrollTo.push(top); scroll = top; window.dispatchEvent(new window.Event('scroll')); };
  const renderer = class {
    constructor(options) { settings.options = options; this.shadowMap = {}; }
    setPixelRatio(value) { settings.pixelRatio = value; }
    setSize() {}
    render(scene) { renders.push(scene.children.find(child => child.isGroup).rotation.y); }
    dispose() { settings.disposed = true; }
  };
  window.__THREE = {...THREE, WebGLRenderer: renderer};
  // Test real geometry and controller with a renderer spy, not a GPU or browser.
  window.eval(webgl ? script.replace('await import("./vendor/three.module.min.js")', 'window.__THREE') : script);
  function flush() {
    for (let i = 0; frames.size; i++) {
      assert.ok(i < 300, 'animation must settle instead of running forever');
      time += 17;
      const callbacks = [...frames.values()]; frames.clear();
      callbacks.forEach(callback => callback(time));
    }
  }
  async function load() {
    const callbacks = [...idles.values()]; idles.clear(); callbacks.forEach(callback => callback());
    await Promise.resolve(); flush();
  }
  return {window, root, frames, idles, renders, settings, scrollTo, flush, load,
    click: id => window.document.getElementById(id).click(),
    chapter: index => root.querySelector(`[data-chapter="${index}"]`).click(),
    intersect: value => intersection([{isIntersecting: value}]),
    visibility: value => { hidden = value; window.document.dispatchEvent(new window.Event('visibilitychange')); },
    session: value => window.document.dispatchEvent(new window.CustomEvent('hawkerflow:session', {detail: {signedIn: value}}))};
}

test('Reduced motion keeps the static illustration until 3D is explicitly enabled', async t => {
  const app = experience(t, {reduced: true}); app.flush();
  assert.equal(app.root.dataset.sceneState, 'static');
  assert.equal(app.idles.size, 0);
  assert.equal(app.window.document.getElementById('scene-motion').textContent, 'Enable 3D');
  app.chapter(1); app.flush();
  assert.equal(app.root.dataset.chapter, '1');
  app.click('scene-motion');
  // jsdom cannot import the browser module: exercise its real failure handler.
  await waitFor(() => app.root.dataset.sceneState === 'fallback');
  assert.ok(app.root.querySelector('.scene-fallback img[src="/static/bowl-fallback.svg"]'));
  assert.equal(app.window.document.getElementById('scene-turn').hidden, true);
  assert.equal(app.window.document.getElementById('scene-motion').hidden, true);
  app.chapter(2); app.flush();
  assert.equal(app.root.dataset.chapter, '2');
  assert.equal(app.root.querySelector('[data-story-panel="1"]').hidden, true);
  assert.equal(app.root.querySelector('[data-chapter="2"]').getAttribute('aria-current'), 'step');
});

test('Data saving avoids an automatic 3D download', t => {
  const app = experience(t, {saveData: true}); app.flush();
  assert.equal(app.idles.size, 0);
  assert.equal(app.root.dataset.sceneState, 'static');
});

test('Short screens switch chapters without a pinned scrolling jump', t => {
  const app = experience(t, {reduced: true, short: true});
  app.chapter(2); app.flush();
  assert.equal(app.root.dataset.chapter, '2');
  assert.deepEqual(app.scrollTo, []);
});

test('3D settles to zero queued frames; rotation, pause and lifecycle work', async t => {
  const app = experience(t, {webgl: true});
  await app.load();
  assert.equal(app.root.dataset.sceneState, 'ready');
  assert.equal(app.settings.pixelRatio, 1.25);
  assert.equal(app.frames.size, 0);
  const initial = app.renders.length;
  for (let i = 0; i < 20; i++) app.window.dispatchEvent(new app.window.Event('scroll'));
  assert.equal(app.frames.size, 1, 'scroll events share one pending frame');
  app.flush();
  assert.equal(app.renders.length, initial, 'no new GPU work for unchanged scroll');
  app.click('scene-turn'); app.flush();
  assert.ok(app.renders.length > initial);
  assert.equal(app.frames.size, 0);
  const pausedAngle = app.renders.at(-1);
  app.click('scene-motion'); app.chapter(2); app.flush();
  assert.equal(app.renders.at(-1), pausedAngle, 'pause freezes the scroll rotation');
  app.session(true); app.chapter(0);
  assert.equal(app.frames.size, 0);
  app.session(false); app.flush();
  app.visibility(true); app.click('scene-turn'); assert.equal(app.frames.size, 0);
  app.visibility(false); app.flush();
  app.intersect(false); app.chapter(1); assert.equal(app.frames.size, 0);
  app.intersect(true); app.flush();
  const pagehide = new app.window.Event('pagehide');
  Object.defineProperty(pagehide, 'persisted', {value: true});
  app.window.dispatchEvent(pagehide);
  assert.equal(app.settings.disposed, undefined, 'back/forward cache retains GPU resources');
  app.window.dispatchEvent(new app.window.Event('pageshow')); app.flush();
  assert.equal(app.frames.size, 0);
});

test('Mobile 3D uses a lower pixel budget and no antialiasing', async t => {
  const app = experience(t, {webgl: true, mobile: true}); await app.load();
  assert.equal(app.settings.pixelRatio, 1);
  assert.equal(app.settings.options.antialias, false);
});

test('Low-core desktop 3D uses the compact pixel budget and no antialiasing', async t => {
  const app = experience(t, {webgl: true, cores: 2}); await app.load();
  assert.equal(app.root.dataset.sceneState, 'ready');
  assert.equal(app.settings.pixelRatio, 1);
  assert.equal(app.settings.options.antialias, false);
});

test('Signing in collapses the experience and signing out restores the public page', async t => {
  const app = mockedApp('staff'); t.after(app.close);
  const events = [];
  app.document.addEventListener('hawkerflow:session', event => events.push(event.detail.signedIn));
  await login(app);
  assert.ok(app.document.body.classList.contains('is-authenticated'));
  assert.equal(app.id('workspace-role').textContent, 'Staff');
  assert.ok(events.includes(true));
  app.id('logout').click();
  assert.equal(app.document.body.classList.contains('is-authenticated'), false);
  assert.equal(events.at(-1), false);
});

test('The public page is concise and calls to action reach the sign-in form', () => {
  const dom = new JSDOM(html), doc = dom.window.document;
  assert.equal(doc.querySelector('.skip-link').getAttribute('href'), '#access');
  assert.ok(doc.querySelector('#access #login'));
  assert.equal(doc.querySelectorAll('.story-footnote, .scene-caption, #the-flow').length, 0);
  assert.ok(!doc.body.textContent.includes('INTERACTIVE ILLUSTRATION'));
  for (const button of doc.querySelectorAll('.story-copy a')) assert.equal(button.getAttribute('href'), '#access');
  assert.ok(doc.querySelector('script[type="module"][src^="/static/experience.js"]'));
  dom.window.close();
});
