(() => {
  'use strict';
  // Browser authentication uses an HTTP-only, same-site cookie; no JWT is stored in JavaScript.
  let token = null, principal = null, currentView = 'menu', pendingSale = null, pendingDelivery = null;
  let sessionVersion = 0, viewVersion = 0;
  let signInMessageTimer = null;
  let stockRows = [];
  let recipeRows = [], recipeMenu = [], recipeIngredients = [], recipeBase = null;
  let loyaltyBalances = [];
  let accountRows = [], accountFilter = 'active';
  let saleMenu = [], saleCustomers = [], saleBranches = [], saleLines = new Map(), saleCatalogReady = false;
  const recordStates = new Map();
  const PAGE_VIEWS = new Set(['orders', 'stock/movements', 'loyalty', 'reviews', 'reviews/shared']);
  const REPORT_VIEWS = new Set(['analytics/sql', 'analytics/mongo']);
  const MAX_POINTS = 2147483647;
  const byId = id => document.getElementById(id);
  const sessionChannel = window.BroadcastChannel ? new BroadcastChannel('hawkerflow-session') : null;
  sessionChannel?.addEventListener('message', event => {
    if (event.data === 'logout') endSession();
  });
  const OPERATIONS = ['admin', 'staff'], REVIEWERS = ['admin', 'customer'];
  const ROLES = ['admin', 'staff', 'customer'];
  const sidebarMedia = window.matchMedia?.('(max-width: 900px)');
  let sidebarOpen = false;
  const compactSidebar = () => sidebarMedia ? sidebarMedia.matches : window.innerWidth <= 900;
  function sidebarState(open, focus = false) {
    const sidebar = byId('workspace-sidebar'), toggle = byId('sidebar-toggle');
    sidebarOpen = Boolean(open && principal);
    const modal = sidebarOpen && compactSidebar();
    document.body.dataset.sidebarOpen = String(sidebarOpen);
    document.body.classList.toggle('navigation-modal', modal);
    toggle.hidden = !principal; toggle.setAttribute('aria-expanded', String(sidebarOpen));
    toggle.setAttribute('aria-label', sidebarOpen ? 'Close navigation' : 'Open navigation');
    sidebar.inert = !sidebarOpen; sidebar.setAttribute('aria-hidden', String(!sidebarOpen));
    if (modal) { sidebar.setAttribute('role', 'dialog'); sidebar.setAttribute('aria-modal', 'true'); }
    else { sidebar.removeAttribute('role'); sidebar.removeAttribute('aria-modal'); }
    byId('sidebar-backdrop').hidden = !modal;
    for (const element of document.querySelectorAll('.workspace-content, .site-header, .site-footer')) element.inert = modal;
    if (focus) {
      if (modal) byId('sidebar-close').focus({preventScroll: true});
      else if (!sidebarOpen && principal) toggle.focus({preventScroll: true});
    }
  }
  const VIEWS = {
    menu: ['Menu', ROLES], orders: ['Orders', ROLES], stock: ['Stock', OPERATIONS],
    'analytics/stock-forecast': ['Stock forecast', OPERATIONS],
    recipes: ['Recipes', OPERATIONS], 'stock/movements': ['Stock movements', OPERATIONS],
    customers: ['Customers', OPERATIONS], loyalty: ['Points history', ROLES],
    reviews: ['My feedback', ROLES], 'reviews/shared': ['Others\u2019 feedback', ROLES],
    'analytics/sql': ['Sales insights', OPERATIONS],
    'analytics/mongo': ['Feedback insights', OPERATIONS],
    'profiles/me': ['My preferences', ['customer']], profiles: ['Customer preferences', ['admin']],
    accounts: ['Accounts', ['admin']]
  };
  class Cancelled extends Error {}
  const allowed = roles => principal !== null && roles.includes(principal.role);
  const values = form => Object.fromEntries(new FormData(form));
  const field = (form, name) => form.elements.namedItem(name);
  const labels = value => value.split(',').map(item => item.trim()).filter(Boolean);
  const titleCase = value => value[0].toUpperCase() + value.slice(1);
  // Backend sends money as preformatted strings like "5.00"; show them with a currency sign.
  const money = value => '$' + value;
  const formatDate = iso => { const date = new Date(iso); return isNaN(date) ? iso : date.toLocaleString(); };
  function node(tag, text, className) {
    const element = document.createElement(tag);
    if (text !== undefined) element.textContent = text;
    if (className) element.className = className;
    return element;
  }
  function message(text, error = false) {
    clearTimeout(signInMessageTimer);
    byId('message').textContent = text;
    byId('message').className = error ? 'error' : 'success';
    if (!error && text === 'Signed in.') signInMessageTimer = setTimeout(() => {
      if (byId('message').textContent === text) byId('message').textContent = '';
    }, 4000);
  }
  function resetEditor(target) {
    const form = typeof target === 'string' ? byId(target) : target;
    // A control named "id" shadows form.id in browsers. Read the attribute instead.
    const id = form.getAttribute('id');
    form.reset();
    if (id === 'checkout') clearCheckout();
    if (id === 'account-editor') updateAccountCreateRole();
    if (id === 'account-details' || id === 'account-password') {
      byId(id + '-card').hidden = true; byId(id + '-context').textContent = '';
    }
    if (id === 'account-search') accountFilter = 'active';
    if (id === 'review-editor') {
      field(form, 'order_id').readOnly = false;
      byId('review-editor-title').textContent = 'Review a purchase';
    }
    if (id === 'menu-editor') byId('menu-editor-title').textContent = 'Add a menu item';
    if (id === 'customer-editor') byId('customer-editor-title').textContent = 'Add a customer record';
    if (id === 'stock-editor' || id === 'restock') resetStockChoices(form);
    if (id === 'recipe-editor') {
      recipeBase = null;
      setChoices(field(form, 'menu_item_id'), new Map(recipeMenu.map(item =>
        [item.id, item.name + (item.active ? '' : ' (unavailable)')])), 'Choose a menu item');
      byId('recipe-components').replaceChildren();
      byId('recipe-editor-context').textContent = 'Choose a menu item to load or create its recipe.';
    }
    if (id === 'points-editor') {
      setChoices(field(form, 'customer_id'), new Map(loyaltyBalances.map(customer =>
        [customer.id, customer.name + ' · ' + customer.points + ' points'])), 'Choose a customer');
      field(form, 'action').value = 'edit'; updatePointsSelection();
    }
  }
  function updatePointsSelection(clearReason = true) {
    const form = byId('points-editor'), remove = field(form, 'action').value === 'remove';
    const customer = loyaltyBalances.find(customer => String(customer.id) === field(form, 'customer_id').value);
    field(form, 'expected_points').value = customer ? customer.points : '';
    field(form, 'value').value = customer && !remove ? customer.points : '';
    field(form, 'value').disabled = !customer; field(form, 'reason').disabled = !customer;
    if (clearReason) field(form, 'reason').value = '';
    byId('points-value-label').textContent = remove ? 'Points to remove' : 'New total points';
    byId('points-current-balance').textContent = customer ? customer.name + ' (ID ' + customer.id +
      ') · Available balance: ' + customer.points + ' points.' :
      'Choose a customer here, or use Edit points / Remove points in the history below.';
  }
  function choosePointsCustomer(customer, remove, suggestedAmount) {
    const form = byId('points-editor');
    field(form, 'customer_id').value = String(customer.id); field(form, 'action').value = remove ? 'remove' : 'edit';
    updatePointsSelection();
    if (remove && suggestedAmount > 0) field(form, 'value').value = suggestedAmount;
    focusEditor('points-editor'); field(form, 'value').focus();
  }
  function renderLoyalty(data, target) {
    const originals = new Map(data.map(entry => [String(entry.adjustment_id ? 'A'+entry.adjustment_id : entry.id), entry]));
    const rows = data.map(entry => ({id: entry.adjustment_id ? 'A'+entry.adjustment_id : entry.id,
      customer_id: entry.customer_id, order_id: entry.order_id ?? '', kind: entry.kind, delta: entry.delta}));
    render(rows, target, allowed(['admin']) ? (row, cell) => {
      const entry = originals.get(String(row.id));
      const customer = loyaltyBalances.find(customer => customer.id === row.customer_id);
      if (customer) {
        const controls = node('div', undefined, 'actions');
        controls.append(action('Edit points', () => run(['admin'], () => choosePointsCustomer(customer, false))));
        const remove = action('Remove points', () => run(['admin'], () => choosePointsCustomer(customer, true, entry.delta)), 'danger');
        remove.disabled = customer.points === 0; controls.append(remove); cell.append(controls);
      }
      if (entry.adjustment_id) {
        const details = node('details', undefined, 'points-audit');
        details.append(node('summary', 'Correction details'),
          node('p', 'Balance: ' + entry.previous_points + ' → ' + entry.points + '. Admin ID: ' + entry.actor_user_id + '.'),
          node('p', entry.reason), node('p', 'Recorded: ' + entry.created_at));
        cell.append(details);
      }
    } : undefined);
  }
  function clearRecipeCache() {
    recipeRows = []; recipeMenu = []; recipeIngredients = []; recipeBase = null;
  }
  function addRecipeIngredient(component = {}) {
    const row = node('div', undefined, 'recipe-row'); row.dataset.recipeComponent = '';
    const ingredientLabel = node('label', 'Ingredient'), select = node('select');
    select.name = 'ingredient_id'; select.required = true;
    setChoices(select, new Map(recipeIngredients.map(ingredient => [ingredient.id, ingredient.name])), 'Choose an ingredient');
    select.value = component.ingredient_id ? String(component.ingredient_id) : '';
    ingredientLabel.append(select);
    const quantityLabel = node('label'), caption = node('span', 'Quantity per serving'), quantity = node('input');
    quantity.name = 'quantity'; quantity.type = 'text'; quantity.inputMode = 'decimal';
    quantity.pattern = '[0-9]+([.][0-9]{1,3})?'; quantity.maxLength = 15; quantity.required = true;
    quantity.value = component.quantity ?? '';
    installStockDecimalInput(quantity);
    const updateUnit = () => {
      const ingredient = recipeIngredients.find(item => String(item.id) === select.value);
      caption.textContent = 'Quantity per serving' + (ingredient ? ' (' + ingredient.unit + ')' : '');
    };
    select.addEventListener('change', updateUnit); updateUnit();
    quantityLabel.append(caption, quantity);
    row.append(ingredientLabel, quantityLabel, action('Remove ingredient', () => row.remove(), 'danger'));
    byId('recipe-components').append(row);
  }
  function chooseRecipeItem() {
    const itemId = field(byId('recipe-editor'), 'menu_item_id').value;
    const item = recipeMenu.find(item => String(item.id) === itemId);
    byId('recipe-components').replaceChildren(); recipeBase = null;
    if (!item) {
      byId('recipe-editor-context').textContent = 'Choose a menu item to load or create its recipe.';
      return;
    }
    recipeBase = recipeRows.filter(row => row.menu_item_id === item.id)
      .map(row => ({ingredient_id: row.ingredient_id, quantity: row.quantity}));
    byId('recipe-editor-context').textContent = item.name + ' · Ingredients needed for one serving.';
    if (recipeBase.length) recipeBase.forEach(addRecipeIngredient);
    else addRecipeIngredient();
  }
  function recipeSubmission(form) {
    return {menu_item_id: field(form, 'menu_item_id').value,
      components: [...form.querySelectorAll('[data-recipe-component]')].map(row => ({
        ingredient_id: Number(row.querySelector('select').value), quantity: row.querySelector('input').value})),
      expected_components: recipeBase === null ? null : recipeBase.map(component => ({...component}))};
  }
  function renderRecipes(data, target) {
    target.replaceChildren();
    const groups = new Map();
    for (const component of data) {
      if (!groups.has(component.menu_item_id)) groups.set(component.menu_item_id, []);
      groups.get(component.menu_item_id).push(component);
    }
    if (!groups.size) { target.textContent = 'No recipes configured yet.'; return; }
    for (const [itemId, components] of groups) {
      const record = node('article', undefined, 'recipe-record'), heading = node('div', undefined, 'toolbar');
      heading.append(node('h4', components[0].menu_item));
      if (allowed(['admin'])) heading.append(action('Edit recipe', () => run(['admin'], () => {
        field(byId('recipe-editor'), 'menu_item_id').value = String(itemId); chooseRecipeItem(); focusEditor('recipe-editor');
      })));
      const wrap = node('div', undefined, 'table-wrap');
      table(components.map(component => ({ingredient: component.ingredient,
        quantity_per_serving: component.quantity, unit: component.unit})), wrap);
      record.append(heading, wrap); target.append(record);
    }
  }
  function setChoices(select, choices, placeholder) {
    select.replaceChildren();
    const prompt = node('option', placeholder); prompt.value = ''; select.append(prompt);
    for (const [id, name] of choices) {
      const option = node('option', name + ' (ID ' + id + ')'); option.value = String(id); select.append(option);
    }
    select.value = '';
  }
  function resetStockChoices(form) {
    setChoices(field(form, 'branch_id'), new Map(stockRows.map(row => [row.branch_id, row.branch])), 'Choose a branch');
    updateStockIngredients(form);
  }
  function updateStockIngredients(form) {
    const branchId = field(form, 'branch_id').value;
    const rows = stockRows.filter(row => String(row.branch_id) === branchId);
    const ingredient = field(form, 'ingredient_id');
    setChoices(ingredient, new Map(rows.map(row => [row.ingredient_id, row.ingredient])),
      branchId ? 'Choose an ingredient' : 'Choose a branch first');
    ingredient.disabled = !branchId || rows.length === 0;
    updateStockSelection(form);
  }
  function updateStockSelection(form) {
    const selected = stockRows.find(row => String(row.branch_id) === field(form, 'branch_id').value &&
      String(row.ingredient_id) === field(form, 'ingredient_id').value);
    if (form.getAttribute('id') === 'restock') {
      byId('restock-quantity-label').textContent = selected ? 'Quantity (' + selected.unit + ')' : 'Quantity';
      return;
    }
    field(form, 'expected_quantity').value = selected ? selected.quantity : '';
    field(form, 'quantity').value = selected ? selected.quantity : '';
    field(form, 'quantity').disabled = !selected;
    field(form, 'reason').value = ''; field(form, 'reason').disabled = !selected;
    byId('stock-editor-context').textContent = selected ? selected.branch + ' · ' + selected.ingredient +
      ' · Current: ' + selected.quantity + ' ' + selected.unit :
      'Choose a branch and ingredient here, or select Edit stock in the table below.';
    byId('stock-quantity-label').textContent = selected ? 'Correct quantity (' + selected.unit + ')' : 'Correct quantity';
  }
  function chooseStockRow(stock) {
    const form = byId('stock-editor');
    field(form, 'branch_id').value = String(stock.branch_id); updateStockIngredients(form);
    field(form, 'ingredient_id').value = String(stock.ingredient_id); updateStockSelection(form);
    focusEditor('stock-editor'); field(form, 'quantity').focus();
  }
  function renderStock(data, target) {
    target.replaceChildren();
    const low = data.filter(row => row.is_low).length;
    target.append(node('p', data.length + ' ingredient balances across branches · ' + low + ' at or below their reorder level.', 'stock-summary'));
    target.append(node('p', 'Reorder level means “warn me at this quantity or below”. It does not change the stock balance.', 'muted'));
    const controls = node('div', undefined, 'toolbar'), branchLabel = node('label', 'Branch'), branch = node('select');
    branch.id = 'stock-branch-filter';
    setChoices(branch, new Map(data.map(row => [row.branch_id, row.branch])), 'All branches');
    branchLabel.append(branch);
    const lowLabel = node('label', undefined, 'checkbox-label'), onlyLow = node('input');
    onlyLow.type = 'checkbox'; onlyLow.id = 'stock-low-only'; lowLabel.append(onlyLow, node('span', 'Show low stock only'));
    controls.append(branchLabel, lowLabel); target.append(controls);
    const list = node('div'); target.append(list);
    const paint = () => {
      const filtered = data.filter(row => (!branch.value || String(row.branch_id) === branch.value) && (!onlyLow.checked || row.is_low));
      const rows = filtered.map(row => ({branch: row.branch, ingredient: row.ingredient, unit: row.unit,
        quantity: row.quantity, reorder_level: row.reorder_level ?? '0.000', status: row.status ?? 'In stock',
        shortfall_to_threshold: row.shortfall ?? '0.000'}));
      render(rows, list, (row, cell) => {
        const stock = filtered.find(item => item.branch === row.branch && item.ingredient === row.ingredient);
        const form = node('form', undefined, 'inline-form'), label = node('label', 'Reorder level (' + row.unit + ')');
        const input = node('input'); input.name = 'reorder_level'; input.type = 'text'; input.inputMode = 'decimal';
        input.required = true; input.maxLength = 15; input.value = stock.reorder_level ?? '0.000';
        installStockDecimalInput(input); label.append(input);
        const save = node('button', 'Save reorder level'); save.type = 'submit'; form.append(label, save);
        handleForm(form, OPERATIONS, async data => {
          validateStockQuantity(data.reorder_level, true);
          await api('stock/' + stock.branch_id + '/' + stock.ingredient_id + '/reorder-level', 'PUT',
            {reorder_level: data.reorder_level, expected_reorder_level: stock.reorder_level ?? '0.000'});
          message('Reorder level saved. Stock quantity has not changed.'); await loadView('stock');
        });
        cell.append(form);
        if (allowed(['admin'])) cell.append(action('Edit stock', () => run(['admin'], () => chooseStockRow(stock))));
      });
      [...list.querySelectorAll('tbody tr')].forEach((row, index) => row.classList.toggle('low-stock', Boolean(filtered[index].is_low)));
      if (!filtered.length) list.textContent = 'No stock records match these filters.';
    };
    branch.onchange = paint; onlyLow.onchange = paint; paint();
  }
  function forecastQuery() {
    const data = values(byId('forecast-filters')), params = new URLSearchParams();
    for (const key of ['branch_id', 'lookback_days', 'cover_days']) if (data[key]) params.set(key, data[key]);
    return 'analytics/stock-forecast?' + params.toString();
  }
  function renderForecast(data, target) {
    target.replaceChildren();
    target.append(node('p', 'Usage: ' + data.usage_start + ' to ' + data.usage_end + ' · Singapore dates · ' + data.lookback_days +
      ' completed days. Current stock as of ' + data.as_of + '. Target: ' + data.cover_days + ' days of stock.'));
    if (!data.items.length) { target.append(node('p', 'No configured stock for this branch.')); return; }
    if (data.items.every(item => item.orders_using_ingredient === 0)) target.append(node('p',
      'No recorded sales in this period. Try 60 or 90 days for older demonstration data. Any restock suggestion below uses the reorder threshold only.', 'forecast-notice'));
    if (data.items.some(item => Number(item.average_daily_usage)>0)) renderForecastChart(data,target);
    const table = node('div'); target.append(table);
    render(data.items.map(item => ({branch: item.branch, ingredient: item.ingredient, unit: item.unit,
      current_stock: item.quantity, used_in_period: item.used, average_per_day: item.average_daily_usage,
      estimated_days_left: item.estimated_days_remaining ?? 'No recent usage',
      suggested_restock: item.suggested_restock, basis: item.basis})), table);
    const explanation = node('details'); explanation.append(node('summary', 'How is this calculated?'), node('p', data.assumptions));
    target.append(explanation);
  }
  function validateStockQuantity(value, allowZero) {
    if (typeof value !== 'string' || !/^[0-9]{1,11}(?:\.[0-9]{1,3})?$/.test(value) ||
        (!allowZero && !/[1-9]/.test(value))) {
      throw new Error('Enter a ' + (allowZero ? 'nonnegative' : 'positive') + ' quantity using digits and up to three decimal places.');
    }
  }
  function installStockDecimalInput(input) {
    installNumericInput(input, /^[0-9]{0,11}(?:\.[0-9]{0,3})?$/);
  }
  function installNumericInput(input, editable) {
    let previous = input.value;
    const remember = () => { if (editable.test(input.value)) previous = input.value; };
    const proposed = text => input.value.slice(0, input.selectionStart) + text + input.value.slice(input.selectionEnd);
    input.addEventListener('focus', remember);
    input.addEventListener('beforeinput', event => {
      remember();
      if (event.data !== null && event.inputType.startsWith('insert') && !editable.test(proposed(event.data))) event.preventDefault();
    });
    input.addEventListener('paste', event => {
      remember();
      if (event.clipboardData && !editable.test(proposed(event.clipboardData.getData('text')))) event.preventDefault();
    });
    input.addEventListener('input', () => {
      if (editable.test(input.value)) previous = input.value;
      else input.value = previous;
    });
    // Recipe inputs are configured while detached, then recreated when their form resets.
    if (input.form) input.form.addEventListener('reset', () => { previous = input.defaultValue; });
  }
  function updateVisibility() {
    document.querySelectorAll('[data-roles]').forEach(element => {
      const roleAllowed = allowed(element.dataset.roles.split(' '));
      const inView = !element.dataset.panel || element.dataset.panel.split(' ').includes(currentView);
      element.hidden = !(roleAllowed && inView);
    });
    const customerId = field(byId('profile-editor'), 'customer_id');
    const reviewTab=document.querySelector('[data-view="reviews"]');
    const reviewText=[...reviewTab.childNodes].filter(node=>node.nodeType===3).at(-1);
    if(reviewText)reviewText.textContent=allowed(OPERATIONS)?'Customer feedback':'My feedback';
    customerId.required = allowed(['admin']) && currentView === 'profiles';
    customerId.disabled = !allowed(['admin']);
    document.querySelectorAll('[data-view]').forEach(button => {
      const active = button.dataset.view === currentView;
      button.classList.toggle('active', active);
      if (active) button.setAttribute('aria-current', 'page');
      else button.removeAttribute('aria-current');
    });
  }
  function showSessionView(signedIn) {
    document.body.classList.toggle('is-authenticated', signedIn);
    document.querySelectorAll('[data-signed-out]').forEach(element => { element.hidden = signedIn; });
    byId('session-check').hidden = true;
    byId('site-footer').hidden = false;
    document.dispatchEvent(new CustomEvent('hawkerflow:session', {detail: {signedIn}}));
  }
  function endSession() {
    token = null; principal = null; pendingSale = null; pendingDelivery = null; stockRows = []; loyaltyBalances = []; accountRows = []; clearRecipeCache();
    sidebarState(false);
    sessionVersion++; viewVersion++; currentView = 'menu';
    byId('workspace').hidden = true; byId('login-card').hidden = false;
    byId('signup-card').hidden = true; byId('results').replaceChildren();
    recordStates.clear();
    clearCustomerSummary();
    document.querySelectorAll('form[id]').forEach(form => resetEditor(form));
    if (byId('confirmation').open) byId('confirmation').close('cancel');
    updateVisibility();
    showSessionView(false);
    byId('access')?.scrollIntoView({block: 'start'});
  }
  function applyPrincipal(user) {
    if (!ROLES.includes(user.role) || !Number.isInteger(user.id) || user.id <= 0) {
      endSession();
      throw new Error('This account cannot open a workspace. Contact an administrator.');
    }
    const changed = !principal || principal.id !== user.id || principal.role !== user.role;
    principal = user;
    byId('workspace-role').textContent = titleCase(user.role);
    if (changed) {
      recordStates.clear();
      sidebarState(!compactSidebar());
      sessionVersion++; viewVersion++; pendingSale = null; pendingDelivery = null; stockRows = []; loyaltyBalances = []; accountRows = []; clearRecipeCache();
      byId('results').replaceChildren();
      clearCustomerSummary();
      document.querySelectorAll('#workspace form[id]').forEach(form => resetEditor(form));
      if (!allowed(VIEWS[currentView][1])) currentView = 'menu';
    }
    byId('workspace').hidden = false; byId('login-card').hidden = true; byId('signup-card').hidden = true;
    byId('welcome').textContent = titleCase(user.role) + ' workspace';
    byId('view-title').textContent = VIEWS[currentView][0];
    byId('role-description').textContent = {
      admin: 'Operations, account administration, reviews and customer preferences.',
      staff: 'Sales, stock, customer records and insights. Read feedback and add business replies.',
      customer: 'Your purchases, points, reviews and food preferences.'
    }[user.role];
    updateVisibility();
    showSessionView(true);
    if (changed) byId('workspace').scrollIntoView({block: 'start'});
  }
  async function api(path, method = 'GET', body, quiet401 = false) {
    // The anonymous diagnostic remains independent of session initialisation.
    const requestToken = ['auth/login', 'auth/signup', 'health'].includes(path) ? null : token;
    const version = sessionVersion;
    const response = await fetch('/api/' + path, {
      method,
      credentials: 'same-origin',
      headers: {'Content-Type': 'application/json', ...(path === 'auth/login' ? {'X-HawkerFlow-Browser-Session': '1'} : {})},
      ...(body === undefined ? {} : {body: JSON.stringify(body)})
    });
    if (requestToken && (requestToken !== token || version !== sessionVersion)) throw new Cancelled();
    let data;
    try { data = await response.json(); }
    catch { throw new Error('The service returned an unexpected response. Try again.'); }
    if (requestToken && (requestToken !== token || version !== sessionVersion)) throw new Cancelled();
    if (!response.ok) {
      if (response.status === 401 && requestToken) {
        if (quiet401 && !principal) { token = null; throw new Cancelled(); }
        endSession();
        if (!quiet401) message('Your session has ended. Please sign in again.', true);
        throw new Cancelled();
      }
      // Validation responses can include submitted inputs. Display messages only.
      const detail = typeof data.detail === 'string' ? data.detail :
        Array.isArray(data.detail) ? data.detail.map(item => item.msg).join(' ') : 'The request could not be completed.';
      const error = new Error(detail);
      error.status = response.status;
      throw error;
    }
    return data;
  }
  async function syncPrincipal(quiet401 = false) {
    if (!token) throw new Cancelled();
    applyPrincipal(await api('auth/me', 'GET', undefined, quiet401));
    if (allowed(['customer'])) {
      const version = sessionVersion;
      const customer = await api('customers/me');
      if (version !== sessionVersion || !allowed(['customer'])) throw new Cancelled();
      if (customer.id !== principal.customer_id || !Number.isInteger(customer.points) || customer.points < 0) {
        throw new Error('Unable to load your points balance. Use Refresh to try again.');
      }
      byId('customer-points').textContent = 'Points balance: ' + customer.points;
      byId('customer-birthday').textContent = customer.birthday ? 'Birthday: ' + customer.birthday : '';
      byId('customer-birthday').hidden = !customer.birthday;
    }
  }
  function clearCustomerSummary() {
    byId('customer-points').textContent = 'Loading points balance…';
    byId('customer-birthday').textContent = ''; byId('customer-birthday').hidden = true;
  }
  async function showError(error) {
    if (error instanceof Cancelled) return;
    if (error.status === 403 && token) {
      try { await syncPrincipal(); } catch (refreshError) { if (!(refreshError instanceof Cancelled)) message(refreshError.message, true); return; }
    }
    message(error.message || 'Unable to connect. Try again.', true);
  }
  async function run(roles, work) {
    const version = sessionVersion;
    await syncPrincipal();
    if (version !== sessionVersion) throw new Error('Your access has changed. Review the workspace and try again.');
    if (!allowed(roles)) throw new Error('This action is not allowed for your role.');
    return work();
  }
  function handleForm(form, roles, work, snapshot = values) {
    form.addEventListener('submit', async event => {
      event.preventDefault();
      const buttons = [...form.querySelectorAll('button')];
      if (form.dataset.busy) return;
      form.dataset.busy = 'true'; buttons.forEach(button => { button.disabled = true; });
      const submitted = snapshot(form);
      if (form === byId('checkout')) updateCheckoutSummary();
      try {
        if (roles) await run(roles, () => work(submitted, form));
        else await work(submitted, form);
      } catch (error) { await showError(error); }
      finally {
        delete form.dataset.busy; buttons.forEach(button => { button.disabled = false; });
        if (form === byId('checkout')) updateCheckoutSummary();
      }
    });
  }
  function action(label, work, className = 'secondary') {
    const button = node('button', label, className); button.type = 'button';
    button.addEventListener('click', async () => {
      button.disabled = true;
      try { await work(); } catch (error) { await showError(error); }
      finally { button.disabled = false; }
    });
    return button;
  }
  async function confirmAction(text, label = 'Confirm') {
    const dialog = byId('confirmation'), version = sessionVersion;
    if (dialog.open) return false;
    byId('confirmation-text').textContent = text;
    byId('confirm-action').textContent = label;
    dialog.returnValue = 'cancel';
    const result = new Promise(resolve => dialog.addEventListener('close',
      () => resolve(dialog.returnValue === 'confirm' && version === sessionVersion && token !== null), {once: true}));
    dialog.showModal();
    return result;
  }
  function focusEditor(id) {
    const form = byId(id);
    form.scrollIntoView({behavior: 'smooth', block: 'center'});
    form.querySelector('input:not([type="hidden"]):not([disabled]),textarea,select')?.focus();
  }
  function fillProfile(profile) {
    const form = byId('profile-editor');
    field(form, 'customer_id').value = profile.customer_id || '';
    field(form, 'dietary_preferences').value = (profile.dietary_preferences || []).join(', ');
    field(form, 'favourite_tags').value = (profile.favourite_tags || []).join(', ');
  }
  function table(data, target, rowActions) {
    if (!data.length) { target.textContent = 'No records yet.'; return; }
    const result = node('table'), head = node('thead'), headings = node('tr');
    const columns = [...new Set(data.flatMap(row => Object.keys(row)))];
    for (const key of columns) {
      const heading = node('th', key.replaceAll('_', ' ')); heading.scope = 'col'; heading.dataset.column = key;
      headings.append(heading);
    }
    if (rowActions) headings.append(node('th', 'Actions'));
    head.append(headings); result.append(head);
    const body = node('tbody');
    for (const row of data) {
      const tr = node('tr');
      for (const key of columns) {
        const value = typeof row[key] === 'object' ? JSON.stringify(row[key]) : String(row[key] ?? '');
        const cell = node('td', value); cell.dataset.column = key;
        if (typeof row[key] === 'number' || /^-?\d+(?:\.\d+)?$/.test(value)) cell.classList.add('numeric-cell');
        tr.append(cell);
      }
      if (rowActions) {
        const cell = node('td'); rowActions(row, cell); tr.append(cell);
      }
      body.append(tr);
    }
    result.append(body);
    const scroll = node('div', undefined, 'table-wrap data-table-scroll');
    scroll.tabIndex = 0; scroll.setAttribute('role', 'region');
    scroll.setAttribute('aria-label', (VIEWS[currentView]?.[0] || 'Data') + ' table; scroll horizontally for more columns');
    scroll.append(result); target.append(scroll);
  }
  function render(data, target, rowActions) {
    target.replaceChildren();
    if (Array.isArray(data)) { table(data, target, rowActions); return; }
    for (const [name, value] of Object.entries(data)) {
      target.append(node('h4', name.replaceAll('_', ' ')));
      const section = node('div'); target.append(section);
      if (Array.isArray(value)) render(value, section);
      else section.append(node('pre', JSON.stringify(value, null, 2)));
    }
  }
  function reportFigure(title, description, className) {
    const figure = node('figure', undefined, 'report-chart ' + className), caption = node('figcaption');
    caption.append(node('h3', title), node('p', description, 'muted')); figure.append(caption);
    return figure;
  }
  function recordState(path) {
    if (!recordStates.has(path)) recordStates.set(path, {offset:0, limit:25});
    return recordStates.get(path);
  }
  function recordQuery(path) {
    if (!PAGE_VIEWS.has(path) && !REPORT_VIEWS.has(path)) return path;
    const state = recordState(path), params = new URLSearchParams();
    if (PAGE_VIEWS.has(path)) {
      params.set('paged','true'); params.set('limit',state.limit); params.set('offset',state.offset);
    }
    for (const key of ['branch_id','start_date','end_date','sentiment']) if (state[key]) params.set(key,state[key]);
    return path + (params.size ? '?' + params : '');
  }
  function recordControls(path, branches, raw, target) {
    const state = recordState(path), form = node('form', undefined, 'report-filters'); form.id = 'record-filters';
    const branchLabel = node('label', 'Branch'), branch = node('select'); branch.name='branch_id';
    setChoices(branch,new Map(branches.map(row=>[row.id,row.name])),'All branches'); branch.value=state.branch_id || ''; branchLabel.append(branch); form.append(branchLabel);
    for (const [name,label] of [['start_date','From'],['end_date','Through']]) {
      const wrapper=node('label',label), input=node('input'); input.name=name; input.type='date'; input.value=state[name] || ''; wrapper.append(input); form.append(wrapper);
    }
    if (PAGE_VIEWS.has(path)) {
      const label=node('label','Rows per page'), select=node('select'); select.name='limit';
      for(const size of [25,50,100]) {const option=node('option',size);option.value=String(size);select.append(option);}
      select.value=String(state.limit);label.append(select);form.append(label);
    }
    if (path.startsWith('reviews')) {
      const label=node('label','Text sentiment'), select=node('select');select.name='sentiment';
      for(const [value,text] of [['','All sentiments'],['positive','Positive'],['neutral','Neutral'],['negative','Negative'],['unanalysed','Not analysed']]) {
        const option=node('option',text);option.value=value;select.append(option);
      }
      select.value=state.sentiment || '';label.append(select);form.append(label);
    }
    const apply=node('button','Apply filters');apply.type='submit';form.append(apply);
    const reset=action('Reset filters',async()=>{recordStates.delete(path);await loadView(path);});form.append(reset);
    handleForm(form,ROLES,async data=>{
      if(data.start_date && data.end_date && data.start_date>data.end_date) throw new Error('From date must be on or before Through date.');
      Object.assign(state,{offset:0,limit:Number(data.limit || 25),branch_id:data.branch_id,start_date:data.start_date,end_date:data.end_date,sentiment:data.sentiment});
      await loadView(path);
    });
    target.prepend(form);
    if (PAGE_VIEWS.has(path)) {
      const items=Array.isArray(raw)?raw:raw.items, total=Array.isArray(raw)?items.length:raw.total;
      const pager=node('nav',undefined,'record-pager');pager.setAttribute('aria-label','Record pages');
      const previous=action('Previous',async()=>{state.offset=Math.max(0,state.offset-state.limit);await loadView(path);});previous.disabled=state.offset===0;
      const next=action('Next',async()=>{state.offset+=state.limit;await loadView(path);});next.disabled=!items.length || state.offset+items.length>=total;
      pager.append(previous,node('span',items.length ? 'Showing '+(state.offset+1)+'–'+(state.offset+items.length)+' of '+total+' records' : '0 matching records'),next);target.append(pager);
      if(path==='loyalty' && state.branch_id) target.append(node('p','Account-wide points corrections appear when All branches is selected.','muted'));
    }
  }
  function chartReadout(figure) {
    const readout=node('p','Focus, tap or hover over a chart value for details.','chart-readout');readout.setAttribute('aria-live','polite');figure.append(readout);return readout;
  }
  function renderForecastChart(data,target) {
    const items=data.items.filter(row=>Number(row.average_daily_usage)>0 && row.estimated_days_remaining!==null);
    const figure=reportFigure('Days of stock remaining','Based on recorded usage in the selected period. Bar lengths stop at 30 days; exact estimates remain in the labels.','forecast-chart');
    const readout=chartReadout(figure), label=node('label','Ingredient'), select=node('select');select.setAttribute('aria-label','Forecast chart ingredient');
    setChoices(select,new Map(items.map(row=>[row.ingredient_id,row.ingredient])),'All used ingredients');
    if(items[0]?.ingredient_id!==undefined)select.value=String(items[0].ingredient_id);
    label.append(select);figure.append(label);
    const list=node('ol',undefined,'branch-bars');figure.append(list);
    const paint=()=>{
      list.replaceChildren();
      for(const row of items.filter(row=>!select.value || String(row.ingredient_id)===select.value).sort((a,b)=>Number(a.estimated_days_remaining)-Number(b.estimated_days_remaining))) {
        const item=node('li'), button=node('button',undefined,'branch-bar-label chart-bar-button');button.type='button';
        button.append(node('span',row.branch+' / '+row.ingredient),node('strong',row.estimated_days_remaining+' days'));
        const track=node('div',undefined,'branch-bar-track'), fill=node('span',undefined,'branch-bar-fill');
        fill.style.width=Math.min(100,Number(row.estimated_days_remaining)/30*100)+'%';track.append(fill);
        const text=row.branch+' / '+row.ingredient+': '+row.quantity+' '+row.unit+' available; '+row.average_daily_usage+' '+row.unit+' per day; '+row.estimated_days_remaining+' days remaining; suggested delivery '+row.suggested_restock+' '+row.unit+'.';
        chartValue(button,text,readout,()=>{field(byId('forecast-filters'),'branch_id').value=String(row.branch_id);loadView('analytics/stock-forecast');});
        item.append(button,track);list.append(item);
      }
    };
    select.onchange=paint;paint();target.append(figure);
  }
  function chartValue(element, text, readout, select) {
    element.tabIndex=0;element.setAttribute('role','button');element.setAttribute('aria-label',text);
    const show=()=>{readout.textContent=text;};
    for(const event of ['focus','pointerenter','mouseenter']) element.addEventListener(event,show);
    element.addEventListener('click',()=>{show();select?.();});
    element.addEventListener('keydown',event=>{if(event.key==='Enter'||event.key===' '){event.preventDefault();show();select?.();}});
  }
  function openChartReviews(label, branchId=null) {
    const filters=recordState('analytics/mongo');
    recordStates.set('reviews',{offset:0,limit:25,branch_id:branchId || filters.branch_id || '',start_date:filters.start_date,end_date:filters.end_date,sentiment:label});
    return loadView('reviews');
  }
  function reportTable(parent, label, rows) {
    const details = node('details', undefined, 'chart-data'), content = node('div', undefined, 'table-wrap');
    details.append(node('summary', label), content); table(rows, content); parent.append(details);
  }
  function renderSalesInsights(data, target) {
    target.replaceChildren();
    const branches = [...(data.branches || [])].sort((a,b) => Number(b.revenue) - Number(a.revenue) || a.branch_id - b.branch_id);
    const selected=recordState('analytics/sql');
    const figure = reportFigure('Branch sales ranking', (selected.start_date || selected.end_date ? 'Selected-period' : 'All-time')+' revenue in SGD, after points discounts. Equal revenues share the same rank.', 'sales-ranking');
    const readout=chartReadout(figure);
    const currency = value => new Intl.NumberFormat('en-SG', {style: 'currency', currency: 'SGD'}).format(Number(value));
    if (!branches.length) figure.append(node('p', 'No branch sales data yet.', 'chart-empty'));
    else {
      const max = Math.max(...branches.map(row => Number(row.revenue)), 0), list = node('ol', undefined, 'branch-bars');
      for (const row of branches) {
        const item = node('li'), label = node('button', undefined, 'branch-bar-label chart-bar-button'), track = node('div', undefined, 'branch-bar-track');
        label.type='button';item.dataset.revenue=row.revenue;item.dataset.branchName=row.branch;
        item.dataset.branchId = row.branch_id;
        label.append(node('span', '#' + row.revenue_rank, 'branch-rank'), node('span', row.branch), node('strong', currency(row.revenue)));
        const fill = node('span', undefined, 'branch-bar-fill');
        fill.style.width = (max ? Math.max(0, Number(row.revenue) / max) * 100 : 0) + '%';
        track.setAttribute('aria-hidden', 'true'); track.append(fill);
        chartValue(label,row.branch+': '+currency(row.revenue)+' from '+row.orders+' orders. Activate to view those orders.',readout,()=>{
          recordStates.set('orders',{...selected,branch_id:row.branch_id,offset:0,limit:25});loadView('orders');
        });
        item.append(label, track, node('p', row.orders + (Number(row.orders) === 1 ? ' order' : ' orders'), 'muted')); list.append(item);
      }
      figure.append(list);
      const sortLabel=node('label','Sort branches'), sort=node('select');sort.setAttribute('aria-label','Sort branches');
      for(const [value,text] of [['high','Revenue: high to low'],['low','Revenue: low to high'],['name','Branch name']]) {const option=node('option',text);option.value=value;sort.append(option);}
      sort.onchange=()=>{
        const items=[...list.children].sort((a,b)=>sort.value==='name'?a.dataset.branchName.localeCompare(b.dataset.branchName):
          (Number(a.dataset.revenue)-Number(b.dataset.revenue))*(sort.value==='low'?1:-1));
        list.append(...items);
      };
      sortLabel.append(sort);sortLabel.className='chart-sort';figure.insertBefore(sortLabel,list);
      if (!max) figure.append(node('p', 'No sales recorded yet. All branch revenues are zero.', 'chart-empty'));
      reportTable(figure, 'View exact branch figures', branches.map(row => ({rank: row.revenue_rank, branch: row.branch, orders: row.orders, revenue_SGD: Number(row.revenue).toFixed(2)})));
    }
    target.append(figure);
    const other = node('section'); target.append(other);
    render({dish_sales_before_points_discounts: data.items || [], above_average_customers: data.above_average_customers || []}, other);
  }
  function svgNode(tag, attrs = {}, text) {
    const element = document.createElementNS('http://www.w3.org/2000/svg', tag);
    for (const [key, value] of Object.entries(attrs)) element.setAttribute(key, String(value));
    if (text !== undefined) element.textContent = text;
    return element;
  }
  function monthNumber(month) {
    const match = /^(\d{4})-(0[1-9]|1[0-2])$/.exec(month || '');
    return match ? Number(match[1]) * 12 + Number(match[2]) - 1 : null;
  }
  function monthLabel(index) {
    const year = Math.floor(index / 12), month = index % 12;
    return ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'][month] + ' ' + year;
  }
  function renderFeedbackInsights(data, branches, target) {
    target.replaceChildren();
    target.append(node('h2','HawkerFlow customer feedback'),node('p','Operational purchase reviews. Seeded reviews are synthetic; application-submitted reviews are recorded separately by source. The branch and date filters apply to this dataset.','muted'));
    const names = new Map(branches.map(branch => [branch.id, branch.name]));
    const figure = reportFigure('Monthly branch ratings', 'Average customer rating out of 5. Months use UTC review dates; gaps mean no reviews, not a zero rating.', 'monthly-ratings');
    const readout=chartReadout(figure);
    const points = (data.monthly_ratings || []).map(row => ({id: row._id?.branch_id, month: monthNumber(row._id?.month),
      rating: Number(row.average_rating), reviews: row.reviews})).filter(row => row.month !== null && Number.isFinite(row.rating) && row.rating >= 1 && row.rating <= 5)
      .sort((a,b) => a.month - b.month || a.id - b.id);
    if (!points.length) figure.append(node('p', 'No monthly reviews yet. Ratings will appear after reviews are recorded.', 'chart-empty'));
    else {
      const colors = ['#652936', '#14766e', '#ad5b11', '#405ba8', '#803e93', '#536c26'];
      const ids = [...new Set(points.map(row => row.id))].sort((a,b) => a-b), min = points[0].month, max = points.at(-1).month;
      const x = month => max === min ? 428 : 56 + (month - min) / (max - min) * 744;
      const y = rating => 250 - (rating - 1) / 4 * 220;
      const chart = svgNode('svg', {viewBox: '0 0 840 320', role: 'img', 'aria-labelledby': 'monthly-chart-title monthly-chart-desc'});
      chart.append(svgNode('title', {id: 'monthly-chart-title'}, 'Monthly average rating by branch'),
        svgNode('desc', {id: 'monthly-chart-desc'}, 'Ratings from 1 to 5. Each branch has its own line and markers. Exact ratings and review counts are available in the table below.'));
      for (let rating = 1; rating <= 5; rating++) {
        chart.append(svgNode('line', {x1:56, x2:800, y1:y(rating), y2:y(rating), class:'chart-gridline'}),
          svgNode('text', {x:40, y:y(rating)+5, 'text-anchor':'end', class:'chart-axis'}, rating));
      }
      const tickStep = Math.max(1, Math.ceil((max - min) / 6)), ticks = new Set();
      for (let tick = min; tick <= max; tick += tickStep) ticks.add(tick);
      ticks.add(max);
      for (const tick of ticks) chart.append(svgNode('text', {x:x(tick), y:282, 'text-anchor':'middle', class:'chart-axis'}, monthLabel(tick)));
      const legend = node('ul', undefined, 'chart-legend');
      ids.forEach((id, index) => {
        const color = colors[index % colors.length], series = points.filter(row => row.id === id), group = svgNode('g', {'data-branch-id':id});
        let previous = null, path = '';
        for (const point of series) {
          path += (previous !== null && point.month === previous + 1 ? ' L ' : ' M ') + x(point.month) + ' ' + y(point.rating);
          previous = point.month;
        }
        group.append(svgNode('path', {d:path.trim(), fill:'none', stroke:color, 'stroke-width':3, 'stroke-linecap':'round', 'stroke-linejoin':'round'}));
        for (const point of series) {
          const marker = svgNode('circle', {cx:x(point.month), cy:y(point.rating), r:5, fill:color, stroke:'white', 'stroke-width':2});
          marker.append(svgNode('title', {}, (names.get(id) || 'Branch ' + id) + ' · ' + monthLabel(point.month) + ': ' + point.rating.toFixed(2) + '/5 from ' + point.reviews + ' reviews'));
          chartValue(marker,marker.textContent,readout,()=>{
            chart.querySelectorAll('.selected-point').forEach(point=>point.classList.remove('selected-point'));marker.classList.add('selected-point');
          });
          group.append(marker);
        }
        chart.append(group);
        const entry = node('li'), swatch = node('span', undefined, 'chart-swatch'); swatch.style.backgroundColor = color; swatch.setAttribute('aria-hidden','true');
        const toggle=node('button',names.get(id) || 'Branch '+id,'chart-legend-toggle');toggle.type='button';toggle.setAttribute('aria-pressed','true');
        toggle.onclick=()=>{
          const shown=toggle.getAttribute('aria-pressed')==='true';toggle.setAttribute('aria-pressed',String(!shown));group.style.display=shown?'none':'';
          group.querySelectorAll('circle').forEach(marker=>marker.tabIndex=shown?-1:0);
          readout.textContent=(names.get(id) || 'Branch '+id)+(shown?' hidden. Select its legend to show it again.':' shown.');
        };
        toggle.prepend(swatch);entry.append(toggle);legend.append(entry);
      });
      const plot = node('div', undefined, 'rating-plot'); plot.append(chart); figure.append(legend, plot);
      if (min === max) figure.append(node('p', 'Only one month has reviews so far. Markers show the available averages.', 'muted'));
      reportTable(figure, 'View exact monthly ratings and review counts', points.map(row => ({month:monthLabel(row.month), branch:names.get(row.id) || 'Branch ' + row.id,
        average_rating_out_of_5:row.rating.toFixed(2), reviews:row.reviews})));
    }
    target.append(figure);
    renderSentiments(data, names, target);
    const complaints = node('section'); complaints.append(node('h4', 'Common tags on 1–2 star reviews'));
    const content = node('div', undefined, 'table-wrap'); table((data.negative_tags || []).map(row => ({tag:row._id, reviews:row.count})), content);
    complaints.append(content); target.append(complaints);
  }
  function renderSentiments(data, names, target) {
    const categories=[['positive','Positive','#14766e'],['neutral','Neutral','#b57415'],['negative','Negative','#aa3c4d']];
    const counts=new Map((data.sentiments || []).map(row=>[row._id,Number(row.count)]));
    const analysed=categories.reduce((sum,[key])=>sum+(counts.get(key)||0),0), pending=counts.get('unanalysed')||0;
    const figure=reportFigure('Review sentiment','Predicted from review text. Percentages cover analysed reviews; reviews awaiting analysis are counted separately.','sentiment-chart');
    const readout=chartReadout(figure), controls=node('div',undefined,'actions'), drill=node('button','View selected reviews');drill.type='button';drill.disabled=true;
    let selected=null;drill.onclick=()=>openChartReviews(selected);controls.append(drill);
    const layout=node('div',undefined,'sentiment-layout'), legend=node('ul',undefined,'chart-legend');
    const select=(key,text)=>{selected=key;readout.textContent=text;drill.disabled=false;
      legend.querySelectorAll('button').forEach(button=>button.setAttribute('aria-pressed',String(button.dataset.sentiment===key)));};
    if(analysed) {
      const svg=svgNode('svg',{viewBox:'0 0 240 240',role:'img','aria-label':'Sentiment distribution of '+analysed+' analysed reviews'});
      svg.append(svgNode('circle',{cx:120,cy:120,r:85,fill:'none',stroke:'#e6dfd9','stroke-width':30}));
      let offset=0;const circumference=2*Math.PI*85;
      for(const [key,label,color] of categories) {
        const count=counts.get(key)||0, length=count/analysed*circumference;
        if(count) {
          const slice=svgNode('circle',{cx:120,cy:120,r:85,fill:'none',stroke:color,'stroke-width':30,
            'stroke-dasharray':length+' '+(circumference-length),'stroke-dashoffset':-offset,transform:'rotate(-90 120 120)','data-sentiment':key});
          const text=label+': '+count+' reviews ('+(count/analysed*100).toFixed(1)+'%).';slice.append(svgNode('title',{},text));
          chartValue(slice,text,readout,()=>select(key,text));svg.append(slice);
        }
        offset+=length;
      }
      svg.append(svgNode('text',{x:120,y:116,'text-anchor':'middle',class:'donut-total'},analysed),svgNode('text',{x:120,y:140,'text-anchor':'middle',class:'chart-axis'},'analysed reviews'));
      layout.append(svg);
    } else layout.append(node('p','No analysed reviews match these filters.','chart-empty'));
    for(const [key,label,color] of [...categories,['unanalysed','Not analysed','#82777b']]) {
      const count=counts.get(key)||0, item=node('li'), button=node('button',label+': '+count+(key!=='unanalysed'&&analysed?' ('+(count/analysed*100).toFixed(1)+'%)':''),'chart-legend-toggle');
      button.type='button';button.dataset.sentiment=key;button.setAttribute('aria-pressed','false');
      const swatch=node('span',undefined,'chart-swatch');swatch.style.backgroundColor=color;button.prepend(swatch);
      button.onclick=()=>select(key,label+': '+count+' reviews.');item.append(button);legend.append(item);
    }
    layout.append(legend);figure.append(layout,controls,node('p',pending+' reviews awaiting analysis.','muted'));
    const help=node('details');help.append(node('summary','How is sentiment calculated?'),node('p','VADER is an offline English rule-based model. Compound scores range from −1 to +1: positive ≥0.05, negative ≤−0.05, otherwise neutral. The score is not confidence. Mixed feedback, sarcasm and local expressions can be misclassified.'));
    figure.append(help);target.append(figure);
    const comparison=reportFigure('Sentiment by branch','Share of all matching reviews in each branch. Grey means not analysed. Activate a segment to browse its reviews.','sentiment-comparison');
    const detail=chartReadout(comparison), groups=new Map();
    for(const row of data.branch_sentiments || []) {
      if(!groups.has(row._id.branch_id))groups.set(row._id.branch_id,new Map());
      groups.get(row._id.branch_id).set(row._id.label,Number(row.count));
    }
    for(const [branch,values] of [...groups].sort((a,b)=>a[0]-b[0])) {
      const row=node('div',undefined,'sentiment-branch'), total=[...values.values()].reduce((a,b)=>a+b,0), bar=node('div',undefined,'sentiment-stack');
      row.append(node('strong',names.get(branch)||'Branch '+branch));
      for(const [key,label,color] of [...categories,['unanalysed','Not analysed','#82777b']]) {
        const count=values.get(key)||0;if(!count)continue;
        const segment=node('button',Math.round(count/total*100)+'%');segment.type='button';segment.style.width=(count/total*100)+'%';segment.style.backgroundColor=color;
        segment.dataset.sentiment=key;segment.dataset.branchId=branch;
        const text=(names.get(branch)||'Branch '+branch)+' — '+label+': '+count+' of '+total+' reviews ('+(count/total*100).toFixed(1)+'%).';
        segment.title=text;chartValue(segment,text,detail,()=>openChartReviews(key,branch));bar.append(segment);
      }
      row.append(bar,node('span',total+' reviews','muted'));comparison.append(row);
    }
    if(!groups.size)comparison.append(node('p','No reviews match these filters.','chart-empty'));
    reportTable(comparison,'View exact sentiment counts',(data.branch_sentiments||[]).map(row=>({branch:names.get(row._id.branch_id)||'Branch '+row._id.branch_id,sentiment:row._id.label,reviews:row.count})));
    target.append(comparison);
  }
  function renderExternalInsights(target) {
    const section=reportFigure('External Yelp review analytics','Real-world UCI Yelp labelled sentences, kept separate from HawkerFlow purchases. Yelp has no HawkerFlow branch or transaction dates.','external-insights');
    const content=node('div');section.append(content);target.append(section);
    const state={offset:0,limit:25}, operational={...recordState('analytics/mongo')};
    let generation=0;
    const percentage=(n,d)=>d ? (100*n/d).toFixed(1)+'%' : 'N/A';
    const name=value=>titleCase(value.replaceAll('_',' '));
    async function load(changes={}) {
      Object.assign(state,changes);const request=++generation;
      content.replaceChildren(node('p','Loading external analytics…','loading'));
      const params=new URLSearchParams();
      for(const key of ['branch_id','start_date','end_date']) if(operational[key])params.set(key,operational[key]);
      for(const [key,value] of Object.entries(state))if(value!=='' && value!==null)params.set(key,value);
      try {
        const data=await api('analytics/yelp?'+params);
        if(request!==generation || !section.isConnected)return;
        if(!Number.isInteger(data.total))throw new Error('External analytics unavailable');
        paint(data);
      } catch(error) {
        if(request!==generation || !section.isConnected)return;
        content.replaceChildren(node('p','External analytics could not be loaded. HawkerFlow feedback remains available.'));
        content.append(action('Retry external analytics',()=>load()));
      }
    }
    function inspect(filters) {return load({...filters,offset:0});}
    function paint(data) {
      content.replaceChildren();
      const form=node('form',undefined,'report-filters');form.setAttribute('aria-label','Filter external Yelp reviews');
      const options={theme:['',...Object.keys(data.rules)],predicted:['','negative','neutral','positive','unanalysed'],expected:['','negative','positive'],outcome:['','correct','incorrect','unanalysed']};
      for(const [key,values] of Object.entries(options)) {
        const label=node('label',key==='expected'?'Ground truth':key==='predicted'?'VADER prediction':name(key)),select=node('select');select.name=key;
        for(const value of values){const option=node('option',value?name(value):'All');option.value=value;select.append(option);}
        select.value=state[key]||'';label.append(select);form.append(label);
      }
      const label=node('label','Review text contains'),input=node('input');input.name='text';input.maxLength=100;input.value=state.text||'';label.append(input);form.append(label);
      const submit=node('button','Apply Yelp filters');submit.type='submit';form.append(submit,action('Reset Yelp filters',()=>load({theme:'',predicted:'',expected:'',outcome:'',text:'',offset:0})));
      form.onsubmit=event=>{event.preventDefault();const values=Object.fromEntries(new FormData(form));inspect(values);};content.append(form);
      content.append(node('p',data.total+' matching Yelp source rows; '+data.evaluated+' evaluated. All figures below use this filtered Yelp selection, not just the current page.'));
      content.append(node('p','Missing or old-method predictions are “unanalysed” and excluded from metrics. Neutral predictions count as incorrect against the binary labels. No predictions are changed by this dashboard.','muted'));
      const distribution=node('div');content.append(node('h3','Sentiment distributions'),distribution);
      const counts=(rows,key)=>rows.find(row=>row._id===key)?.count||0;
      table(['negative','neutral','positive','unanalysed'].map(key=>({sentiment:key,ground_truth:counts(data.ground_truth,key),predicted:counts(data.distribution,key)})),distribution,
        (row,cell)=>{const controls=node('div',undefined,'actions');controls.append(action('Inspect prediction',()=>inspect({predicted:row.sentiment})));
          if(['negative','positive'].includes(row.sentiment))controls.append(action('Inspect truth',()=>inspect({expected:row.sentiment})));cell.append(controls);});
      content.append(node('h3','Evaluation metrics'));
      if(data.metrics){const m=data.metrics,metricsTarget=node('div');table([{measure:'Accuracy',value:percentage(m.accuracy,1)},
        ...['precision','recall','f1'].map(key=>({measure:'Macro '+key,value:percentage(m.macro_average[key],1)})),
        {measure:'Neutral prediction rate',value:percentage(m.neutral_prediction_rate,1)}],metricsTarget);content.append(metricsTarget);
        reportTable(content,'Per-class precision, recall and F1',Object.entries(m.per_class).map(([key,value])=>({label:key,support:value.support,precision:percentage(value.precision,1),recall:percentage(value.recall,1),f1:percentage(value.f1,1)})));
      }else content.append(node('p','No evaluated reviews in this selection; metrics are unavailable.'));
      content.append(node('p','Macro metrics give equal weight to the two truth classes. Precision with no predicted positives is defined as zero. The VADER score is not confidence.','muted'));
      const outcomes=node('div',undefined,'actions');
      for(const key of ['correct','incorrect','unanalysed'])outcomes.append(action(name(key)+': '+counts(data.outcomes,key),()=>inspect({outcome:key})));
      content.append(outcomes,node('h3','Confusion matrix — truth rows × prediction columns'));
      const matrix=node('table'),head=node('tr');head.append(node('th','Ground truth'));
      for(const predicted of ['negative','neutral','positive','unanalysed'])head.append(node('th',name(predicted)));matrix.append(head);
      for(const expected of ['negative','positive']){const row=node('tr');row.append(node('th',name(expected)));
        for(const predicted of ['negative','neutral','positive','unanalysed']){const cell=node('td'),count=data.confusion.find(c=>c._id.expected===expected && c._id.predicted===predicted)?.count||0;
          const button=action(String(count),()=>inspect({expected,predicted}));button.setAttribute('aria-label','Inspect '+expected+' truth, '+predicted+' prediction: '+count+' reviews');cell.append(button);row.append(cell);}matrix.append(row);}
      const matrixWrap=node('div',undefined,'table-wrap');matrixWrap.append(matrix);content.append(matrixWrap);
      content.append(node('h3','Shared keyword themes'),node('p','Mentions, not complaints or aspect sentiment. One review can match several themes; percentages need not sum to 100%. HawkerFlow uses the selected branch/date range; Yelp uses the filters above.'));
      const op=data.operational;content.append(node('p','HawkerFlow: '+op.total+' reviews. Sources: '+op.sources.map(row=>(row._id||'unknown')+': '+row.count).join(', ')+'. Yelp: '+data.total+' real-world source sentences.','muted'));
      const themes=node('div');table(Object.keys(data.rules).map(key=>({theme:key,hawkerflow_mentions:counts(op.themes,key),hawkerflow_share:percentage(counts(op.themes,key),op.total),yelp_mentions:counts(data.themes,key),yelp_share:percentage(counts(data.themes,key),data.total)})),themes,
        (row,cell)=>cell.append(action('Inspect Yelp theme',()=>inspect({theme:row.theme}))));content.append(themes);
      reportTable(content,'Keyword rules and limitations',Object.entries(data.rules).map(([theme,rule])=>({theme,rule})));
      content.append(node('p','Case-insensitive whole-word rules run identically on review text in MongoDB. They miss synonyms and local expressions and can match ambiguous words (for example “small” or “fast”). Balanced, selected Yelp sentences are not representative of Singapore customers. Four repeated source texts are retained; no neutral ground-truth class exists.','muted'));
      content.append(node('h3','Inspect external Yelp reviews'));
      const rows=node('div');table(data.items,rows);content.append(rows);
      const pages=node('div',undefined,'actions'),previous=action('Previous Yelp page',()=>load({offset:Math.max(0,state.offset-state.limit)})),next=action('Next Yelp page',()=>load({offset:state.offset+state.limit}));
      previous.disabled=state.offset===0;next.disabled=state.offset+state.limit>=data.total;
      pages.append(previous,node('span',data.total?'Rows '+Math.min(state.offset+1,data.total)+'–'+Math.min(state.offset+state.limit,data.total)+' of '+data.total:'No matching Yelp reviews'),next);content.append(pages);
    }
    load();
  }
  function updateAccountCreateRole() {
    const form = byId('account-editor'), customer = field(form, 'role').value === 'customer';
    byId('account-create-name').hidden = !customer;
    field(form, 'name').disabled = !customer; field(form, 'name').required = customer;
    if (!customer) field(form, 'name').value = '';
  }
  function editAccount(account, password = false) {
    resetEditor('account-details'); resetEditor('account-password');
    const id = password ? 'account-password' : 'account-details', form = byId(id);
    field(form, 'account_id').value = account.id;
    byId(id + '-context').textContent = account.email + ' (account ID ' + account.id + ')';
    if (!password) {
      field(form, 'email').value = account.email;
      const linked = account.customer_id !== null;
      byId('account-details-name').hidden = !linked;
      field(form, 'name').disabled = !linked; field(form, 'name').required = linked;
      field(form, 'name').value = account.name || '';
    }
    byId(id + '-card').hidden = false; focusEditor(id);
  }
  function renderAccounts(accounts, target) {
    const query = field(byId('account-search'), 'query').value.trim().toLowerCase();
    const filtered = accounts.filter(account => query ? [account.id, account.email, account.name,
      account.role, account.customer_id, account.active ? 'active' : 'disabled'].some(value =>
        value !== null && value !== undefined && String(value).toLowerCase().includes(query)) :
      account.active === (accountFilter === 'active'));
    byId('account-status-view').textContent = accountFilter === 'active' ? 'View disabled accounts' : 'View active accounts';
    byId('account-status-view').setAttribute('aria-pressed', String(accountFilter === 'disabled'));
    byId('account-list-context').textContent = filtered.length + (filtered.length === 1 ? ' account' : ' accounts') +
      (query ? ' matching your search across active and disabled accounts.' : ' · ' + accountFilter + ' accounts.');
    const originals = new Map(accounts.map(account => [account.id, account]));
    const rows = filtered.map(account => ({id: account.id, email: account.email, name: account.name || '',
      role: account.role, customer_id: account.customer_id ?? '', status: account.active ? 'Active' : 'Disabled'}));
    render(rows, target, (row, cell) => {
      const account = originals.get(row.id);
      cell.classList.add('account-actions');
      const form = node('form', undefined, 'inline-form'), label = node('label', 'Role');
      const select = node('select'); select.name = 'role';
      select.setAttribute('aria-label', 'Role for ' + account.email);
      for (const role of ROLES) {
        const option = node('option', titleCase(role)); option.value = role;
        option.disabled = role === 'customer' && account.customer_id === null;
        option.selected = role === account.role; select.append(option);
      }
      label.append(select); form.append(label);
      const save = node('button', 'Save role'); save.type = 'submit'; form.append(save);
      handleForm(form, ['admin'], async data => {
        if (data.role === account.role) { message('This account already has that role.'); return; }
        if (!await confirmAction('Change ' + account.email + ' to ' + titleCase(data.role) + '? The account ID will stay the same.', 'Change role')) return;
        await api('accounts/' + account.id + '/role', 'PUT', {role: data.role});
        message('Account role updated.'); await loadView('accounts');
      });
      cell.append(form);
      const controls = node('div', undefined, 'actions');
      controls.append(action('Edit details', () => run(['admin'], () => editAccount(account))),
        action('Reset password', () => run(['admin'], () => editAccount(account, true))));
      controls.append(action(account.active ? 'Deactivate account' : 'Reactivate account', () => run(['admin'], async () => {
        const verb = account.active ? 'Deactivate' : 'Reactivate';
        if (!await confirmAction(verb + ' ' + account.email + '? Existing account IDs and purchase history will be preserved.', verb + ' account')) return;
        await api('accounts/' + account.id + '/status', 'PUT', {active: !account.active});
        message('Account ' + (account.active ? 'deactivated' : 'reactivated') + '.');
        await loadView('accounts');
      }), account.active ? 'danger' : 'secondary'));
      if (!account.active) controls.append(action('Delete unused account', () => run(['admin'], async () => {
        if (!await confirmAction('Permanently delete ' + account.email + '? This cannot be undone. Accounts with linked history will be kept.', 'Delete unused account')) return;
        await api('accounts/' + account.id, 'DELETE');
        resetEditor('account-details'); resetEditor('account-password');
        message('Unused account deleted.'); await loadView('accounts');
      }), 'danger'));
      cell.append(controls);
    });
    if (!filtered.length) target.textContent = query ? 'No accounts match your search.' : 'No ' + accountFilter + ' accounts.';
  }
  function buildReceipt(order) {
    const body = byId('receipt-body');
    body.replaceChildren();
    body.append(node('h2', 'Order ' + order.order_id));
    const branchName = order.branch?.name || ('Branch ' + order.branch?.id);
    body.append(node('p', formatDate(order.created_at) + ' · ' + branchName, 'muted'));
    const table = node('table'), head = node('thead'), headRow = node('tr');
    for (const heading of ['Dish', 'Qty', 'Unit price', 'Line total']) headRow.append(node('th', heading));
    head.append(headRow); table.append(head);
    const tbody = node('tbody');
    for (const line of order.lines || []) {
      const row = node('tr');
      row.append(node('td', line.name), node('td', String(line.quantity)),
        node('td', money(line.unit_price)), node('td', money(line.line_total)));
      tbody.append(row);
    }
    table.append(tbody); body.append(table);
    const totals = node('dl', undefined, 'totals');
    const line = (term, value) => {
      const row = node('div'); row.append(node('dt', term), node('dd', value)); return row;
    };
    totals.append(line('Subtotal', money(order.subtotal)));
    totals.append(line('Points discount', '-' + money(order.discount)));
    const grand = line('Total paid', money(order.total)); grand.className = 'grand-total';
    totals.append(grand);
    body.append(totals);
    body.append(node('p', 'Points earned: ' + order.points_earned + ' · Points redeemed: ' + order.points_redeemed, 'muted'));
  }
  async function showReceipt(orderId) {
    const dialog = byId('receipt'), version = sessionVersion;
    if (dialog.open) return;
    const order = await api('orders/' + orderId);
    if (version !== sessionVersion || token === null) return;
    buildReceipt(order);
    dialog.showModal();
  }
  async function fillOwnOrderOptions() {
    // Suggest the customer's own order ids in the review editor datalist.
    const list = byId('own-order-ids');
    if (!list) return;
    try {
      const orders = await api('orders');
      list.replaceChildren();
      for (const order of orders) {
        const option = node('option'); option.value = String(order.order_id);
        option.label = money(order.total) + ' \u00b7 ' + formatDate(order.created_at);
        list.append(option);
      }
    } catch { /* suggestions are optional; ignore load failures */ }
  }
  function renderOrders(orders, target) {
    target.replaceChildren();
    if (!orders.length) { target.append(node('p','No purchases yet.','empty-state')); return; }
    for (const order of orders) {
      const card = node('article', undefined, 'review-record');
      card.append(node('h4', 'Order ' + order.order_id + ' · ' + money(order.total)));
      card.append(node('p', formatDate(order.created_at), 'muted'));
      const controls = node('div', undefined, 'actions');
      controls.append(action('View receipt', () => showReceipt(order.order_id)));
      card.append(controls);
      target.append(card);
    }
  }
  const cash = cents => '$' + (cents / 100).toFixed(2);
  function priceCents(value) {
    const match = /^(\d+)(?:\.(\d{1,2}))?$/.exec(String(value));
    if (!match) throw new Error('A menu price is unavailable. Refresh before completing the sale.');
    return Number(match[1]) * 100 + Number((match[2] || '').padEnd(2, '0'));
  }
  function wholeNumber(value, label, min, max) {
    if (!/^[0-9]+$/.test(String(value)) || !Number.isSafeInteger(Number(value)) || Number(value) < min || Number(value) > max)
      throw new Error(label + ' must be a whole number from ' + min + ' to ' + max + '.');
    return Number(value);
  }
  function clearCheckout() {
    pendingSale = null; saleLines = new Map(); saleMenu = []; saleCustomers = []; saleBranches = []; saleCatalogReady = false;
    const form = byId('checkout'); form.reset();
    for (const [key, label] of [['branch_id', 'branch'], ['customer_id', 'customer'], ['menu_item_id', 'dish']])
      setChoices(field(form, key), new Map(), 'Choose a ' + label);
    renderCart();
  }
  function loadCheckout([branches, customers, menu]) {
    saleBranches = branches; saleCustomers = customers.filter(row => row.active); saleMenu = menu; saleCatalogReady = true;
    const form = byId('checkout');
    for (const [key, rows, label] of [['branch_id', branches, 'branch'], ['customer_id', saleCustomers, 'customer'],
      ['menu_item_id', menu.filter(row => row.active), 'dish']]) {
      const select = field(form, key), selected = select.value;
      setChoices(select, new Map(rows.map(row => [row.id, row.name + (key === 'menu_item_id' ? ' · ' + cash(priceCents(row.price)) : '')])), 'Choose a ' + label);
      select.value = selected;
    }
    renderCart();
  }
  function checkoutSubtotal(lines) {
    if (!lines.length) throw new Error('Your bill is empty. Add a dish to get started.');
    if (lines.length > 20) throw new Error('A bill supports up to 20 different dishes.');
    return lines.reduce((sum, line) => {
      const item = saleMenu.find(row => row.id === line.menu_item_id);
      if (!item?.active) throw new Error('A dish in this bill is unavailable. Remove it or refresh the menu.');
      return sum + priceCents(item.price) * wholeNumber(line.quantity, 'Each dish quantity', 1, 100);
    }, 0);
  }
  function checkoutSnapshot(form) {
    return {branch_id: field(form, 'branch_id').value, customer_id: field(form, 'customer_id').value,
      redeem_points: field(form, 'redeem_points').value,
      lines: [...saleLines].map(([menu_item_id, quantity]) => ({menu_item_id, quantity}))};
  }
  function validateCheckout(data) {
    if (!saleCatalogReady) throw new Error('Refresh Orders to load the checkout choices.');
    const subtotal = checkoutSubtotal(data.lines);
    const branch_id = Number(data.branch_id), customer_id = Number(data.customer_id);
    if (!saleBranches.some(row => row.id === branch_id)) throw new Error('Choose a branch.');
    const customer = saleCustomers.find(row => row.id === customer_id);
    if (!customer) throw new Error('Choose an active customer.');
    const redeem_points = wholeNumber(data.redeem_points, 'Points to redeem', 0, 1000000);
    if (redeem_points > customer.points) throw new Error('This customer does not have enough points.');
    if (redeem_points > subtotal) throw new Error('Points discount cannot exceed the bill subtotal.');
    return {branch_id, customer_id, redeem_points,
      lines: data.lines.map(line => ({menu_item_id: line.menu_item_id, quantity: Number(line.quantity)})).sort((a,b) => a.menu_item_id - b.menu_item_id)};
  }
  function updateCheckoutSummary() {
    const form = byId('checkout'), customer = saleCustomers.find(row => String(row.id) === field(form, 'customer_id').value);
    byId('checkout-points').textContent = customer ? customer.name + ' has ' + customer.points + ' points available.' : 'Choose a customer to see their points.';
    const lines = [...saleLines].map(([menu_item_id, quantity]) => ({menu_item_id, quantity}));
    let subtotal = 0, discount = 0, error = '';
    try { subtotal = checkoutSubtotal(lines); } catch (issue) { error = issue.message; }
    if (/^[0-9]+$/.test(field(form, 'redeem_points').value)) discount = Number(field(form, 'redeem_points').value);
    let valid = false;
    try { validateCheckout(checkoutSnapshot(form)); valid = true; } catch (issue) { error ||= issue.message; }
    byId('cart-subtotal').textContent = cash(subtotal);
    byId('cart-discount').textContent = cash(discount);
    byId('cart-total').textContent = discount <= subtotal ? cash(subtotal - discount) : 'Check points';
    const uncertain = Boolean(pendingSale?.uncertain), busy = Boolean(form.dataset.busy);
    byId('cart-status').textContent = uncertain ? 'The last sale result is unknown. Keep this page open and retry the same bill safely before starting another sale.' :
      busy ? 'Saving sale…' : error || 'Ready to complete this cash sale.';
    for (const control of form.querySelectorAll('input,select,button')) control.disabled = busy || uncertain;
    byId('checkout-complete').disabled = busy || (!uncertain && !valid);
    byId('checkout-complete').textContent = uncertain ? 'Retry sale safely' : 'Complete cash sale';
    byId('cart-clear').disabled ||= !saleLines.size;
    byId('cart-add').disabled ||= !saleCatalogReady;
  }
  function renderCart() {
    const target = byId('cart-items'); target.replaceChildren();
    if (!saleLines.size) target.append(node('p', 'Your bill is empty. Add a dish to get started.', 'muted'));
    else {
      const table = node('table'), head = node('thead'), headings = node('tr'), body = node('tbody');
      for (const label of ['Dish', 'Unit price', 'Quantity', 'Line total', '']) headings.append(node('th', label));
      head.append(headings); table.append(head, body);
      for (const [id, quantity] of saleLines) {
        const item = saleMenu.find(row => row.id === id), tr = node('tr'), quantityCell = node('td'), input = node('input');
        const name = item?.name || 'Unavailable dish';
        tr.dataset.itemId = id; input.type = 'text'; input.inputMode = 'numeric'; input.maxLength = 3; input.value = quantity;
        input.setAttribute('aria-label', 'Quantity for ' + name); input.className = 'cart-quantity';
        const totalCell = node('td');
        const paintLine = () => { totalCell.textContent = item && /^[0-9]+$/.test(input.value) ? cash(priceCents(item.price) * Number(input.value)) : 'Check quantity'; };
        input.addEventListener('input', () => {
          if (byId('checkout').dataset.busy || pendingSale?.uncertain) return;
          saleLines.set(id, input.value); paintLine(); updateCheckoutSummary();
        });
        paintLine(); quantityCell.append(input);
        tr.append(node('td', name), node('td', item ? cash(priceCents(item.price)) : 'Unavailable'), quantityCell, totalCell);
        const controls = node('td'), remove = node('button', 'Remove', 'text-button'); remove.type = 'button';
        remove.setAttribute('aria-label', 'Remove ' + name);
        remove.onclick = () => {
          if (!allowed(OPERATIONS) || byId('checkout').dataset.busy || pendingSale?.uncertain) return;
          saleLines.delete(id); renderCart();
        };
        controls.append(remove); tr.append(controls); body.append(tr);
      }
      target.append(table);
    }
    updateCheckoutSummary();
  }
  function renderReviews(reviews, target) {
    target.replaceChildren();
    if (!reviews.length) { target.textContent = 'No reviews yet.'; return; }
    for (const review of reviews) {
      const card = node('article', undefined, 'review-record');
      card.append(node('h4', 'Order ' + review.order_id + ' · ' + review.rating + '/5'));
      card.append(node('p', review.text));
      if(review.sentiment_analysis) card.append(node('p','Predicted text sentiment: '+titleCase(review.sentiment_analysis.label),'muted'));
      card.append(node('p', 'Tags: ' + (review.tags || []).join(', '), 'muted'));
      if (Object.keys(review.category_ratings || {}).length)
        card.append(node('p', Object.entries(review.category_ratings).map(([name, rating]) => name + ': ' + rating + '/5').join(' · '), 'muted'));
      if (allowed(REVIEWERS)) {
        const controls = node('div', undefined, 'actions');
        controls.append(action('Edit review', () => {
          const form = byId('review-editor');
          field(form, 'editing').value = 'true';
          field(form, 'order_id').value = review.order_id; field(form, 'order_id').readOnly = true;
          field(form, 'rating').value = review.rating; field(form, 'text').value = review.text;
          field(form, 'tags').value = (review.tags || []).join(', ');
          for (const category of ['food', 'service', 'value']) field(form, category).value = review.category_ratings?.[category] || '';
          byId('review-editor-title').textContent = 'Edit review for order ' + review.order_id; focusEditor('review-editor');
        }));
        controls.append(action('Delete review', () => run(REVIEWERS, async () => {
          if (!await confirmAction('Delete the review and business replies for order ' + review.order_id + '? This cannot be undone.', 'Delete review')) return;
          await api('reviews/' + review.order_id, 'DELETE');
          resetEditor('review-editor'); message('Review deleted.'); await loadView('reviews');
        }), 'danger'));
        card.append(controls);
      }
      for (const [index, reply] of (review.replies || []).entries()) {
        const section = node('section', undefined, 'reply');
        section.append(node('strong', 'Business reply'), node('p', reply.text));
        if (allowed(['admin'])) {
          const edit = node('form'), label = node('label', 'Edit business reply'), text = node('textarea');
          text.name = 'text'; text.maxLength = 1000; text.required = true; text.value = reply.text; label.append(text);
          const save = node('button', 'Save reply'); save.type = 'submit'; edit.append(label, save); edit.hidden = true;
          handleForm(edit, ['admin'], async data => {
            await api('reviews/' + review.order_id + '/replies/' + index, 'PUT', {text: data.text});
            message('Business reply updated.'); await loadView('reviews');
          });
          const controls = node('div', undefined, 'actions');
          controls.append(action('Edit reply', () => { edit.hidden = !edit.hidden; if (!edit.hidden) text.focus(); }));
          controls.append(action('Delete reply', () => run(['admin'], async () => {
            if (!await confirmAction('Delete this business reply? This cannot be undone.', 'Delete reply')) return;
            await api('reviews/' + review.order_id + '/replies/' + index, 'DELETE');
            message('Business reply deleted.'); await loadView('reviews');
          }), 'danger'));
          section.append(controls, edit);
        }
        card.append(section);
      }
      if (allowed(OPERATIONS)) {
        const form = node('form', undefined, 'reply-form'), label = node('label', 'Business reply');
        const text = node('textarea'); text.name = 'text'; text.required = true; text.maxLength = 1000;
        label.append(text);
        const submit = node('button', 'Add reply'); submit.type = 'submit';
        if ((review.replies || []).length >= 20) {
          submit.disabled = true; text.disabled = true;
          form.append(node('p', 'This review has reached the 20-reply limit.', 'muted'));
        }
        form.append(label, submit);
        handleForm(form, OPERATIONS, async data => {
          await api('reviews/' + review.order_id + '/replies', 'POST', {text: data.text});
          message('Business reply added.'); await loadView('reviews');
        });
        card.append(form);
      }
      target.append(card);
    }
  }
  function sharedReviewCard(review) {
    // Shared reviews are anonymous: no order id, customer id or author shown.
    const card = node('article', undefined, 'review-record');
    card.append(node('h4', review.rating + '/5'));
    card.append(node('p', review.text));
    if(review.sentiment) card.append(node('p','Predicted text sentiment: '+titleCase(review.sentiment.label),'muted'));
    if ((review.tags || []).length) card.append(node('p', 'Tags: ' + review.tags.join(', '), 'muted'));
    if (Object.keys(review.category_ratings || {}).length)
      card.append(node('p', Object.entries(review.category_ratings).map(([name, rating]) => name + ': ' + rating + '/5').join(' \u00b7 '), 'muted'));
    for (const reply of review.replies || []) {
      const section = node('section', undefined, 'reply');
      section.append(node('strong', 'Business reply'), node('p', reply.text));
      card.append(section);
    }
    return card;
  }
  async function renderSharedReviews(reviews, target) {
    target.replaceChildren();
    if (!reviews.length) target.append(node('p', 'No shared feedback yet.', 'muted'));
    for (const review of reviews) target.append(sharedReviewCard(review));
  }
  async function loadView(requested = currentView) {
    let request = null, version = sessionVersion;
    try {
      await syncPrincipal();
      const path = VIEWS[requested] && allowed(VIEWS[requested][1]) ? requested : 'menu';
      request = ++viewVersion; version = sessionVersion;
      currentView = path; updateVisibility();
      if (compactSidebar() && sidebarOpen) {
        sidebarState(false); byId('view-title').focus({preventScroll: true});
      }
      if (path !== 'accounts') { resetEditor('account-details'); resetEditor('account-password'); }
      byId('view-title').textContent = path === 'reviews' && allowed(OPERATIONS) ? 'Customer feedback' : VIEWS[path][0];
      byId('results').replaceChildren(node('p', 'Loading…', 'loading'));
      const rawData = await api(path === 'analytics/stock-forecast' ? forecastQuery() : recordQuery(path));
      const data = PAGE_VIEWS.has(path) && !Array.isArray(rawData) ? rawData.items : rawData;
      if (request !== viewVersion || version !== sessionVersion) return;
      let viewBranches=[];
      if(PAGE_VIEWS.has(path) || REPORT_VIEWS.has(path)) {
        viewBranches=await api('branches');
        if (request !== viewVersion || version !== sessionVersion) return;
      }
      const target = byId('results');
      if (path === 'reviews') { renderReviews(data, target); if (allowed(['customer'])) fillOwnOrderOptions(); }
      else if (path === 'analytics/sql') renderSalesInsights(data, target);
      else if (path === 'analytics/mongo') {
        renderFeedbackInsights(data, viewBranches, target);
        renderExternalInsights(target);
      }
      else if (path === 'reviews/shared') await renderSharedReviews(data, target);
      else if (path === 'orders') {
        if (allowed(OPERATIONS)) {
          saleCatalogReady = false; updateCheckoutSummary();
          const catalog = [viewBranches,...await Promise.all([api('customers'), api('menu')])];
          if (request !== viewVersion || version !== sessionVersion) return;
          loadCheckout(catalog);
        }
        renderOrders(data, target);
      }
      else if (path === 'accounts') { accountRows = data; renderAccounts(data, target); }
      else if (path === 'loyalty') {
        const balances = allowed(['admin']) ? await api('customers') : [];
        if (request !== viewVersion || version !== sessionVersion) return;
        loyaltyBalances = balances; resetEditor('points-editor'); renderLoyalty(data, target);
      }
      else if (path === 'recipes') {
        let menu = [], ingredients = [];
        if (allowed(['admin'])) [menu, ingredients] = await Promise.all([api('menu'), api('ingredients')]);
        if (request !== viewVersion || version !== sessionVersion) return;
        recipeRows = data; recipeMenu = menu; recipeIngredients = ingredients;
        resetEditor('recipe-editor'); renderRecipes(data, target);
      }
      else if (path === 'stock') {
        stockRows = data;
        resetEditor('restock'); resetEditor('stock-editor');
        renderStock(data, target);
      }
      else if (path === 'analytics/stock-forecast') {
        const branches = await api('branches');
        if (request !== viewVersion || version !== sessionVersion) return;
        const select = field(byId('forecast-filters'), 'branch_id'), selected = select.value;
        setChoices(select, new Map(branches.map(branch => [branch.id, branch.name])), 'All branches');
        select.value = selected;
        renderForecast(data, target);
      }
      else if (path === 'profiles/me') {
        target.replaceChildren(
          node('p', 'Points balance: ' + (data.points ?? 0)),
          node('p', 'Dietary preferences: ' + ((data.dietary_preferences || []).join(', ') || 'None saved')),
          node('p', 'Favourite tags: ' + ((data.favourite_tags || []).join(', ') || 'None saved')));
        fillProfile(data);
      }
      else if (path === 'profiles') {
        resetEditor('profile-editor');
        render(data, target, (profile, cell) => {
          const controls = node('div', undefined, 'actions');
          controls.append(action('Edit preferences', () => { fillProfile(profile); focusEditor('profile-editor'); }));
          controls.append(action('Delete preferences', () => run(['admin'], async () => {
            if (!await confirmAction('Delete preferences for customer ' + profile.customer_id + '? Purchases and the customer account will remain.', 'Delete preferences')) return;
            await api('profiles/' + profile.customer_id, 'DELETE'); message('Preferences deleted.'); await loadView('profiles');
          }), 'danger'));
          cell.append(controls);
        });
      } else if (path === 'menu' && allowed(OPERATIONS)) {
        render(data, target, (item, cell) => {
          const controls = node('div', undefined, 'actions');
          controls.append(action('Edit item', () => {
            const form = byId('menu-editor');
            for (const name of ['id', 'name', 'price']) field(form, name).value = item[name];
            field(form, 'active').checked = item.active;
            byId('menu-editor-title').textContent = 'Edit menu item ' + item.id; focusEditor('menu-editor');
          }));
          controls.append(action('Delete item', () => run(OPERATIONS, async () => {
            if (!await confirmAction('Delete ' + item.name + '? Items used in past sales must be marked unavailable instead.', 'Delete item')) return;
            await api('menu/' + item.id, 'DELETE'); resetEditor('menu-editor');
            message('Menu item deleted.'); await loadView('menu');
          }), 'danger'));
          cell.append(controls);
        });
      } else if (path === 'customers') {
        render(data, target, (customer, cell) => cell.append(action('Edit customer', () => {
          const form = byId('customer-editor');
          for (const name of ['id', 'name', 'email']) field(form, name).value = customer[name];
          byId('customer-editor-title').textContent = 'Edit customer ' + customer.id; focusEditor('customer-editor');
        })));
      } else {
        render(data, target);
        if (path === 'orders' && allowed(['customer']) && !data.length) target.textContent = 'You have no purchases yet.';
      }
      if (PAGE_VIEWS.has(path) || REPORT_VIEWS.has(path)) {
        if (request !== viewVersion || version !== sessionVersion) return;
        recordControls(path, viewBranches, rawData, target);
      }
    } catch (error) {
      if ((request !== null && request !== viewVersion) || version !== sessionVersion) return;
      if (!(error instanceof Cancelled)) byId('results').replaceChildren(node('p', 'Unable to load records. Use Refresh to try again.'));
      await showError(error);
    }
  }
  byId('show-signup').onclick = () => {
    byId('login').reset(); byId('login-card').hidden = true; byId('signup-card').hidden = false;
    message(''); field(byId('signup'), 'name').focus();
  };
  byId('show-login').onclick = () => {
    byId('signup').reset(); byId('signup-card').hidden = true; byId('login-card').hidden = false;
    message(''); field(byId('login'), 'email').focus();
  };
  handleForm(byId('signup'), null, async (data, form) => {
    if (data.password !== data.confirm_password) throw new Error('Passwords do not match.');
    const result = await api('auth/signup', 'POST', {name: data.name, email: data.email, password: data.password,
      confirm_password: data.confirm_password, ...(data.birthday ? {birthday: data.birthday} : {})});
    form.reset(); byId('signup-card').hidden = true; byId('login-card').hidden = false;
    field(byId('login'), 'email').value = result.email;
    field(byId('login'), 'password').value = ''; field(byId('login'), 'password').focus();
    message('Your customer account is ready. Sign in to continue.');
  });
  handleForm(byId('login'), null, async (data, form) => {
    await api('auth/login', 'POST', {email: data.email, password: data.password});
    form.reset(); sessionVersion++; token = 'cookie';
    try { await syncPrincipal(); } catch (error) { endSession(); throw error; }
    message('Signed in.'); await loadView('menu');
  });
  byId('logout').onclick = () => {
    const revoke = fetch('/api/auth/logout', {method: 'POST', credentials: 'same-origin',
      headers: {'Content-Type': 'application/json'}});
    endSession(); message('Signed out.');
    sessionChannel?.postMessage('logout');
    revoke.then(response => {
      if (!response.ok && response.status !== 401) message('Session revocation could not be confirmed.', true);
    }).catch(() => message('Session revocation could not be confirmed.', true));
  };
  byId('sidebar-toggle').onclick = () => sidebarState(!sidebarOpen, true);
  byId('sidebar-close').onclick = () => sidebarState(false, true);
  byId('sidebar-backdrop').onclick = () => sidebarState(false, true);
  const resizeSidebar = () => sidebarState(!compactSidebar(), true);
  if (sidebarMedia?.addEventListener) sidebarMedia.addEventListener('change', resizeSidebar);
  else window.addEventListener('resize', resizeSidebar);
  document.addEventListener('keydown', event => {
    if (!sidebarOpen) return;
    if (event.key === 'Escape' && !document.querySelector('dialog[open]')) {
      event.preventDefault(); sidebarState(false, true);
    } else if (event.key === 'Tab' && compactSidebar()) {
      const controls = [...byId('workspace-sidebar').querySelectorAll('button:not([disabled])')].filter(button => !button.closest('[hidden]'));
      const first = controls[0], last = controls.at(-1);
      if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last?.focus(); }
      else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first?.focus(); }
    }
  });
  byId('cart-add').onclick = () => {
    if (!allowed(OPERATIONS) || byId('checkout').dataset.busy || pendingSale?.uncertain) return;
    try {
      const form = byId('checkout'), id = Number(field(form, 'menu_item_id').value);
      if (!saleCatalogReady || !saleMenu.some(item => item.id === id && item.active)) throw new Error('Choose an available dish.');
      const quantity = wholeNumber(field(form, 'quantity').value, 'Quantity to add', 1, 100);
      if (!saleLines.has(id) && saleLines.size >= 20) throw new Error('A bill supports up to 20 different dishes.');
      const combined = quantity + (saleLines.has(id) ? wholeNumber(saleLines.get(id), 'Existing quantity', 1, 100) : 0);
      if (combined > 100) throw new Error('Each dish is limited to 100 servings per bill.');
      saleLines.set(id, String(combined)); field(form, 'quantity').value = '1'; renderCart(); message('');
    } catch (error) { message(error.message, true); }
  };
  byId('cart-clear').onclick = () => {
    if (!allowed(OPERATIONS) || byId('checkout').dataset.busy || pendingSale?.uncertain) return;
    saleLines.clear(); field(byId('checkout'), 'redeem_points').value = '0'; renderCart();
  };
  for (const key of ['branch_id', 'customer_id', 'redeem_points']) {
    field(byId('checkout'), key).addEventListener(key === 'redeem_points' ? 'input' : 'change', updateCheckoutSummary);
  }
  for (const key of ['menu_item_id', 'quantity']) field(byId('checkout'), key).addEventListener('keydown', event => {
    if (event.key === 'Enter') { event.preventDefault(); byId('cart-add').click(); }
  });
  byId('customer-view-orders').onclick = () => loadView('orders');
  const todayParts = Object.fromEntries(new Intl.DateTimeFormat('en', {timeZone: 'Asia/Singapore',
    year: 'numeric', month: '2-digit', day: '2-digit'}).formatToParts(new Date()).map(part => [part.type, part.value]));
  field(byId('signup'), 'birthday').max = todayParts.year + '-' + todayParts.month + '-' + todayParts.day;
  byId('refresh-view').onclick = () => loadView();
  document.querySelectorAll('[data-view]').forEach(button => { button.onclick = () => loadView(button.dataset.view); });
  document.querySelectorAll('[data-reset]').forEach(button => { button.onclick = () => resetEditor(button.dataset.reset); });
  document.querySelectorAll('[data-stock-quantity]').forEach(installStockDecimalInput);
  installNumericInput(field(byId('points-editor'), 'value'), /^[0-9]{0,10}$/);
  field(byId('points-editor'), 'customer_id').addEventListener('change', () => updatePointsSelection());
  field(byId('points-editor'), 'action').addEventListener('change', () => updatePointsSelection(false));
  field(byId('recipe-editor'), 'menu_item_id').addEventListener('change', chooseRecipeItem);
  byId('add-recipe-ingredient').onclick = () => {
    if (!allowed(['admin'])) return;
    if (recipeBase === null) { message('Choose a menu item first.', true); return; }
    if (byId('recipe-components').children.length >= 100) { message('A recipe supports at most 100 ingredients.', true); return; }
    addRecipeIngredient();
  };
  for (const id of ['restock', 'stock-editor']) {
    const form = byId(id);
    field(form, 'branch_id').addEventListener('change', () => updateStockIngredients(form));
    field(form, 'ingredient_id').addEventListener('change', () => updateStockSelection(form));
  }
  handleForm(byId('menu-editor'), OPERATIONS, async (data, form) => {
    await api(data.id ? 'menu/' + data.id : 'menu', data.id ? 'PUT' : 'POST',
      {name: data.name, price: data.price, active: field(form, 'active').checked});
    resetEditor(form); message('Menu item saved.'); await loadView('menu');
  });
  handleForm(byId('recipe-editor'), ['admin'], async data => {
    if (!data.menu_item_id || data.expected_components === null) throw new Error('Choose a menu item first.');
    if (!data.components.length || data.components.length > 100) throw new Error('A recipe needs between 1 and 100 ingredients.');
    const seen = new Set();
    for (const component of data.components) {
      if (!recipeIngredients.some(ingredient => ingredient.id === component.ingredient_id)) throw new Error('Choose an ingredient for every row.');
      if (seen.has(component.ingredient_id)) throw new Error('Each ingredient can appear only once. Combine its quantities into one row.');
      seen.add(component.ingredient_id); validateStockQuantity(component.quantity, false);
    }
    const item = recipeMenu.find(item => String(item.id) === data.menu_item_id);
    if (!await confirmAction('Save the recipe for ' + item.name + '? Future sales will use these quantities. Past orders and stock movements will stay unchanged.', 'Save recipe')) return;
    await api('recipes/' + data.menu_item_id, 'PUT', {components: data.components, expected_components: data.expected_components});
    message('Recipe saved. Future sales will use the updated quantities.'); await loadView('recipes');
    if (allowed(['admin']) && currentView === 'recipes') {
      field(byId('recipe-editor'), 'menu_item_id').value = data.menu_item_id; chooseRecipeItem();
    }
  }, recipeSubmission);
  handleForm(byId('customer-editor'), OPERATIONS, async (data, form) => {
    await api(data.id ? 'customers/' + data.id : 'customers', data.id ? 'PUT' : 'POST', {name: data.name, email: data.email});
    resetEditor(form); message('Customer record saved.'); await loadView('customers');
  });
  handleForm(byId('points-editor'), ['admin'], async data => {
    const customer = loyaltyBalances.find(customer => String(customer.id) === data.customer_id);
    if (!customer || data.expected_points === '') throw new Error('Choose a customer first.');
    if (!['edit', 'remove'].includes(data.action)) throw new Error('Choose a valid points action.');
    if (!/^[0-9]{1,10}$/.test(data.value || '') || Number(data.value) > MAX_POINTS)
      throw new Error('Enter whole-number points between 0 and ' + MAX_POINTS + '.');
    const value = Number(data.value), expected = Number(data.expected_points), remove = data.action === 'remove';
    if (remove && (value <= 0 || value > expected)) throw new Error('Remove a positive number of points, up to the available balance.');
    const target = remove ? expected-value : value;
    if (target === expected) throw new Error('Enter a different balance to record a correction.');
    if (!data.reason?.trim()) throw new Error('Enter a reason for the points correction.');
    const description = remove ? 'Remove ' + value + ' points from ' : 'Set the points balance for ';
    if (!await confirmAction(description + customer.name + '? Balance: ' + expected + ' → ' + target +
        '. The correction and reason will be recorded; existing history stays unchanged.', remove ? 'Remove points' : 'Save points')) return;
    const body = {expected_points: expected, reason: data.reason.trim(), ...(remove ? {amount: value} : {points: target})};
    await api('loyalty/customers/' + data.customer_id + '/points' + (remove ? '/removals' : ''), remove ? 'POST' : 'PUT', body);
    message('Customer points updated. The correction is recorded in Points history.'); await loadView('loyalty');
  });
  handleForm(byId('checkout'), OPERATIONS, async data => {
    const cart = pendingSale?.uncertain ? pendingSale.cart : validateCheckout(data);
    const signature = JSON.stringify(cart);
    if (!pendingSale || pendingSale.signature !== signature) pendingSale = {signature, key: crypto.randomUUID(), cart};
    let result;
    try { result = await api('orders', 'POST', {...cart, request_key: pendingSale.key}); }
    catch (error) {
      if (!(error instanceof Cancelled) && pendingSale) {
        pendingSale.uncertain = !error.status || error.status >= 500 || [408, 429].includes(error.status);
        if (!pendingSale.uncertain) pendingSale = null;
      }
      throw error;
    }
    clearCheckout();
    message('Sale completed. Order ' + result.order_id + '.'); await loadView('orders');
    try { await showReceipt(result.order_id); }
    catch (error) {
      if (!(error instanceof Cancelled)) message('Sale completed. Order ' + result.order_id + '. Use View receipt to open the receipt.');
    }
  }, checkoutSnapshot);
  handleForm(byId('restock'), OPERATIONS, async data => {
    if (!stockRows.some(row => String(row.branch_id) === data.branch_id && String(row.ingredient_id) === data.ingredient_id))
      throw new Error('Choose a branch and ingredient from the stock list.');
    validateStockQuantity(data.quantity, false);
    const delivery = {branch_id: Number(data.branch_id), ingredient_id: Number(data.ingredient_id),
      quantity: Number(data.quantity).toFixed(3), note: data.note, reference: data.reference};
    const signature = JSON.stringify(delivery);
    if (!pendingDelivery || pendingDelivery.signature !== signature) pendingDelivery = {signature, key: crypto.randomUUID()};
    const receipt = await api('stock/receipts', 'POST', {...delivery, request_key: pendingDelivery.key});
    pendingDelivery = null;
    resetEditor('restock');
    message('Delivery recorded once. Receipt ' + receipt.receipt_id + '.'); await loadView('stock');
  });
  handleForm(byId('forecast-filters'), OPERATIONS, () => loadView('analytics/stock-forecast'));
  handleForm(byId('stock-editor'), ['admin'], async data => {
    if (!data.branch_id || !data.ingredient_id || data.expected_quantity === '') throw new Error('Choose a branch and ingredient first.');
    validateStockQuantity(data.quantity, true);
    if (!data.reason.trim()) throw new Error('Enter a reason for the stock correction.');
    if (!await confirmAction('Set stock for branch ' + data.branch_id + ', ingredient ' + data.ingredient_id +
        ' from ' + data.expected_quantity + ' to ' + data.quantity + '? This correction will be recorded in stock movements.', 'Save correction')) return;
    await api('stock/' + data.branch_id + '/' + data.ingredient_id, 'PUT',
      {quantity: data.quantity, expected_quantity: data.expected_quantity, reason: data.reason.trim()});
    resetEditor('stock-editor'); message('Stock quantity corrected. The adjustment is recorded in stock movements.'); await loadView('stock');
  });
  handleForm(byId('review-editor'), REVIEWERS, async (data, form) => {
    const category_ratings = {};
    for (const category of ['food', 'service', 'value']) if (data[category]) category_ratings[category] = Number(data[category]);
    await api(data.editing ? 'reviews/' + data.order_id : 'reviews', data.editing ? 'PUT' : 'POST',
      {order_id: Number(data.order_id), rating: Number(data.rating), text: data.text, tags: labels(data.tags), category_ratings});
    resetEditor(form); message('Review saved.'); await loadView('reviews');
  });
  handleForm(byId('profile-editor'), REVIEWERS, async data => {
    const path = allowed(['admin']) ? 'profiles/' + data.customer_id : 'profiles/me';
    await api(path, 'PUT', {dietary_preferences: labels(data.dietary_preferences), favourite_tags: labels(data.favourite_tags)});
    message('Preferences saved.'); await loadView(allowed(['admin']) ? 'profiles' : 'profiles/me');
  });
  handleForm(byId('account-editor'), ['admin'], async (data, form) => {
    if (data.password !== data.confirm_password) throw new Error('Passwords do not match.');
    if (!await confirmAction('Create a new ' + titleCase(data.role) + ' account for ' + data.email + '?', 'Create account')) return;
    await api('accounts', 'POST', {email: data.email, password: data.password, role: data.role,
      ...(data.role === 'customer' ? {name: data.name} : {})});
    resetEditor(form); message('Account created. The new user can sign in.'); await loadView('accounts');
  });
  field(byId('account-editor'), 'role').addEventListener('change', updateAccountCreateRole);
  handleForm(byId('account-details'), ['admin'], async (data, form) => {
    const original = accountRows.find(account => String(account.id) === data.account_id);
    if (!original) throw new Error('Refresh Accounts and select the account again.');
    if (!await confirmAction('Save account details for ' + original.email + '? IDs and purchase history will stay intact.', 'Save details')) return;
    const result = await api('accounts/' + data.account_id, 'PUT', {email: data.email,
      ...(original.customer_id !== null ? {name: data.name} : {})});
    resetEditor(form);
    if (original.id === principal.id && original.email !== result.email) {
      endSession(); message('Email updated. Please sign in with your new email.'); return;
    }
    message('Account details updated.'); await loadView('accounts');
  });
  handleForm(byId('account-password'), ['admin'], async (data, form) => {
    if (data.password !== data.confirm_password) throw new Error('Passwords do not match.');
    if (!await confirmAction('Reset this account\'s password? The old password and all existing sessions will stop working.', 'Reset password')) return;
    await api('accounts/' + data.account_id + '/password', 'PUT', {password: data.password});
    const ownAccount = String(principal.id) === data.account_id;
    resetEditor(form);
    if (ownAccount) { endSession(); message('Password reset. Please sign in with your new password.'); return; }
    message('Password reset. Existing sessions have ended.'); await loadView('accounts');
  });
  handleForm(byId('account-search'), ['admin'], () => renderAccounts(accountRows, byId('results')));
  byId('account-search-clear').addEventListener('click', () => run(['admin'], () => {
    field(byId('account-search'), 'query').value = ''; renderAccounts(accountRows, byId('results'));
  }).catch(showError));
  byId('account-status-view').addEventListener('click', () => run(['admin'], () => {
    accountFilter = accountFilter === 'active' ? 'disabled' : 'active';
    field(byId('account-search'), 'query').value = ''; renderAccounts(accountRows, byId('results'));
  }).catch(showError));
  sidebarState(false);
  updateVisibility();
  token = 'cookie';
  syncPrincipal(true).then(() => loadView('menu')).catch(error => {
    if (principal) return;
    if (error instanceof Cancelled) showSessionView(false);
    else endSession();
  });
  api('health').then(status => {
    const ready = status.sql === 'connected' && status.mongo === 'connected';
    byId('health').textContent = ready ? 'All systems ready' : 'Some services are unavailable';
    byId('health').dataset.status = ready ? 'ready' : 'unavailable';
    byId('health').title = 'SQL: ' + status.sql + ' · MongoDB: ' + status.mongo;
  }).catch(error => {
    // Public deployments deliberately keep database diagnostics private.
    // An unavailable diagnostic URL is not evidence of a database outage.
    if (error.status === 404) { byId('health').hidden = true; return; }
    byId('health').textContent = 'Service unavailable';
  });
})();
