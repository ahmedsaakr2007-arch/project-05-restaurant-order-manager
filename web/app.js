/* Ember web app, part 3: the terminal (floor plan, order screen, kitchen display, pass, checks, bookings). */
(function () {
  'use strict';
  var h = K.h, A = K.api, T = EM.TERM = {};
  EM.TERM_NAV = [['floor', 'floor', 'Floor'], ['quick', 'bag', 'Quick order'], ['kitchen', 'kitchen', 'Kitchen'], ['expo', 'bell2', 'Pass'], ['orders', 'receipt', 'Checks'], ['bookings', 'calendar', 'Bookings']];
  K.registerIcon('receipt', 'M5 3h14v18l-3-2-2 2-2-2-2 2-2-2-3 2zM9 8h6M9 12h6');
  var STATE_LABEL = {free: 'Free', seated: 'Seated', ordering: 'Ordering', cooking: 'Cooking', ready: 'Food ready', eating: 'Eating', reserved: 'Reserved', dirty: 'Needs cleaning'};
  var STATE_COLOR = {free: '#DDDDE4', seated: '#1D68B5', ordering: '#7CB4EE', cooking: '#FF4C00', ready: '#1E7F52', eating: '#626573', reserved: '#164E88', dirty: '#C42B44'};
  EM.poll = function (sel, fn, ms) { var t = setInterval(function () { if (!K.$(sel)) { clearInterval(t); return; } if (!K.$('.backdrop')) fn(); }, ms); };
  var menuCache = null;
  function getMenu() { return menuCache ? Promise.resolve(menuCache) : A('menu').then(function (m) { menuCache = m; return m; }); }
  EM.dropMenu = function () { menuCache = null; };

  /* ------------------------------------------------------------ floor */
  T.floor = function (root) {
    var wrap = h('div'); var top = h('div', {class: 'floor-top'});
    root.className = 'main tmain';
    root.appendChild(top); root.appendChild(wrap);
    function load() {
      A('floor').then(function (f) {
        K.clear(top); K.clear(wrap);
        var c = f.counts;
        top.appendChild(h('div', {class: 'seg'}, [['All', ''], ['Mine', 'mine']].map(function (x) { return h('button', {type: 'button', class: (T._fl || '') === x[1] ? 'on' : '', onclick: function () { T._fl = x[1]; load(); }}, x[0]); })));
        top.appendChild(h('div', {class: 'legend-dots'}, ['free', 'seated', 'ordering', 'cooking', 'ready', 'eating', 'reserved', 'dirty'].map(function (s) { return h('span', null, h('i', {style: {background: STATE_COLOR[s]}}), STATE_LABEL[s] + ' ' + c[s]); })));
        top.appendChild(h('div', {class: 'grow'}));
        top.appendChild(h('span', {class: 'badge info'}, f.seats_used + ' of ' + f.seats_total + ' seats in use'));
        var me = EM.session();
        f.areas.forEach(function (a) {
          var tl = f.tables.filter(function (t) { return t.area_id === a.id; });
          var maxX = Math.max.apply(null, tl.map(function (t) { return t.x + Math.max(2, t.w * 2); }).concat([6])), maxY = Math.max.apply(null, tl.map(function (t) { return Math.floor(t.y / 2) + 1; }).concat([1]));
          var grid = h('div', {class: 'fgrid', style: {gridTemplateColumns: 'repeat(' + maxX + ', 56px)', gridTemplateRows: 'repeat(' + maxY + ', 92px)'}});
          tl.forEach(function (t) {
            var dim = T._fl === 'mine' && (!t.order || t.order.server !== me.name);
            var el = h('button', {type: 'button', class: 'ft st-' + t.state + ' ' + t.shape, style: {gridColumn: (t.x + 1) + ' / span ' + (t.shape === 'bar' ? 2 : Math.max(2, t.w * 2)), gridRow: (Math.floor(t.y / 2) + 1) + ' / span 1', opacity: dim ? .35 : 1}, onclick: function () { tableClick(t); }},
              h('span', {class: 'seats'}, String(t.seats)), h('b', null, t.label),
              t.order ? h('small', null, h('span', {class: 'srv', style: {background: t.order.server_color}}), h('span', {class: 'elapsed'}, t.order.minutes + 'm'), ' ' + EM.money(t.order.total)) : t.state === 'reserved' ? h('small', null, t.reservation.at + ' ' + t.reservation.name) : h('small', null, STATE_LABEL[t.state]));
            grid.appendChild(el);
          });
          wrap.appendChild(h('div', {class: 'area', style: {marginBottom: '16px'}}, h('h3', null, h('i', {style: {background: a.color}}), a.name, h('span', {class: 'muted'}, tl.length + ' tables')), grid));
        });
      }).catch(K.fail);
    }
    function tableClick(t) {
      if (t.order) { EM.go('order', String(t.order.id)); return; }
      if (t.state === 'dirty') { K.confirm('Clean ' + t.label, 'Mark this table as clean and ready for guests?', 'Table is clean', function () { A('clean', {table_id: t.id, dirty: false}).then(function () { load(); }).catch(K.fail); }); return; }
      var gs = K.select([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12], Math.min(t.seats, 4));
      var acts = [h('button', {class: 'btn ghost', onclick: function () { m.close(); }}, 'Cancel')];
      if (t.state === 'reserved') acts.push(h('button', {class: 'btn soft', onclick: function () { m.close(); A('reservation/seat', {id: t.reservation.id, server_id: EM.session().id, table_id: t.id}).then(function (o) { EM.go('order', String(o.id)); }).catch(K.fail); }}, 'Seat the booking'));
      acts.push(h('button', {class: 'btn primary', onclick: function () { m.close(); A('seat', {table_id: t.id, guests: +gs.value, server_id: EM.session().role === 'cook' ? null : EM.session().id}).then(function (o) { EM.go('order', String(o.id)); }).catch(K.fail); }}, 'Seat guests'));
      var m = K.modal('Table ' + t.label + ', ' + t.seats + ' seats', h('div', {class: 'stack'}, t.state === 'reserved' ? h('p', null, 'Booked by ' + t.reservation.name + ' at ' + t.reservation.at + ' for ' + t.reservation.party) : null, K.field('Guests', gs)), acts);
    }
    load(); EM.poll('.floor-top', load, 12000);
  };

  /* ------------------------------------------------------------ item dialog (modifiers, seat, course) */
  function itemDialog(it, o, add) {
    var picks = {}, qty = 1, note = K.input({placeholder: 'Note for the kitchen'});
    var seat = K.select([[0, 'Whole table']].concat([1, 2, 3, 4, 5, 6, 7, 8, 9, 10].map(function (n) { return [n, 'Seat ' + n]; })), 0);
    var course = K.select([[1, 'Course 1, starters'], [2, 'Course 2, mains'], [3, 'Course 3, dessert']], it.course);
    var body = h('div', {class: 'stack'});
    it.groups.forEach(function (g) {
      picks[g.id] = []; var box = h('div', {class: 'mopts'});
      g.options.forEach(function (op) {
        box.appendChild(h('button', {type: 'button', class: 'mopt', onclick: function () {
          var p = picks[g.id], i = p.indexOf(op.id); if (i >= 0) p.splice(i, 1); else { if (p.length >= g.max_pick) p.shift(); p.push(op.id); }
          Array.prototype.forEach.call(box.children, function (c, k) { c.classList.toggle('on', p.indexOf(g.options[k].id) >= 0); });
        }}, op.name + (op.price ? '  +' + EM.money(op.price) : '')));
      });
      body.appendChild(h('div', {class: 'mgroup'}, h('h5', null, g.name + (g.required ? ' (required)' : '')), box));
    });
    if (o.kind === 'dine_in') body.appendChild(h('div', {class: 'form-grid'}, K.field('Seat', seat), K.field('Course', course)));
    body.appendChild(K.field('Note', note));
    var qs = h('b', null, '1');
    var q = h('span', {class: 'qty'}, h('button', {onclick: function () { qty = Math.max(1, qty - 1); qs.textContent = qty; }}, '-'), qs, h('button', {onclick: function () { qty = Math.min(20, qty + 1); qs.textContent = qty; }}, '+'));
    var m = K.modal(it.name + '  ' + EM.money(it.price), body, [q, h('button', {class: 'btn primary', onclick: function () {
      var ids = []; for (var i = 0; i < it.groups.length; i++) { var g = it.groups[i]; if (g.required && !picks[g.id].length) { K.toast('Choose a required option first', 'error'); return; } ids = ids.concat(picks[g.id]); }
      m.close(); add({item_id: it.id, qty: qty, mods: ids, note: note.value, seat: +seat.value, course: +course.value});
    }}, 'Add to check')]);
  }

  /* ------------------------------------------------------------ order screen */
  T.order = function (root) { orderScreen(root, +EM.arg()); };
  T.quick = function (root) {
    root.className = 'main tmain';
    var kind = 'takeout', nm = K.input({placeholder: 'Guest name'});
    root.appendChild(EM.title('Quick order', 'Takeout and delivery checks, no table needed'));
    root.appendChild(h('div', {class: 'card stack', style: {maxWidth: '520px'}}, K.field('Order type', K.select([['takeout', 'Takeout'], ['delivery', 'Delivery']], 'takeout', {onchange: function (e) { kind = e.target.value; }})), K.field('Guest name', nm),
      K.btn('Start the check', 'primary', function () { A('order/new', {kind: kind, server_id: EM.session().id, guest_name: nm.value || 'Guest', guests: 1}).then(function (o) { EM.go('order', String(o.id)); }).catch(K.fail); }, 'plus')));
  };
  function orderScreen(root, id) {
    root.className = 'main tmain';
    var o = null, menu = null, cat = null, menuBox = h('div', {class: 'pos-menu'}), checkBox = h('aside', {class: 'check'});
    root.appendChild(h('div', {class: 'pos'}, menuBox, checkBox));
    function set(d) { o = d; drawCheck(); }
    function act(p) { return p.then(set).catch(K.fail); }
    function drawMenu() {
      K.clear(menuBox);
      menuBox.appendChild(h('div', {class: 'pcats'}, menu.categories.map(function (c) { return h('button', {type: 'button', class: 'pcat' + (cat === c.id ? ' on' : ''), style: {background: c.color}, onclick: function () { cat = c.id; drawMenu(); }}, c.name); })));
      var c = menu.categories.filter(function (x) { return x.id === cat; })[0];
      menuBox.appendChild(h('div', {class: 'ptiles'}, menu.items.filter(function (i) { return i.category_id === cat; }).map(function (it) {
        var out = !it.available;
        return h('button', {type: 'button', class: 'ptile' + (out ? ' out' : ''), style: {background: c.color}, onclick: function () {
          if (out) { K.toast(it.eighty_six ? 'This item is 86\'d for today' : 'Out of stock', 'error'); return; }
          if (o.status === 'paid' || o.status === 'void') return;
          if (it.groups.length || o.kind === 'dine_in') itemDialog(it, o, function (p) { p.order_id = id; act(A('order/item', p)); });
          else act(A('order/item', {order_id: id, item_id: it.id, qty: 1, mods: []}));
        }}, it.portions < 6 && !out ? h('span', {class: 'tag'}, it.portions + ' left') : out ? h('span', {class: 'tag'}, '86') : null, h('span', null, it.name), h('em', null, EM.money(it.price)));
      })));
    }
    function lineDialog(l) {
      var qs = h('b', null, String(l.qty)), q = l.qty, note = K.input({value: l.note, placeholder: 'Note'});
      var body = h('div', {class: 'stack'}, h('p', {class: 'muted'}, l.mods.map(function (m) { return m.name; }).join(', ')));
      if (l.status === 'draft') body.appendChild(h('div', {class: 'row'}, h('span', {class: 'qty'}, h('button', {onclick: function () { q = Math.max(1, q - 1); qs.textContent = q; }}, '-'), qs, h('button', {onclick: function () { q++; qs.textContent = q; }}, '+')), h('span', {class: 'muted'}, 'Quantity')));
      body.appendChild(K.field('Note', note));
      var acts = [h('button', {class: 'btn danger', onclick: function () {
        if (l.status === 'draft') { m.close(); act(A('order/remove', {id: l.id})); } else { m.close(); EM.pinAsk('Void ' + l.name, function (pin, reason) { act(A('order/remove', {id: l.id, pin: pin, reason: reason, staff_id: EM.session().id})); }); }
      }}, l.status === 'draft' ? 'Remove' : 'Void'), h('button', {class: 'btn primary', onclick: function () { m.close(); act(A('order/line', {id: l.id, qty: l.status === 'draft' ? q : null, note: note.value})); }}, 'Save')];
      var m = K.modal(l.name, body, acts);
    }
    function drawCheck() {
      K.clear(checkBox);
      var t = o.totals, drafts = o.lines.filter(function (l) { return l.status === 'draft'; }), held = {};
      o.lines.forEach(function (l) { if (l.status === 'held') held[l.course] = true; });
      checkBox.appendChild(h('div', {class: 'check-head'}, h('div', null, h('b', null, (o.table ? 'Table ' + o.table : EM.kindLabel(o.kind)) + '  ' + o.code), h('small', null, (o.server || 'No server') + '  ' + o.minutes + ' min  ' + (o.customer ? o.customer.name : o.guest_name || '')), h('div', {style: {marginTop: '6px'}}, EM.statusBadge(o.status))),
        h('div', {class: 'row'}, o.kind === 'dine_in' ? h('button', {class: 'btn sm ghost', onclick: function () {
          var g = K.input({type: 'number', min: 1, max: 20, value: o.guests}); var m = K.modal('Guests at the table', K.field('Guests', g), [h('button', {class: 'btn primary', onclick: function () { m.close(); act(A('order/guests', {order_id: id, guests: +g.value})); }}, 'Save')]);
        }}, K.icon('users', 14), String(o.guests)) : null, h('button', {class: 'icon-btn', 'aria-label': 'Close', style: {color: '#fff'}, onclick: function () { EM.go(o.kind === 'dine_in' ? 'floor' : 'orders'); }}, K.icon('x', 18)))));
      var body = h('div', {class: 'check-body'});
      if (!o.lines.length) body.appendChild(h('p', {class: 'empty'}, 'Tap a dish to start the check'));
      [1, 2, 3].forEach(function (c) {
        var ls = o.lines.filter(function (l) { return l.course === c; }); if (!ls.length) return;
        body.appendChild(h('div', {class: 'course-h'}, h('span', null, o.kind === 'dine_in' ? 'Course ' + c : 'Items'), held[c] && o.status !== 'paid' && o.status !== 'void' ? h('button', {class: 'btn sm primary', onclick: function () { act(A('order/fire', {order_id: id, course: c})); }}, K.icon('flame', 14), 'Fire course ' + c) : null));
        ls.forEach(function (l) {
          body.appendChild(h('div', {class: 'cl' + (l.status === 'void' ? ' void' : ''), onclick: function () { if (o.status !== 'paid' && o.status !== 'void' && l.status !== 'void') lineDialog(l); }}, h('span', {class: 'q'}, String(l.qty)),
            h('div', null, h('b', null, l.name), h('span', {class: 'st ' + l.status}, l.status === 'draft' ? 'New' : l.status === 'fired' ? 'Cooking' : l.status === 'held' ? 'Held' : l.status === 'ready' ? 'Ready' : l.status === 'served' ? 'Served' : 'Void'),
              l.mods.length ? h('small', null, l.mods.map(function (m) { return m.name; }).join(', ')) : null, l.note ? h('small', null, 'Note: ' + l.note) : null, l.seat ? h('small', null, 'Seat ' + l.seat) : null, l.happy ? h('small', {class: 'minus'}, 'Happy hour') : null),
            h('b', null, EM.money(l.line))));
        });
      });
      checkBox.appendChild(body);
      var sums = h('div', {class: 'sums'}, h('div', null, h('span', null, 'Subtotal'), h('span', null, EM.money(t.subtotal))));
      [['Happy hour', t.happy], ['Promo ' + (t.promo_code || ''), t.promo], ['Discount', t.discount], ['Loyalty points', t.loyalty]].forEach(function (r) { if (r[1]) sums.appendChild(h('div', {class: 'minus'}, h('span', null, r[0]), h('span', null, '-' + EM.money(r[1])))); });
      if (t.service) sums.appendChild(h('div', null, h('span', null, 'Service charge 12%'), h('span', null, EM.money(t.service))));
      sums.appendChild(h('div', null, h('span', null, 'Tax 14%'), h('span', null, EM.money(t.tax))));
      sums.appendChild(h('div', {class: 'total'}, h('span', null, t.paid ? 'Due' : 'Total'), h('span', null, EM.money(t.paid ? t.due : t.total))));
      checkBox.appendChild(sums);
      var acts = h('div', {class: 'check-actions'});
      var ready = o.lines.filter(function (l) { return l.status === 'ready'; }).map(function (l) { return l.id; });
      if (o.status !== 'paid' && o.status !== 'void') {
        acts.appendChild(h('button', {class: 'btn primary wide', disabled: !drafts.length, onclick: function () { act(A('order/send', {order_id: id})).then(function () { K.toast('Sent to the kitchen'); }); }}, K.icon('flame', 16), 'Send ' + (drafts.length ? drafts.reduce(function (s, l) { return s + l.qty; }, 0) + ' items' : 'to kitchen')));
        acts.appendChild(h('button', {class: 'btn ghost', onclick: function () { guestDialog(); }}, K.icon('user', 16), o.customer ? o.customer.name.split(' ')[0] : 'Guest'));
        acts.appendChild(h('button', {class: 'btn ghost', onclick: function () { offerDialog(); }}, K.icon('tag', 16), 'Offers'));
        acts.appendChild(h('button', {class: 'btn ghost', onclick: function () { receipt(o); }}, K.icon('printer', 16), 'Receipt'));
        acts.appendChild(h('button', {class: 'btn ghost', onclick: function () { moreDialog(); }}, K.icon('menu', 16), 'More'));
        if (ready.length) acts.appendChild(h('button', {class: 'btn ghost wide', onclick: function () { act(A('serve', {ids: ready})).then(function () { K.toast('Served'); }); }}, 'Serve ' + ready.length + ' ready'));
        acts.appendChild(h('button', {class: 'btn soft wide', disabled: !t.items || drafts.length > 0, onclick: function () { payDialog(); }}, K.icon('wallet', 16), 'Pay ' + EM.money(t.due)));
      } else acts.appendChild(h('div', {class: 'wide row between'}, EM.statusBadge(o.status), h('button', {class: 'btn ghost', onclick: function () { receipt(o); }}, 'Receipt')));
      checkBox.appendChild(acts);
    }
    function guestDialog() {
      var q = K.input({type: 'search', placeholder: 'Search a guest by name or phone'}), list = h('div', {class: 'list'});
      function load() { A('guests?q=' + encodeURIComponent(q.value)).then(function (rs) { K.clear(list); rs.slice(0, 8).forEach(function (g) { list.appendChild(h('button', {class: 'item', type: 'button', onclick: function () { m.close(); act(A('order/guest', {order_id: id, customer_id: g.id})); }}, K.avatar(g.name, 34), h('div', {class: 'grow'}, h('b', null, g.name), h('small', null, g.phone + '  ' + g.points + ' points' + (g.allergies ? '  Allergy: ' + g.allergies : ''))), g.vip ? K.badge('VIP', 'warn') : null)); }); }); }
      q.addEventListener('input', load); load();
      var acts = [h('button', {class: 'btn ghost', onclick: function () { m.close(); act(A('order/guest', {order_id: id, customer_id: null})); }}, 'Remove guest')];
      if (o.customer) acts.push(h('button', {class: 'btn soft', onclick: function () { var p = K.input({type: 'number', step: 100, min: 0, value: 100}); var mm = K.modal('Redeem points (100 points = 10.00)', K.field('Points, you have ' + o.customer.points, p), [h('button', {class: 'btn primary', onclick: function () { mm.close(); m.close(); act(A('order/points', {order_id: id, points: +p.value})); }}, 'Redeem')]); }}, 'Redeem points'));
      var m = K.modal('Attach a guest', h('div', {class: 'stack'}, q, list), acts);
    }
    function offerDialog() {
      var code = K.input({placeholder: 'Promo code', value: o.totals.promo_code}), pct = K.input({type: 'number', min: 0, max: 100, value: o.discount_pct || 0}), why = K.input({placeholder: 'Reason', value: o.discount_reason}), pin = K.input({type: 'password', inputmode: 'numeric', maxlength: 4, placeholder: 'Manager PIN above 20%'});
      A('promos').then(function (ps) { hint.textContent = 'Active codes: ' + ps.filter(function (p) { return p.active; }).map(function (p) { return p.code; }).join(', '); });
      var hint = h('small', {class: 'muted'});
      var m = K.modal('Offers and discounts', h('div', {class: 'stack'}, K.field('Promo code', code, null), hint, K.btn('Apply code', 'soft', function () { m.close(); act(A('order/promo', {order_id: id, code: code.value})); }),
        h('hr', {style: {border: 0, borderTop: '1px solid var(--line)', width: '100%'}}), h('div', {class: 'form-grid'}, K.field('Discount percent', pct), K.field('Reason', why)), K.field('Manager PIN', pin), K.btn('Apply discount', 'primary', function () { m.close(); act(A('order/discount', {order_id: id, percent: +pct.value, reason: why.value, pin: pin.value})); })));
    }
    function moreDialog() {
      var items = [];
      if (o.kind === 'dine_in') items.push(h('button', {class: 'btn ghost', onclick: function () { m.close(); moveDialog(); }}, K.icon('swap', 16), 'Move to another table'));
      items.push(h('button', {class: 'btn ghost', onclick: function () { m.close(); var n = K.input({value: o.note}); var mm = K.modal('Check note', K.field('Note for the whole check', n), [h('button', {class: 'btn primary', onclick: function () { mm.close(); act(A('order/note', {order_id: id, note: n.value})); }}, 'Save')]); }}, K.icon('edit', 16), 'Check note'));
      items.push(h('button', {class: 'btn danger', onclick: function () { m.close(); EM.pinAsk('Void this check', function (pin, reason) { A('order/void', {order_id: id, pin: pin, reason: reason, staff_id: EM.session().id}).then(function () { K.toast('Check voided'); EM.go('floor'); }).catch(K.fail); }); }}, K.icon('trash', 16), 'Void the whole check'));
      var m = K.modal('More actions', h('div', {class: 'stack'}, items));
    }
    function moveDialog() {
      A('floor').then(function (f) { var free = f.tables.filter(function (t) { return t.state === 'free'; }); var s = K.select(free.map(function (t) { return [t.id, t.label + ' (' + t.seats + ' seats)']; }), free[0] ? free[0].id : '');
        var m = K.modal('Move to a free table', K.field('Table', s), [h('button', {class: 'btn primary', onclick: function () { m.close(); act(A('move', {order_id: id, table_id: +s.value})); }}, 'Move')]); });
    }
    function payDialog() {
      var t = o.totals, method = 'card', amount = K.input({type: 'number', step: '0.01', min: 0, value: t.due.toFixed(2)}), tip = K.input({type: 'number', step: '0.1', min: 0, value: '0'}), tendered = K.input({type: 'number', step: '0.5', min: 0, placeholder: 'Cash given'});
      var change = h('b', {class: 'muted'}, ''), seg = h('div', {class: 'seg'});
      [['card', 'Card'], ['cash', 'Cash'], ['wallet', 'Wallet'], ['gift', 'Gift card']].forEach(function (x) { seg.appendChild(h('button', {type: 'button', class: x[0] === 'card' ? 'on' : '', onclick: function () { method = x[0]; Array.prototype.forEach.call(seg.children, function (c) { c.classList.toggle('on', c === this); }, this); tw.hidden = method !== 'cash'; }}, x[1])); });
      var tw = K.field('Cash given', tendered); tw.hidden = true;
      function upd() { var d = (+tendered.value || 0) - (+amount.value || 0); change.textContent = tendered.value ? (d >= 0 ? 'Change ' + EM.money(d) : 'Short by ' + EM.money(-d)) : ''; }
      tendered.addEventListener('input', upd); amount.addEventListener('input', upd);
      var tipRow = h('div', {class: 'chips'}, [0, 10, 15, 20].map(function (p) { return h('button', {type: 'button', class: 'chip', onclick: function () { tip.value = (t.total * p / 100).toFixed(1); }}, p + '%'); }));
      var splitRow = h('div', {class: 'chips'}, [2, 3, 4, 6].map(function (n) { return h('button', {type: 'button', class: 'chip', onclick: function () { A('order/split', {order_id: id, ways: n}).then(function (r) { amount.value = r.parts[0].toFixed(2); upd(); }); }}, 'Split ' + n); }));
      var m = K.modal('Pay ' + o.code + '  due ' + EM.money(t.due), h('div', {class: 'stack'}, seg, K.field('Amount', amount), splitRow, K.field('Tip', tip), tipRow, tw, change), [
        h('button', {class: 'btn ghost', onclick: function () { m.close(); }}, 'Cancel'),
        h('button', {class: 'btn primary', onclick: function () {
          A('order/pay', {order_id: id, method: method, amount: +amount.value, tip: +tip.value || 0, staff_id: EM.session().id}).then(function (d) { m.close(); set(d); if (d.status === 'paid') { K.toast('Paid in full, table goes to cleaning'); receipt(d); } else K.toast('Payment taken'); }).catch(K.fail);
        }}, 'Take payment')]);
    }
    Promise.all([getMenu(), A('order?id=' + id)]).then(function (r) { menu = r[0]; o = r[1]; cat = menu.categories[0].id; drawMenu(); drawCheck(); }).catch(K.fail);
  }
  function receipt(o) {
    var t = o.totals;
    var body = h('div', {class: 'stack'}, h('div', {class: 'row between'}, h('b', null, 'Ember Grill House'), h('span', {class: 'muted'}, o.opened_at)), h('div', {class: 'muted'}, o.code + '  ' + EM.kindLabel(o.kind) + (o.table ? '  Table ' + o.table : '') + (o.server ? '  ' + o.server : '')),
      h('div', {class: 'list'}, o.lines.filter(function (l) { return l.status !== 'void'; }).map(function (l) { return h('div', {class: 'row between'}, h('span', null, l.qty + ' x ' + l.name), h('span', null, EM.money(l.line))); })),
      h('div', {class: 'sums', style: {padding: 0}}, h('div', null, h('span', null, 'Subtotal'), h('span', null, EM.money(t.subtotal))), t.happy + t.promo + t.discount + t.loyalty ? h('div', {class: 'minus'}, h('span', null, 'Savings'), h('span', null, '-' + EM.money(t.happy + t.promo + t.discount + t.loyalty))) : null,
        t.service ? h('div', null, h('span', null, 'Service'), h('span', null, EM.money(t.service))) : null, h('div', null, h('span', null, 'Tax'), h('span', null, EM.money(t.tax))), h('div', {class: 'total'}, h('span', null, 'Total'), h('span', null, EM.money(t.total))),
        t.tips ? h('div', null, h('span', null, 'Tips'), h('span', null, EM.money(t.tips))) : null), o.payments.map(function (p) { return h('div', {class: 'row between muted'}, h('span', null, p.method), h('span', null, EM.money(p.amount))); }));
    K.modal('Receipt', body, [h('button', {class: 'btn ghost', onclick: function () { window.print(); }}, 'Print')]);
  }
  EM.receipt = receipt;

  /* ------------------------------------------------------------ kitchen display */
  T.kitchen = function (root) {
    root.className = 'main full';
    var st = T._st || '', box = h('div', {class: 'kds'});
    root.appendChild(box);
    function load() {
      A('kds' + (st ? '?station=' + st : '')).then(function (d) {
        K.clear(box);
        box.appendChild(h('div', {class: 'ktop'}, h('h2', {style: {color: '#fff', marginInlineEnd: '10px'}}, 'Kitchen'), [''].concat(d.stations).map(function (s) { return h('button', {type: 'button', class: 'kst' + (st === s ? ' on' : ''), onclick: function () { T._st = s; st = s; load(); }}, s || 'All stations'); }),
          h('div', {class: 'grow'}), h('span', {class: 'badge'}, d.tickets.length + ' tickets')));
        if (d.counts.length) box.appendChild(h('div', {class: 'kcounts'}, d.counts.slice(0, 14).map(function (c) { return h('span', null, h('b', null, String(c.qty)), c.name); })));
        var grid = h('div', {class: 'kgrid'});
        d.tickets.forEach(function (tk) {
          var fired = tk.items.filter(function (i) { return i.status === 'fired'; }).map(function (i) { return i.id; });
          grid.appendChild(h('div', {class: 'tk ' + (tk.done ? 'done' : tk.tone)}, h('div', {class: 'tk-head'}, h('b', null, tk.table ? 'Table ' + tk.table : tk.code), h('span', {class: 'age'}, tk.done ? 'Ready' : tk.age + ' min')),
            h('div', {class: 'tk-sub'}, h('span', {class: 'chip2'}, EM.kindLabel(tk.kind)), tk.guests > 1 ? h('span', null, tk.guests + ' guests') : null, tk.server ? h('span', null, tk.server) : null, h('span', null, tk.code), tk.paid ? h('span', {class: 'chip2 paid'}, 'Paid') : null, tk.partial ? h('span', {class: 'chip2'}, 'Partly ready') : null),
            tk.note ? h('div', {class: 'tk-sub'}, h('span', {style: {color: '#FFC24A', fontWeight: 700}}, tk.note)) : null,
            tk.items.map(function (i) {
              return h('div', {class: 'ti ' + i.status, onclick: function () { (i.status === 'fired' ? A('bump', {ids: [i.id]}) : i.status === 'ready' ? A('recall', {id: i.id}) : Promise.resolve()).then(load).catch(K.fail); }}, h('span', {class: 'q'}, String(i.qty)),
                h('div', null, h('span', {class: 't'}, i.name), i.mods.length ? h('span', {class: 'm'}, i.mods.join(', ')) : null, i.note ? h('span', {class: 'n'}, i.note) : null, i.status === 'held' ? h('span', {class: 'm'}, 'Held, course ' + i.course) : null, !st ? h('span', {class: 'm'}, i.station) : null));
            }),
            fired.length ? h('div', {class: 'tk-foot'}, h('button', {class: 'btn primary', onclick: function () { A('bump', {ids: fired}).then(function () { K.toast('Bumped to the pass'); load(); }).catch(K.fail); }}, K.icon('check', 16), 'Bump all')) : null));
        });
        if (!d.tickets.length) grid.appendChild(h('p', {class: 'empty', style: {color: '#C9CAD3'}}, 'No tickets. The kitchen is clear.'));
        box.appendChild(grid);
        box.appendChild(h('div', {class: 'eighty'}, h('b', null, '86 list'), d.eighty_six.length ? d.eighty_six.map(function (i) { return h('span', {onclick: function () { A('86', {id: i.id, on: false}).then(function () { EM.dropMenu(); K.toast(i.name + ' is back on'); load(); }); }, style: {cursor: 'pointer'}, title: 'Tap to bring back'}, i.name); }) : h('span', null, 'Nothing is 86\'d'),
          h('button', {class: 'btn sm ghost', onclick: function () { eightySix(load); }}, K.icon('plus', 14), '86 an item')));
      }).catch(K.fail);
    }
    load(); EM.poll('.kds', load, 6000);
  };
  function eightySix(done) {
    getMenu().then(function (m) { var s = K.select(m.items.filter(function (i) { return !i.eighty_six; }).map(function (i) { return [i.id, i.name]; }), '');
      var mo = K.modal('86 an item for today', K.field('Item', s), [h('button', {class: 'btn danger', onclick: function () { mo.close(); A('86', {id: +s.value, on: true}).then(function () { EM.dropMenu(); K.toast('Item is 86\'d'); done(); }).catch(K.fail); }}, 'Mark as 86')]); });
  }

  /* ------------------------------------------------------------ pass (expo / runner) */
  T.expo = function (root) {
    root.className = 'main tmain';
    var box = h('div');
    root.appendChild(EM.title('Pass', 'Plates that are ready and waiting for a runner')); root.appendChild(box);
    function load() {
      A('expo').then(function (d) {
        K.clear(box);
        var grid = h('div', {class: 'grid cols-3'});
        d.runs.forEach(function (r) {
          grid.appendChild(K.card((r.table ? 'Table ' + r.table : r.guest || r.code) + '  ' + r.code, h('div', {class: 'stack'}, h('div', {class: 'row'}, K.badge(r.wait + ' min waiting', r.wait >= 5 ? 'bad' : r.wait >= 3 ? 'warn' : 'ok'), r.server ? K.badge(r.server) : null, r.cooking ? K.badge(r.cooking + ' still cooking', 'info') : null),
            h('div', {class: 'list'}, r.items.map(function (i) { return h('div', {class: 'item'}, h('span', {class: 'badge'}, String(i.qty)), h('div', {class: 'grow'}, h('b', null, i.name), i.seat ? h('small', null, 'Seat ' + i.seat) : null), h('button', {class: 'btn sm ghost', onclick: function () { A('serve', {ids: [i.id]}).then(load); }}, 'Served')); })),
            K.btn('Serve everything', 'primary', function () { A('serve', {ids: r.items.map(function (i) { return i.id; })}).then(function () { K.toast('Served'); load(); }).catch(K.fail); }, 'check')), null, ''));
        });
        if (!d.runs.length) grid.appendChild(h('p', {class: 'empty'}, 'Nothing is waiting at the pass'));
        box.appendChild(grid);
      }).catch(K.fail);
    }
    load(); EM.poll('.page-title', load, 7000);
  };

  /* ------------------------------------------------------------ checks list */
  T.orders = function (root) {
    root.className = 'main tmain';
    var st = T._os || 'open', box = h('div');
    root.appendChild(EM.title('Checks', 'Open and closed checks, newest first', h('div', {class: 'seg'}, [['open', 'Open'], ['sent', 'Sent'], ['served', 'Served'], ['paid', 'Paid'], ['void', 'Void'], ['', 'All']].map(function (x) { return h('button', {type: 'button', class: st === x[0] ? 'on' : '', onclick: function () { T._os = x[0]; K.refresh(); }}, x[1]); }))));
    root.appendChild(box);
    A('orders?' + EM.qs({status: st})).then(function (rows) {
      box.appendChild(K.card('', K.table({search: true, pageSize: 12, rows: rows, empty: 'No checks here', onRow: function (r) { if (r.status === 'open' || r.status === 'sent' || r.status === 'served') EM.go('order', String(r.id)); else A('order?id=' + r.id).then(EM.receipt); },
        cols: [{key: 'code', label: 'Check'}, {key: 'kind', label: 'Type', render: function (r) { return EM.kindLabel(r.kind) + (r.table_label ? '  ' + r.table_label : ''); }}, {key: 'server', label: 'Server', render: function (r) { return r.server || r.guest_name || 'Online'; }},
          {key: 'opened_at', label: 'Opened', render: function (r) { return K.date(r.opened_at.slice(0, 10), {day: 'numeric', month: 'short'}) + ' ' + EM.time(r.opened_at); }}, {key: 'items', label: 'Items', align: 'right'}, {key: 'total', label: 'Total', align: 'right', render: function (r) { return EM.money(r.total); }},
          {key: 'status', label: 'Status', render: function (r) { return EM.statusBadge(r.status); }}]})));
    }).catch(K.fail);
  };

  /* ------------------------------------------------------------ bookings */
  T.bookings = function (root) {
    root.className = 'main tmain';
    var day = T._day || K.today(), box = h('div');
    function setDay(d) { T._day = d; K.refresh(); }
    root.appendChild(EM.title('Bookings', 'Today\'s tables and the days ahead', h('div', {class: 'row'}, h('button', {class: 'icon-btn', 'aria-label': 'Previous day', onclick: function () { setDay(K.addDays(day, -1)); }}, K.icon('chevl', 18)), h('b', null, K.date(day, {weekday: 'long', day: 'numeric', month: 'long'})),
      h('button', {class: 'icon-btn', 'aria-label': 'Next day', onclick: function () { setDay(K.addDays(day, 1)); }}, K.icon('chevr', 18)), K.btn('New booking', 'primary', function () { newBooking(day); }, 'plus'))));
    root.appendChild(box);
    A('reservations?day=' + day).then(function (d) {
      box.appendChild(h('div', {class: 'grid cols-3', style: {marginBottom: '16px'}}, K.stat('calendar', 'Bookings', String(d.count), null, '#1D68B5'), K.stat('users', 'Covers expected', String(d.covers), null, '#FF4C00'), K.stat('alert', 'No-shows', String(d.no_shows), null, '#C42B44')));
      var list = h('div');
      d.rows.forEach(function (r) {
        var acts = [];
        if (r.status === 'booked') {
          if (day === K.today()) acts.push(K.btn('Seat', 'primary sm', function () { A('reservation/seat', {id: r.id, server_id: EM.session().id}).then(function (o) { EM.go('order', String(o.id)); }).catch(K.fail); }));
          if (r.late) acts.push(K.btn('No-show', 'ghost sm', function () { A('reservation/set', {id: r.id, status: 'no_show'}).then(K.refresh).catch(K.fail); }));
          acts.push(K.btn('Cancel', 'ghost sm', function () { A('reservation/set', {id: r.id, status: 'cancelled'}).then(K.refresh).catch(K.fail); }));
        }
        list.appendChild(h('div', {class: 'resrow'}, h('span', {class: 'at'}, r.at), h('div', null, h('b', null, r.guest_name + (r.vip ? '  VIP' : '')), h('small', {class: 'muted', style: {display: 'block'}}, r.party + ' guests  Table ' + (r.table_label || '?') + (r.occasion ? '  ' + r.occasion : '') + (r.allergies ? '  Allergy: ' + r.allergies : '') + (r.note ? '  ' + r.note : ''))),
          h('div', {class: 'row'}, r.late ? K.badge('Late', 'bad') : null, EM.statusBadge(r.status), acts)));
      });
      if (!d.rows.length) list.appendChild(h('p', {class: 'empty'}, 'No bookings for this day'));
      box.appendChild(K.card('', list));
    }).catch(K.fail);
  };
  function newBooking(day) {
    var party = K.select([1, 2, 3, 4, 5, 6, 7, 8, 10, 12], 2), d = K.input({type: 'date', value: day, min: K.today()}), at = '', slots = h('div', {class: 'slots'}), name = K.input({placeholder: 'Guest name'}), phone = K.input({placeholder: 'Phone'}), occ = K.select([['', 'None'], ['Birthday', 'Birthday'], ['Anniversary', 'Anniversary'], ['Business', 'Business']], ''), note = K.input({placeholder: 'Notes'});
    function load() { at = ''; A('slots?day=' + d.value + '&party=' + party.value).then(function (r) { K.clear(slots); r.forEach(function (s) { slots.appendChild(h('button', {type: 'button', class: 'slot', disabled: !s.open, onclick: function () { at = s.at; Array.prototype.forEach.call(slots.children, function (c) { c.classList.toggle('on', c.textContent === s.at); }); }}, s.at)); }); }); }
    party.addEventListener('change', load); d.addEventListener('change', load); load();
    var m = K.modal('New booking', h('div', {class: 'stack'}, h('div', {class: 'form-grid'}, K.field('Guests', party), K.field('Date', d)), K.field('Time', slots), h('div', {class: 'form-grid'}, K.field('Name', name), K.field('Phone', phone)), h('div', {class: 'form-grid'}, K.field('Occasion', occ), K.field('Notes', note))), [
      h('button', {class: 'btn primary', onclick: function () { if (!at) { K.toast('Pick a time first', 'error'); return; } A('reservation/new', {name: name.value, phone: phone.value, party: +party.value, day: d.value, at: at, occasion: occ.value, note: note.value}).then(function () { m.close(); K.toast('Booking saved'); T._day = d.value; K.refresh(); }).catch(K.fail); }}, 'Save booking')], {wide: true});
  }
})();
