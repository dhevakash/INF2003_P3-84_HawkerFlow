import test from 'node:test';
import assert from 'node:assert/strict';
import {mockedApp,login,view,waitFor} from './helpers.mjs';

async function page(t) {const app=mockedApp('staff');t.after(app.close);await login(app);return app;}

// Deliberately small UI fixture; actual dataset measurements are saved separately.
const yelpFixture=()=>({total:30,evaluated:30,rules:{food_quality:'\\bfood\\b',value:'\\bvalue\\b'},
 distribution:[{_id:'positive',count:20},{_id:'neutral',count:10}],ground_truth:[{_id:'positive',count:30}],
 confusion:[{_id:{expected:'positive',predicted:'positive'},count:20}],outcomes:[{_id:'correct',count:20}],
 metrics:{accuracy:2/3,neutral_prediction_rate:1/3,macro_average:{precision:.5,recall:1/3,f1:.4},per_class:{positive:{precision:1,recall:2/3,f1:.8,support:30}}},
 themes:[{_id:'food_quality',count:15}],operational:{total:2,themes:[{_id:'food_quality',count:1}],sources:[{_id:'synthetic_purchase',count:2}]},
 items:[{source_row:1,text:'<img src=x onerror=alert(1)> food',expected:'positive',predicted:'positive',themes:['food_quality']} ]});

test('Yelp is separate, shows metrics and themes, and matrix drill-down uses both labels',async t=>{
 const app=await page(t);app.mock.overrides.set('GET analytics/yelp',()=>yelpFixture());
 await view(app,'analytics/mongo');const section=app.id('results').querySelector('.external-insights');
 assert.match(section.textContent,/Real-world UCI Yelp/);assert.match(section.textContent,/66.7%/);
 assert.match(section.textContent,/synthetic_purchase: 2/);assert.match(section.textContent,/50.0%/);
 assert.equal(section.querySelector('img'),null);
 section.querySelector('[aria-label="Inspect positive truth, neutral prediction: 0 reviews"]').click();
 await waitFor(()=>app.requests('analytics/yelp','GET').length===2 && !section.querySelector('.loading'));
 const url=new URL('http://test/'+app.requests('analytics/yelp','GET').at(-1).path);
 assert.equal(url.searchParams.get('expected'),'positive');assert.equal(url.searchParams.get('predicted'),'neutral');
 assert.equal(url.searchParams.get('offset'),'0');
});

test('Yelp pagination, filters and reset preserve read-only access',async t=>{
 const app=await page(t);app.mock.overrides.set('GET analytics/yelp',()=>yelpFixture());await view(app,'analytics/mongo');
 const section=app.id('results').querySelector('.external-insights');
 const button=text=>[...section.querySelectorAll('button')].find(b=>b.textContent===text);
 assert.equal(button('Previous Yelp page').disabled,true);button('Next Yelp page').click();
 await waitFor(()=>app.requests('analytics/yelp','GET').length===2 && !section.querySelector('.loading'));
 assert.match(app.requests('analytics/yelp','GET').at(-1).path,/offset=25/);
 const form=section.querySelector('form');form.elements.namedItem('theme').value='value';form.elements.namedItem('text').value='cheap';
 form.dispatchEvent(new app.window.Event('submit',{bubbles:true,cancelable:true}));
 await waitFor(()=>app.requests('analytics/yelp','GET').length===3 && !section.querySelector('.loading'));
 assert.match(app.requests('analytics/yelp','GET').at(-1).path,/theme=value/);assert.match(app.requests('analytics/yelp','GET').at(-1).path,/offset=0/);
 button('Reset Yelp filters').click();await waitFor(()=>app.requests('analytics/yelp','GET').length===4);
 assert.ok(!app.requests('analytics/yelp','GET').at(-1).path.includes('theme='));
 assert.equal(app.requests('analytics/yelp','POST').length,0);
});

test('Yelp empty and unavailable states keep HawkerFlow usable',async t=>{
 const app=await page(t);app.mock.overrides.set('GET analytics/yelp',()=>({...yelpFixture(),total:0,evaluated:0,metrics:null,items:[]}));
 await view(app,'analytics/mongo');assert.match(app.id('results').textContent,/No evaluated reviews/);
 app.mock.overrides.set('GET analytics/yelp',()=>({status:503,data:{detail:'Unavailable'}}));
 await view(app,'menu');await view(app,'analytics/mongo');
 assert.match(app.id('results').textContent,/HawkerFlow feedback remains available/);
 assert.ok(app.id('results').querySelector('.monthly-ratings'));
});

test('Late Yelp results cannot restore a departed private view',async t=>{
 const app=await page(t);let resolve;
 app.mock.overrides.set('GET analytics/yelp',()=>new Promise(done=>{resolve=done;}));
 app.document.querySelector('[data-view="analytics/mongo"]').click();await waitFor(()=>!!resolve);
 await view(app,'menu');resolve(yelpFixture());await new Promise(done=>setImmediate(done));
 assert.equal(app.id('results').querySelector('.external-insights'),null);
});

test('Sentiment drill-down stays disabled until a category is selected',async t=>{
 const app=await page(t);
 app.mock.overrides.set('GET analytics/mongo',()=>({monthly_ratings:[],sentiments:[{_id:'positive',count:2}]}));
 await view(app,'analytics/mongo');
 const chart=app.id('results').querySelector('.sentiment-chart');
 const drill=chart.querySelector('.actions button');
 assert.equal(drill.disabled,true);
 drill.dispatchEvent(new app.window.MouseEvent('mouseover',{bubbles:true}));
 assert.equal(drill.disabled,true);
 chart.querySelector('button[data-sentiment="positive"]').click();
 assert.equal(drill.disabled,false);
 assert.match(chart.textContent,/Positive: 2 reviews/);
});

test('Sales chart sorts revenue, preserves shared ranks and shows exact SGD values',async t=>{
 const app=await page(t);
 app.mock.overrides.set('GET analytics/sql',()=>({branches:[
  {branch_id:2,branch:'Bedok',orders:3,revenue:'50.25',revenue_rank:2},
  {branch_id:1,branch:'Adam Road',orders:4,revenue:'100.50',revenue_rank:1},
  {branch_id:3,branch:'Amoy',orders:5,revenue:'100.50',revenue_rank:1},
  {branch_id:4,branch:'No sales',orders:0,revenue:'0.00',revenue_rank:3}],items:[],above_average_customers:[]}));
 await view(app,'analytics/sql');
 const rows=[...app.id('results').querySelectorAll('.branch-bars li')];
 assert.deepEqual(rows.map(row=>Number(row.dataset.branchId)),[1,3,2,4]);
 assert.deepEqual(rows.map(row=>row.querySelector('.branch-rank').textContent),['#1','#1','#2','#3']);
 assert.equal(rows[2].querySelector('.branch-bar-fill').style.width,'50%');
 assert.equal(rows[3].querySelector('.branch-bar-fill').style.width,'0%');
 assert.match(rows[0].textContent,/100.50/);
 assert.match(app.id('results').textContent,/after points discounts/);
 assert.equal(app.id('results').querySelectorAll('.chart-data tbody tr').length,4);
});

test('Zero and absent sales have honest empty states without invalid chart widths',async t=>{
 const app=await page(t);
 app.mock.overrides.set('GET analytics/sql',()=>({branches:[{branch_id:1,branch:'Adam',orders:0,revenue:0,revenue_rank:1}]}));
 await view(app,'analytics/sql');
 assert.match(app.id('results').textContent,/All branch revenues are zero/);
 assert.equal(app.id('results').querySelector('.branch-bar-fill').style.width,'0%');
 app.mock.overrides.set('GET analytics/sql',()=>({branches:[]}));await view(app,'menu');await view(app,'analytics/sql');
 assert.match(app.id('results').textContent,/No branch sales data yet/);
});

test('Monthly chart uses named branches and rating scale; exact averages and counts remain accessible',async t=>{
 const app=await page(t);
 app.mock.overrides.set('GET branches',()=>[{id:1,name:'Adam Road'},{id:2,name:'Bedok'}]);
 app.mock.overrides.set('GET analytics/mongo',()=>({monthly_ratings:[
  {_id:{branch_id:1,month:'2026-01'},average_rating:1,reviews:2},
  {_id:{branch_id:1,month:'2026-02'},average_rating:5,reviews:4},
  {_id:{branch_id:2,month:'2026-01'},average_rating:3,reviews:1},
  {_id:{branch_id:2,month:'2026-02'},average_rating:4,reviews:3}],negative_tags:[{_id:'waiting-time',count:2}]}));
 await view(app,'analytics/mongo');
 const svg=app.id('results').querySelector('svg[role="img"]');assert.ok(svg);
 assert.equal(svg.querySelectorAll('circle').length,4);
 assert.equal(svg.querySelector('[data-branch-id="1"] circle').getAttribute('cy'),'250');
 assert.equal(svg.querySelectorAll('[data-branch-id="1"] circle')[1].getAttribute('cy'),'30');
 assert.match(svg.querySelector('[data-branch-id="1"] path').getAttribute('d'),/ L /);
 assert.match(app.id('results').querySelector('.chart-legend').textContent,/Adam Road.*Bedok/);
 assert.match(svg.textContent,/1.00\/5 from 2 reviews/);
 assert.match(app.id('results').textContent,/UTC review dates/);
 assert.equal(app.id('results').querySelectorAll('.chart-data tbody tr').length,4);
 assert.match(app.id('results').textContent,/waiting-time/);
});

test('Missing months break the line and a single month renders real markers',async t=>{
 const app=await page(t);
 app.mock.overrides.set('GET analytics/mongo',()=>({monthly_ratings:[
  {_id:{branch_id:1,month:'2026-01'},average_rating:2,reviews:1},
  {_id:{branch_id:1,month:'2026-03'},average_rating:4,reviews:1}]}));
 await view(app,'analytics/mongo');
 const path=app.id('results').querySelector('path').getAttribute('d');
 assert.equal((path.match(/M /g)||[]).length,2);assert.ok(!path.includes('L '));
 assert.match(app.id('results').querySelector('svg').textContent,/Feb 2026/);
 app.mock.overrides.set('GET analytics/mongo',()=>({monthly_ratings:[{_id:{branch_id:1,month:'2026-03'},average_rating:4,reviews:1}]}));
 await view(app,'menu');await view(app,'analytics/mongo');
 assert.match(app.id('results').textContent,/Only one month/);
 assert.equal(app.id('results').querySelector('circle').getAttribute('cx'),'428');
});

test('Empty feedback is explained and untrusted branch labels stay text',async t=>{
 const app=await page(t);
 app.mock.overrides.set('GET analytics/mongo',()=>({monthly_ratings:[]}));await view(app,'analytics/mongo');
 assert.match(app.id('results').textContent,/No monthly reviews yet/);
 app.mock.overrides.set('GET branches',()=>[{id:1,name:'<img src=x onerror=alert(1)>'}]);
 app.mock.overrides.set('GET analytics/mongo',()=>({monthly_ratings:[{_id:{branch_id:1,month:'2026-03'},average_rating:4,reviews:1}]}));
 await view(app,'menu');await view(app,'analytics/mongo');
 assert.equal(app.id('results').querySelector('img,script'),null);
 assert.ok(app.id('results').textContent.includes('<img'));
});

test('Customer cannot request chart reports; a delayed branch lookup cannot overwrite navigation',async t=>{
 const customer=mockedApp('customer');t.after(customer.close);await login(customer);customer.document.querySelector('[data-view="analytics/sql"]').click();await new Promise(done=>setImmediate(done));
 assert.equal(customer.requests('analytics/sql','GET').length,0);
 const app=await page(t);let resolve;
 app.mock.overrides.set('GET analytics/mongo',()=>({monthly_ratings:[]}));
 app.mock.overrides.set('GET branches',()=>new Promise(done=>{resolve=done;}));
 app.document.querySelector('[data-view="analytics/mongo"]').click();await waitFor(()=>resolve);
 await view(app,'menu');resolve([{id:1,name:'Private branch'}]);
 await new Promise(done=>setImmediate(done));
 assert.equal(app.id('view-title').textContent,'Menu');
 assert.equal(app.id('results').querySelector('.report-chart'),null);
});
