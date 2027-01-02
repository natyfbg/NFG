/* How good a new password is, while it's typed: a bar and a line under the box. The rules
   are the server's (passwords.py) without its list of common ones; the app has the same in
   mobile/src/lib/password.ts. Tested with tests/password_cases.json. */
(function (root) {
  var MIN = 8;
  var ROWS = ['abcdefghijklmnopqrstuvwxyz', '01234567890123456789', 'qwertyuiopasdfghjklzxcvbnm'];
  ROWS = ROWS.concat(ROWS.map(function (row) { return row.split('').reverse().join(''); }));
  var HINT = 'At least 8 characters. Three random words work well.';

  function rate(typed, username, email) {
    var password = (typed || '').trim();
    var low = password.toLowerCase();
    var length = Array.from(password).length;
    if (length < MIN) return { level: 0, text: length ? 'Too short: ' + (MIN - length) + ' more' : HINT };
    if (new Set(low).size < 4) return { level: 1, text: 'Easy to guess: the same few characters' };
    if (ROWS.some(function (row) { return row.includes(low); })) return { level: 1, text: 'Easy to guess: keys in a row' };
    var named = [username || '', (email || '').split('@')[0], 'qiltsim'].some(function (name) {
      name = name.trim().toLowerCase();
      return name.length >= 4 && low.includes(name) && length - Array.from(name).length < 5;
    });
    if (named) return { level: 1, text: 'Easy to guess: it’s your name or email' };
    var kinds = [/\p{Ll}/u, /\p{Lu}/u, /\d/, /[^\p{L}\d]/u].filter(function (k) { return k.test(password); }).length;
    if (length >= 15 || (length >= 12 && kinds >= 3)) return { level: 3, text: 'Strong' };
    return { level: 2, text: 'Okay. Longer is stronger.' };
  }

  if (typeof module === 'object') { module.exports = rate; return; }

  document.querySelectorAll('[data-pass-rate]').forEach(function (line) {
    var input = document.getElementById(line.getAttribute('data-pass-rate'));
    if (!input) return;
    var form = input.form;
    function show() {
      var value = function (name) { return form && form.elements[name] ? form.elements[name].value : ''; };
      var got = rate(input.value, value('username'), value('email'));
      line.setAttribute('data-level', input.value.trim() ? got.level : '');
      line.querySelector('span').textContent = got.text;
    }
    form.addEventListener('input', show);
    show();
  });
})(this);
