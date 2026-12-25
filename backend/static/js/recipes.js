/* The Recipes page: search, filters and sort at once, without loading the page again.
   Every card is on the page; this hides and orders them, and keeps the address in step, so
   going back or sharing the link gives the same list. The rules are in recipes_content.py
   (`pick`, `matches`), and the app has them too (mobile/src/lib/recipes.ts): change all. */
(function () {
  var root = document.querySelector('[data-recipes]');
  if (!root) return;
  var how = JSON.parse(root.dataset.recipes);
  var state = JSON.parse(root.dataset.state);
  var list = root.querySelector('[data-list]');
  if (!list) return;
  var search = root.querySelector('input[name=q]');
  var select = root.querySelector('select[name=sort]');
  var cards = Array.prototype.map.call(list.children, function (el) {
    var r = JSON.parse(el.dataset.recipe);
    r.el = el;
    r.find = el.dataset.find;
    r.saved = 'saved' in el.dataset;
    return r;
  });
  // By meal, then the most protein: the order it has with nothing asked.
  var meals = Array.prototype.map.call(root.querySelectorAll('[data-set=meal]'), function (a) {
    return a.dataset.value;
  });
  cards.sort(function (a, b) {
    return meals.indexOf(a.meal) - meals.indexOf(b.meal) || b.n.protein - a.n.protein ||
      (a.el.pathname < b.el.pathname ? -1 : 1);
  });

  function forms(word) {
    return [word].concat(['s', 'es'].filter(function (end) {
      return word.slice(-end.length) === end && word.length - end.length >= 2;
    }).map(function (end) { return word.slice(0, -end.length); }));
  }

  function matches(r) {
    if (state.meal && r.meal !== state.meal) return false;
    if (state.tag && r.tags.indexOf(state.tag) < 0) return false;
    if (state.goal && r.goals.indexOf(state.goal) < 0) return false;
    if (state.saved && !r.saved) return false;
    if (state.sort === how.fits && r.n.kcal > how.left) return false;
    return state.q.toLowerCase().split(/\s+/).filter(Boolean).every(function (word) {
      return forms(word).some(function (f) { return r.find.indexOf(f) >= 0; });
    });
  }

  function show() {
    var sort = how.sorts[state.sort === how.fits ? 'protein' : state.sort];
    var by = sort ? sort.by : 'protein';
    var found = cards.filter(matches);
    if (sort) {
      found.sort(function (a, b) { return (a.n[by] - b.n[by]) * (sort.down ? -1 : 1); });
    }
    cards.forEach(function (r) { r.el.hidden = found.indexOf(r) < 0; });
    found.forEach(function (r) {
      r.el.querySelector('[data-lead]').textContent = r.n[by];
      r.el.querySelector('[data-unit]').textContent = how.units[by];
      r.el.querySelector('[data-corner]').textContent =
        by === 'kcal' ? r.n.protein + ' ' + how.units.protein : r.n.kcal + ' kcal';
      list.appendChild(r.el);
    });
    root.querySelector('[data-count]').textContent =
      found.length + (found.length === 1 ? ' recipe' : ' recipes');
    root.querySelector('[data-none]').hidden = found.length > 0;
    root.querySelector('.nfg-rcount [data-clear]').hidden =
      !Object.keys(state).some(function (k) { return state[k]; });
    select.value = state.sort;
    select.parentNode.classList.toggle('is-on', !!state.sort);
    if (search !== document.activeElement) search.value = state.q;
    root.querySelectorAll('[data-set]').forEach(function (a) {
      var on = state[a.dataset.set] === a.dataset.value;
      a.classList.toggle('is-on', on);
      if (on) a.setAttribute('aria-current', 'true');
      else a.removeAttribute('aria-current');
    });
    var query = Object.keys(state).filter(function (k) { return state[k]; })
      .map(function (k) { return k + '=' + encodeURIComponent(state[k]); }).join('&');
    history.replaceState(history.state, '', location.pathname + (query ? '?' + query : ''));
  }

  root.addEventListener('click', function (e) {
    var a = e.target.closest('[data-set], [data-clear]');
    if (!a || e.metaKey || e.ctrlKey || e.shiftKey || e.button) return;
    e.preventDefault();
    if (a.dataset.set) {
      state[a.dataset.set] = state[a.dataset.set] === a.dataset.value ? '' : a.dataset.value;
    } else {
      Object.keys(state).forEach(function (k) { state[k] = ''; });
      search.value = '';
    }
    show();
  });
  search.addEventListener('input', function () { state.q = search.value.trim(); show(); });
  select.addEventListener('change', function () { state.sort = select.value; show(); });
  root.querySelector('form').addEventListener('submit', function (e) {
    e.preventDefault();
    search.blur();
  });
})();
