import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {mockedApp,login,view,waitFor} from './helpers.mjs';
const css=await readFile(new URL('../../app/static/style.css',import.meta.url),'utf8');
const key=(app,name,shiftKey=false)=>app.document.dispatchEvent(new app.window.KeyboardEvent('keydown',{key:name,shiftKey,bubbles:true,cancelable:true}));
async function mobile(t) {
 const app=mockedApp('staff');t.after(app.close);
 Object.defineProperty(app.window,'innerWidth',{value:390,configurable:true});
 app.window.dispatchEvent(new app.window.Event('resize'));await login(app);return app;
}

test('Desktop hamburger collapses and reopens navigation without losing the selected page',async t=>{
 const app=mockedApp('staff');t.after(app.close);await login(app);await view(app,'orders');
 assert.equal(app.id('sidebar-toggle').hidden,false);
 assert.equal(app.id('sidebar-toggle').getAttribute('aria-expanded'),'true');
 app.id('sidebar-toggle').click();
 assert.equal(app.id('workspace-sidebar').inert,true);
 assert.equal(app.document.body.dataset.sidebarOpen,'false');
 assert.equal(app.id('view-title').textContent,'Orders');
 assert.equal(app.document.querySelector('.workspace-content').inert,false);
 app.id('sidebar-toggle').click();
 assert.equal(app.id('workspace-sidebar').getAttribute('aria-hidden'),'false');
 assert.equal(app.id('sidebar-toggle').getAttribute('aria-expanded'),'true');
});

test('Mobile drawer opens with focus, traps Tab and closes with Escape or outside tap',async t=>{
 const app=await mobile(t);
 assert.equal(app.document.body.dataset.sidebarOpen,'false');
 app.id('sidebar-toggle').click();
 assert.equal(app.id('workspace-sidebar').getAttribute('aria-modal'),'true');
 assert.equal(app.id('workspace-sidebar').getAttribute('role'),'dialog');
 assert.equal(app.id('sidebar-backdrop').hidden,false);
 assert.equal(app.document.activeElement,app.id('sidebar-close'));
 assert.equal(app.document.querySelector('.workspace-content').inert,true);
 const controls=[...app.id('workspace-sidebar').querySelectorAll('button')].filter(button=>!button.closest('[hidden]'));
 controls.at(-1).focus();key(app,'Tab');assert.equal(app.document.activeElement,controls[0]);
 key(app,'Tab',true);assert.equal(app.document.activeElement,controls.at(-1));
 key(app,'Escape');
 assert.equal(app.id('sidebar-toggle').getAttribute('aria-expanded'),'false');
 assert.equal(app.document.activeElement,app.id('sidebar-toggle'));
 assert.equal(app.document.querySelector('.workspace-content').inert,false);
 assert.equal(app.document.querySelector('.site-header').inert,false);
 app.id('sidebar-toggle').click();app.id('sidebar-backdrop').click();
 assert.equal(app.id('sidebar-backdrop').hidden,true);
 assert.equal(app.document.body.classList.contains('navigation-modal'),false);
});

test('Selecting a page closes the mobile drawer; sign-out restores background controls',async t=>{
 const app=await mobile(t);app.id('sidebar-toggle').click();await view(app,'stock');
 assert.equal(app.id('sidebar-toggle').getAttribute('aria-expanded'),'false');
 assert.equal(app.document.activeElement,app.id('view-title'));
 assert.equal(app.id('workspace-sidebar').hasAttribute('aria-modal'),false);
 app.id('sidebar-toggle').click();app.id('logout').click();
 assert.equal(app.id('sidebar-toggle').hidden,true);
 assert.equal(app.id('sidebar-backdrop').hidden,true);
 assert.equal(app.document.querySelector('.workspace-content').inert,false);
 assert.equal(app.document.body.classList.contains('navigation-modal'),false);
});

test('Resizing out of mobile removes modal state and restores the desktop sidebar',async t=>{
 const app=await mobile(t);app.id('sidebar-toggle').click();
 Object.defineProperty(app.window,'innerWidth',{value:1280,configurable:true});app.window.dispatchEvent(new app.window.Event('resize'));
 assert.equal(app.document.body.dataset.sidebarOpen,'true');
 assert.equal(app.id('sidebar-backdrop').hidden,true);
 assert.equal(app.document.querySelector('.workspace-content').inert,false);
 assert.equal(app.id('workspace-sidebar').hasAttribute('aria-modal'),false);
});

test('Forecast prose stays outside table scroll regions and descriptive cells keep whole words',async t=>{
 const app=mockedApp('staff');t.after(app.close);await login(app);
 app.mock.overrides.set('GET analytics/stock-forecast?lookback_days=28&cover_days=7',()=>({usage_start:'2026-10-27',usage_end:'2026-11-23',as_of:'2026-11-24',lookback_days:28,cover_days:7,assumptions:'Worked example',items:[
 {branch:'Adam Road Kitchen',ingredient:'Rice',unit:'g',quantity:'1490.881',used:'0.000',average_daily_usage:'0.000000',estimated_days_remaining:null,suggested_restock:'0.000',basis:'No recent usage; reorder threshold only',orders_using_ingredient:0}]}));
 await view(app,'analytics/stock-forecast');
 assert.equal(app.id('results').classList.contains('table-wrap'),false);
 const table=app.id('results').querySelector('table');assert.ok(table);
 assert.equal(table.parentElement.classList.contains('data-table-scroll'),true);
 assert.equal(table.parentElement.tabIndex,0);
 assert.equal(app.id('results').querySelector('.forecast-notice').closest('.table-wrap'),null);
 assert.equal(table.querySelector('[data-column="branch"]').textContent,'branch');
 assert.match(table.querySelector('td[data-column="basis"]').textContent,/No recent usage/);
 assert.equal(table.querySelector('td[data-column="current_stock"]').classList.contains('numeric-cell'),true);
 assert.match(css,/td\s*\{\s*overflow-wrap: normal;/);
 assert.match(css,/\[data-column="basis"\]/);
 assert.match(css,/prefers-reduced-motion/);
});
