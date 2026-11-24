import test from 'node:test';
import assert from 'node:assert/strict';
import {mockedApp,login,view,fill,submit,beginSubmit,idle,waitFor} from './helpers.mjs';

async function page(t,role='staff') {
  const app=mockedApp(role);t.after(app.close);
  app.mock.overrides.set('GET menu',()=>[
    {id:1,name:'Chicken Rice',price:'5.50',active:true},
    {id:2,name:'Noodles',price:'4.20',active:true},
    {id:3,name:'Unavailable dish',price:'9.00',active:false}]);
  await login(app);await view(app,'orders');
  return app;
}
function add(app,id,quantity='1') {
  fill(app,'checkout',{menu_item_id:String(id),quantity});app.id('cart-add').click();
}
function quantity(app,id,value) {
  const input=app.id('cart-items').querySelector(`[data-item-id="${id}"] input`);
  input.value=value;input.dispatchEvent(new app.window.Event('input',{bubbles:true}));
}

test('Named selectors, repeated dishes, quantity edits, removal and exact money totals',async t=>{
  const app=await page(t);
  assert.match(app.id('checkout').textContent,/Test kitchen/);
  assert.match(app.id('checkout').textContent,/Buyer/);
  assert.ok(!app.id('checkout').elements.menu_item_id.textContent.includes('Unavailable dish'));
  fill(app,'checkout',{branch_id:'1',customer_id:'1'});
  add(app,1);add(app,2,'2');add(app,1);
  assert.equal(app.id('cart-items').querySelectorAll('tbody tr').length,2);
  assert.equal(app.id('cart-subtotal').textContent,'$19.40');
  quantity(app,1,'3');
  fill(app,'checkout',{redeem_points:'100'});
  app.id('checkout').elements.redeem_points.dispatchEvent(new app.window.Event('input'));
  assert.equal(app.id('cart-total').textContent,'$23.90');
  assert.match(app.id('checkout-points').textContent,/100 points/);
  app.id('cart-items').querySelector('[data-item-id="2"] button').click();
  assert.equal(app.id('cart-subtotal').textContent,'$16.50');
  assert.equal(app.id('cart-total').textContent,'$15.50');
  app.id('cart-clear').click();
  assert.equal(app.id('cart-subtotal').textContent,'$0.00');
  assert.equal(app.id('checkout-complete').disabled,true);
});

test('One multi-item request completes the sale, opens receipt and clears the cart',async t=>{
  const app=await page(t);
  fill(app,'checkout',{branch_id:'1',customer_id:'1',redeem_points:'100'});
  add(app,2,'2');add(app,1);
  assert.equal(app.id('checkout-complete').disabled,false);
  await submit(app,'checkout');
  const [request]=app.requests('orders');
  assert.deepEqual(request.body.lines,[{menu_item_id:1,quantity:1},{menu_item_id:2,quantity:2}]);
  assert.equal(request.body.redeem_points,100);
  assert.equal(request.body.branch_id,1);
  assert.equal(app.id('cart-items').querySelectorAll('tbody tr').length,0);
  assert.equal(app.id('receipt').open,true);
  assert.match(app.id('message').textContent,/Order 99/);
});

test('Invalid and empty carts, quantities and excessive points send no sale',async t=>{
  const app=await page(t);
  fill(app,'checkout',{branch_id:'1',customer_id:'1'});
  await submit(app,'checkout');assert.equal(app.requests('orders').length,0);
  for(const invalid of ['0','101','1.5','1e2','-1','']) { add(app,1,invalid);assert.equal(app.id('cart-items').querySelectorAll('tbody tr').length,0); }
  add(app,1);
  for(const invalid of ['0','101','1.5','1e2','']) {
    quantity(app,1,invalid);await submit(app,'checkout');assert.equal(app.requests('orders').length,0);
  }
  quantity(app,1,'1');
  for(const invalid of ['101','1.5','1e2','-1','']) {
    fill(app,'checkout',{redeem_points:invalid});await submit(app,'checkout');assert.equal(app.requests('orders').length,0);
  }
});

test('Ambiguous connection failure locks the bill and retries exactly the same sale',async t=>{
  const app=await page(t);let first=true;
  app.mock.overrides.set('POST orders',()=>{if(first){first=false;throw new Error('Connection lost');}return {order_id:99};});
  fill(app,'checkout',{branch_id:'1',customer_id:'1'});add(app,1);add(app,2);
  await submit(app,'checkout');
  assert.equal(app.id('cart-add').disabled,true);
  assert.equal(app.id('checkout').elements.customer_id.disabled,true);
  assert.equal(app.id('checkout-complete').disabled,false);
  assert.match(app.id('cart-status').textContent,/unknown/);
  await view(app,'menu');await view(app,'orders');
  await submit(app,'checkout');
  const requests=app.requests('orders');assert.equal(requests.length,2);
  assert.deepEqual(requests[0].body,requests[1].body);
  assert.equal(app.id('cart-items').querySelectorAll('tbody tr').length,0);
});

test('Server rejection retains editable bill; double submission sends only one request',async t=>{
  const app=await page(t);
  app.mock.overrides.set('POST orders',()=>({status:409,data:{detail:'Insufficient stock'}}));
  fill(app,'checkout',{branch_id:'1',customer_id:'1'});add(app,1);add(app,2);
  await submit(app,'checkout');
  assert.equal(app.id('cart-items').querySelectorAll('tbody tr').length,2);
  assert.equal(app.id('cart-add').disabled,false);
  assert.equal(app.id('checkout-complete').disabled,false);
  let resolve;
  app.mock.overrides.set('POST orders',()=>new Promise(done=>{resolve=done;}));
  const form=beginSubmit(app,'checkout');await waitFor(()=>resolve);
  beginSubmit(app,'checkout');
  assert.equal(app.requests('orders').length,2);
  assert.equal(app.id('checkout').elements.customer_id.disabled,true);
  resolve({order_id:99});await idle(form);
});

test('Logout removes cart data; customers cannot forge a checkout',async t=>{
  const staff=await page(t);add(staff,1);staff.id('logout').click();
  assert.equal(staff.id('cart-items').querySelectorAll('tbody tr').length,0);
  assert.equal(staff.id('checkout').elements.customer_id.options.length,1);
  const customer=await page(t,'customer');
  await submit(customer,'checkout');
  assert.equal(customer.requests('orders').length,0);
  assert.equal(customer.requests('customers','GET').length,0);
});
