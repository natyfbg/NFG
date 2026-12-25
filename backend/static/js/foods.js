/* Looking up a food (Macros and /macros/find): everyday foods while you type, and what the
   amount picked comes to. Without it the search button does the same, one page further. */
(function () {
  var search = document.querySelector('.nfg-food-search');
  var typed = document.querySelector('[data-typed]');
  var rest = document.querySelector('[data-found]');
  if (!search || !typed) return;
  var box = search.elements.q, first = box.value.trim(), latest = '', timer;

  function show(html) {
    typed.innerHTML = html;
    typed.hidden = !typed.querySelector('.nfg-food');
    if (rest) rest.hidden = !typed.hidden;
    typed.querySelectorAll('.nfg-food-add').forEach(count);
  }

  box.addEventListener('input', function () {
    var q = latest = box.value.trim();
    clearTimeout(timer);
    /* Too short, a barcode, or back to what the page shows already. */
    if (q.length < 2 || q === first || /^[\d\s-]+$/.test(q)) return show('');
    timer = setTimeout(function () {
      fetch(search.action + '?typing=1&q=' + encodeURIComponent(q), { credentials: 'same-origin' })
        .then(function (r) { return r.ok && !r.redirected ? r.text() : ''; })
        .then(function (html) { if (q === latest) show(html); })
        .catch(function () { /* no signal: the search button says so */ });
    }, 120);
  });

  /* The numbers for the amount picked. The server works out what's saved. */
  function count(form) {
    var per = form.elements.per.value.split('|').map(Number);
    var amount = parseFloat(form.elements.count.value) * parseFloat(form.elements.size.value) / 100;
    var live = form.querySelector('[data-live]');
    live.hidden = !(amount > 0);
    if (live.hidden) return;
    live.innerHTML = '<b>' + Math.round(per[0] * amount).toLocaleString('en-US') + ' kcal</b> · ' +
      Math.round(per[1] * amount) + ' g protein · ' + Math.round(per[2] * amount) + ' g carbs · ' +
      Math.round(per[3] * amount) + ' g fat';
  }
  function changed(event) {
    var form = event.target.closest && event.target.closest('.nfg-food-add');
    if (!form) return;
    if (event.type === 'change' && event.target === form.elements.size) {
      form.elements.count.value = event.target.selectedOptions[0].dataset.start || 1;
    }
    count(form);
  }
  document.addEventListener('input', changed);
  document.addEventListener('change', changed);
  document.querySelectorAll('.nfg-food-add').forEach(count);
})();
