/* Ember web app, part 5: shells, role based navigation and start-up. */
(function () {
  'use strict';
  var h = K.h, A = K.api, KEY = 'em_session';
  var ROLE_TABS = {manager: ['floor', 'quick', 'kitchen', 'expo', 'orders', 'bookings'], server: ['floor', 'quick', 'orders', 'bookings'], host: ['floor', 'bookings', 'orders'], cook: ['kitchen', 'expo']};
  var ROLE_NAME = {manager: 'Manager', server: 'Server', host: 'Host', cook: 'Cook'};
  var stop = null;

  function pagesFor(role) {
    var p = {};
    if (role === 'guest') { Object.keys(EM.GUEST).forEach(function (k) { p[k] = EM.GUEST[k]; }); return p; }
    Object.keys(EM.TERM).forEach(function (k) { p[k] = EM.TERM[k]; });
    if (role === 'manager') Object.keys(EM.BO).forEach(function (k) { p[k] = EM.BO[k]; });
    return p;
  }
  function inBO(name) { return !!EM.BO[name]; }
  function allowed(role, name) {
    if (role === 'guest') return !!EM.GUEST[name];
    if (role === 'manager') return true;
    var tabs = ROLE_TABS[role] || [];
    return tabs.indexOf(name) >= 0 || (name === 'order' && role !== 'cook');
  }
  function first(role) { return role === 'guest' ? 'menu' : role === 'cook' ? 'kitchen' : role === 'manager' ? 'dashboard' : 'floor'; }

  function show(id, on) { var e = document.getElementById(id); if (e) e.hidden = !on; }

  function palette(role) {
    var items = [];
    if (role === 'guest') EM.GUEST_NAV.forEach(function (n) { items.push({label: n[2], icon: n[1], hint: 'Page', run: function () { EM.go(n[0]); }}); });
    else {
      EM.TERM_NAV.forEach(function (n) { if (allowed(role, n[0])) items.push({label: n[2], icon: n[1], hint: 'Page', run: function () { EM.go(n[0]); }}); });
      if (role === 'manager') EM.BO_NAV.forEach(function (g) { g[1].forEach(function (n) { items.push({label: n[2], icon: n[1], hint: 'Back office', run: function () { EM.go(n[0]); }}); }); });
    }
    return items;
  }

  function tbar(role, name) {
    var bar = document.getElementById('tbar'), s = EM.session(), clock = h('span', {class: 'clock'}, '');
    function tick() { var d = new Date(); clock.textContent = String(d.getHours()).padStart(2, '0') + ':' + String(d.getMinutes()).padStart(2, '0'); }
    tick(); if (stop) clearInterval(stop); stop = setInterval(tick, 20000);
    K.clear(bar);
    var tabs = h('nav', {class: 'ttabs', 'aria-label': 'Terminal'});
    EM.TERM_NAV.forEach(function (n) {
      if (!allowed(role, n[0])) return;
      var on = name === n[0] || (name === 'order' && n[0] === 'floor');
      tabs.appendChild(h('a', {class: on ? 'on' : '', href: '/' + n[0]}, K.icon(n[1], 18), n[2]));
    });
    var tools = h('div', {class: 'tools'});
    if (role === 'manager') tools.appendChild(inBO(name) ? h('button', {class: 'bo-btn ghost', type: 'button', onclick: function () { EM.go('floor'); }}, K.icon('floor', 16), 'Terminal')
      : h('button', {class: 'bo-btn', type: 'button', onclick: function () { EM.go('dashboard'); }}, K.icon('grid', 16), 'Back office'));
    tools.appendChild(clock);
    tools.appendChild(h('button', {class: 'icon-btn', 'aria-label': 'Search', title: 'Search (Ctrl K)', onclick: function () { if (EM.openSearch) EM.openSearch(); }}, K.icon('search', 18)));
    tools.appendChild(K.langPicker());
    tools.appendChild(K.themeButton());
    tools.appendChild(h('div', {class: 'who'}, K.avatar(s.name, 30), h('div', null, s.name, h('small', null, ROLE_NAME[role] || role))));
    tools.appendChild(h('button', {class: 'icon-btn', 'aria-label': 'Sign out', title: 'Sign out', onclick: signOut}, K.icon('logout', 18)));
    bar.appendChild(h('a', {class: 'brandmark', href: '/' + first(role)}, h('i', null, K.icon('flame', 20)), 'Ember'));
    bar.appendChild(tabs); bar.appendChild(tools);
  }

  /* The basket lives in this browser, so the header count is a subscriber to it:
     every add, remove and quantity change calls basketChanged(), and the bar reads
     the same function on load, so the two can never disagree. */
  function basketCount() {
    try { return JSON.parse(localStorage.getItem('em_basket') || '[]').reduce(function (s, l) { return s + (l.qty || 0); }, 0); } catch (e) { return 0; }
  }
  function basketLabel(n) { return n ? 'Basket, ' + n + (n === 1 ? ' item' : ' items') : 'Basket, empty'; }
  EM.basketChanged = function () {
    var n = basketCount(), a = document.getElementById('gbasket');
    if (!a) return;
    var long = a.querySelector('.gl'), short = a.querySelector('.gs');
    if (long) long.textContent = 'Basket' + (n ? ' (' + n + ')' : '');
    if (short) short.textContent = n ? String(n) : '';
    a.setAttribute('aria-label', basketLabel(n));
    a.classList.toggle('has', !!n);
  };

  function gbar(name) {
    var bar = document.getElementById('tbar');
    K.clear(bar); bar.className = 'gbar no-print';
    var bs = basketCount();
    var links = h('nav', {class: 'row grow'});
    var SHORT = {menu: 'Menu', reserve: 'Book', track: 'Track'};
    EM.GUEST_NAV.forEach(function (x) { links.appendChild(h('a', {class: 'glink' + (name === x[0] ? ' on' : ''), href: '/' + x[0]},
      K.icon(x[1], 16), h('span', {class: 'gl'}, x[2]), h('span', {class: 'gs'}, SHORT[x[0]] || x[2]))); });
    links.appendChild(h('button', {type: 'button', class: 'glink gbasket' + (bs ? ' has' : ''), id: 'gbasket', 'aria-label': basketLabel(bs),
      onclick: function () { if (EM.openBasket) EM.openBasket(); else EM.go('menu'); }},
      K.icon('cart', 16), h('span', {class: 'gl'}, 'Basket' + (bs ? ' (' + bs + ')' : '')), h('span', {class: 'gs'}, bs ? String(bs) : '')));
    bar.appendChild(h('a', {class: 'brandmark', href: '/menu', 'aria-label': 'Ember'}, h('i', null, K.icon('flame', 20)), h('span', {class: 'bt'}, 'Ember')));
    bar.appendChild(links);
    var panelNav = h('div', {class: 'gmore-nav'});
    EM.GUEST_NAV.forEach(function (x) { panelNav.appendChild(h('a', {class: 'glink' + (name === x[0] ? ' on' : ''), href: '/' + x[0]},
      K.icon(x[1], 16), h('span', {class: 'gl'}, x[2]), h('span', {class: 'gs'}, SHORT[x[0]] || x[2]))); });
    var panel = h('div', {class: 'gmore-panel', hidden: true}, panelNav, K.langPicker(), K.themeButton(),
      h('button', {class: 'btn ghost sm', type: 'button', onclick: signOut}, K.icon('lock', 14), 'Staff sign in'));
    var more = h('button', {class: 'icon-btn gmore-btn', type: 'button', 'aria-label': 'More options', 'aria-expanded': 'false',
      onclick: function () { var open = panel.hidden; panel.hidden = !open; more.setAttribute('aria-expanded', open ? 'true' : 'false'); }}, K.icon('menu', 18));
    bar.appendChild(h('div', {class: 'gmore'}, more, panel));
  }

  function side(name) {
    var s = h('aside', {class: 'side no-print', 'aria-label': 'Back office'});
    EM.BO_NAV.forEach(function (g) {
      s.appendChild(h('h6', null, g[0]));
      g[1].forEach(function (n) { s.appendChild(h('a', {class: name === n[0] ? 'on' : '', href: '/' + n[0]}, K.icon(n[1], 18), n[2])); });
    });
    return s;
  }

  function shell(role, name) {
    var sh = document.getElementById('shell'), main = document.getElementById('main');
    var wantBO = role === 'manager' && inBO(name);
    var has = sh.classList.contains('bo');
    if (wantBO !== has || (wantBO && !sh.querySelector('.side'))) {
      sh.className = wantBO ? 'bo' : '';
      var old = sh.querySelector('.side'); if (old) old.remove();
      if (wantBO) sh.insertBefore(side(name), main);
    } else if (wantBO) {
      var s = sh.querySelector('.side'); if (s) s.replaceWith(side(name));
    }
    document.getElementById('tbar').className = role === 'guest' ? 'gbar no-print' : 'tbar no-print';
    if (role === 'guest') gbar(name); else tbar(role, name);
  }

  function signOut() {
    var s = EM.session();
    function done() { EM.setSession(null); history.pushState({}, '', '/'); show('portal', false); EM.showGate(); }
    if (s && s.role !== 'guest' && s.id) A('clockout', {staff_id: s.id}).then(done, done); else done();
  }

  EM.start = function () {
    var s = EM.session();
    if (!s) {
      /* A visitor is a guest unless they asked for the staff gate: staff sign-in
         is a deliberate choice (the "Staff sign in" button, or #/staff), never
         something a guest link drops you into. */
      var want = (location.pathname || '/').replace(/^\/+/, '').split('/')[0];
      if (want === 'staff') { show('portal', false); show('gate', true); EM.showGate(); return; }
      EM.setSession({role: 'guest', name: 'Guest'});
      s = EM.session();
    }
    show('gate', false); show('portal', true);
    var role = s.role, pages = pagesFor(role), main = document.getElementById('main');
    if (!allowed(role, (location.pathname || '/').replace(/^\/+/, '').split('/')[0] || first(role))) history.pushState({}, '', '/' + first(role));
    EM.openSearch = K.palette(palette(role));
    if (!window.__emRouter) {
      window.__emRouter = true;
      K.router(new Proxy({}, {
        get: function (_, k) { var sess = EM.session(); if (!sess) return function () {}; var p = pagesFor(sess.role); return typeof k === 'string' && p[k] && allowed(sess.role, k) ? p[k] : undefined; },
        has: function (_, k) { var sess = EM.session(); return !!sess && typeof k === 'string' && !!pagesFor(sess.role)[k] && allowed(sess.role, k); },
        ownKeys: function () { var sess = EM.session(); return sess ? [first(sess.role)] : []; },
        getOwnPropertyDescriptor: function () { return {enumerable: true, configurable: true}; }
      }), main, function (name) { var sess = EM.session(); if (sess) shell(sess.role, name); });
    } else { K.refresh(); }
  };

  document.addEventListener('click', function (e) {
    if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    var a = e.target && e.target.closest ? e.target.closest('a[href^="/"]') : null;
    if (!a || a.target) return;
    e.preventDefault(); EM.go(a.getAttribute('href').replace(/^\/+/, ''));
  });
  document.addEventListener('DOMContentLoaded', function () { EM.start(); });
  if (document.readyState !== 'loading') EM.start();
  if (window.I18N) I18N.onChange = function () { var s = EM.session(); if (s) { var n = (location.pathname || '/').replace(/^\/+/, '').split('/')[0] || first(s.role); shell(s.role, n); } };
})();
