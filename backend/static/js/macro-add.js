/* Tap Protein, Carbs or Fat under today's rings: a small form opens with that box ready to
   type in, and what's added shows on the rings without leaving the page. Without this the
   form posts like any other. */
(function () {
  "use strict";
  var sheet = document.getElementById("macroAdd");
  var form = sheet && sheet.querySelector("[data-macro-add]");
  var done = document.querySelector("[data-macro-done]");
  if (!form || !done || !window.fetch) return;
  var KEYS = ["protein", "carbs", "fat"], PER = { protein: 4, carbs: 4, fat: 9 };
  var problem = form.querySelector("[data-macro-error]");
  var button = form.querySelector("button[type=submit]");
  var title = form.querySelector("[data-macro-title]");
  var hide, undo;

  function box(key) { return form.querySelector('input[name="' + key + '"]'); }
  function grams(key) { return parseFloat(box(key).value.replace(",", ".")) || 0; }
  function fmt(n) { return Math.round(n).toLocaleString("en-US"); }
  function say(text) { problem.textContent = text || ""; problem.hidden = !text; }
  function ready() { box(sheet.dataset.pick || "protein").focus(); }
  function sum() {
    var kcal = KEYS.reduce(function (all, k) { return all + grams(k) * PER[k]; }, 0);
    title.textContent = kcal ? "Add · " + fmt(kcal) + " kcal" : "Add";
  }

  function rings(totals) {
    document.querySelectorAll(".nfg-ring").forEach(function (r) {
      var key = r.dataset.key, value = totals[key], target = parseFloat(r.dataset.target);
      if (value === undefined) return;
      var fill = r.querySelector(".nfg-ring-fill"), circ = parseFloat(fill.dataset.circ);
      r.dataset.value = value;
      r.classList.toggle("is-over", value > target);
      fill.setAttribute("stroke-dasharray", (circ * Math.min(value / (target || 1), 1)).toFixed(2) + " " + circ);
      r.querySelector(".nfg-ring-center b").textContent = fmt(value);
      if (key !== "kcal") return;
      var left = Math.round(target - value);
      r.querySelector(".nfg-ring-label").textContent = fmt(Math.abs(left)) + (left >= 0 ? " kcal left" : " kcal over");
    });
  }
  /* The tracker's list and chart, if this is the tracker. */
  function rest() {
    if (!document.getElementById("log")) return;
    fetch(location.href, { credentials: "same-origin" })
      .then(function (r) { return r.ok ? r.text() : Promise.reject(); })
      .then(function (html) {
        var fresh = new DOMParser().parseFromString(html, "text/html");
        ["log", "progress"].forEach(function (id) {
          var now = document.getElementById(id), next = fresh.getElementById(id);
          if (now && next) now.innerHTML = next.innerHTML;
        });
      })
      .catch(function () {});
  }
  function send(url, body) {
    return fetch(url, { method: "POST", body: body, headers: { Accept: "application/json" }, credentials: "same-origin" })
      .then(function (r) { return r.json().then(function (got) { return r.ok ? got : Promise.reject(new Error(got.error)); }); });
  }

  /* Bootstrap opens it inside the tap itself, so an iPhone opens the keyboard too. */
  sheet.addEventListener("show.bs.modal", function (e) {
    var from = e.relatedTarget && e.relatedTarget.closest("[data-macro-pick]");
    form.reset(); say(""); sum();
    sheet.dataset.pick = from ? from.dataset.macroPick : "protein";
    KEYS.forEach(function (k) {
      var r = document.querySelector('.nfg-ring[data-key="' + k + '"]');
      if (r) form.querySelector('[data-macro-so-far="' + k + '"]').textContent = fmt(r.dataset.value) + " of " + fmt(r.dataset.target);
    });
  });
  sheet.addEventListener("shown.bs.modal", ready);
  form.addEventListener("input", function () { say(""); sum(); });

  form.addEventListener("submit", function (e) {
    e.preventDefault();
    if (button.disabled) return;
    if (!KEYS.some(grams)) { say("Type how many grams you had."); ready(); return; }
    var d = new Date();
    form.querySelector('[name="date"]').value = d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0");
    KEYS.forEach(function (k) { box(k).value = box(k).value.replace(",", ".").trim(); });
    var words = KEYS.filter(grams).map(function (k) { return fmt(grams(k)) + " g " + k; }).join(", ");
    button.disabled = true;
    send(form.action, new FormData(form)).then(function (got) {
      bootstrap.Modal.getInstance(sheet).hide();
      rings(got.totals); rest();
      undo = got.undo;
      done.querySelector("span").textContent = "Added " + words;
      done.hidden = false;
      clearTimeout(hide); hide = setTimeout(function () { done.hidden = true; }, 8000);
    }).catch(function (err) {
      say(err.name !== "Error" || !err.message ? "That didn't go through. Check your connection and try again." : err.message);
      ready();
    }).then(function () { button.disabled = false; });
  });

  done.querySelector("button").addEventListener("click", function () {
    done.hidden = true;
    var body = new FormData();
    body.append("csrf_token", form.querySelector('[name="csrf_token"]').value);
    body.append("date", form.querySelector('[name="date"]').value);
    send(undo, body).then(function (got) { rings(got.totals); rest(); }).catch(function () { location.reload(); });
  });
})();
