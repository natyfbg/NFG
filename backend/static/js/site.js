/* What every page does (base.html loads this at its end, after Bootstrap). One file, kept by
   the browser, instead of 31 KB in each page. What a page tells it is on <body>: data-tab (0
   to 3 on the four tabs), data-back-url, data-ahead (links may be fetched ahead), data-sw. */

/* Start loading a page when the finger touches its link (or the pointer rests on it
   for a moment), so the tap lands on a page that's already on its way. Chrome and
   Android do it for plain links with the speculation rules above; Safari (every
   iPhone) has no such thing, so the service worker fetches the page and hands it to
   the tap (sw.js, "fetched ahead"). Links with a query string only when every
   parameter is a filter that changes nothing: ?level=, ?env=, ?goal= change settings. */
(function () {
  var sw = navigator.serviceWorker;
  if (!('ahead' in document.body.dataset) || !sw || !sw.controller || !window.URL) return;
  var spec = !!(window.HTMLScriptElement && HTMLScriptElement.supports && HTMLScriptElement.supports('speculationrules'));
  var SAFE = ['q', 'group', 'g', 'p', 'eq', 'page', 'sort', 'meal', 'tag', 'tab', 'day', 'back'];
  var SKIP = /^\/(admin|account|login|logout|static|api|privacy\/forget|sw\.js)(\/|$)/;
  var sent = {};
  var here = function () { return location.href.split('#')[0]; };
  function target(a) {
    if (!a || a.target || a.hasAttribute('download') || a.hasAttribute('data-no-prefetch')) return null;
    var u;
    try { u = new URL(a.href, location.href); } catch (e) { return null; }
    u.hash = '';
    if (u.origin !== location.origin || SKIP.test(u.pathname) || u.href === here()) return null;
    var keys = [];
    u.searchParams.forEach(function (v, k) { keys.push(k); });
    if (!keys.length && spec) return null;  /* Chrome fetches those itself */
    for (var i = 0; i < keys.length; i++) if (SAFE.indexOf(keys[i]) === -1) return null;
    return u.href;
  }
  function ahead(a) {
    var url = target(a), c = sw.controller;
    if (!url || !c || (sent[url] && Date.now() - sent[url] < 9000)) return;
    sent[url] = Date.now();
    c.postMessage({ type: 'prefetch', url: url });
  }
  var link = function (e) { return e.target && e.target.closest ? e.target.closest('a[href]') : null; };
  document.addEventListener('touchstart', function (e) { ahead(link(e)); }, { passive: true, capture: true });
  document.addEventListener('mousedown', function (e) { ahead(link(e)); }, { passive: true, capture: true });
  var rest = null;
  document.addEventListener('mouseover', function (e) {
    var a = link(e);
    clearTimeout(rest);
    if (a) rest = setTimeout(function () { ahead(a); }, 80);
  }, { passive: true });
})();

/* Top bar: in the page's color until that has scrolled away, then plain. A filter bar
   that sticks under it says so itself (.is-stuck, _filterbar.html). */
(function () {
  var bar = document.querySelector('.nfg-topbar'), root = document.documentElement;
  /* The block that ends it: the last one that draws it (an exercise has one for narrow
     and one for wide screens). */
  var top = document.querySelector('[data-filterbar]');
  if (!top) document.querySelectorAll('.nfg-top').forEach(function (el) {
    if (getComputedStyle(el, '::before').display !== 'none') top = el;
  });
  if (!bar) return;
  var ticking = false, was = null;
  var update = function () {
    ticking = false;
    var past = !top || (top.matches('[data-filterbar]') ? top.classList.contains('is-stuck') : top.getBoundingClientRect().bottom < bar.offsetHeight - 6);
    if (past === was) return;
    was = past;
    bar.classList.toggle('is-past', past && (!!top || window.scrollY > 4));
    root.toggleAttribute('data-plain', past);
    if (window.nfgBar) window.nfgBar();
  };
  window.addEventListener('scroll', function () {
    if (!ticking) { ticking = true; requestAnimationFrame(update); }
  }, { passive: true });
  update();
})();

/* Tap feedback. A thin gold bar at the top while the next page loads (only when that
   takes longer than a blink), so a tap never looks ignored. And press states on
   iPhone: Safari only shows :active styles when the page listens for touches. */
(function () {
  document.addEventListener('touchstart', function () {}, { passive: true });
  var bar = null, showTimer = 0, stopTimer = 0;
  function stop() {
    clearTimeout(showTimer);
    clearTimeout(stopTimer);
    if (bar) bar.classList.remove('is-on');
  }
  function start() {
    stop();
    showTimer = setTimeout(function () {
      if (!bar) {
        bar = document.createElement('div');
        bar.className = 'nfg-loadbar';
        bar.setAttribute('aria-hidden', 'true');
        document.body.appendChild(bar);
      }
      void bar.offsetWidth;  /* restart the animation */
      bar.classList.add('is-on');
    }, 120);
    stopTimer = setTimeout(stop, 12000);  /* a download or a cancelled load */
  }
  function leavesPage(a, e) {
    if (e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return false;
    if (a.hasAttribute('download') || (a.target && a.target !== '_self')) return false;
    var href = a.getAttribute('href') || '';
    if (!href || href.charAt(0) === '#') return false;
    var url;
    try { url = new URL(a.href, location.href); } catch (err) { return false; }
    if (url.origin !== location.origin) return false;
    return !(url.hash && url.pathname === location.pathname && url.search === location.search);
  }
  /* Checked after every other handler has run, so links and forms that scripts handle
     themselves (preventDefault) never show the bar. */
  document.addEventListener('click', function (e) {
    var a = e.target && e.target.closest ? e.target.closest('a[href]') : null;
    if (!a || !leavesPage(a, e)) return;
    setTimeout(function () { if (!e.defaultPrevented) start(); }, 0);
  });
  document.addEventListener('submit', function (e) {
    var form = e.target;
    if (form.target && form.target !== '_self') return;
    setTimeout(function () { if (!e.defaultPrevented) start(); }, 0);
  });
  window.addEventListener('pageshow', stop);
  window.addEventListener('pagehide', stop);
  window.nfgProgress = { start: start, stop: stop };
})();

/* Swipe back: on any sub-page a right-swipe takes one step back (the page
   declares where that is in data-back-url). The page follows the finger;
   letting go past a quarter of the screen, or a quick flick, commits. Links
   with .nfg-back slide the same way. Uses the browser's history when the
   previous page is the same site, so scroll position comes back too. */
(function () {
  const root = document.documentElement;
  const shell = document.getElementById('page-shell');
  const backUrl = document.body.dataset.backUrl;
  if (!shell || !backUrl) return;
  const isMobile = () => window.matchMedia('(max-width: 991.98px)').matches;
  const reduceMotion = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const BLOCK = [
    'input', 'textarea', 'select', '[contenteditable="true"]',
    '[data-no-page-swipe]', '.nfg-rail', '.carousel', '.overflow-auto', '.swipe-block',
    '.modal', '.offcanvas', '.bottom-nav', '.nfg-topbar', '.dropdown-menu', '.nfg-gallery', '[data-bodymap]'
  ].join(',');
  const LOCK_PX = 10, COMMIT_RATIO = 0.25, FLICK_SPEED = 0.5, EDGE_GUARD = 10;
  let state = null, swiped = false, navigating = false;

  function sameSiteReferrer() {
    try { return !!document.referrer && new URL(document.referrer).origin === location.origin; } catch (e) { return false; }
  }
  function goBack() {
    if (navigating) return;
    navigating = true;
    root.dataset.navDir = 'prev';
    try { sessionStorage.setItem('nfgNavDir', 'prev'); } catch (e) {}
    const leave = () => {
      if (window.nfgProgress) window.nfgProgress.start();
      if (sameSiteReferrer() && history.length > 1) history.back(); else window.location.href = backUrl;
    };
    if (reduceMotion()) { leave(); return; }
    shell.classList.add('is-leaving');
    shell.style.setProperty('--swipe-x', (window.innerWidth * 0.35) + 'px');
    setTimeout(leave, 90);
    /* Still here after the slide (a slow phone load): put the page back and let the
       loading bar show progress, so it never sits half-faded ("light gray"). */
    setTimeout(settle, 450);
  }
  function settle() {
    if (!shell.classList.contains('is-leaving')) return;
    shell.classList.remove('is-leaving'); shell.style.removeProperty('--swipe-x');
    shell.classList.add('is-settling');
    setTimeout(() => shell.classList.remove('is-settling'), 220);
  }
  /* "Back" only moved within this page (a #hash or an in-page state): leave properly. */
  const stayed = () => {
    if (!navigating) return;
    settle(); navigating = false;
    setTimeout(() => { if (!navigating) { navigating = true; window.location.href = backUrl; } }, 0);
  };
  window.addEventListener('popstate', stayed);
  window.addEventListener('hashchange', stayed);
  document.querySelectorAll('a.nfg-back').forEach((a) => a.addEventListener('click', (e) => {
    if (e.metaKey || e.ctrlKey || e.shiftKey || e.button) return;
    e.preventDefault(); goBack();
  }));
  window.addEventListener('pageshow', (e) => {
    if (!e.persisted) return;
    navigating = false; delete root.dataset.navDir;
    shell.classList.remove('is-leaving'); shell.style.removeProperty('--swipe-x');
  });

  function setDrag(px) {
    shell.style.setProperty('--swipe-x', px + 'px');
    shell.style.setProperty('--swipe-opacity', String(Math.max(0.55, 1 - px / 500)));
  }
  function clearDrag() {
    shell.classList.add('is-settling'); shell.classList.remove('is-swiping');
    shell.style.removeProperty('--swipe-x'); shell.style.removeProperty('--swipe-opacity');
    setTimeout(() => shell.classList.remove('is-settling'), 220);
  }
  document.addEventListener('pointerdown', (e) => {
    if (!isMobile() || navigating) return;
    if (e.pointerType === 'mouse' || (e.pointerType === 'touch' && !e.isPrimary)) return;
    if (!shell.contains(e.target) || e.target.closest(BLOCK)) return;
    if (e.clientX < EDGE_GUARD || window.innerWidth - e.clientX < EDGE_GUARD) return;
    swiped = false;
    state = { id: e.pointerId, x: e.clientX, y: e.clientY, dx: 0, locked: false, lastX: e.clientX, lastT: performance.now(), v: 0 };
  }, { passive: true, capture: true });
  window.addEventListener('pointermove', (e) => {
    if (!state || e.pointerId !== state.id) return;
    const dx = e.clientX - state.x, dy = e.clientY - state.y;
    if (!state.locked) {
      if (Math.abs(dy) > LOCK_PX && Math.abs(dy) > Math.abs(dx)) { state = null; return; }
      if (dx < LOCK_PX || dx < Math.abs(dy) * 1.2) return;   // only rightwards
      state.locked = true; shell.classList.add('is-swiping');
    }
    if (e.cancelable) e.preventDefault();
    swiped = true;
    const now = performance.now();
    state.v = (e.clientX - state.lastX) / Math.max(1, now - state.lastT);
    state.lastX = e.clientX; state.lastT = now; state.dx = dx;
    setDrag(Math.max(0, dx) * 0.9);
  }, { passive: false });
  function end(e) {
    if (!state || (e && e.pointerId !== state.id)) return;
    const { dx, v, locked } = state; state = null;
    if (!locked) return;
    if (dx > window.innerWidth * COMMIT_RATIO || (v > FLICK_SPEED && dx > 30)) goBack(); else clearDrag();
  }
  window.addEventListener('pointerup', end, { passive: true });
  window.addEventListener('pointercancel', () => { if (state) { state = null; clearDrag(); } }, { passive: true });
  document.addEventListener('click', (e) => {
    if (!swiped && !navigating) return;
    if (e.target.closest && e.target.closest('.bottom-nav')) return;
    e.preventDefault(); e.stopPropagation(); swiped = false;
  }, true);
})();

/* Top-level swipe navigation: Home <-> Exercises <-> Programs <-> Recipes.
   Smoothness comes from three things: neighbouring pages are prefetched
   (speculation rules below), the page follows your finger while dragging,
   and the browser's cross-document View Transitions slide the next page in
   while the top bar and bottom nav stay still (see app.css). */
(function () {
  const root = document.documentElement;
  const routes = ['/', '/workouts', '/programs', '/recipes'];
  const active = Number(document.body.dataset.tab);

  function setDirection(dir) {
    root.dataset.navDir = dir;
    try { sessionStorage.setItem('nfgNavDir', dir); } catch (e) {}
  }

  // Back/forward cache: forget a direction left over from leaving this page.
  window.addEventListener('pageshow', (e) => { if (e.persisted) delete root.dataset.navDir; });

  // Taps on the main nav slide in the right direction too.
  if (active >= 0) {
    document.querySelectorAll('.bottom-nav a[data-nav-index], .nfg-topnav a[data-nav-index]').forEach((link) => {
      link.addEventListener('click', () => {
        const idx = parseInt(link.dataset.navIndex, 10);
        if (idx !== active) setDirection(idx > active ? 'next' : 'prev');
      });
    });
  }

  const zone = document.getElementById('swipe-zone');
  const shell = document.getElementById('page-shell');
  if (!zone || !shell || active < 0 || document.body.dataset.topLevelSwipe !== 'true') return;

  const isMobile = () => window.matchMedia('(max-width: 991.98px)').matches;
  const reduceMotion = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  // Only places where a sideways drag already means something else.
  const BLOCK = [
    'input', 'textarea', 'select', '[contenteditable="true"]',
    '[data-no-page-swipe]', '.nfg-rail', '.carousel', '.overflow-auto', '.swipe-block',
    '.modal', '.offcanvas', '.bottom-nav', '.nfg-topbar', '.dropdown-menu'
  ].join(',');

  const LOCK_PX = 9;           // movement before we decide horizontal vs vertical
  const COMMIT_RATIO = 0.2;    // share of screen width that commits a swipe
  const FLICK_SPEED = 0.45;    // px per ms that commits a quick flick
  const EDGE_GUARD = 12;       // leave the OS back-gesture edges alone
  let state = null;
  let swiped = false;
  let navigating = false;

  function setDrag(px) {
    shell.style.setProperty('--swipe-x', px + 'px');
    shell.style.setProperty('--swipe-opacity', String(Math.max(0.6, 1 - Math.abs(px) / 600)));
  }

  function clearDrag(animated) {
    shell.classList.toggle('is-settling', !!animated);
    shell.classList.remove('is-swiping');
    shell.style.removeProperty('--swipe-x');
    shell.style.removeProperty('--swipe-opacity');
    if (animated) setTimeout(() => shell.classList.remove('is-settling'), 220);
  }

  function go(nextIdx, dir) {
    if (navigating) return;
    navigating = true;
    setDirection(dir);
    const link = document.querySelector(`.bottom-nav a[data-nav-index="${nextIdx}"]`);
    if (link) link.classList.add('is-pending');
    if (window.nfgProgress) window.nfgProgress.start();
    if (reduceMotion()) { window.location.href = routes[nextIdx]; return; }
    // Finish the drag off-screen, then let the view transition bring the next page in.
    shell.classList.add('is-leaving');
    setDrag(dir === 'next' ? -window.innerWidth * 0.35 : window.innerWidth * 0.35);
    setTimeout(() => { window.location.href = routes[nextIdx]; }, 90);
  }

  document.addEventListener('pointerdown', (e) => {
    if (!isMobile() || navigating) return;
    if (e.pointerType === 'mouse' && e.button !== 0) return;
    if (e.pointerType === 'touch' && !e.isPrimary) return;
    if (!zone.contains(e.target) || e.target.closest(BLOCK)) return;
    if (e.clientX < EDGE_GUARD || window.innerWidth - e.clientX < EDGE_GUARD) return;
    swiped = false;
    state = { id: e.pointerId, x: e.clientX, y: e.clientY, t: performance.now(), dx: 0, locked: false, lastX: e.clientX, lastT: performance.now(), v: 0 };
  }, { passive: true, capture: true });

  window.addEventListener('pointermove', (e) => {
    if (!state || e.pointerId !== state.id) return;
    const dx = e.clientX - state.x;
    const dy = e.clientY - state.y;
    if (!state.locked) {
      if (Math.abs(dy) > LOCK_PX && Math.abs(dy) > Math.abs(dx)) { state = null; return; }  // scrolling
      if (Math.abs(dx) < LOCK_PX || Math.abs(dx) < Math.abs(dy) * 1.2) return;
      state.locked = true;
      shell.classList.add('is-swiping');
    }
    if (e.cancelable) e.preventDefault();
    swiped = true;
    const now = performance.now();
    state.v = (e.clientX - state.lastX) / Math.max(1, now - state.lastT);
    state.lastX = e.clientX; state.lastT = now;
    state.dx = dx;
    const atEdge = (dx > 0 && active === 0) || (dx < 0 && active === routes.length - 1);
    setDrag(atEdge ? dx * 0.18 : dx * 0.9);  // resistance when there's no page that way
  }, { passive: false });

  function end(e) {
    if (!state || (e && e.pointerId !== state.id)) return;
    const { dx, v, locked } = state;
    state = null;
    if (!locked) return;
    const far = Math.abs(dx) > window.innerWidth * COMMIT_RATIO;
    const fast = Math.abs(v) > FLICK_SPEED && Math.abs(dx) > 30;
    const nextIdx = dx < 0 ? active + 1 : active - 1;
    if ((far || fast) && nextIdx >= 0 && nextIdx < routes.length) {
      go(nextIdx, dx < 0 ? 'next' : 'prev');
    } else {
      clearDrag(true);
    }
  }
  window.addEventListener('pointerup', end, { passive: true });
  window.addEventListener('pointercancel', () => { if (state) { state = null; clearDrag(true); } }, { passive: true });

  // A swipe that started on a card must not also open that card.
  document.addEventListener('click', (e) => {
    if (!swiped && !navigating) return;
    if (e.target.closest && e.target.closest('.bottom-nav')) return;
    e.preventDefault();
    e.stopPropagation();
    swiped = false;
  }, true);
})();

/* Theme switch in the menu: apply at once and remember it in the cookie (no reload). */
(function () {
  var form = document.querySelector('[data-theme-switch]');
  if (!form) return;
  var root = document.documentElement;
  var dark = window.matchMedia('(prefers-color-scheme: dark)');
  var apply = function (choice) {
    var t = choice === 'system' ? (dark.matches ? 'dark' : 'light') : choice;
    window.nfgTheme(t, choice === 'system');
    var scheme = document.querySelector('meta[name="color-scheme"]');
    if (scheme) scheme.content = choice === 'light' ? 'only light' : (choice === 'dark' ? 'dark' : 'light dark');
    var base = 'nfg_theme=' + (choice === 'system' ? '' : choice) + '; path=/; SameSite=Lax' + (location.protocol === 'https:' ? '; Secure' : '');
    document.cookie = base + (choice === 'system' ? '; max-age=0' : '; max-age=31536000');
    form.querySelectorAll('button[name="theme"]').forEach(function (b) {
      var on = b.value === choice;
      b.classList.toggle('is-on', on); b.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
  };
  /* Signed in: also keep it on the account, so other devices get it at sign-in. */
  var save = function (choice) {
    if (!form.hasAttribute('data-save') || !window.fetch) return;
    var body = new URLSearchParams({ csrf_token: form.elements.csrf_token.value, theme: choice, next: '/' });
    fetch(form.action, { method: 'POST', body: body, credentials: 'same-origin', redirect: 'manual', keepalive: true })
      .catch(function () {});
  };
  form.addEventListener('click', function (e) {
    var b = e.target.closest('button[name="theme"]');
    if (!b) return;
    e.preventDefault(); e.stopPropagation();
    apply(b.value);
    save(b.value);
  });
})();

/* Small pop-ups (ui.pick): one at a time, closed by a tap elsewhere or Escape. */
(function () {
  var close = function (but) {
    document.querySelectorAll('[data-drop][open]').forEach(function (d) { if (d !== but) d.open = false; });
  };
  document.addEventListener('click', function (e) { close(e.target.closest && e.target.closest('[data-drop]')); });
  document.addEventListener('keydown', function (e) {
    var open = e.key === 'Escape' && document.querySelector('[data-drop][open]');
    if (open) { open.open = false; open.querySelector('summary').focus(); }
  });
  /* Low on the screen: bring the whole pop-up above the bottom bar. */
  document.addEventListener('toggle', function (e) {
    if (!e.target.open || !e.target.matches('[data-drop]')) return;
    var under = e.target.querySelector('.nfg-drop-pop').getBoundingClientRect().bottom - (innerHeight - 96);
    if (under > 0) window.scrollBy({ top: under, behavior: 'smooth' });
  }, true);
  window.addEventListener('pageshow', function (e) { if (e.persisted) close(); });
})();

/* Back to a page from the back/forward cache: close popups left open when it was
   left, so it never comes back dimmed or scroll-locked. */
window.addEventListener('pageshow', function (e) {
  if (!e.persisted || !window.bootstrap) return;
  document.querySelectorAll('.modal.show').forEach(function (m) {
    var i = bootstrap.Modal.getInstance(m); if (i) i.hide();
  });
  document.querySelectorAll('[data-bs-toggle="dropdown"][aria-expanded="true"]').forEach(function (t) {
    var i = bootstrap.Dropdown.getInstance(t); if (i) i.hide();
  });
});

/* Mobile search drawer: put the cursor in the field as soon as it opens. */
(function () {
  var drawer = document.getElementById('topSearchDrawer');
  if (!drawer) return;
  drawer.addEventListener('shown.bs.collapse', function () {
    var input = drawer.querySelector('input');
    if (input) input.focus();
  });
})();

/* Make cards fully tappable while preserving carousel controls and links */
(function(){
  const INTERACTIVE_SELECTOR = [
    'a',
    'button',
    'input',
    'textarea',
    'select',
    'label',
    '[role="button"]',
    '.carousel-control-prev',
    '.carousel-control-next',
    '.carousel-indicators',
    '.page-link'
  ].join(',');

  let startX = 0;
  let startY = 0;
  let moved = false;

  document.addEventListener('pointerdown', (e) => {
    const card = e.target.closest('.js-workout-card[data-href]');
    if (!card) return;
    startX = e.clientX || 0;
    startY = e.clientY || 0;
    moved = false;
  }, { passive: true });

  document.addEventListener('pointermove', (e) => {
    const dx = Math.abs((e.clientX || 0) - startX);
    const dy = Math.abs((e.clientY || 0) - startY);
    if (dx > 10 || dy > 10) moved = true;
  }, { passive: true });

  document.addEventListener('click', (e) => {
    const card = e.target.closest('.js-workout-card[data-href]');
    if (!card) return;
    if (moved) return;
    if (e.target.closest(INTERACTIVE_SELECTOR)) return;
    const href = card.dataset.href || '';
    if (!href) return;
    if (window.nfgProgress) window.nfgProgress.start();
    window.location.href = href;
  });
})();

/* Share a link: the phone's own sheet, or the link is copied. */
(function () {
  var note = document.querySelector('[data-share-note]'), timer;
  function say(text) {
    note.textContent = text; note.hidden = false;
    clearTimeout(timer); timer = setTimeout(function () { note.hidden = true; }, 2600);
  }
  function copy(url) {
    if (!navigator.clipboard) { say(url); return; }
    navigator.clipboard.writeText(url).then(function () { say('Link copied'); }, function () { say(url); });
  }
  document.addEventListener('click', function (e) {
    var button = e.target.closest('[data-share]');
    if (!button) return;
    var url = button.dataset.share;
    if (!navigator.share || !window.matchMedia('(pointer: coarse)').matches) { copy(url); return; }
    navigator.share({ url: url }).catch(function (err) { if (err.name !== 'AbortError') copy(url); });
  });
})();

/* The heart (favorites.py): it turns at once and the page stays where it is. When that doesn't
   work out the form goes the plain way, which says what's wrong. */
(function () {
  if (!window.fetch) return;
  var turns = new WeakMap();  /* two quick taps: only the last one's answer counts */
  document.addEventListener('submit', function (e) {
    var form = e.target.closest('[data-heart]');
    if (!form) return;
    e.preventDefault();
    var button = form.querySelector('button'), on = button.getAttribute('aria-pressed') !== 'true';
    var turn = (turns.get(form) || 0) + 1;
    turns.set(form, turn);
    function show(state) {
      button.setAttribute('aria-pressed', String(state));
      button.classList.toggle('is-new', state);
    }
    show(on);
    var body = new FormData(form);
    body.set('on', on ? '1' : '0');
    fetch(form.action, { method: 'POST', body: body, credentials: 'same-origin', keepalive: true }).then(function (r) {
      if (turns.get(form) === turn && r.status !== 204) { show(!on); form.submit(); }
    }, function () {
      if (turns.get(form) === turn) { show(!on); if (navigator.onLine) form.submit(); }
    });
  });
})();

/* Install to home screen + offline (pwa.py, templates/sw.js). */
(function () {
  var worker = document.body.dataset.sw;
  if (!worker) return;
  if ('serviceWorker' in navigator && window.isSecureContext) {
    window.addEventListener('load', function () {
      navigator.serviceWorker.register(worker, { scope: '/' }).catch(function () {});
    });
  }
  var item = document.querySelector('[data-install]');
  var tip = document.querySelector('[data-install-tip]');
  if (!item) return;
  var installed = window.matchMedia('(display-mode: standalone)').matches || window.navigator.standalone === true;
  if (installed) return;
  var prompt = null;
  var ios = /iphone|ipad|ipod/i.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  window.addEventListener('beforeinstallprompt', function (e) { e.preventDefault(); prompt = e; item.hidden = false; });
  window.addEventListener('appinstalled', function () { prompt = null; item.hidden = true; });
  if (ios && tip) item.hidden = false;
  item.addEventListener('click', function () {
    if (prompt) { prompt.prompt(); prompt.userChoice.finally(function () { prompt = null; item.hidden = true; }); return; }
    if (tip) tip.hidden = false;
  });
  if (tip) tip.querySelector('[data-install-close]').addEventListener('click', function () { tip.hidden = true; });
})();
