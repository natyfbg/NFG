/* Hold and drag: in a list with [data-sort], hold a row's [data-hold] button for a moment and
   the row comes along; the others make room. Let go and the list gets a "sorted" event. A short
   tap is still the button's own, and a finger that moves first still scrolls the page. */
(function () {
  var HOLD = 300, SLOP = 9, EDGE = 110, calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
  var timer, press, held;

  function begin(e) {
    var button = e.target.closest('[data-hold]'), list = button && button.closest('[data-sort]');
    if (!list || held || e.button || list.children.length < 2) return;
    press = { id: e.pointerId, x: e.clientX, y: e.clientY, list: list, row: button.closest('[data-sort] > *') };
    clearTimeout(timer);
    timer = setTimeout(lift, HOLD);
  }
  function drop() { clearTimeout(timer); press = null; }

  function lift() {
    var p = press;
    p.list.querySelectorAll('details[open]').forEach(function (d) { d.open = false; });
    var rows = [].slice.call(p.list.children), top = scrollY;
    held = {
      id: p.id, list: p.list, row: p.row, rows: rows, from: rows.indexOf(p.row), at: rows.indexOf(p.row),
      boxes: rows.map(function (r) { var b = r.getBoundingClientRect(); return { top: b.top + top, height: b.height }; }),
      start: p.y + top, y: p.y
    };
    held.gap = held.boxes[1].top - held.boxes[0].top - held.boxes[0].height;
    p.list.classList.add('is-sorting');
    p.row.classList.add('is-held');
    if (navigator.vibrate) navigator.vibrate(12);
    place();
    requestAnimationFrame(edge);
  }

  /* Where the held row is now, and the ones it passed one place over. */
  function place() {
    var h = held, mine = h.boxes[h.from], last = h.boxes[h.boxes.length - 1];
    var by = h.y + scrollY - h.start;
    by = Math.max(h.boxes[0].top - mine.top - 12, Math.min(last.top + last.height - mine.top - mine.height + 12, by));
    h.row.style.transform = 'translateY(' + by + 'px) scale(1.02)';
    var middle = mine.top + by + mine.height / 2, at = 0;
    h.boxes.forEach(function (b, i) { if (i !== h.from && middle > b.top + b.height / 2) at++; });
    h.at = at;
    h.rows.forEach(function (r, i) {
      if (i === h.from) return;
      var over = i > h.from && i <= at ? -1 : i < h.from && i >= at ? 1 : 0;
      r.style.transform = over ? 'translateY(' + over * (mine.height + h.gap) + 'px)' : '';
    });
    number(h, at);
  }

  /* Rows with a number ([data-n]) show the place they'd have. */
  function number(h, at) {
    if (h.shown === at) return;
    h.shown = at;
    var rows = h.rows.filter(function (r) { return r !== h.row; }), base;
    rows.splice(at, 0, h.row);
    var spots = h.rows.map(function (r) { return r.querySelector('[data-n]'); });
    if (!spots[0]) return;
    if (!h.base) h.base = +spots[0].textContent;
    base = h.base;
    rows.forEach(function (r, i) { r.querySelector('[data-n]').textContent = base + i; });
  }

  /* Near the top or the bottom of the screen the page comes along. */
  function edge() {
    if (!held) return;
    var over = held.y < EDGE ? held.y - EDGE : Math.max(0, held.y - (innerHeight - EDGE));
    if (over) { scrollBy(0, over / 7); place(); }
    requestAnimationFrame(edge);
  }

  function end(keep) {
    var h = held;
    held = null;
    if (!h) return;
    var to = keep ? h.at : h.from, mine = h.boxes[h.from], target = h.boxes[to];
    var by = to > h.from ? target.top + target.height - mine.top - mine.height : target.top - mine.top;
    h.row.classList.add('is-landing');
    h.row.style.transform = 'translateY(' + by + 'px)';
    number(h, to);
    if (!keep) h.rows.forEach(function (r) { if (r !== h.row) r.style.transform = ''; });
    setTimeout(function () {
      h.list.classList.remove('is-sorting');
      h.row.classList.remove('is-held', 'is-landing');
      h.rows.forEach(function (r) { r.style.transform = ''; });
      if (to === h.from) return;
      var others = h.rows.filter(function (r) { return r !== h.row; });
      h.list.insertBefore(h.row, others[to] || null);
      say(h.row.dataset.name + ' is now ' + (to + 1) + ' of ' + h.rows.length);
      h.list.dispatchEvent(new CustomEvent('sorted', { bubbles: true }));
    }, calm ? 0 : 170);
  }

  function say(text) {
    var box = document.querySelector('[data-sort-said]');
    if (!box) {
      box = document.createElement('p');
      box.className = 'visually-hidden'; box.setAttribute('role', 'status'); box.setAttribute('data-sort-said', '');
      document.body.appendChild(box);
    }
    box.textContent = text;
  }

  document.addEventListener('pointerdown', begin);
  document.addEventListener('pointermove', function (e) {
    if (held) { if (e.pointerId === held.id) { held.y = e.clientY; place(); } return; }
    if (press && Math.hypot(e.clientX - press.x, e.clientY - press.y) > SLOP) drop();
  });
  document.addEventListener('pointerup', function () { drop(); end(true); });
  document.addEventListener('pointercancel', function () { drop(); end(false); });
  document.addEventListener('keydown', function (e) { if (held && e.key === 'Escape') end(false); });
  /* While a row is held the page stays put (Safari only listens to this when it's here from
     the start), no menu comes up, and letting go is no tap. */
  document.addEventListener('touchmove', function (e) { if (held) e.preventDefault(); }, { passive: false });
  document.addEventListener('dragstart', function (e) { if (press || held) e.preventDefault(); });
  document.addEventListener('contextmenu', function (e) { if (press || held) e.preventDefault(); });
  document.addEventListener('click', function (e) {
    if (!held && !document.querySelector('.is-landing')) return;
    e.preventDefault(); e.stopPropagation();
  }, true);
})();
