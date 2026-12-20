/* Ember web app, part 2: the guest site (online menu and basket, order tracking, table booking). */
(function () {
  'use strict';
  var h = K.h, A = K.api, G = EM.GUEST;
  var BK = 'em_basket';
  /* The basket belongs to the visitor and is kept in this browser: the demo
     server keeps a database per instance, so a basket can land on an instance
     that never saw it, and a reload should not lose it either. */
  function basket() { try { return JSON.parse(localStorage.getItem(BK) || '[]'); } catch (e) { return []; } }
  function saveBasket(b) { try { localStorage.setItem(BK, JSON.stringify(b)); } catch (e) {} if (EM.basketChanged) EM.basketChanged(); }
  function lineUnit(l) { return l.price + l.modPrice; }
  function total(b) { return b.reduce(function (s, l) { return s + lineUnit(l) * l.qty; }, 0); }
  var MIN_ORDER = 8;
  /* Every part of the bill, named: a promo that changes the total has to show as
     its own line, not just move the number. */
  function totalsRows(t) {
    var rows = [['Subtotal', t.subtotal]];
    if (t.happy) rows.push(['Happy hour discount', -t.happy]);
    if (t.promo) rows.push(['Promo discount' + (t.promo_code ? ' (' + t.promo_code + ')' : ''), -t.promo]);
    if (t.discount) rows.push(['Manager discount', -t.discount]);
    if (t.loyalty) rows.push(['Points redeemed', -t.loyalty]);
    if (t.service) rows.push(['Service', t.service]);
    rows.push(['Tax', t.tax]);
    var box = h('div', {class: 'totals', style: {marginTop: '12px'}});
    rows.forEach(function (r) {
      box.appendChild(h('div', {class: 'row between'}, h('span', {class: 'muted'}, r[0]),
        h('span', null, (r[1] < 0 ? '-' : '') + EM.money(Math.abs(r[1])))));
    });
    box.appendChild(h('div', {class: 'row between', style: {borderTop: '1px solid var(--line)', marginTop: '6px', paddingTop: '6px'}},
      h('b', null, 'Total'), h('b', null, EM.money(t.total))));
    return box;
  }
  EM.GUEST_NAV = [['menu', 'utensils', 'Menu'], ['reserve', 'calendar', 'Book a table'], ['track', 'clock', 'Track my order']];
  // كل طبق ليه صورة حقيقية في img/dishes، ولو مفيش صورة حقيقية للطبق
  // الكارت بيبقى اسم الطبق بخط الموقع على أرضية دافية، مش مربع رمادي ولا أيقونة.
  function dishSlug(name) { return String(name || '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, ''); }
  function pic(it, size) {
    var hgt = size || 96;
    var box = h('div', {class: 'pic', style: {minHeight: hgt + 'px'}});
    var img = h('img', {class: 'pic-img', src: 'img/dishes/' + dishSlug(it.name) + '.jpg', alt: '',
      width: String(hgt), height: String(hgt), loading: 'lazy', decoding: 'async'});
    img.addEventListener('error', function () {
      img.remove();
      box.appendChild(h('span', {class: 'pic-type'}, it.name));
    });
    box.appendChild(img);
    return box;
  }
  function tagBadges(it) { return (it.tags || '').split(',').filter(Boolean).map(function (t) { return K.badge(t === 'veg' ? 'Vegetarian' : t === 'spicy' ? 'Spicy' : t, t === 'spicy' ? 'bad' : 'ok'); }); }

  function openItem(it, done) {
    var picks = {}, qty = 1, note = K.input({placeholder: 'Special requests, for example no onions'});
    var body = h('div', {class: 'stack'}, h('p', {class: 'muted'}, it.description), h('div', {class: 'row'}, tagBadges(it), it.calories ? h('span', {class: 'muted'}, it.calories + ' kcal') : null));
    it.groups.forEach(function (g) {
      picks[g.id] = [];
      var box = h('div', {class: 'mopts'});
      g.options.forEach(function (o) {
        var b = h('button', {type: 'button', class: 'mopt', onclick: function () {
          var p = picks[g.id], i = p.indexOf(o.id);
          if (i >= 0) p.splice(i, 1); else { if (p.length >= g.max_pick) p.shift(); p.push(o.id); }
          Array.prototype.forEach.call(box.children, function (c, k) { c.classList.toggle('on', p.indexOf(g.options[k].id) >= 0); });
        }}, o.name + (o.price ? '  +' + EM.money(o.price) : ''));
        box.appendChild(b);
      });
      body.appendChild(h('div', {class: 'mgroup'}, h('h5', null, g.name + (g.required ? ' (required)' : '')), box));
    });
    body.appendChild(K.field('Note', note));
    var q = h('span', {class: 'qty'}, h('button', {onclick: function () { qty = Math.max(1, qty - 1); qs.textContent = qty; }}, '-'), h('b'), h('button', {onclick: function () { qty = Math.min(20, qty + 1); qs.textContent = qty; }}, '+'));
    var qs = q.children[1]; qs.textContent = '1';
    var m = K.modal(it.name + '  ' + EM.money(it.price), body, [q, h('button', {class: 'btn primary', onclick: function () {
      var ids = [], names = [], mp = 0;
      for (var i = 0; i < it.groups.length; i++) {
        var g = it.groups[i];
        if (g.required && !picks[g.id].length) { K.toast('Choose a required option first', 'error'); return; }
        picks[g.id].forEach(function (id) { var o = g.options.filter(function (x) { return x.id === id; })[0]; ids.push(id); names.push(o.name); mp += o.price; });
      }
      var b = basket(); b.push({item_id: it.id, name: it.name, price: it.price, modPrice: mp, qty: qty, mods: ids, modNames: names, note: note.value});
      saveBasket(b); m.close(); done();
      var run = total(basket()), short = Math.max(0, MIN_ORDER - run);
      K.toast(short > 0
        ? 'Added. ' + EM.money(run) + ' of the ' + EM.money(MIN_ORDER) + ' minimum - ' + EM.money(short) + ' to go.'
        : 'Added. ' + EM.money(run) + ' in your basket, minimum met.');
    }}, 'Add to basket')]);
  }

  G.menu = function (root) {
    var data = null, cat = 0, side = h('aside', {class: 'basket'}), list = h('div');
    root.className = 'main full';
    var hero = h('section', {class: 'hero'}, h('div', {class: 'hero-in'},
      h('h1', null, 'Fire-grilled favourites, ready when you are'),
      h('p', null, 'Order for pick-up in 15 minutes or more, or scan the code on your table and we bring it over.'),
      h('div', {class: 'chips2'}, h('span', null, 'Open 12:00 to 23:00'), h('span', null, 'Happy hour 16:00 to 18:00, drinks 20% off'), h('span', null, 'Minimum order 8.00'), h('span', null, 'Earn points on every order'))));
    var wrap = h('div', {class: 'gwrap'}, h('div', null, h('div', {class: 'gcats', id: 'gcats'}), list), side);
    root.appendChild(hero); root.appendChild(wrap);
    function drawBasket() {
      K.clear(side); var b = basket();
      side.appendChild(h('h3', null, 'Your basket'));
      if (!b.length) side.appendChild(h('p', {class: 'muted'}, 'Your basket is empty. Add something tasty.'));
      b.forEach(function (l, i) {
        side.appendChild(h('div', {class: 'bl'}, h('div', null, h('b', null, l.name), l.modNames.length ? h('small', {class: 'muted'}, l.modNames.join(', ')) : null),
          h('div', {class: 'qty'}, h('button', {'aria-label': 'Less', onclick: function () { if (l.qty > 1) l.qty--; else b.splice(i, 1); saveBasket(b); drawBasket(); }}, '-'), h('b', null, String(l.qty)),
            h('button', {'aria-label': 'More', onclick: function () { l.qty++; saveBasket(b); drawBasket(); }}, '+'), h('span', null, EM.money(lineUnit(l) * l.qty)))));
      });
      if (b.length) {
        side.appendChild(h('div', {class: 'row between'}, h('b', null, 'Subtotal'), h('b', null, EM.money(total(b)))));
        var short = Math.max(0, MIN_ORDER - total(b));
        side.appendChild(h('small', {class: 'muted'}, short > 0
          ? 'Add ' + EM.money(short) + ' more to reach the ' + EM.money(MIN_ORDER) + ' minimum order. Tax and offers are added at checkout.'
          : 'Minimum order ' + EM.money(MIN_ORDER) + ' reached. Tax and offers are added at checkout.'));
        var go = K.btn('Checkout', 'primary', checkout, 'bag');
        if (short > 0) { go.disabled = true; go.title = 'Minimum order ' + EM.money(MIN_ORDER); }
        side.appendChild(go);
        side.appendChild(h('p', {class: 'demo-note'}, 'This is a demonstration build with sample data. Nothing is charged and no real order reaches a kitchen.'));
      }
    }
    function checkout() {
      var b = basket(); if (!b.length) return;
      if (total(b) < MIN_ORDER) { K.toast('Minimum order is ' + EM.money(MIN_ORDER), 'error'); return; }
      var name = K.input({placeholder: 'Your name'}), phone = K.input({type: 'tel', placeholder: '01012345678'}), promo = K.input({placeholder: 'Promo code (optional)'});
      var kind = K.select([['pickup', 'Pick-up'], ['qr', 'Eat at my table']], 'pickup'), mins = K.select([[15, 'In 15 minutes'], [30, 'In 30 minutes'], [45, 'In 45 minutes'], [60, 'In 1 hour']], 15);
      var table = K.select(['T1'], 'T1'), method = K.select([['card', 'Card'], ['wallet', 'Wallet']], 'card'), note = K.input({placeholder: 'Order note (optional)'});
      var tw = K.field('Table', table); tw.hidden = true;
      A('guest/tables').then(function (ts) { K.clear(table); ts.forEach(function (t) { table.appendChild(h('option', {value: t}, t)); }); });
      kind.addEventListener('change', function () { tw.hidden = kind.value !== 'qr'; mw.hidden = kind.value === 'qr'; });
      var mw = K.field('Pick-up time (Cairo time)', mins);
      var bill = h('div', {class: 'bill'}), note2 = h('small', {class: 'muted'}), pay = null;
      function payload() { return {items: b.map(function (l) { return {item_id: l.item_id, qty: l.qty, mods: l.mods, note: l.note}; }), promo: promo.value, kind: kind.value}; }
      function refresh() {
        K.clear(bill);
        A('guest/quote', payload()).then(function (q) {
          bill.appendChild(totalsRows(q));
          if (q.promo_note) note2.textContent = q.promo_note;
          else if (q.promo_code) note2.textContent = q.promo_code + ' applied';
          else note2.textContent = 'Tax and any discount are shown before you pay.';
          if (pay) pay.textContent = 'Place order - ' + EM.money(q.total);
        }).catch(function (e) { note2.textContent = (e && e.message) || 'Could not price this basket'; });
      }
      var m = K.modal('Checkout', h('div', {class: 'stack'}, h('div', {class: 'form-grid'}, K.field('Name', name), K.field('Phone', phone)),
        h('div', {class: 'form-grid'}, K.field('How do you want it?', kind), mw, tw), h('div', {class: 'form-grid'}, K.field('Promo code', promo), K.field('Pay with', method)), K.field('Note', note),
        bill, note2), [
        h('button', {class: 'btn ghost', onclick: function () { m.close(); }}, 'Cancel'),
        pay = h('button', {class: 'btn primary', onclick: function () {
          A('guest/order', {name: name.value, phone: phone.value, kind: kind.value, items: b.map(function (l) { return {item_id: l.item_id, qty: l.qty, mods: l.mods, note: l.note}; }), minutes: +mins.value,
            promo: promo.value, table: table.value, method: method.value, note: note.value}).then(function (r) {
            m.close(); saveBasket([]); localStorage.setItem('em_last_code', r.code);
            try { localStorage.setItem('em_order_' + r.code, JSON.stringify({saved_at: Date.now(), order: r})); } catch (e) {}
            K.toast('Order placed, thank you'); EM.go('track', r.code);
          }).catch(K.fail);
        }}, 'Place order')]);
      promo.addEventListener('change', refresh);
      kind.addEventListener('change', refresh);
      refresh();
    }
    A('guest/menu').then(function (d) {
      data = d; cat = d.categories[0].id; drawCats(); drawList(); drawBasket();
    }).catch(K.fail);
    function drawCats() {
      var c = K.$('#gcats'); K.clear(c);
      data.categories.forEach(function (x) {
        c.appendChild(h('button', {type: 'button', class: x.id === cat ? 'on' : '', onclick: function () { cat = x.id; drawCats(); var s = K.$('#sec' + x.id); if (s) s.scrollIntoView({behavior: 'smooth', block: 'start'}); }}, x.name));
      });
    }
    function drawList() {
      K.clear(list);
      data.categories.forEach(function (c) {
        var items = data.items.filter(function (i) { return i.category_id === c.id; }); if (!items.length) return;
        list.appendChild(h('section', {class: 'gsec', id: 'sec' + c.id}, h('h3', null, c.name), h('div', {class: 'gitems'}, items.map(function (it) {
          return h('button', {type: 'button', class: 'gcard' + (it.available ? '' : ' out'), title: it.available ? null : 'Sold out today', onclick: function () { if (!it.available) { K.toast(it.name + ' is sold out today', 'error'); return; } openItem(it, drawBasket); }},
            h('div', null, h('b', null, it.name), h('p', null, it.description), h('div', {class: 'row'}, h('span', {class: 'price'}, EM.money(it.price)), tagBadges(it), it.available ? null : K.badge('Sold out', 'bad'))), pic(it));
        }))));
      });
    }
  };

  G.track = function (root) {
    root.className = 'main';
    var code = EM.arg() || localStorage.getItem('em_last_code') || '', box = h('div'), timer = null;
    var inp = K.input({placeholder: 'For example E-1618KA', value: code});
    root.appendChild(h('div', {class: 'track-card'}, EM.title('Track my order', 'Enter the code from your receipt'),
      h('div', {class: 'row'}, h('div', {class: 'grow'}, inp), K.btn('Show', 'primary', function () { EM.go('track', inp.value.trim()); })), box));
    function draw(r) {
      K.clear(box);
      var steps = ['Received', 'Cooking', 'Ready', 'Collected'];
      var fb = r.feedback, stars = 0;
      box.appendChild(h('div', {class: 'card', style: {marginTop: '16px'}}, h('div', {class: 'row between'}, h('div', null, h('h3', null, 'Order ' + r.code), h('small', {class: 'muted'}, r.name + (r.table ? ' at table ' + r.table : r.pickup_at ? ' pick-up at ' + EM.time(r.pickup_at) : ''))), EM.statusBadge(r.status)),
        h('div', {class: 'steps'}, steps.map(function (s, i) { return h('div', {class: i < r.step ? 'on' : ''}, h('i'), s); })),
        r.step === 2 ? h('p', null, 'About ' + r.eta_min + ' minutes left') : r.step === 3 ? h('p', null, 'Your food is ready') : null,
        h('div', {class: 'list'}, r.lines.map(function (l) { return h('div', {class: 'item'}, h('span', {class: 'badge'}, String(l.qty)), h('div', {class: 'grow'}, h('b', null, l.name), l.mods.length ? h('small', null, l.mods.map(function (m) { return m.name; }).join(', ')) : null), EM.statusBadge(l.status === 'void' ? 'void' : l.status)); })),
        totalsRows(r.totals)));
      if (r.status === 'paid' && r.step >= 3) {
        if (fb) box.appendChild(h('p', {class: 'muted', style: {marginTop: '12px'}}, 'Thank you for rating us ' + fb.rating + ' of 5.'));
        else {
          var st = h('div', {class: 'stars'}), cm = K.input({placeholder: 'Tell us more (optional)'});
          for (var i = 1; i <= 5; i++) (function (n) { st.appendChild(h('button', {type: 'button', 'aria-label': n + ' stars', onclick: function () { stars = n; Array.prototype.forEach.call(st.children, function (c, k) { c.classList.toggle('on', k < n); }); }}, K.icon('star', 26))); })(i);
          box.appendChild(h('div', {class: 'card', style: {marginTop: '14px'}}, h('h3', null, 'How was it?'), st, cm, K.btn('Send feedback', 'primary', function () {
            A('guest/feedback', {code: r.code, rating: stars, comment: cm.value}).then(function () { K.toast('Thanks for your feedback'); load(); }).catch(K.fail);
          })));
        }
      }
    }
    function local() {
      try { var raw = localStorage.getItem('em_order_' + code); return raw ? JSON.parse(raw).order : null; } catch (e) { return null; }
    }
    function load() {
      if (!code) return;
      /* Draw the order this browser kept before asking the server, so a code
         still shows its order when the request lands on an instance that has
         never seen it. The server's answer replaces it when it arrives. */
      var mine0 = local();
      if (mine0) draw(mine0);
      A('guest/status?code=' + encodeURIComponent(code)).then(function (r) {
        try { localStorage.setItem('em_order_' + r.code, JSON.stringify({saved_at: Date.now(), order: r})); } catch (e) {}
        draw(r);
      }).catch(function (e) {
        var mine = local();
        if (mine) { draw(mine); return; }
        K.clear(box); box.appendChild(h('p', {class: 'empty'}, e.message));
      });
    }
    load();
    timer = setInterval(function () { if (!K.$('.track-card')) { clearInterval(timer); return; } if (!K.$('.stars')) load(); }, 10000);
  };

  G.reserve = function (root) {
    root.className = 'main';
    var party = K.select([1, 2, 3, 4, 5, 6, 7, 8, 10, 12], 2), day = K.input({type: 'date', value: K.today(), min: K.today()}), at = '', slots = h('div', {class: 'slots'}), out = h('div');
    var name = K.input({placeholder: 'Your name'}), phone = K.input({type: 'tel', placeholder: '01012345678'}), occ = K.select([['', 'No special occasion'], ['Birthday', 'Birthday'], ['Anniversary', 'Anniversary'], ['Business', 'Business meal']], ''), note = K.input({placeholder: 'Allergies, high chair, window seat'});
    function loadSlots() { at = ''; A('guest/slots?day=' + day.value + '&party=' + party.value).then(function (r) { K.clear(slots);
      if (!r.some(function (s) { return s.open; })) slots.appendChild(h('small', {class: 'muted'}, 'No tables left for this date. Try another day.')); r.forEach(function (s) { slots.appendChild(h('button', {type: 'button', class: 'slot', disabled: !s.open, onclick: function () { at = s.at; Array.prototype.forEach.call(slots.children, function (c) { c.classList.toggle('on', c.textContent === s.at); }); }}, s.at)); }); }).catch(K.fail); }
    party.addEventListener('change', loadSlots); day.addEventListener('change', loadSlots);
    root.appendChild(h('div', {class: 'track-card', style: {maxWidth: '760px'}}, EM.title('Book a table', 'We seat parties from 1 to 20. Tables from 12:00, last seating 22:00, kitchen open until 23:00.'),
      h('div', {class: 'card stack'}, h('div', {class: 'form-grid'}, K.field('Guests', party), K.field('Date', day)), K.field('Time (Cairo time)', slots),
        h('small', {class: 'muted'}, 'All times are the restaurant clock, Cairo time. Times that have already passed are not offered.'),
        h('div', {class: 'form-grid'}, K.field('Name', name), K.field('Phone', phone)), h('div', {class: 'form-grid'}, K.field('Occasion', occ), K.field('Notes', note)),
        h('small', {class: 'muted'}, 'This booking is not real: no table will be held.'),
        K.btn('Confirm booking', 'primary', function () {
          if (!at) { K.toast('Pick a time first', 'error'); return; }
          A('guest/reserve', {name: name.value, phone: phone.value, party: +party.value, day: day.value, at: at, occasion: occ.value, note: note.value}).then(function (r) {
            K.clear(out); out.appendChild(h('div', {class: 'card', style: {marginTop: '16px', borderColor: 'var(--ok)'}}, h('h3', null, 'You are booked'), h('p', null, K.date(r.day) + ' at ' + r.at + ' for ' + r.party + ', table ' + r.table_label), h('p', {class: 'muted'}, 'We keep your table for 15 minutes.')));
            loadSlots(); K.toast('Table booked');
          }).catch(K.fail);
        }, 'check')), out));
    loadSlots();
  };
})();
