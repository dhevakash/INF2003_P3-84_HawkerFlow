import test from 'node:test';
import assert from 'node:assert/strict';
import {mockedApp,login,view,fill,submit,waitFor} from './helpers.mjs';

test('Signed in clears after four seconds without erasing a newer error',async t=>{
 const app=mockedApp('staff');t.after(app.close);let expire;
 const original=app.window.setTimeout;
 app.window.setTimeout=(fn,delay,...args)=>delay===4000?(expire=fn,123):original(fn,delay,...args);
 await login(app);assert.equal(app.id('message').textContent,'Signed in.');assert.ok(expire);
 expire();assert.equal(app.id('message').textContent,'');
 app.id('logout').click();await login(app);
 await submit(app,'points-editor',{value:'80',reason:'Forged'});
 const error=app.id('message').textContent;expire();assert.equal(app.id('message').textContent,error);
});

test('History pages reach older results and branch/date filters reset the offset',async t=>{
 const app=mockedApp('staff');t.after(app.close);await login(app);
 app.mock.overrides.set('GET orders',request=>{
  const params=new URLSearchParams(request.path.split('?')[1]),offset=Number(params.get('offset')||0);
  return {items:[{order_id:offset+1,total:'5.00',created_at:'2026-11-01T12:00:00Z'}],total:125,offset,limit:25};
 });
 await view(app,'orders');
 const next=()=>[...app.id('results').querySelectorAll('button')].find(button=>button.textContent==='Next');
 next().click();await waitFor(()=>app.id('results').querySelector('.record-pager')?.textContent.includes('Showing 26'));
 assert.ok(app.requests('orders','GET').some(row=>row.path.includes('offset=25')));
 await submit(app,'record-filters',{branch_id:'1',start_date:'2026-11-01',end_date:'2026-11-20',limit:'50'});
 const latest=app.requests('orders','GET').at(-1).path;
 assert.match(latest,/offset=0/);assert.match(latest,/branch_id=1/);assert.match(latest,/limit=50/);assert.match(latest,/start_date=2026-11-01/);
});

test('Sentiment doughnut separates pending reviews, supports selection and opens filtered reviews',async t=>{
 const app=mockedApp('staff');t.after(app.close);await login(app);
 app.mock.overrides.set('GET analytics/mongo',()=>({monthly_ratings:[],sentiments:[{_id:'positive',count:3},{_id:'negative',count:1},{_id:'unanalysed',count:2}],
 branch_sentiments:[{_id:{branch_id:1,label:'positive'},count:3},{_id:{branch_id:1,label:'negative'},count:1}]}));
 await view(app,'analytics/mongo');
 const chart=app.id('results').querySelector('.sentiment-chart');assert.match(chart.textContent,/75.0%/);assert.match(chart.textContent,/2 reviews awaiting analysis/);
 const positive=chart.querySelector('circle[data-sentiment="positive"]');positive.dispatchEvent(new app.window.Event('click'));
 assert.match(chart.querySelector('.chart-readout').textContent,/3 reviews/);
 const drill=[...chart.querySelectorAll('button')].find(button=>button.textContent==='View selected reviews');assert.equal(drill.disabled,false);drill.click();
 await waitFor(()=>app.id('view-title').textContent==='Customer feedback');
 await waitFor(()=>app.requests('reviews','GET').some(row=>row.path.includes('sentiment=positive')));
});

test('Rating legend toggles visibility and chart markers support keyboard selection',async t=>{
 const app=mockedApp('staff');t.after(app.close);await login(app);
 app.mock.overrides.set('GET analytics/mongo',()=>({monthly_ratings:[{_id:{branch_id:1,month:'2026-11'},average_rating:4,reviews:3}]}));
 await view(app,'analytics/mongo');
 const chart=app.id('results').querySelector('.monthly-ratings'),toggle=chart.querySelector('.chart-legend-toggle'),group=chart.querySelector('g[data-branch-id="1"]');
 toggle.click();assert.equal(group.style.display,'none');assert.equal(toggle.getAttribute('aria-pressed'),'false');
 toggle.click();assert.equal(group.style.display,'');
 const point=group.querySelector('circle');point.dispatchEvent(new app.window.KeyboardEvent('keydown',{key:'Enter',bubbles:true,cancelable:true}));
 assert.match(chart.querySelector('.chart-readout').textContent,/4.00\/5 from 3 reviews/);
 assert.equal(point.classList.contains('selected-point'),true);
});

test('Sales bars open branch-filtered orders and report filters are sent to the server',async t=>{
 const app=mockedApp('staff');t.after(app.close);await login(app);
 app.mock.overrides.set('GET analytics/sql',()=>({branches:[{branch_id:1,branch:'Test kitchen',orders:3,revenue:15,revenue_rank:1}]}));
 await view(app,'analytics/sql');
 await submit(app,'record-filters',{branch_id:'1',start_date:'2026-11-01',end_date:'2026-11-20'});
 assert.match(app.requests('analytics/sql','GET').at(-1).path,/start_date=2026-11-01/);
 app.id('results').querySelector('.chart-bar-button').click();
 await waitFor(()=>app.id('view-title').textContent==='Orders');
 assert.ok(app.requests('orders','GET').some(row=>row.path.includes('branch_id=1')));
});
