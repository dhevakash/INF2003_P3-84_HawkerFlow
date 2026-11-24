import test from 'node:test';
import assert from 'node:assert/strict';
import {login, mockedApp, submit, view, waitFor, visible} from './helpers.mjs';

const stock = [
  {branch_id: 1, branch: 'North', ingredient_id: 1, ingredient: 'Rice', unit: 'g', quantity: '10.000', reorder_level: '12.000', is_low: true, status: 'Low stock', shortfall: '2.000'},
  {branch_id: 2, branch: 'South', ingredient_id: 2, ingredient: 'Oil', unit: 'ml', quantity: '20.000', reorder_level: '5.000', is_low: false, status: 'In stock', shortfall: '0.000'}
];

test('Staff can set a reorder warning and filter low stock without Admin correction controls', async t => {
  const app = mockedApp('staff'); t.after(app.close);
  app.mock.overrides.set('GET stock', () => stock);
  await login(app); await view(app, 'stock');
  assert.match(app.id('results').textContent, /1 at or below/);
  assert.equal(app.id('results').querySelectorAll('tr.low-stock').length, 1);
  assert.equal(app.id('results').textContent.includes('Edit stock'), false);
  const form = app.id('results').querySelector('tbody form');
  await submit(app, form, {reorder_level: '15.000'});
  assert.deepEqual(app.requests('stock/1/1/reorder-level', 'PUT')[0].body,
    {reorder_level: '15.000', expected_reorder_level: '12.000'});
  const filter = app.id('stock-low-only'); filter.checked = true; filter.dispatchEvent(new app.window.Event('change'));
  assert.equal(app.id('results').querySelectorAll('tbody tr').length, 1);
  assert.equal(app.id('results').querySelector('tbody').textContent.includes('South'), false);
});

test('Delivery retry keeps its key, and a separate identical delivery gets a new key', async t => {
  const app = mockedApp('staff'); t.after(app.close); await login(app); await view(app, 'stock');
  let fail = true;
  app.mock.overrides.set('POST stock/receipts', () => {
    if (fail) { fail = false; throw new Error('Lost connection'); }
    return {receipt_id: 72};
  });
  const data = {branch_id: '1', ingredient_id: '1', quantity: '3', reference: 'Delivery 42', note: 'Rice'};
  await submit(app, 'restock', data);
  assert.match(app.id('message').textContent, /Lost connection/);
  await submit(app, 'restock');
  assert.match(app.id('message').textContent, /Delivery recorded once/);
  await submit(app, 'restock', data);
  const calls = app.requests('stock/receipts');
  assert.equal(calls[0].body.request_key, calls[1].body.request_key);
  assert.notEqual(calls[1].body.request_key, calls[2].body.request_key);
  assert.equal(calls[0].body.reference, 'Delivery 42');
  assert.equal(calls[0].body.quantity, '3.000');
});

test('Forecast shows dates, units, explanation and no-usage state; filters request the chosen period', async t => {
  const app = mockedApp('staff'); t.after(app.close);
  const forecast = {as_of: '2026-11-18', usage_start: '2026-10-21', usage_end: '2026-11-17', lookback_days: 28, cover_days: 7,
    assumptions: 'Divide by all 28 days, including zero-sale days.',
    items: [{branch: 'North', ingredient: 'Rice', unit: 'g', quantity: '10.000', used: '0.000', average_daily_usage: '0.000000',
      estimated_days_remaining: null, suggested_restock: '2.000', orders_using_ingredient: 0, basis: 'Reorder threshold only'}]};
  app.mock.overrides.set('GET analytics/stock-forecast?lookback_days=28&cover_days=7', () => forecast);
  app.mock.overrides.set('GET branches', () => [{id: 1, name: 'North'}]);
  await login(app); await view(app, 'analytics/stock-forecast');
  await waitFor(() => app.id('results').textContent.includes('How is this calculated?'));
  assert.match(app.id('results').textContent, /No recorded sales/);
  assert.match(app.id('results').textContent, /2026-10-21/);
  assert.match(app.id('results').textContent, /No recent usage/);
  app.mock.overrides.set('GET analytics/stock-forecast?branch_id=1&lookback_days=90&cover_days=14', () => ({...forecast, lookback_days: 90, cover_days: 14}));
  await submit(app, 'forecast-filters', {branch_id: '1', lookback_days: '90', cover_days: '14'});
  assert.equal(app.requests('analytics/stock-forecast?branch_id=1&lookback_days=90&cover_days=14', 'GET').length, 1);
  assert.equal(app.id('forecast-filters').elements.branch_id.value, '1');
});

test('Customer has no forecast controls and forged submission makes no forecast request', async t => {
  const app = mockedApp('customer'); t.after(app.close); await login(app);
  assert.equal(visible(app.document.querySelector('[data-view="analytics/stock-forecast"]')), false);
  await submit(app, 'forecast-filters');
  assert.equal(app.mock.requests.some(request => request.path.startsWith('analytics/stock-forecast')), false);
  assert.match(app.id('message').textContent, /not allowed/);
});
