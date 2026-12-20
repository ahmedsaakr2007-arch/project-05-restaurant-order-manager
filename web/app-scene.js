/* Ember web app, part 1: shared helpers, icons, and the staff sign-in gate (people cards + PIN pad). */
(function () {
  'use strict';
  var h = K.h, A = K.api;
  var EM = window.EM = {PAGES: {}, GUEST: {}};
  var KEY = 'em_session';
  K.registerIcon('floor', 'M3 3h8v8H3zM13 3h8v5h-8zM13 11h8v10h-8zM3 14h8v7H3z');
  K.registerIcon('pos', 'M5 3h14v18l-3-2-2 2-2-2-2 2-2-2-3 2zM9 8h6M9 12h6');
  K.registerIcon('kitchen', 'M12 22c4 0 7-3 7-7 0-3-2-5-3-7-1 2-2 3-3 3 0-4-1-7-4-9 0 4-4 6-4 12 0 4 3 8 7 8z');
  K.registerIcon('bell2', 'M3 18h18M5 18a7 7 0 0114 0M12 7V5M10 5h4');
  K.registerIcon('grid', 'M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z');
  K.registerIcon('lock', 'M6 11h12v10H6zM8 11V8a4 4 0 018 0v3');
  K.registerIcon('receipt', 'M6 3h12v18l-3-2-3 2-3-2-3 2zM9 8h6M9 12h6');
  K.registerIcon('tag', 'M3 12V4h8l10 10-8 8zM7.5 8h.01');
  K.registerIcon('swap', 'M7 4L3 8l4 4M3 8h14M17 20l4-4-4-4M21 16H7');
  K.registerIcon('bag', 'M5 8h14l-1 13H6zM9 8V6a3 3 0 016 0v2');
  K.registerIcon('snow', 'M12 3v18M5 7l14 10M19 7L5 17');
  K.registerIcon('truck2', 'M2 6h12v11H2zM14 10h4l4 3v4h-8');
  EM.session = function () { try { return JSON.parse(localStorage.getItem(KEY) || 'null'); } catch (e) { return null; } };
  EM.setSession = function (s) { if (s) localStorage.setItem(KEY, JSON.stringify(s)); else localStorage.removeItem(KEY); };
  EM.role = function () { var s = EM.session(); return s ? s.role : ''; };
  EM.isGuest = function () { return EM.role() === 'guest'; };
  EM.isManager = function () { return EM.role() === 'manager'; };
  EM.go = function (page, q) { location.hash = '#/' + page + (q ? '/' + q : ''); };
  EM.arg = function () { return decodeURIComponent((location.hash || '').replace(/^#\/?/, '').split('/')[1] || ''); };
  EM.title = function (t, sub, right) { return h('div', {class: 'page-title'}, h('div', null, h('h2', null, t), sub ? h('p', null, sub) : null), right || null); };
  EM.time = function (s) { return s ? String(s).slice(11, 16) : ''; };
  EM.money = function (n) { return K.money(n || 0); };
  EM.kindLabel = function (k) { return {dine_in: 'Dine in', takeout: 'Takeout', delivery: 'Delivery', online: 'Online'}[k] || k; };
  EM.statusBadge = function (s) {
    var m = {open: ['Open', 'info'], paid: ['Paid', 'ok'], void: ['Void', 'bad'], booked: ['Booked', 'info'], seated: ['Seated', 'ok'], done: ['Done', ''], cancelled: ['Cancelled', 'bad'], no_show: ['No-show', 'warn'],
      draft: ['New', 'warn'], held: ['Held', 'info'], fired: ['Cooking', 'warn'], ready: ['Ready', 'ok'], served: ['Served', ''], received: ['Received', ''], sent: ['Sent', 'info'], cancelled2: ['Cancelled', 'bad']}[s] || [s, ''];
    return K.badge(m[0], m[1]);
  };
  EM.qs = function (o) { return Object.keys(o).filter(function (k) { return o[k] !== '' && o[k] !== null && o[k] !== undefined; }).map(function (k) { return k + '=' + encodeURIComponent(o[k]); }).join('&'); };
  EM.pinAsk = function (title, then) {   /* manager PIN dialog */
    var pin = K.input({type: 'password', inputmode: 'numeric', maxlength: 4, placeholder: 'PIN'}), reason = K.input({placeholder: 'Reason'});
    var m = K.modal(title, h('div', {class: 'stack'}, h('p', {class: 'muted'}, 'A manager must approve this.'), K.field('Reason', reason), K.field('Manager PIN', pin)), [
      h('button', {class: 'btn ghost', onclick: function () { m.close(); }}, 'Cancel'),
      h('button', {class: 'btn primary', onclick: function () { m.close(); then(pin.value, reason.value); }}, 'Approve')]);
  };
  EM.mark = function (size) { return h('i', null, K.icon('kitchen', size || 20)); };

  /* ---------------------------------------------------------------- staff gate */
  EM.showGate = function () {
    var g = K.$('#gate'); K.clear(g); g.hidden = false; K.$('#portal').hidden = true;
    var staff = [], pick = null, pin = '';
    var panel = h('div', {class: 'gate-panel'});
    g.appendChild(h('div', {class: 'gate-staff'},
      h('div', {class: 'gate-photo'}),
      h('div', {class: 'gate-flow'},
        h('div', {class: 'gate-intro'},
          h('span', {class: 'brandmark'}, EM.mark(26), 'Ember'),
          h('h1', null, 'Run the whole restaurant from one screen'),
          h('p', null, 'Floor plan, orders, kitchen display, bookings, stock and sales reports. Pick your name and enter your PIN to clock in.')),
        panel,
        h('div', {class: 'gate-guest'},
          h('button', {class: 'btn primary', onclick: function () { EM.setSession({role: 'guest', name: 'Guest'}); EM.go('menu'); EM.start(); }}, K.icon('bag', 16), 'Order food online'),
          h('button', {class: 'btn ghost', onclick: function () { EM.setSession({role: 'guest', name: 'Guest'}); EM.go('reserve'); EM.start(); }}, K.icon('calendar', 16), 'Book a table')),
        h('p', {class: 'demo-note on-photo'}, 'This is a demonstration build with sample data. The menu, the orders and the bookings are all examples.'))));
    function drawPeople() {
      K.clear(panel);
      panel.appendChild(h('div', null, h('h2', null, 'Who is working?'), h('p', {class: 'muted'}, 'Tap your name, then type your 4 digit PIN.')));
      panel.appendChild(h('div', {class: 'crew'}, staff.map(function (s) {
        return h('button', {type: 'button', onclick: function () { pick = s; pin = ''; drawPin(); }}, K.avatar(s.name, 38), h('span', null, h('b', null, s.name), h('small', null, s.role)), s.on_shift ? h('i', {class: 'live', title: 'On shift'}) : null);
      })));
      panel.appendChild(h('p', {class: 'hint-pins'}, 'Demo PINs: manager 1111, server 1234, host 5678, kitchen 6789.'));
      panel.appendChild(h('p', {class: 'demo-note'}, 'This is a demonstration build with sample data. The names, the PINs and the orders are all examples.'));
    }
    function drawPin() {
      K.clear(panel);
      var dots = h('div', {class: 'pin-dots'}, [0, 1, 2, 3].map(function () { return h('i'); }));
      function paint() { Array.prototype.forEach.call(dots.children, function (d, i) { d.className = i < pin.length ? 'on' : ''; }); }
      function key(k) {
        if (k === 'x') pin = pin.slice(0, -1); else if (pin.length < 4) pin += k;
        paint(); if (pin.length === 4) submit();
      }
      function submit() {
        A('signin', {staff_id: pick.id, pin: pin}).then(function (s) { EM.setSession(s); EM.go(s.role === 'cook' ? 'kitchen' : s.role === 'manager' ? 'dashboard' : 'floor'); EM.start(); }).catch(function (e) { K.fail(e); pin = ''; paint(); });
      }
      var keys = ['1', '2', '3', '4', '5', '6', '7', '8', '9', 'x', '0', 'ok'].map(function (k) {
        return h('button', {type: 'button', class: k === 'ok' ? 'go' : '', 'aria-label': k === 'x' ? 'Delete' : k, onclick: function () { if (k === 'ok') { if (pin.length === 4) submit(); } else key(k); }}, k === 'x' ? K.icon('chevl', 20) : k === 'ok' ? K.icon('check', 22) : k);
      });
      panel.appendChild(h('div', {class: 'pin'}, h('div', {class: 'row'}, K.avatar(pick.name, 46), h('div', null, h('h2', null, pick.name), h('small', {class: 'muted'}, pick.role))),
        dots, h('div', {class: 'keypad'}, keys), h('button', {class: 'btn ghost', type: 'button', onclick: drawPeople}, 'Back')));
      pin = ''; paint();
    }
    var keyHandler = function (e) {
      if (!pick || K.$('#gate').hidden) return;
      if (/^\d$/.test(e.key)) { var b = Array.prototype.filter.call(K.$$('.keypad button', panel), function (x) { return x.textContent === e.key; })[0]; if (b) b.click(); }
      if (e.key === 'Backspace') { var d = K.$$('.keypad button', panel)[9]; if (d) d.click(); }
    };
    document.removeEventListener('keydown', EM._kh || function () {}); EM._kh = keyHandler; document.addEventListener('keydown', keyHandler);
    A('staff').then(function (r) { staff = r; drawPeople(); }).catch(K.fail);
  };
})();
