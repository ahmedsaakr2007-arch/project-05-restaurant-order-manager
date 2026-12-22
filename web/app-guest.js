/* Ember web app, part 2: the guest site (menu, basket, checkout, tracking, table booking). */
(function () {
  'use strict';
  var h = K.h, A = K.api;
  var EM = window.EM;
  var BK = 'em_basket';
  var MIN_ORDER = 200;
  var OPEN_FROM = 12, OPEN_TO = 23;

  function basket() { try { return JSON.parse(localStorage.getItem(BK) || '[]'); } catch (e) { return []; } }
  function saveBasket(b) {
    try { localStorage.setItem(BK, JSON.stringify(b)); } catch (e) {}
    if (EM.basketChanged) EM.basketChanged();
    if (EM.basketDraw) EM.basketDraw();
  }
  function lineUnit(l) { return l.price + l.modPrice; }
  function total(b) { return b.reduce(function (s, l) { return s + lineUnit(l) * l.qty; }, 0); }
  function count(b) { return b.reduce(function (s, l) { return s + l.qty; }, 0); }
  function lineKey(l) { return [l.item_id, (l.mods || []).join('.'), l.note || ''].join('|'); }
  function addLine(line) {
    var b = basket(), same = null;
    b.forEach(function (l) { if (lineKey(l) === lineKey(line)) same = l; });
    if (same) same.qty = Math.min(20, same.qty + line.qty); else b.push(line);
    saveBasket(b);
  }

  function totalsRows(t) {
    var rows = [['Subtotal', t.subtotal]];
    if (t.happy) rows.push(['Happy hour, drinks 20% off', -t.happy]);
    if (t.promo) rows.push(['Promo' + (t.promo_code ? ' ' + t.promo_code : ''), -t.promo]);
    if (t.discount) rows.push(['Manager discount', -t.discount]);
    if (t.loyalty) rows.push(['Points redeemed', -t.loyalty]);
    if (t.service) rows.push(['Service', t.service]);
    rows.push(['Tax', t.tax]);
    var box = h('div', {class: 'totals'});
    rows.forEach(function (r) {
      box.appendChild(h('div', {class: 'trow'}, h('span', null, r[0]), h('span', null, (r[1] < 0 ? '-' : '') + EM.money(Math.abs(r[1])))));
    });
    box.appendChild(h('div', {class: 'trow total'}, h('b', null, 'Total'), h('b', null, EM.money(t.total))));
    return box;
  }

  EM.GUEST_NAV = [['menu', 'utensils', 'Menu'], ['reserve', 'calendar', 'Book a table'], ['track', 'clock', 'Track my order']];

  function dishSlug(name) { return String(name || '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, ''); }
  function fadeIn(img) {
    img.className += ' picfade';
    function show() { img.classList.add('in'); }
    if (img.complete && img.naturalWidth) show();
    img.addEventListener('load', show);
    return img;
  }
  function dishPic(it) {
    var box = h('div', {class: 'gc-pic'});
    var img = fadeIn(h('img', {src: 'img/dishes/' + dishSlug(it.name) + '.jpg', alt: it.name, width: '800', height: '600', loading: 'lazy', decoding: 'async'}));
    img.addEventListener('error', function () {
      img.remove();
      box.classList.add('type');
      box.appendChild(h('span', null, it.name));
    });
    box.appendChild(img);
    return box;
  }
  function tagList(it) {
    return (it.tags || '').split(',').filter(Boolean).map(function (t) {
      return h('span', {class: 'gtag' + (t === 'spicy' ? ' hot' : t === 'veg' ? ' veg' : '')}, t === 'veg' ? 'Vegetarian' : t === 'spicy' ? 'Spicy' : t);
    });
  }
  function cairoHour() {
    try { return +new Intl.DateTimeFormat('en-GB', {timeZone: 'Africa/Cairo', hour: '2-digit', hour12: false}).format(new Date()); }
    catch (e) { return new Date().getHours(); }
  }

  /* ---------------------------------------------------------------- overlay */
  function overlay(cls, onClose) {
    var back = h('div', {class: 'ovl ' + cls, role: 'presentation'});
    function close() {
      back.remove();
      document.body.classList.remove('ovl-on');
      document.removeEventListener('keydown', esc);
      if (onClose) onClose();
    }
    function esc(e) { if (e.key === 'Escape') close(); }
    back.addEventListener('mousedown', function (e) { if (e.target === back) close(); });
    document.addEventListener('keydown', esc);
    document.body.classList.add('ovl-on');
    document.body.appendChild(back);
    return {back: back, close: close};
  }

  /* ------------------------------------------------------------- item sheet */
  function openItem(it, done) {
    var picks = {}, qty = 1;
    var ovl = overlay('ovl-sheet');
    var priceOut = h('b', null, EM.money(it.price));
    var addBtn = h('button', {class: 'btn primary grow', type: 'button'});
    var note = h('textarea', {class: 'note-in', rows: '2', placeholder: 'No onions, extra sauce, allergy notes'});

    function picked() {
      var sum = it.price, names = [], ids = [];
      it.groups.forEach(function (g) {
        (picks[g.id] || []).forEach(function (id) {
          var o = g.options.filter(function (x) { return x.id === id; })[0];
          sum += o.price; names.push(o.name); ids.push(o.id);
        });
      });
      return {sum: sum, names: names, ids: ids};
    }
    function paint() {
      var p = picked();
      priceOut.textContent = EM.money(p.sum * qty);
      addBtn.textContent = 'Add to basket · ' + EM.money(p.sum * qty);
    }

    var body = h('div', {class: 'sheet-body'},
      h('p', {class: 'eyebrow'}, it.section || 'Menu'),
      h('h2', null, it.name),
      h('p', {class: 'sheet-desc'}, it.description),
      h('div', {class: 'sheet-meta'}, tagList(it), it.calories ? h('span', {class: 'gmeta'}, it.calories + ' kcal') : null,
        it.available && it.portions < 8 ? h('span', {class: 'gmeta low'}, 'Only ' + it.portions + ' left today') : null));

    it.groups.forEach(function (g) {
      picks[g.id] = [];
      var hint = g.required ? (g.max_pick > 1 ? 'Choose up to ' + g.max_pick : 'Required') : (g.max_pick > 1 ? 'Choose up to ' + g.max_pick : 'Optional');
      var box = h('div', {class: 'gopts'});
      g.options.forEach(function (o) {
        var b = h('button', {type: 'button', class: 'gopt', 'aria-pressed': 'false'}, h('span', null, o.name), o.price ? h('em', null, '+' + EM.money(o.price)) : null);
        b.addEventListener('click', function () {
          var p = picks[g.id], i = p.indexOf(o.id);
          if (i >= 0) p.splice(i, 1);
          else { if (p.length >= g.max_pick) p.shift(); p.push(o.id); }
          Array.prototype.forEach.call(box.children, function (c, k) { c.classList.toggle('on', p.indexOf(g.options[k].id) >= 0); c.setAttribute('aria-pressed', p.indexOf(g.options[k].id) >= 0 ? 'true' : 'false'); });
          paint();
        });
        box.appendChild(b);
      });
      body.appendChild(h('div', {class: 'ggroup'}, h('div', {class: 'ggroup-h'}, h('h4', null, g.name), h('span', {class: g.required ? 'req' : 'muted'}, hint)), box));
    });

    body.appendChild(h('label', {class: 'gfield'}, h('span', null, 'Special requests'), note));

    var q = h('div', {class: 'qty-step'},
      h('button', {type: 'button', 'aria-label': 'One less', onclick: function () { qty = Math.max(1, qty - 1); qv.textContent = qty; paint(); }}, '−'),
      h('b', null, '1'),
      h('button', {type: 'button', 'aria-label': 'One more', onclick: function () { qty = Math.min(20, qty + 1); qv.textContent = qty; paint(); }}, '+'));
    var qv = q.children[1];

    var media = h('div', {class: 'sheet-media'}, dishPic(it), h('button', {class: 'sheet-x', type: 'button', 'aria-label': 'Close', onclick: function () { ovl.close(); }}, K.icon('x', 20)));

    addBtn.addEventListener('click', function () {
      var missing = it.groups.filter(function (g) { return g.required && !(picks[g.id] || []).length; })[0];
      if (missing) {
        K.toast('Choose ' + missing.name.toLowerCase() + ' first', 'error');
        var first = body.querySelector('.ggroup .gopt');
        if (first) first.focus();
        return;
      }
      var p = picked();
      addLine({item_id: it.id, name: it.name, price: it.price, modPrice: p.sum - it.price, qty: qty, mods: p.ids, modNames: p.names, note: note.value});
      ovl.close();
      if (done) done();
      var run = total(basket()), short = Math.max(0, MIN_ORDER - run);
      K.toast(short > 0
        ? 'Added. ' + EM.money(run) + ' of the ' + EM.money(MIN_ORDER) + ' minimum, ' + EM.money(short) + ' to go.'
        : 'Added. ' + EM.money(run) + ' in your basket.');
    });

    ovl.back.appendChild(h('div', {class: 'sheet', role: 'dialog', 'aria-modal': 'true', 'aria-label': it.name},
      media, body,
      h('div', {class: 'sheet-foot'}, q, h('div', {class: 'sheet-price'}, h('small', null, 'Total'), priceOut), addBtn)));
    paint();
    var f = ovl.back.querySelector('.gopt');
    if (f) f.focus();
  }

  /* ------------------------------------------------------------- basket view */
  function basketLines(onChange) {
    var b = basket();
    if (!b.length) {
      return h('div', {class: 'bempty'}, K.icon('bag', 26), h('b', null, 'Your basket is empty'), h('p', {class: 'muted'}, 'Pick something from the menu and it lands here.'));
    }
    var box = h('div', {class: 'blines'});
    b.forEach(function (l, i) {
      var qv = h('b', null, String(l.qty));
      function step(d) {
        var cur = basket();
        cur[i].qty += d;
        if (cur[i].qty < 1) cur.splice(i, 1);
        saveBasket(cur);
        if (onChange) onChange();
      }
      box.appendChild(h('div', {class: 'bline'},
        h('div', {class: 'bline-pic'}, dishPic({name: l.name})),
        h('div', {class: 'bline-txt'}, h('b', null, l.name), l.modNames && l.modNames.length ? h('small', null, l.modNames.join(', ')) : null,
          l.note ? h('small', {class: 'muted'}, l.note) : null,
          h('div', {class: 'qty-step sm'}, h('button', {type: 'button', 'aria-label': 'One less', onclick: function () { step(-1); }}, '−'), qv,
            h('button', {type: 'button', 'aria-label': 'One more', onclick: function () { step(1); }}, '+'))),
        h('div', {class: 'bline-end'}, h('b', null, EM.money(lineUnit(l) * l.qty)),
          h('button', {class: 'link-x', type: 'button', 'aria-label': 'Remove ' + l.name, onclick: function () { var cur = basket(); cur.splice(i, 1); saveBasket(cur); if (onChange) onChange(); }}, K.icon('trash', 15)))));
    });
    return box;
  }

  function basketSummary(onCheckout, redraw) {
    var b = basket(), t = total(b), short = Math.max(0, MIN_ORDER - t), pct = Math.min(100, Math.round(t / MIN_ORDER * 100));
    var box = h('div', {class: 'bsum'});
    box.appendChild(h('div', {class: 'trow'}, h('span', null, 'Subtotal'), h('b', null, EM.money(t))));
    box.appendChild(h('div', {class: 'bprog' + (short ? '' : ' done')}, h('i', {style: {width: pct + '%'}})));
    box.appendChild(h('p', {class: 'muted small'}, short ? 'Add ' + EM.money(short) + ' more to reach the ' + EM.money(MIN_ORDER) + ' minimum order.' : 'Minimum order reached. Tax and offers are shown at checkout.'));
    var go = h('button', {class: 'btn primary block', type: 'button', disabled: !!short, onclick: onCheckout}, K.icon('bag', 17), 'Checkout · ' + EM.money(t));
    box.appendChild(go);
    box.appendChild(h('p', {class: 'demo-note'}, 'This is a demonstration build with sample data. Nothing is charged and no real order reaches a kitchen.'));
    return box;
  }

  EM.openBasket = function () {
    var ovl = overlay('ovl-basket');
    var card = h('div', {class: 'drawer', role: 'dialog', 'aria-modal': 'true', 'aria-label': 'Your basket'});
    function draw() {
      K.clear(card);
      var b = basket();
      card.appendChild(h('div', {class: 'drawer-h'}, h('h3', null, 'Your basket'), h('span', {class: 'muted'}, count(b) + (count(b) === 1 ? ' item' : ' items')),
        h('button', {class: 'icon-btn', type: 'button', 'aria-label': 'Close', onclick: function () { ovl.close(); }}, K.icon('x', 18))));
      card.appendChild(h('div', {class: 'drawer-b'}, basketLines(draw)));
      card.appendChild(h('div', {class: 'drawer-f'}, b.length ? basketSummary(function () { ovl.close(); openCheckout(); }, draw) : null));
    }
    draw();
    ovl.back.appendChild(card);
  };

  /* ---------------------------------------------------------------- checkout */
  function openCheckout() {
    var b = basket();
    if (!b.length) return;
    if (total(b) < MIN_ORDER) { K.toast('Minimum order is ' + EM.money(MIN_ORDER), 'error'); return; }
    var step = 1, quote = null;
    var form = {name: '', phone: '', kind: 'pickup', minutes: 15, table: '', method: 'card', promo: '', note: ''};
    var ovl = overlay('ovl-checkout');
    var stepsBar = h('ol', {class: 'csteps'});
    var pane = h('div', {class: 'cpane'});
    var rail = h('aside', {class: 'crail'});
    var next = h('button', {class: 'btn primary', type: 'button'});
    var back = h('button', {class: 'btn ghost', type: 'button', onclick: function () { if (step > 1) { step--; draw(); } else ovl.close(); }}, 'Back');

    var name = K.input({placeholder: 'Your name', value: form.name, autocomplete: 'name'});
    var phone = K.input({type: 'tel', placeholder: '01012345678', value: form.phone, autocomplete: 'tel'});
    var table = K.select([['T1', 'T1']], 'T1');
    var promo = K.input({placeholder: 'Promo code', value: form.promo});
    var note = K.input({placeholder: 'Anything the kitchen should know'});
    A('guest/tables').then(function (ts) {
      K.clear(table);
      ts.forEach(function (t) { table.appendChild(h('option', {value: t}, t)); });
      if (ts.indexOf(form.table) < 0) form.table = ts[0] || '';
    }).catch(function () {});

    function payload() {
      return {items: b.map(function (l) { return {item_id: l.item_id, qty: l.qty, mods: l.mods, note: l.note}; }), promo: form.promo, kind: form.kind};
    }
    function refreshQuote() {
      A('guest/quote', payload()).then(function (q) {
        quote = q;
        K.clear(rail);
        rail.appendChild(h('h3', null, 'Order summary'));
        var lines = h('div', {class: 'clines'});
        b.forEach(function (l) { lines.appendChild(h('div', {class: 'cline'}, h('span', {class: 'cq'}, String(l.qty)), h('span', {class: 'cn'}, l.name), h('span', {class: 'cp'}, EM.money(lineUnit(l) * l.qty)))); });
        rail.appendChild(lines);
        rail.appendChild(totalsRows(q));
        if (q.promo_note) rail.appendChild(h('p', {class: 'promo-note'}, q.promo_note));
        if (step === 3) next.textContent = 'Place order · ' + EM.money(q.total);
        rail.appendChild(h('p', {class: 'demo-note'}, 'Demo build: this order is not sent to a kitchen and nothing is charged.'));
      }).catch(function (e) { K.toast((e && e.message) || 'Could not price this basket', 'error'); });
    }

    function draw() {
      K.clear(stepsBar);
      ['Your details', 'When and where', 'Payment'].forEach(function (label, i) {
        var n = i + 1;
        stepsBar.appendChild(h('li', {class: n === step ? 'on' : n < step ? 'done' : ''}, h('i', null, n < step ? K.icon('check', 12) : String(n)), h('span', null, label)));
      });
      K.clear(pane);
      if (step === 1) {
        pane.appendChild(h('h2', null, 'Who is this for?'));
        pane.appendChild(h('p', {class: 'muted'}, 'We only use your name and number to call the order.'));
        pane.appendChild(h('label', {class: 'gfield'}, h('span', null, 'Name'), name));
        pane.appendChild(h('label', {class: 'gfield'}, h('span', null, 'Mobile'), phone));
      } else if (step === 2) {
        pane.appendChild(h('h2', null, 'How would you like it?'));
        var seg = h('div', {class: 'seg'});
        [['pickup', 'Pick-up', 'Ready in 15 minutes or more'], ['qr', 'Eat at my table', 'We bring it over']].forEach(function (k) {
          seg.appendChild(h('button', {type: 'button', class: 'seg-b' + (form.kind === k[0] ? ' on' : ''), onclick: function () {
            form.kind = k[0];
            Array.prototype.forEach.call(seg.children, function (c, i) { c.classList.toggle('on', i === (k[0] === 'pickup' ? 0 : 1)); });
            draw();
          }}, h('b', null, k[1]), h('small', null, k[2])));
        });
        pane.appendChild(seg);
        if (form.kind === 'pickup') {
          var times = h('div', {class: 'chips-row'});
          [15, 30, 45, 60].forEach(function (m) {
            times.appendChild(h('button', {type: 'button', class: 'chip' + (form.minutes === m ? ' on' : ''), onclick: function () {
              form.minutes = m;
              Array.prototype.forEach.call(times.children, function (c) { c.classList.toggle('on', c.textContent === (m === 60 ? 'In 1 hour' : 'In ' + m + ' min')); });
            }}, m === 60 ? 'In 1 hour' : 'In ' + m + ' min'));
          });
          pane.appendChild(h('label', {class: 'gfield'}, h('span', null, 'Pick-up time, Cairo clock'), times));
          pane.appendChild(h('p', {class: 'muted small'}, 'Kitchen open 12:00 to 23:00. Times are the restaurant clock.'));
        } else {
          pane.appendChild(h('label', {class: 'gfield'}, h('span', null, 'Table number'), table));
          pane.appendChild(h('p', {class: 'muted small'}, 'The table number is printed on the QR card on your table.'));
        }
      } else {
        pane.appendChild(h('h2', null, 'Payment'));
        var pay = h('div', {class: 'seg'});
        [['card', 'Card'], ['wallet', 'Wallet']].forEach(function (k) {
          pay.appendChild(h('button', {type: 'button', class: 'seg-b' + (form.method === k[0] ? ' on' : ''), onclick: function () {
            form.method = k[0];
            Array.prototype.forEach.call(pay.children, function (c, i) { c.classList.toggle('on', i === (k[0] === 'card' ? 0 : 1)); });
          }}, h('b', null, k[1])));
        });
        pane.appendChild(h('div', {class: 'gfield'}, h('span', null, 'Pay with'), pay));
        pane.appendChild(h('label', {class: 'gfield'}, h('span', null, 'Promo code'), promo));
        pane.appendChild(h('label', {class: 'gfield'}, h('span', null, 'Note for the kitchen'), note));
        pane.appendChild(h('p', {class: 'muted small'}, 'Nothing is charged in this demo. Placing the order shows you the tracking screen, and the back office dashboard lists it from this browser.'));
      }
      next.textContent = step === 3 ? 'Place order' + (quote ? ' · ' + EM.money(quote.total) : '') : 'Continue';
      next.disabled = false;
      if (step === 3 && quote) next.textContent = 'Place order · ' + EM.money(quote.total);
    }

    promo.addEventListener('change', function () { form.promo = promo.value.trim(); refreshQuote(); });

    next.addEventListener('click', function () {
      if (step === 1) {
        form.name = name.value.trim(); form.phone = phone.value.trim();
        if (form.name.length < 2) { K.toast('Add the name for the order', 'error'); name.focus(); return; }
        if (form.phone.replace(/\D/g, '').length < 8) { K.toast('Add a number we can call', 'error'); phone.focus(); return; }
        step = 2; draw(); refreshQuote(); return;
      }
      if (step === 2) {
        form.table = table.value;
        step = 3; draw(); refreshQuote(); return;
      }
      next.disabled = true;
      A('guest/order', {name: form.name, phone: form.phone, kind: form.kind, items: b.map(function (l) { return {item_id: l.item_id, qty: l.qty, mods: l.mods, note: l.note}; }),
        minutes: +form.minutes, promo: form.promo, table: form.table, method: form.method, note: note.value}).then(function (r) {
        saveBasket([]);
        try { localStorage.setItem('em_last_code', r.code); localStorage.setItem('em_order_' + r.code, JSON.stringify({saved_at: Date.now(), order: r})); } catch (e) {}
        ovl.close();
        K.toast('Order placed, thank you');
        EM.go('track', r.code);
      }).catch(function (e) { next.disabled = false; K.fail(e); });
    });

    ovl.back.appendChild(h('div', {class: 'checkout', role: 'dialog', 'aria-modal': 'true', 'aria-label': 'Checkout'},
      h('div', {class: 'co-h'}, h('div', {class: 'co-h-in'}, h('p', {class: 'eyebrow'}, 'Checkout'), h('h2', null, 'Finish your order')), h('button', {class: 'icon-btn co-x', type: 'button', 'aria-label': 'Close', onclick: function () { ovl.close(); }}, K.icon('x', 20))),
      h('div', {class: 'co-grid'}, h('div', {class: 'co-main'}, stepsBar, pane, h('div', {class: 'co-actions'}, back, next)), rail)));
    draw();
    refreshQuote();
  }


  /* Motion: elements rise as they arrive, headings come in word by word, and the
     photographs drift a little against the scroll. All of it off for anyone who
     asked their system for reduced motion. */
  var REDUCE = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  function splitWords(el) {
    var text = (el.textContent || '').trim();
    if (!text || REDUCE) return;
    el.textContent = '';
    text.split(/\s+/).forEach(function (w, i) {
      var span = h('span', {class: 'gw'}, w);
      span.style.transitionDelay = Math.min(i * 55, 440) + 'ms';
      el.appendChild(span);
      el.appendChild(document.createTextNode(' '));
    });
  }

  function wireMotion(root) {
    if (REDUCE || !window.requestAnimationFrame) { root.classList.add('no-motion'); return; }
    Array.prototype.forEach.call(root.querySelectorAll('.gflow-lines'), splitWords);
    var items = Array.prototype.slice.call(root.querySelectorAll('.gflow-rise, .gflow-lines'));
    items.forEach(function (el, i) {
      if (el.classList.contains('gflow-rise')) el.style.transitionDelay = (i % 3) * 70 + 'ms';
    });
    var drift = root.querySelectorAll('[data-drift]'), ticking = false;
    function vh() { return window.innerHeight || document.documentElement.clientHeight || 800; }
    function onScreen(el) {
      var r = el.getBoundingClientRect();
      return r.bottom > -80 && r.top < vh() * 0.9;
    }
    function reveal() {
      items = items.filter(function (el) {
        if (!onScreen(el)) return true;
        el.classList.add('in');
        return false;
      });
    }
    function driftFrame() {
      var h = vh();
      Array.prototype.forEach.call(drift, function (el) {
        var r = el.getBoundingClientRect();
        if (r.bottom < -240 || r.top > h + 240) return;
        var p = (r.top + r.height / 2 - h / 2) / h;
        var hero = el.getAttribute('data-drift') === 'hero';
        var shift = hero ? 0 : (p * -34).toFixed(1);
        var scale = hero ? (1.08 + p * 0.05).toFixed(3) : (1.06 + Math.abs(p) * 0.02).toFixed(3);
        el.style.transform = 'translate3d(0,' + shift + 'px,0) scale(' + scale + ')';
      });
    }
    function frame() { ticking = false; reveal(); driftFrame(); }
    function onScroll() { if (ticking) return; ticking = true; requestAnimationFrame(frame); }
    /* Everything already on screen is revealed before the animation is armed, so
       arming can never hide something the visitor is looking at. If the script is
       blocked, throws, or frames are throttled, the base stylesheet still shows
       every element: the animation only ever adds the fade. */
    reveal();
    document.documentElement.classList.add('m-armed', 'img-armed');
    frame();
    window.addEventListener('scroll', onScroll, {passive: true});
    window.addEventListener('resize', onScroll, {passive: true});
    window.addEventListener('load', onScroll);
    window.addEventListener('hashchange', onScroll);
    window.addEventListener('pageshow', onScroll);
    document.addEventListener('visibilitychange', onScroll);
    setTimeout(onScroll, 600);
    setTimeout(onScroll, 1500);
  }

  /* -------------------------------------------------------------------- menu */
  EM.GUEST.menu = function (root) {
    root.className = 'main full gmenu';
    var data = null, activeCat = '', query = '', sort = 'menu';
    var list = h('div', {class: 'glist'});
    var chips = h('div', {class: 'gchips', role: 'tablist'});
    var search = h('input', {type: 'search', class: 'gsearch', placeholder: 'Search the menu', 'aria-label': 'Search the menu'});
    var sortSel = K.select([['menu', 'Menu order'], ['low', 'Price: low to high'], ['high', 'Price: high to low'], ['light', 'Lightest first']], 'menu', {class: 'gsort', 'aria-label': 'Sort the menu'});
    var panel = h('aside', {class: 'gpanel', 'aria-label': 'Your basket'});
    var mbar = h('div', {class: 'gmbar', hidden: true});
    var countOut = h('span', {class: 'gcount'});

    var hour = cairoHour(), openNow = hour >= OPEN_FROM && hour < OPEN_TO;
    var hero = h('section', {class: 'ghero gflow-hero'},
      h('div', {class: 'ghero-photo', 'data-drift': 'hero'}),
      h('div', {class: 'ghero-in'},
        h('p', {class: 'eyebrow'}, 'Charcoal grill · Cairo'),
        h('h1', null, 'Fire-grilled favourites, ready when you are'),
        h('p', {class: 'ghero-lede'}, 'Order for pick-up in 15 minutes, or scan the code on your table and we bring it over.'),
        h('div', {class: 'ghero-cta'},
          h('button', {class: 'btn primary lg', type: 'button', onclick: function () { var t = document.getElementById('gmenu-top'); if (t) t.scrollIntoView({behavior: 'smooth', block: 'start'}); }}, 'See the menu'),
          h('a', {class: 'btn ghost lg', href: '#/reserve'}, 'Book a table')),
        h('ul', {class: 'ghero-facts'},
          h('li', null, h('b', {class: openNow ? 'live' : ''}, openNow ? 'Open now' : 'Closed'), h('span', null, openNow ? 'until 23:00' : 'opens 12:00')),
          h('li', null, h('b', null, '15 min'), h('span', null, 'pick-up')),
          h('li', null, h('b', null, EM.money(MIN_ORDER)), h('span', null, 'minimum order')),
          h('li', null, h('b', null, '20% off'), h('span', null, 'drinks 16:00 to 18:00')))));

    var tools = h('div', {class: 'gtools', id: 'gmenu-top'},
      h('div', {class: 'gtools-row'},
        h('label', {class: 'gsearch-wrap'}, K.icon('search', 17), search),
        h('label', {class: 'gsort-wrap'}, h('span', null, 'Sort'), sortSel)),
      chips);

    var wrap = h('div', {class: 'gcols'}, list, panel);
    var foot = h('footer', {class: 'gfoot'},
      h('div', {class: 'gfoot-col'}, h('b', null, 'Ember'), h('p', null, 'A demonstration restaurant build. Every dish, price and table in it is made up.')),
      h('div', {class: 'gfoot-col'}, h('b', null, 'Hours'), h('p', null, 'Kitchen 12:00 to 23:00, every day. Drinks 20% off 16:00 to 18:00.')),
      h('div', {class: 'gfoot-col'}, h('b', null, 'Photographs'), h('p', null, 'Pixabay, Pexels and Wikimedia Commons, each credited on its own page in ',
        h('a', {href: 'https://github.com/ahmedsaakr2007-arch/project-05-restaurant-order-manager/blob/main/web/img/dishes/CREDITS.md', target: '_blank', rel: 'noopener'}, 'CREDITS.md'), '.')));

    root.appendChild(hero); root.appendChild(tools); root.appendChild(wrap); root.appendChild(foot); root.appendChild(mbar);

    function drawPanel() {
      K.clear(panel);
      var b = basket();
      panel.appendChild(h('div', {class: 'gpanel-h'}, h('h3', null, 'Your basket'), countOut));
      countOut.textContent = b.length ? count(b) + (count(b) === 1 ? ' item' : ' items') : '';
      panel.appendChild(basketLines(drawPanel));
      panel.appendChild(basketSummary(function () { openCheckout(); }, drawPanel));
      if (b.length) panel.appendChild(h('button', {class: 'link-clear', type: 'button', onclick: function () { saveBasket([]); drawPanel(); }}, 'Empty the basket'));
    }
    function drawBar() {
      var b = basket();
      K.clear(mbar);
      if (!b.length) { mbar.hidden = true; return; }
      mbar.hidden = false;
      mbar.appendChild(h('button', {class: 'gmbar-b', type: 'button', onclick: function () { EM.openBasket(); }},
        h('span', {class: 'gmbar-n'}, String(count(b))),
        h('span', {class: 'gmbar-t'}, 'View basket'),
        h('b', null, EM.money(total(b)))));
    }
    EM.basketDraw = function () { drawPanel(); drawBar(); };

    function visibleItems() {
      var items = data.items.filter(function (it) {
        if (!query) return true;
        var hay = (it.name + ' ' + (it.description || '') + ' ' + (it.tags || '')).toLowerCase();
        return hay.indexOf(query.toLowerCase()) >= 0;
      });
      return items;
    }

    function card(it) {
      var quick = !it.groups.some(function (g) { return g.required; });
      var add = h('button', {class: 'gc-add', type: 'button', 'aria-label': 'Add ' + it.name + ' to basket', onclick: function (e) {
        e.stopPropagation();
        if (!it.available) { K.toast(it.name + ' is sold out today', 'error'); return; }
        if (!quick) { openItem(it, drawPanel); return; }
        addLine({item_id: it.id, name: it.name, price: it.price, modPrice: 0, qty: 1, mods: [], modNames: [], note: ''});
        K.toast('Added ' + it.name);
      }}, K.icon('plus', 18));
      var badges = h('div', {class: 'gc-badges'}, tagList(it),
        it.available && it.portions < 8 ? h('span', {class: 'gtag low'}, 'Only ' + it.portions + ' left') : null);
      var open = h('button', {class: 'gc-open', type: 'button', 'aria-label': it.name + ', ' + EM.money(it.price), onclick: function () {
        if (!it.available) { K.toast(it.name + ' is sold out today', 'error'); return; }
        openItem(it, drawPanel);
      }},
        dishPic(it),
        badges,
        h('div', {class: 'gc-txt'},
          h('h4', null, it.name),
          h('p', null, it.description),
          it.calories ? h('span', {class: 'gc-kcal'}, it.calories + ' kcal') : null),
        h('div', {class: 'gc-foot'}, h('b', {class: 'gc-price'}, EM.money(it.price))));
      return h('article', {class: 'gc gflow-rise' + (it.available ? '' : ' out')},
        open,
        it.available ? add : h('span', {class: 'gc-sold'}, 'Sold out'));
    }

    /* Each section opens on a photograph that belongs to that section alone: the
       name is set inside the picture, the picture fades into the page, and the
       dishes ride up over its lower edge so nothing stops at a hard boundary. */
    var BAND = {
      Starters: 'img/bands/starters.jpg', Salads: 'img/bands/salads.jpg',
      Grill: 'img/bands/grill.jpg', Burgers: 'img/bands/burgers.jpg',
      Pasta: 'img/bands/pasta.jpg', Sides: 'img/bands/sides.jpg',
      Desserts: 'img/bands/desserts.jpg', 'Soft drinks': 'img/bands/soft-drinks.jpg',
      'Coffee and tea': 'img/bands/coffee-tea.jpg', Mocktails: 'img/bands/mocktails.jpg'
    };
    function bandPic(src) {
      return fadeIn(h('img', {class: 'gsec-band-img', 'data-drift': 'band', src: src, alt: '', width: '1600', height: '900', decoding: 'async'}));
    }
    function sectionEl(title, items, id) {
      var band = BAND[title] || 'img/restaurant/hero-grill.jpg';
      return h('section', {class: 'gsec gflow-sec', id: id},
        h('div', {class: 'gsec-band'},
          bandPic(band),
          h('div', {class: 'gsec-band-in'},
            h('h3', {class: 'gflow-lines'}, title),
            h('span', {class: 'gsec-n'}, items.length + (items.length === 1 ? ' dish' : ' dishes')))),
        h('div', {class: 'ggrid'}, items.map(function (it) { return card(it); })));
    }

    function drawList() {
      K.clear(list);
      if (!data) return;
      var items = visibleItems();
      if (!items.length) {
        list.appendChild(h('div', {class: 'gempty'}, K.icon('search', 26), h('b', null, 'Nothing matches “' + query + '”'),
          h('p', {class: 'muted'}, 'Try a shorter word, or clear the search to see the whole menu.'),
          h('button', {class: 'btn ghost', type: 'button', onclick: function () { query = ''; search.value = ''; drawList(); }}, 'Clear search')));
        return;
      }
      if (sort !== 'menu') {
        var sorted = items.slice();
        if (sort === 'low') sorted.sort(function (a, b) { return a.price - b.price; });
        if (sort === 'high') sorted.sort(function (a, b) { return b.price - a.price; });
        if (sort === 'light') sorted.sort(function (a, b) { return (a.calories || 9999) - (b.calories || 9999); });
        list.appendChild(sectionEl(sort === 'light' ? 'Lightest first' : sort === 'low' ? 'Lowest price first' : 'Highest price first', sorted, 'sec-all'));
        return;
      }
      data.categories.forEach(function (c) {
        var inCat = items.filter(function (i) { return i.category_id === c.id; });
        if (!inCat.length) return;
        list.appendChild(sectionEl(c.name, inCat, 'sec' + c.id));
      });
      wireMotion(list);
    }

    function drawChips() {
      K.clear(chips);
      if (!data) return;
      var all = h('button', {type: 'button', class: 'gchip' + (activeCat === '' ? ' on' : ''), role: 'tab', onclick: function () { jump(''); }}, 'All');
      chips.appendChild(all);
      data.categories.forEach(function (c) {
        chips.appendChild(h('button', {type: 'button', class: 'gchip' + (activeCat === 'sec' + c.id ? ' on' : ''), role: 'tab', onclick: function () { jump('sec' + c.id); }}, c.name));
      });
    }
    function jump(id) {
      activeCat = id;
      drawChips();
      var el = id ? document.getElementById(id) : document.getElementById('gmenu-top');
      if (el) {
        var y = el.getBoundingClientRect().top + window.scrollY - 132;
        window.scrollTo({top: y, behavior: 'smooth'});
      }
    }
    function spy() {
      if (sort !== 'menu' || query) return;
      var secs = Array.prototype.slice.call(list.querySelectorAll('.gsec'));
      if (!secs.length) return;
      var cur = '';
      secs.forEach(function (s) { if (s.getBoundingClientRect().top <= 170) cur = s.id; });
      if (cur !== activeCat) { activeCat = cur; drawChips(); }
    }
    window.addEventListener('scroll', spy, {passive: true});

    search.addEventListener('input', function () { query = search.value.trim(); drawList(); });
    sortSel.addEventListener('change', function () { sort = sortSel.value; drawList(); spy(); });

    drawPanel(); drawBar();
    A('guest/menu').then(function (d) {
      data = d;
      var byId = {};
      d.categories.forEach(function (c) { byId[c.id] = c.name; });
      d.items.forEach(function (it) { it.section = byId[it.category_id] || 'Menu'; });
      drawChips(); drawList(); drawPanel(); wireMotion(root);
    }).catch(K.fail);
  };

  /* ------------------------------------------------------------------- track */
  EM.GUEST.track = function (root) {
    root.className = 'main gtrack-page';
    var code = EM.arg() || localStorage.getItem('em_last_code') || '';
    var box = h('div'), timer = null;
    var inp = K.input({placeholder: 'For example E-1618KA', value: code});
    var preview = h('div', {class: 'gtrack-preview'});

    function drawPreview() {
      K.clear(preview);
      preview.appendChild(h('div', {class: 'gtrack-preview-h'}, h('p', {class: 'eyebrow'}, 'What tracking looks like'),
        h('span', {class: 'gpv-tag'}, 'Example')));
      preview.appendChild(h('ol', {class: 'gpv-steps'}, ['Received', 'Cooking', 'Ready', 'Collected'].map(function (s, i) {
        return h('li', {class: i < 3 ? 'on' : ''}, h('i', null, i < 3 ? K.icon('check', 12) : String(i + 1)), h('span', null, s));
      })));
      preview.appendChild(h('div', {class: 'tlines'}, [['Mixed Grill Platter', 'Cooking'], ['Baba Ghanoush', 'Ready']].map(function (l) {
        return h('div', {class: 'tline'}, h('div', {class: 'bline-pic'}, dishPic({name: l[0]})),
          h('div', {class: 'bline-txt'}, h('b', null, '1 × ' + l[0]), h('small', null, 'Example line')),
          h('span', {class: 'gpv-state'}, l[1]));
      })));
      preview.appendChild(h('p', {class: 'muted small'}, 'Every dish on your order, its own status, the running total, and a rating once you have eaten.'));
    }

    /* One tap, no receipt: place a small demo order and land on its tracking page,
       so a visitor can see the whole thing work before they have ordered anything. */
    function startDemo(btn) {
      btn.disabled = true;
      A('guest/menu').then(function (d) {
        var it = (d.items || []).filter(function (x) { return x.available !== false; })[0];
        if (!it) throw new Error('The menu is not available right now');
        return A('guest/order', {name: 'Demo guest', phone: '01000000000', kind: 'pickup',
          items: [{item_id: it.id, qty: 2, mods: [], note: ''}], minutes: 15, promo: '', table: '', method: 'card',
          note: 'Demo order started from the tracking page'});
      }).then(function (r) {
        try { localStorage.setItem('em_last_code', r.code); localStorage.setItem('em_order_' + r.code, JSON.stringify({saved_at: Date.now(), order: r})); } catch (e) {}
        K.toast('Demo order placed');
        EM.go('track', r.code);
      }).catch(function (e) { btn.disabled = false; K.fail(e); });
    }

    var demoBtn = K.btn('Start a demo order', 'ghost', function () { startDemo(demoBtn); }, 'play');
    drawPreview();
    root.appendChild(h('div', {class: 'gband gband-track'},
      h('div', {class: 'gband-in'},
        h('p', {class: 'eyebrow'}, 'Track my order'),
        h('h1', null, 'Where is my food?'),
        h('p', {class: 'gband-sub'}, 'The code is printed on your receipt. No receipt handy? Start a demo order and watch the kitchen work.'))));
    root.appendChild(h('div', {class: 'gtrack'},
      h('div', {class: 'gtrack-head'}, null),
      h('div', {class: 'gtrack-card'},
        h('div', {class: 'gtrack-form'}, h('label', {class: 'gsearch-wrap'}, K.icon('receipt', 17), inp),
          K.btn('Show order', 'primary', function () { EM.go('track', inp.value.trim()); })),
        h('div', {class: 'gtrack-demo'}, h('p', {class: 'muted small'}, 'A demo order is not sent to a kitchen and nothing is charged.'), demoBtn)),
      box,
      preview));

    function draw(r) {
      K.clear(box);
      if (preview) preview.hidden = true;
      var steps = ['Received', 'Cooking', 'Ready', 'Collected'];
      var fb = r.feedback, stars = 0;
      box.appendChild(h('div', {class: 'tcard'},
        h('div', {class: 'tcard-h'}, h('div', null, h('p', {class: 'eyebrow'}, 'Order ' + r.code),
          h('h3', null, (r.name ? r.name : 'Your order') + (r.table ? ' · table ' + r.table : r.pickup_at ? ' · pick-up ' + EM.time(r.pickup_at) : '')),
          h('p', {class: 'muted small'}, r.step === 2 ? 'About ' + r.eta_min + ' minutes left' : r.step === 3 ? 'Your food is ready' : r.step === 4 ? 'Collected, enjoy' : 'The kitchen has your order')), EM.statusBadge(r.status)),
        h('ol', {class: 'ttrack'}, steps.map(function (s, i) { return h('li', {class: i < r.step ? 'on' : ''}, h('i', null, i < r.step ? K.icon('check', 12) : String(i + 1)), h('span', null, s)); })),
        h('div', {class: 'tlines'}, r.lines.map(function (l) {
          return h('div', {class: 'tline'}, h('div', {class: 'bline-pic'}, dishPic({name: l.name})),
            h('div', {class: 'bline-txt'}, h('b', null, String(l.qty) + ' × ' + l.name), l.mods && l.mods.length ? h('small', null, l.mods.map(function (m) { return m.name; }).join(', ')) : null),
            EM.statusBadge(l.status === 'void' ? 'void' : l.status));
        })),
        totalsRows(r.totals)));
      if (r.status === 'paid' && r.step >= 3) {
        if (fb) box.appendChild(h('p', {class: 'muted center'}, 'Thank you for rating us ' + fb.rating + ' of 5.'));
        else {
          var st = h('div', {class: 'stars'}), cm = K.input({placeholder: 'Tell us more (optional)'});
          for (var i = 1; i <= 5; i++) (function (n) { st.appendChild(h('button', {type: 'button', 'aria-label': n + ' stars', onclick: function () { stars = n; Array.prototype.forEach.call(st.children, function (c, k) { c.classList.toggle('on', k < n); }); }}, K.icon('star', 24))); })(i);
          box.appendChild(h('div', {class: 'tcard'}, h('h3', null, 'How was it?'), h('p', {class: 'muted'}, 'Your rating goes on the demo order only.'),
            st, cm, K.btn('Send feedback', 'primary', function () {
              A('guest/feedback', {code: r.code, rating: stars, comment: cm.value}).then(function () { K.toast('Thanks for your feedback'); load(); }).catch(K.fail);
            })));
        }
      }
    }
    function local() { try { var raw = localStorage.getItem('em_order_' + code); return raw ? JSON.parse(raw).order : null; } catch (e) { return null; } }
    function load() {
      if (!code) return;
      var mine0 = local();
      if (mine0) draw(mine0);
      A('guest/status?code=' + encodeURIComponent(code)).then(function (r) {
        try { localStorage.setItem('em_order_' + r.code, JSON.stringify({saved_at: Date.now(), order: r})); } catch (e) {}
        draw(r);
      }).catch(function (e) {
        var mine = local();
        if (mine) { draw(mine); return; }
        K.clear(box);
        box.appendChild(h('div', {class: 'gempty'}, K.icon('receipt', 26), h('b', null, 'No order under that code'), h('p', {class: 'muted'}, e.message)));
      });
    }
    load();
    timer = setInterval(function () { if (!K.$('.gtrack')) { clearInterval(timer); return; } if (!K.$('.stars')) load(); }, 10000);
  };

  /* ----------------------------------------------------------------- reserve */
  EM.GUEST.reserve = function (root) {
    root.className = 'main greserve-page';
    var party = 2, day = K.today(), at = '';
    var slots = h('div', {class: 'slots'}), out = h('div');
    var name = K.input({placeholder: 'Your name'}), phone = K.input({type: 'tel', placeholder: '01012345678'});
    var occ = K.select([['', 'No special occasion'], ['Birthday', 'Birthday'], ['Anniversary', 'Anniversary'], ['Business', 'Business meal']], '');
    var note = K.input({placeholder: 'Allergies, high chair, window seat'});
    var dateIn = K.input({type: 'date', value: day, min: K.today()});

    var partyRow = h('div', {class: 'chips-row'});
    function drawParty() {
      K.clear(partyRow);
      [1, 2, 3, 4, 5, 6, 8, 10, 12].forEach(function (n) {
        partyRow.appendChild(h('button', {type: 'button', class: 'chip' + (party === n ? ' on' : ''), onclick: function () { party = n; drawParty(); loadSlots(); }}, String(n)));
      });
    }
    var autoDay = false;
    function loadSlots() {
      at = '';
      A('guest/slots?day=' + day + '&party=' + party).then(function (r) {
        K.clear(slots);
        var open = r.filter(function (s) { return s.open; });
        if (!open.length && !autoDay && day === K.today()) {
          autoDay = true; day = K.addDays(day, 1); dateIn.value = day; loadSlots(); return;
        }
        if (!open.length) {
          slots.appendChild(h('div', {class: 'slots-none'}, h('p', null, 'No tables left on this date for ' + party + (party === 1 ? ' guest' : ' guests') + '.'),
            h('button', {class: 'btn ghost sm', type: 'button', onclick: function () { day = K.addDays(day, 1); dateIn.value = day; loadSlots(); }}, 'Try the next day')));
          return;
        }
        r.forEach(function (s) {
          slots.appendChild(h('button', {type: 'button', class: 'slot' + (s.open ? '' : ' off'), disabled: !s.open, onclick: function () {
            at = s.at;
            Array.prototype.forEach.call(slots.children, function (c) { c.classList.toggle('on', c.textContent === s.at); });
          }}, s.at));
        });
      }).catch(K.fail);
    }
    dateIn.addEventListener('change', function () { day = dateIn.value; loadSlots(); });

    root.appendChild(h('div', {class: 'gband gband-book'},
      h('div', {class: 'gband-in'},
        h('p', {class: 'eyebrow'}, 'Book a table'),
        h('h1', null, 'We keep your table for 15 minutes'),
        h('p', {class: 'gband-sub'}, 'Parties from 1 to 20. Tables from 12:00, last seating 22:00, kitchen open until 23:00.'))));
    root.appendChild(h('div', {class: 'greserve'},
      h('div', {class: 'greserve-form'},
        h('div', {class: 'gfield'}, h('span', null, 'Guests'), partyRow),
        h('label', {class: 'gfield'}, h('span', null, 'Date'), dateIn),
        h('div', {class: 'gfield'}, h('span', null, 'Time, Cairo clock'), slots),
        h('div', {class: 'g2'}, h('label', {class: 'gfield'}, h('span', null, 'Name'), name), h('label', {class: 'gfield'}, h('span', null, 'Mobile'), phone)),
        h('div', {class: 'g2'}, h('label', {class: 'gfield'}, h('span', null, 'Occasion'), occ), h('label', {class: 'gfield'}, h('span', null, 'Notes'), note)),
        h('p', {class: 'demo-note'}, 'This booking is a demonstration: no table is really held.'),
        K.btn('Confirm booking', 'primary', function () {
          if (!at) { K.toast('Pick a time first', 'error'); return; }
          if (name.value.trim().length < 2) { K.toast('Add the name for the booking', 'error'); name.focus(); return; }
          A('guest/reserve', {name: name.value, phone: phone.value, party: party, day: day, at: at, occasion: occ.value, note: note.value}).then(function (r) {
            K.clear(out);
            out.appendChild(h('div', {class: 'tcard ok'}, h('h3', null, 'You are booked'),
              h('p', null, K.date(r.day) + ' at ' + r.at + ' for ' + r.party + ', table ' + r.table_label),
              h('p', {class: 'muted'}, 'We keep your table for 15 minutes.')));
            loadSlots(); K.toast('Table booked');
          }).catch(K.fail);
        }, 'check')),
      h('aside', {class: 'greserve-side'},
        h('div', {class: 'tcard'},
          h('h3', null, 'Before you come'),
          h('ul', {class: 'glist-check'},
            h('li', null, 'Kitchen open 12:00 to 23:00, last seating 22:00.'),
            h('li', null, 'Parties of 9 or more: call the restaurant and we will plan the room.'),
            h('li', null, 'Drinks are 20% off between 16:00 and 18:00.'),
            h('li', null, 'Tell us about allergies in the notes and the kitchen will check every dish.'))),
        out)));

    drawParty(); loadSlots();
  };
})();
