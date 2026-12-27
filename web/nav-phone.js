/* One menu button for phones: both nav strips open in a single sheet.
   Above 760px nothing here runs, and the strips stay where they are. */
(function () {
  var MQ = window.matchMedia('(max-width: 760px)');
  var sheet = null, backdrop = null, btn = null;

  function ensureButton() {
    var tbar = document.querySelector('.tbar');
    if (!tbar) return;
    if (!btn || !document.body.contains(btn)) {
      btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'icon-btn menu-btn no-print';
      btn.setAttribute('aria-label', 'Menu');
      btn.setAttribute('aria-expanded', 'false');
      btn.setAttribute('aria-controls', 'navSheet');
      btn.innerHTML = '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16"/></svg>';
      btn.addEventListener('click', toggle);
      var tools = tbar.querySelector('.tools');
      (tools || tbar).prepend(btn);
    }
  }

  function build() {
    sheet = document.createElement('div');
    sheet.id = 'navSheet';
    sheet.className = 'nav-sheet no-print';
    sheet.setAttribute('role', 'dialog');
    sheet.setAttribute('aria-modal', 'true');
    sheet.hidden = true;

    [['.tbar nav.ttabs', 'Service'], ['.side', 'Back office']].forEach(function (g) {
      var src = document.querySelector(g[0]);
      if (!src) return;
      var box = document.createElement('div');
      box.className = 'nav-group';
      var h = document.createElement('h6');
      h.textContent = g[1];
      box.appendChild(h);
      src.querySelectorAll('a').forEach(function (a) {
        var c = a.cloneNode(true);
        if (a.classList.contains('on')) c.classList.add('on');
        c.addEventListener('click', close);
        box.appendChild(c);
      });
      sheet.appendChild(box);
    });

    backdrop = document.createElement('div');
    backdrop.className = 'nav-backdrop no-print';
    backdrop.hidden = true;
    backdrop.addEventListener('click', close);

    document.body.appendChild(backdrop);
    document.body.appendChild(sheet);
  }

  function open() {
    ensureButton();
    if (!sheet) build();
    sheet.hidden = false;
    backdrop.hidden = false;
    document.body.classList.add('nav-open');
    if (btn) btn.setAttribute('aria-expanded', 'true');
    var first = sheet.querySelector('a');
    if (first) first.focus();
  }

  function close() {
    if (!sheet || sheet.hidden) return;
    sheet.hidden = true;
    backdrop.hidden = true;
    document.body.classList.remove('nav-open');
    if (btn) { btn.setAttribute('aria-expanded', 'false'); btn.focus(); }
  }

  function toggle() { if (sheet && !sheet.hidden) close(); else open(); }

  document.addEventListener('keydown', function (e) { if (e.key === 'Escape') close(); });

  function start() { if (MQ.matches) ensureButton(); }
  if (document.readyState !== 'loading') start();
  else document.addEventListener('DOMContentLoaded', start);

  /* The top bar is rebuilt on some renders, so keep the button present. */
  new MutationObserver(function () { if (MQ.matches) ensureButton(); })
    .observe(document.body, { childList: true, subtree: true });

  MQ.addEventListener('change', function () { if (!MQ.matches) close(); });
})();
