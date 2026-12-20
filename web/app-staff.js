/* Ember web app, part 4: back office (dashboard, menu, stock, buying, guests, team, offers, waste, reports, settings). */
(function () {
  'use strict';
  var h = K.h, A = K.api, B = EM.BO = {};

  /* Online orders placed from this browser. The demo server keeps its database in a
     temporary folder on the host, so an order placed from the guest site can outlive
     the request that made it only in the browser. The guest flow saves each order
     here, and this is where the back office reads it, next to the server's own checks. */
  function browserOrders() {
    var out = [];
    try {
      for (var i = 0; i < localStorage.length; i++) {
        var k = localStorage.key(i);
        if (!k || k.indexOf('em_order_') !== 0) continue;
        var rec = JSON.parse(localStorage.getItem(k) || 'null');
        var o = rec && rec.order;
        if (!o || !o.code) continue;
        out.push({saved_at: rec.saved_at || 0, code: o.code, name: o.name || 'Guest',
          items: (o.lines || []).reduce(function (sum, l) { return sum + (l.qty || 0); }, 0),
          where: o.table ? 'table ' + o.table : 'pick-up',
          state: ['Received', 'Cooking', 'Ready', 'Collected'][Math.max(0, Math.min(3, (o.step || 1) - 1))],
          total: (o.totals || {}).total || 0});
      }
    } catch (e) {}
    out.sort(function (a, b) { return b.saved_at - a.saved_at; });
    return out.slice(0, 6);
  }
  EM.BO_NAV = [['Overview', [['dashboard', 'grid', 'Dashboard'], ['reports', 'chart', 'Reports']]], ['Menu and stock', [['menu', 'utensils', 'Menu'], ['inventory', 'box', 'Inventory'], ['purchasing', 'truck', 'Purchasing'], ['waste', 'trash', 'Waste and voids']]],
    ['People', [['guests', 'users', 'Guests'], ['team', 'user', 'Team and shifts'], ['promos', 'tag', 'Offers']]], ['System', [['settings', 'cog', 'Settings']]]];
  var RULES = ['A check needs at least one item before it is sent (R1)', 'A table holds one open dine-in check (R2)', 'Items that are 86\'d or out of stock cannot be added (R3)', 'Required options must be chosen (R4)',
    'Course 1 fires on send, later courses wait for a server (R5)', 'Kitchen flow is cooking, ready, served (R6)', 'Firing an item takes its recipe from stock (R7)', 'A discount above 20% needs a manager PIN (R8)',
    'Service charge 12% for parties of 6 or more (R9)', 'Tax is 14% on the net bill and service (R10)', 'A payment can never exceed what is due (R11)', 'Voiding a sent item needs a manager PIN and a reason (R12)',
    'Bookings run 12:00 to 22:00 with a 15 minute grace (R13)', '1 point per 10 spent, 100 points are worth 10 off (R14)', 'Happy hour 16:00 to 18:00 takes 20% off drinks (R15)', 'Late tickets turn amber then red (R16)',
    'Signing in clocks the person in (R17)', 'Low stock is suggested on purchase orders by supplier (R18)', 'Online orders need 8.00 and 15 minutes lead time (R19)', 'A paid check sends the table to cleaning (R20)'];
  function mini(label, v, max, color) { return h('div', {class: 'bar-row'}, h('span', null, label), h('div', {class: 'track'}, h('i', {style: {width: Math.max(2, v / Math.max(max, 1) * 100) + '%', background: color || 'var(--accent)'}})), h('b', {class: 'right'}, EM.money(v))); }
  function heat(hours) {
    var max = Math.max.apply(null, hours.concat([1])), cells = h('div', {class: 'heat'}), lab = h('div', {class: 'heat-l'});
    hours.forEach(function (v, i) { cells.appendChild(h('i', {title: i + ':00  ' + EM.money(v), style: {opacity: Math.max(.08, v / max)}})); lab.appendChild(h('span', null, i % 3 === 0 ? String(i) : '')); });
    return h('div', null, cells, lab);
  }

  B.dashboard = function (root) {
    A('dashboard').then(function (d) {
      var diff = d.sales_last_week ? Math.round((d.sales_today - d.sales_last_week) / d.sales_last_week * 100) : 0;
      root.appendChild(EM.title('Good service, ' + EM.session().name.split(' ')[0], K.date(K.today(), {weekday: 'long', day: 'numeric', month: 'long'}) + '  ' + d.clocked_in + ' people on shift'));
      if (d.alerts.length) root.appendChild(h('div', {class: 'alerts'}, d.alerts.map(function (a) { return h('div', {class: 'alert ' + a.kind, onclick: function () { EM.go(a.go); }}, K.icon('alert', 18), a.text, h('span', {class: 'grow'}), K.icon('chevr', 16)); })));
      root.appendChild(h('div', {class: 'hero-kpi'},
        h('div', {class: 'kpi'}, h('small', null, 'Sales today'), h('b', null, EM.money(d.sales_today)), h('em', {class: diff >= 0 ? 'up' : 'down'}, (diff >= 0 ? '+' : '') + diff + '% vs last week')),
        h('div', {class: 'kpi'}, h('small', null, 'Open checks'), h('b', null, String(d.open_checks)), h('em', null, EM.money(d.open_total) + ' still to collect')),
        h('div', {class: 'kpi'}, h('small', null, 'Kitchen tickets'), h('b', null, String(d.tickets)), h('em', {class: d.late_tickets ? 'down' : 'up'}, d.late_tickets + ' late  avg ' + d.avg_ticket_min + ' min')),
        h('div', {class: 'kpi'}, h('small', null, 'Tables in use'), h('b', null, (d.tables_total - d.tables.free - d.tables.dirty - d.tables.reserved) + ' of ' + d.tables_total), h('em', null, d.seats_used + ' of ' + d.seats_total + ' seats'))));
      var rowA = h('div', {class: 'grid cols-main', style: {marginBottom: '18px'}},
        K.card('Sales, last 14 days', K.bars(d.spark.map(function (v, i) { return {label: String(i + 1), value: v, color: i === d.spark.length - 1 ? '#FF4C00' : '#1D68B5'}; }), {height: 220})),
        K.card('Today by hour', h('div', null, heat(d.hours), h('div', {class: 'row', style: {marginTop: '14px'}}, K.badge(d.orders_today + ' checks', 'info'), K.badge(d.covers_today + ' covers'), K.badge('Avg ' + EM.money(d.avg_check), 'ok'), K.badge('Tips ' + EM.money(d.tips_today))))));
      root.appendChild(rowA);
      var online = browserOrders();
      if (online.length) {
        root.appendChild(K.card('Online orders from this browser', h('div', {class: 'list'}, online.map(function (o) {
          return h('div', {class: 'item'}, h('b', null, o.code),
            h('span', {class: 'grow muted'}, o.name + ' · ' + o.items + (o.items === 1 ? ' dish · ' : ' dishes · ') + o.where),
            K.badge(o.state, 'info'), h('b', null, EM.money(o.total)));
        })), h('p', {class: 'muted small', style: {marginTop: '10px'}},
          'These were placed from the guest site in this browser and are kept here, alongside the checks the demo server holds. Nothing was charged.')));
      }
      var tops = d.top, mx = Math.max.apply(null, tops.map(function (t) { return t.qty; }).concat([1]));
      root.appendChild(h('div', {class: 'grid cols-3'},
        K.card('Next bookings', h('div', null, d.upcoming.map(function (r) { return h('div', {class: 'resrow'}, h('span', {class: 'at'}, r.at), h('div', null, h('b', null, r.guest_name), h('small', {class: 'muted', style: {display: 'block'}}, r.party + ' guests' + (r.table_label ? '  ' + r.table_label : ''))), r.late ? K.badge('Late', 'bad') : K.badge(r.in_min > 0 ? 'in ' + r.in_min + ' min' : 'now', 'info')); }), d.upcoming.length ? null : h('p', {class: 'empty'}, 'No more bookings today'))),
        K.card('Best sellers, last 14 days', h('div', null, tops.map(function (t) { return h('div', {class: 'bar-row'}, h('span', null, t.name), h('div', {class: 'track'}, h('i', {style: {width: t.qty / mx * 100 + '%'}})), h('b', {class: 'right'}, String(t.qty))); }))),
        K.card('Watch list', h('div', {class: 'stack'}, h('div', null, h('small', {class: 'muted'}, '86 list'), h('div', {class: 'row'}, d.eighty_six.length ? d.eighty_six.map(function (i) { return K.badge(i.name, 'bad'); }) : h('span', null, 'Nothing is 86\'d'))),
          h('div', null, h('small', {class: 'muted'}, 'Low stock'), h('div', {class: 'row'}, d.low_stock.map(function (g) { return K.badge(g.name + ' ' + Math.round(g.stock * 10) / 10 + g.unit, g.status === 'out' ? 'bad' : 'warn'); })))))));
    }).catch(K.fail);
  };

  B.menu = function (root) {
    var cat = B._cat || 0;
    root.appendChild(EM.title('Menu', 'Prices, margins, recipes and options', K.btn('New item', 'primary', function () { editItem(null); }, 'plus')));
    A('menu/admin').then(function (m) {
      root.appendChild(h('div', {class: 'chips', style: {marginBottom: '14px'}}, [{id: 0, name: 'All'}].concat(m.categories).map(function (c) { return h('button', {type: 'button', class: 'chip' + (cat === c.id ? ' on' : ''), onclick: function () { B._cat = c.id; K.refresh(); }}, c.name); })));
      var cn = {}; m.categories.forEach(function (c) { cn[c.id] = c; });
      var rows = m.items.filter(function (i) { return !cat || i.category_id === cat; }).map(function (i) { return Object.assign({cat: cn[i.category_id].name, color: cn[i.category_id].color}, i); });
      root.appendChild(K.card('', K.table({search: true, pageSize: 14, rows: rows, onRow: function (r) { editItem(r, m); },
        cols: [{key: 'name', label: 'Item', render: function (r) { return h('div', {class: 'cell'}, h('span', {class: 'swatch', style: {background: r.color}}), h('div', null, h('b', null, r.name), h('small', null, r.cat + '  ' + r.prep_min + ' min  course ' + r.course))); }}, {key: 'price', label: 'Price', align: 'right', render: function (r) { return EM.money(r.price); }},
          {key: 'food_cost', label: 'Food cost', align: 'right', render: function (r) { return EM.money(r.food_cost); }}, {key: 'margin', label: 'Margin', align: 'right', render: function (r) { return h('span', {class: r.margin >= 65 ? 'up' : r.margin < 55 ? 'down' : ''}, r.margin + '%'); }},
          {key: 'sold30', label: 'Sold 30 days', align: 'right'}, {key: 'portions', label: 'Portions left', align: 'right', render: function (r) { return r.portions >= 999 ? 'No recipe' : String(r.portions); }},
          {key: 'active', label: 'Status', render: function (r) { return !r.active ? K.badge('Hidden') : r.eighty_six ? K.badge('86', 'bad') : r.available ? K.badge('On', 'ok') : K.badge('Sold out', 'warn'); }}]})));
    }).catch(K.fail);
    function editItem(it, m) {
      A('menu/admin').then(function (md) {
        var f = {name: K.input({value: it ? it.name : ''}), desc: K.input({value: it ? it.description : ''}), price: K.input({type: 'number', step: '0.1', value: it ? it.price : ''}), cost: K.input({type: 'number', step: '0.1', value: it ? it.cost : ''}), prep: K.input({type: 'number', value: it ? it.prep_min : 8}),
          cat: K.select(md.categories.map(function (c) { return [c.id, c.name]; }), it ? it.category_id : md.categories[0].id), course: K.select([[1, 'Course 1'], [2, 'Course 2'], [3, 'Course 3']], it ? it.course : 1), tags: K.input({value: it ? it.tags : '', placeholder: 'veg, spicy'})};
        var acts = [];
        if (it) {
          acts.push(h('button', {class: 'btn ghost', onclick: function () { A('menu/active', {id: it.id, active: !it.active}).then(function () { mo.close(); EM.dropMenu(); K.refresh(); }); }}, it.active ? 'Hide from menu' : 'Show on menu'));
          acts.push(h('button', {class: 'btn ghost', onclick: function () { A('86', {id: it.id, on: !it.eighty_six}).then(function () { mo.close(); EM.dropMenu(); K.refresh(); }); }}, it.eighty_six ? 'Bring back' : 'Mark 86'));
          acts.push(h('button', {class: 'btn soft', onclick: function () { mo.close(); recipe(it, md); }}, 'Recipe'));
        }
        acts.push(h('button', {class: 'btn primary', onclick: function () {
          A('menu/save', {id: it ? it.id : null, name: f.name.value, description: f.desc.value, price: +f.price.value, cost: +f.cost.value, prep_min: +f.prep.value, category_id: +f.cat.value, course: +f.course.value, tags: f.tags.value}).then(function () { mo.close(); EM.dropMenu(); K.toast('Menu item saved'); K.refresh(); }).catch(K.fail);
        }}, 'Save'));
        var mo = K.modal(it ? 'Edit ' + it.name : 'New menu item', h('div', {class: 'stack'}, K.field('Name', f.name), K.field('Description', f.desc), h('div', {class: 'form-grid'}, K.field('Price', f.price), K.field('Cost', f.cost), K.field('Prep minutes', f.prep)), h('div', {class: 'form-grid'}, K.field('Category', f.cat), K.field('Course', f.course), K.field('Tags', f.tags))), acts, {wide: true});
      });
    }
    function recipe(it, md) {
      var lines = it.recipe.map(function (r) { return {ingredient_id: r.ingredient_id, qty: r.qty}; }), box = h('div', {class: 'list'});
      var add = K.select(md.ingredients.map(function (g) { return [g.id, g.name + ' (' + g.unit + ')']; }), ''), aq = K.input({type: 'number', step: '0.01', placeholder: 'Quantity'});
      function draw() { K.clear(box); lines.forEach(function (l, i) { var g = md.ingredients.filter(function (x) { return x.id === l.ingredient_id; })[0]; box.appendChild(h('div', {class: 'item'}, h('div', {class: 'grow'}, h('b', null, g.name)), h('span', null, l.qty + ' ' + g.unit), h('button', {class: 'icon-btn', 'aria-label': 'Remove', onclick: function () { lines.splice(i, 1); draw(); }}, K.icon('x', 16)))); }); if (!lines.length) box.appendChild(h('p', {class: 'empty'}, 'No ingredients yet')); }
      draw();
      var mo = K.modal('Recipe for ' + it.name, h('div', {class: 'stack'}, h('p', {class: 'muted'}, 'Each sale takes these amounts from stock.'), box, h('div', {class: 'row'}, h('div', {class: 'grow'}, add), h('div', {style: {width: '110px'}}, aq), K.btn('Add', 'soft', function () { if (+aq.value > 0) { lines.push({ingredient_id: +add.value, qty: +aq.value}); aq.value = ''; draw(); } }))), [
        h('button', {class: 'btn primary', onclick: function () { A('menu/recipe', {id: it.id, lines: lines}).then(function () { mo.close(); K.toast('Recipe saved'); K.refresh(); }).catch(K.fail); }}, 'Save recipe')], {wide: true});
    }
  };

  B.inventory = function (root) {
    var only = B._low || false;
    root.appendChild(EM.title('Inventory', 'What is on the shelf and how long it will last', h('div', {class: 'row'}, h('div', {class: 'seg'}, [['All', false], ['Needs attention', true]].map(function (x) { return h('button', {type: 'button', class: only === x[1] ? 'on' : '', onclick: function () { B._low = x[1]; K.refresh(); }}, x[0]); })), K.btn('Log waste', 'ghost', function () { wasteDialog(); }, 'trash'))));
    A('inventory').then(function (rows) {
      var worth = rows.reduce(function (s, r) { return s + r.value; }, 0);
      root.appendChild(h('div', {class: 'grid cols-3', style: {marginBottom: '16px'}}, K.stat('box', 'Stock value', EM.money(worth), null, '#1D68B5'), K.stat('alert', 'Below par', String(rows.filter(function (r) { return r.status === 'low'; }).length), null, '#FF4C00'), K.stat('x', 'Out of stock', String(rows.filter(function (r) { return r.status === 'out'; }).length), null, '#C42B44')));
      rows = rows.filter(function (r) { return !only || r.status !== 'ok'; });
      root.appendChild(K.card('', K.table({search: true, pageSize: 14, rows: rows, onRow: function (r) { adjust(r); }, cols: [{key: 'name', label: 'Ingredient', render: function (r) { return h('div', null, h('b', null, r.name), h('small', {class: 'muted', style: {display: 'block'}}, r.supplier || '')); }},
        {key: 'stock', label: 'In stock', render: function (r) { return h('div', null, h('b', null, Math.round(r.stock * 100) / 100 + ' ' + r.unit), h('div', {class: 'stock-bar ' + r.status}, h('i', {style: {width: Math.min(100, r.stock / Math.max(r.par * 2, 1) * 100) + '%'}}))); }},
        {key: 'par', label: 'Par', align: 'right'}, {key: 'days_left', label: 'Days left', align: 'right', render: function (r) { return r.days_left === null ? '-' : String(r.days_left); }}, {key: 'unit_cost', label: 'Unit cost', align: 'right', render: function (r) { return EM.money(r.unit_cost); }},
        {key: 'status', label: 'Status', render: function (r) { return r.status === 'ok' ? K.badge('OK', 'ok') : r.status === 'low' ? K.badge('Low', 'warn') : K.badge('Out', 'bad'); }}]})));
      B._inv = rows;
    }).catch(K.fail);
    function adjust(r) {
      var d = K.input({type: 'number', step: '0.1', placeholder: 'For example 5 or -2'}), why = K.input({placeholder: 'Reason, for example count or delivery'});
      var m = K.modal('Adjust ' + r.name, h('div', {class: 'stack'}, h('p', {class: 'muted'}, 'In stock now: ' + Math.round(r.stock * 100) / 100 + ' ' + r.unit), K.field('Change', d), K.field('Reason', why)), [h('button', {class: 'btn primary', onclick: function () { A('stock/adjust', {id: r.id, delta: +d.value, reason: why.value}).then(function () { m.close(); K.toast('Stock updated'); K.refresh(); }).catch(K.fail); }}, 'Save')]);
    }
    function wasteDialog() {
      A('inventory').then(function (all) { var s = K.select(all.map(function (g) { return [g.id, g.name + ' (' + Math.round(g.stock * 100) / 100 + ' ' + g.unit + ')']; }), ''), q = K.input({type: 'number', step: '0.1', placeholder: 'Quantity'}), why = K.input({placeholder: 'Why was it wasted'});
        var m = K.modal('Log waste', h('div', {class: 'stack'}, K.field('Ingredient', s), K.field('Quantity', q), K.field('Reason', why)), [h('button', {class: 'btn primary', onclick: function () { A('waste/add', {id: +s.value, qty: +q.value, reason: why.value, staff_id: EM.session().id}).then(function () { m.close(); K.toast('Waste logged'); K.refresh(); }).catch(K.fail); }}, 'Log waste')]); });
    }
  };

  B.purchasing = function (root) {
    root.appendChild(EM.title('Purchasing', 'Suggested orders from low stock, and orders on the way'));
    A('purchasing').then(function (d) {
      root.appendChild(h('div', {class: 'grid cols-2', style: {marginBottom: '18px'}}, d.suggestions.map(function (s) {
        return K.card('Suggested: ' + s.supplier, h('div', {class: 'stack'}, h('div', {class: 'list'}, s.lines.map(function (l) { return h('div', {class: 'row between'}, h('span', null, l.name), h('b', null, l.qty + ' ' + l.unit)); })), h('div', {class: 'row between'}, h('b', null, EM.money(s.total)), K.btn('Create order', 'primary sm', function () { A('po/auto', {supplier_id: s.supplier_id}).then(function () { K.toast('Purchase order drafted'); K.refresh(); }).catch(K.fail); }))));
      }).concat(d.suggestions.length ? [] : [K.card('Suggested orders', h('p', {class: 'empty'}, 'Everything is above par'))])));
      root.appendChild(K.card('Purchase orders', h('div', {class: 'list'}, d.orders.map(function (p) {
        var acts = [];
        if (p.status === 'draft') { acts.push(K.btn('Send', 'primary sm', function () { A('po/set', {id: p.id, status: 'sent'}).then(K.refresh).catch(K.fail); })); acts.push(K.btn('Cancel', 'ghost sm', function () { A('po/set', {id: p.id, status: 'cancelled'}).then(K.refresh).catch(K.fail); })); }
        if (p.status === 'sent') acts.push(K.btn('Mark received', 'primary sm', function () { A('po/set', {id: p.id, status: 'received'}).then(function () { K.toast('Stock added'); K.refresh(); }).catch(K.fail); }));
        return h('div', {class: 'item'}, h('div', {class: 'grow'}, h('b', null, 'PO ' + p.id + '  ' + p.supplier), h('small', null, p.lines.map(function (l) { return l.name + ' ' + l.qty + l.unit; }).join(', '))), h('b', null, EM.money(p.total)), EM.statusBadge(p.status === 'cancelled' ? 'cancelled' : p.status), acts);
      }))));
      root.appendChild(h('div', {style: {height: '18px'}}));
      root.appendChild(K.card('Suppliers', K.table({rows: d.suppliers, cols: [{key: 'name', label: 'Supplier'}, {key: 'contact', label: 'Contact'}, {key: 'phone', label: 'Phone'}, {key: 'lead_days', label: 'Lead days', align: 'right'}, {key: 'ingredients', label: 'Ingredients', align: 'right'}]})));
    }).catch(K.fail);
  };

  B.waste = function (root) {
    root.appendChild(EM.title('Waste and voids', 'Everything that was thrown away or cancelled, with who approved it'));
    A('waste').then(function (d) {
      root.appendChild(h('div', {class: 'grid cols-2'}, K.card('Waste log, 30 day cost ' + EM.money(d.cost30), K.table({pageSize: 8, rows: d.rows, cols: [{key: 'at', label: 'When', render: function (r) { return K.date(r.at.slice(0, 10), {day: 'numeric', month: 'short'}); }}, {key: 'what', label: 'What', render: function (r) { return r.ingredient || r.item; }}, {key: 'qty', label: 'Qty', align: 'right'}, {key: 'reason', label: 'Reason'}, {key: 'cost', label: 'Cost', align: 'right', render: function (r) { return EM.money(r.cost); }}]})),
        K.card('Voids', K.table({pageSize: 8, rows: d.voids, cols: [{key: 'code', label: 'Check'}, {key: 'amount', label: 'Amount', align: 'right', render: function (r) { return EM.money(r.amount); }}, {key: 'reason', label: 'Reason'}, {key: 'staff', label: 'By'}, {key: 'approver', label: 'Approved'}]}))));
    }).catch(K.fail);
  };

  B.guests = function (root) {
    root.appendChild(EM.title('Guests', 'Loyalty, allergies and visit history', K.btn('Add guest', 'primary', function () { addGuest(); }, 'plus')));
    A('guests').then(function (rows) {
      root.appendChild(K.card('', K.table({search: true, pageSize: 12, rows: rows, onRow: function (r) { detail(r.id); }, cols: [{key: 'name', label: 'Guest', render: function (r) { return h('div', {class: 'cell'}, K.avatar(r.name, 34), h('div', null, h('b', null, r.name), h('small', null, r.phone))); }}, {key: 'tier', label: 'Tier', render: function (r) { return K.badge(r.tier, r.tier === 'Gold' ? 'warn' : r.tier === 'Silver' ? 'info' : ''); }},
        {key: 'points', label: 'Points', align: 'right'}, {key: 'visits', label: 'Visits', align: 'right'}, {key: 'spent', label: 'Spent here', align: 'right', render: function (r) { return EM.money(r.spent); }}, {key: 'allergies', label: 'Allergies', render: function (r) { return r.allergies ? K.badge(r.allergies, 'bad') : ''; }}, {key: 'vip', label: '', render: function (r) { return r.vip ? K.badge('VIP', 'warn') : ''; }}]})));
    }).catch(K.fail);
    function detail(id) {
      A('guest?id=' + id).then(function (g) {
        var al = K.input({value: g.allergies}), nt = K.input({value: g.notes});
        var m = K.modal(g.name, h('div', {class: 'stack'}, h('div', {class: 'row'}, K.badge(g.tier, 'info'), K.badge(g.points + ' points'), K.badge(g.visits + ' visits'), K.badge(EM.money(g.spent) + ' spent', 'ok')),
          h('div', {class: 'form-grid'}, K.field('Allergies', al), K.field('Notes', nt)), h('div', null, h('h5', {class: 'muted'}, 'Favourites'), h('div', {class: 'row'}, g.favorites.map(function (f) { return K.badge(f.name + ' x' + f.qty); }))),
          h('div', null, h('h5', {class: 'muted'}, 'Recent checks'), h('div', {class: 'list'}, g.orders.slice(0, 5).map(function (o) { return h('div', {class: 'item'}, h('b', null, o.code), h('span', {class: 'grow muted'}, o.opened_at.slice(0, 10)), h('b', null, EM.money(o.total))); })))), [
          h('button', {class: 'btn ghost', onclick: function () { A('guest/update', {id: id, vip: !g.vip}).then(function () { m.close(); K.refresh(); }); }}, g.vip ? 'Remove VIP' : 'Make VIP'),
          h('button', {class: 'btn primary', onclick: function () { A('guest/update', {id: id, allergies: al.value, notes: nt.value}).then(function () { m.close(); K.toast('Guest saved'); K.refresh(); }).catch(K.fail); }}, 'Save')], {wide: true});
      });
    }
    function addGuest() {
      var f = {n: K.input({placeholder: 'Full name'}), p: K.input({placeholder: 'Phone'}), e: K.input({placeholder: 'Email'}), a: K.input({placeholder: 'Allergies'})};
      var m = K.modal('Add a guest', h('div', {class: 'stack'}, K.field('Name', f.n), K.field('Phone', f.p), K.field('Email', f.e), K.field('Allergies', f.a)), [h('button', {class: 'btn primary', onclick: function () { A('guest/add', {name: f.n.value, phone: f.p.value, email: f.e.value, allergies: f.a.value}).then(function () { m.close(); K.refresh(); }).catch(K.fail); }}, 'Add guest')]);
    }
  };

  B.team = function (root) {
    root.appendChild(EM.title('Team and shifts', 'Hours, labour cost and tips for the last 7 days', K.btn('Add staff', 'primary', function () { addStaff(); }, 'plus')));
    Promise.all([A('team'), A('shifts')]).then(function (r) {
      var t = r[0], sh = r[1];
      root.appendChild(h('div', {class: 'grid cols-3', style: {marginBottom: '16px'}}, K.stat('clock', 'Hours, 7 days', String(t.hours7), null, '#1D68B5'), K.stat('dollar', 'Labour cost, 7 days', EM.money(t.labor7), null, '#FF4C00'), K.stat('users', 'On shift now', String(t.staff.filter(function (s) { return s.on_shift; }).length), null, '#1E7F52')));
      root.appendChild(K.card('Today\'s shifts', h('div', {class: 'stack'}, sh.map(function (s) {
        var a = (+s.clock_in.slice(11, 13) + +s.clock_in.slice(14, 16) / 60), b = s.clock_out ? (+s.clock_out.slice(11, 13) + +s.clock_out.slice(14, 16) / 60) : new Date().getHours() + new Date().getMinutes() / 60;
        return h('div', {class: 'row'}, h('div', {style: {width: '180px'}, class: 'cell'}, K.avatar(s.name, 28), h('div', null, h('b', null, s.name), h('small', null, s.role))), h('div', {class: 'grow shiftbar'}, h('i', {style: {insetInlineStart: (a / 24 * 100) + '%', width: Math.max(2, (b - a) / 24 * 100) + '%', background: s.color}})), h('span', {style: {width: '110px', textAlign: 'end'}}, EM.time(s.clock_in) + ' to ' + (s.clock_out ? EM.time(s.clock_out) : 'now')));
      }))));
      root.appendChild(h('div', {style: {height: '18px'}}));
      root.appendChild(K.card('Team', K.table({rows: t.staff, pageSize: 14, cols: [{key: 'name', label: 'Name', render: function (r) { return h('div', {class: 'cell'}, K.avatar(r.name, 32), h('div', null, h('b', null, r.name), h('small', null, r.role + (r.station ? '  ' + r.station : '')))); }}, {key: 'hours7', label: 'Hours', align: 'right'}, {key: 'cost7', label: 'Cost', align: 'right', render: function (r) { return EM.money(r.cost7); }}, {key: 'tips7', label: 'Tips', align: 'right', render: function (r) { return EM.money(r.tips7); }},
        {key: 'on_shift', label: 'Now', render: function (r) { return r.on_shift ? K.badge('On shift', 'ok') : K.badge('Off'); }}, {key: 'active', label: '', noSort: true, render: function (r) { return h('button', {class: 'btn sm ghost', onclick: function (e) { e.stopPropagation(); A('team/active', {id: r.id, active: !r.active}).then(K.refresh).catch(K.fail); }}, r.active ? 'Deactivate' : 'Activate'); }}]})));
    }).catch(K.fail);
    function addStaff() {
      var f = {n: K.input({placeholder: 'Full name'}), r: K.select([['server', 'Server'], ['cook', 'Cook'], ['host', 'Host'], ['manager', 'Manager']], 'server'), p: K.input({placeholder: '4 digits', maxlength: 4}), w: K.input({type: 'number', value: 9}), s: K.select([['', 'No station'], 'grill', 'fry', 'cold', 'pastry', 'bar'], '')};
      var m = K.modal('Add staff', h('div', {class: 'stack'}, K.field('Name', f.n), h('div', {class: 'form-grid'}, K.field('Role', f.r), K.field('PIN', f.p)), h('div', {class: 'form-grid'}, K.field('Hourly wage', f.w), K.field('Station', f.s))), [h('button', {class: 'btn primary', onclick: function () { A('team/add', {name: f.n.value, role: f.r.value, pin: f.p.value, wage: +f.w.value, station: f.s.value}).then(function () { m.close(); K.refresh(); }).catch(K.fail); }}, 'Add')]);
    }
  };

  B.promos = function (root) {
    root.appendChild(EM.title('Offers', 'Promo codes and the automatic happy hour', K.btn('New code', 'primary', function () { addPromo(); }, 'plus')));
    A('promos').then(function (rows) {
      root.appendChild(h('div', {class: 'alert info', style: {marginBottom: '16px', cursor: 'default'}}, K.icon('clock', 18), 'Happy hour is automatic: 20% off every drink from 16:00 to 18:00.'));
      root.appendChild(h('div', {class: 'grid cols-3'}, rows.map(function (p) { return K.card(p.code, h('div', {class: 'stack'}, h('p', null, p.name), h('div', {class: 'row'}, K.badge(p.percent + '% off', 'info'), p.min_total ? K.badge('Min ' + EM.money(p.min_total)) : null, p.drinks_only ? K.badge('Drinks only', 'warn') : null, K.badge('Used ' + p.uses)), K.btn(p.active ? 'Switch off' : 'Switch on', 'ghost sm', function () { A('promo/toggle', {id: p.id}).then(K.refresh); })), p.active ? K.badge('Active', 'ok') : K.badge('Off')); })));
    }).catch(K.fail);
    function addPromo() {
      var f = {c: K.input({placeholder: 'CODE'}), n: K.input({placeholder: 'Name'}), p: K.input({type: 'number', value: 10}), m: K.input({type: 'number', value: 0})}, dr = h('input', {type: 'checkbox'});
      var m = K.modal('New promo code', h('div', {class: 'stack'}, K.field('Code', f.c), K.field('Name', f.n), h('div', {class: 'form-grid'}, K.field('Percent off', f.p), K.field('Minimum bill', f.m)), h('label', {class: 'row'}, dr, 'Drinks only')), [h('button', {class: 'btn primary', onclick: function () { A('promo/add', {code: f.c.value, name: f.n.value, percent: +f.p.value, min_total: +f.m.value, drinks_only: dr.checked}).then(function () { m.close(); K.refresh(); }).catch(K.fail); }}, 'Create')]);
    }
  };

  B.reports = function (root) {
    var days = B._rd || 14, end = K.today(), start = K.addDays(end, -(days - 1));
    root.appendChild(EM.title('Reports', K.date(start) + ' to ' + K.date(end), h('div', {class: 'row'}, h('div', {class: 'seg'}, [7, 14, 20].map(function (n) { return h('button', {type: 'button', class: days === n ? 'on' : '', onclick: function () { B._rd = n; K.refresh(); }}, n + ' days'); })), K.btn('Print', 'ghost', function () { window.print(); }, 'printer'))));
    A('report?start=' + start + '&end=' + end).then(function (r) {
      root.appendChild(h('div', {class: 'hero-kpi'}, [['Sales', EM.money(r.sales), r.orders + ' checks'], ['Average check', EM.money(r.avg_check), r.covers + ' covers'], ['Food cost', r.food_cost_pct + '%', 'of net sales'], ['Labour', r.labor_pct + '%', EM.money(r.labor)]].map(function (x) { return h('div', {class: 'kpi'}, h('small', null, x[0]), h('b', null, x[1]), h('em', null, x[2])); })));
      root.appendChild(h('div', {class: 'grid cols-main', style: {marginBottom: '18px'}}, K.card('Sales per day', K.bars(r.series.map(function (d) { return {label: d.day.slice(8), value: d.sales, color: '#FF4C00'}; }), {height: 240}), K.btn('CSV', 'ghost sm', function () { K.csv('ember-sales.csv', ['day', 'sales', 'checks', 'covers'], r.series.map(function (d) { return [d.day, d.sales, d.orders, d.covers]; })); })),
        K.card('By hour of day', h('div', null, heat(r.hours), h('div', {class: 'row', style: {marginTop: '14px'}}, K.badge('Tips ' + EM.money(r.tips)), K.badge('Discounts ' + EM.money(r.discounts), 'warn'), K.badge(r.void_count + ' voids ' + EM.money(r.void_amount), 'bad'), r.rating ? K.badge(r.rating + ' stars, ' + r.ratings + ' ratings', 'ok') : null)))));
      var catMax = Math.max.apply(null, r.categories.map(function (c) { return c.revenue; }).concat([1])), topMax = Math.max.apply(null, r.top.map(function (c) { return c.qty; }).concat([1]));
      root.appendChild(h('div', {class: 'grid cols-3', style: {marginBottom: '18px'}}, K.card('Sales by category', h('div', null, r.categories.map(function (c) { return mini(c.name, c.revenue, catMax, c.color); }))),
        K.card('Top 10 dishes', h('div', null, r.top.map(function (t) { return h('div', {class: 'bar-row'}, h('span', null, t.name), h('div', {class: 'track'}, h('i', {style: {width: t.qty / topMax * 100 + '%', background: '#1D68B5'}})), h('b', {class: 'right'}, String(t.qty))); }))),
        K.card('Order types and payments', h('div', null, K.donut(r.kinds.map(function (k, i) { return {label: EM.kindLabel(k.kind), value: k.amount, color: ['#FF4C00', '#1D68B5', '#C42B44', '#626573'][i % 4]}; }), {center: EM.money(r.sales)}), K.legend(r.kinds.map(function (k, i) { return {label: EM.kindLabel(k.kind), value: EM.money(k.amount), color: ['#FF4C00', '#1D68B5', '#C42B44', '#626573'][i % 4]}; })), h('div', {class: 'row', style: {marginTop: '10px'}}, r.methods.map(function (m) { return K.badge(m.method + ' ' + EM.money(m.amount)); }))))));
      root.appendChild(K.card('Servers', K.table({rows: r.servers, cols: [{key: 'name', label: 'Server'}, {key: 'checks', label: 'Checks', align: 'right'}, {key: 'sales', label: 'Sales', align: 'right', render: function (x) { return EM.money(x.sales); }}, {key: 'avg', label: 'Average', align: 'right', render: function (x) { return EM.money(x.avg); }}, {key: 'tips', label: 'Tips', align: 'right', render: function (x) { return EM.money(x.tips); }}]})));
    }).catch(K.fail);
  };

  B.settings = function (root) {
    root.appendChild(EM.title('Settings', 'Language, appearance and house rules'));
    var sel = K.select([['system', 'Follow my device'], ['light', 'Light'], ['dark', 'Dark']], localStorage.getItem('app_theme') || 'system');
    sel.addEventListener('change', function () { K.theme(sel.value); });
    root.appendChild(h('div', {class: 'grid cols-2'}, K.card('Appearance', h('div', {class: 'stack'}, K.field('Theme', sel), K.field('Language', K.langPicker()))), K.card('House rules', h('ul', {class: 'muted'}, RULES.map(function (t) { return h('li', null, t); })))));
  };
})();
