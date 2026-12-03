/* Qiltsim service worker (served by pwa.py at /sw.js, versioned per deploy).
   Pages: fetched ahead on touch when asked, else network first, a copy kept for offline
   use. Static files: kept, served from the phone. Never kept: account, admin and sign-in
   pages. Signing out clears kept pages. */
"use strict";
{% if not enabled %}
/* PWA_ENABLED=0: delete everything this worker kept and step aside. */
self.addEventListener("install", function () { self.skipWaiting(); });
self.addEventListener("activate", function (event) {
  event.waitUntil(
    caches.keys()
      .then(function (keys) { return Promise.all(keys.filter(function (k) { return k.indexOf("qiltsim-") === 0; }).map(function (k) { return caches.delete(k); })); })
      .then(function () { return self.registration.unregister(); })
  );
});
{% else %}
var VERSION = {{ version|tojson }};
var SHELL = "qiltsim-shell-" + VERSION;
var PAGES = "qiltsim-pages";
var FILES = "qiltsim-files";
var OFFLINE_URL = {{ offline_url|tojson }};
var SHELL_URLS = {{ shell|tojson }};
var NO_KEEP = {{ no_keep|tojson }};
var CLEAR_ON = {{ clear_on|tojson }};
var MAX_PAGES = {{ max_pages }};
var MAX_FILES = {{ max_files }};
var CDN = "https://cdn.jsdelivr.net/";

self.addEventListener("install", function (event) {
  event.waitUntil(
    caches.open(SHELL)
      .then(function (cache) { return cache.addAll(SHELL_URLS); })
      .then(function () { return self.skipWaiting(); })
  );
});

self.addEventListener("activate", function (event) {
  event.waitUntil(
    caches.keys()
      .then(function (keys) {
        return Promise.all(keys.filter(function (k) {
          return k.indexOf("qiltsim-shell-") === 0 && k !== SHELL;
        }).map(function (k) { return caches.delete(k); }));
      })
      /* Navigation preload: the phone asks the server for the page while this worker is
         still waking up, instead of after (saves the worker's start-up on every tap). */
      .then(function () {
        if (self.registration.navigationPreload) return self.registration.navigationPreload.enable().catch(function () {});
      })
      .then(function () { return self.clients.claim(); })
  );
});

function startsWithAny(path, list) {
  for (var i = 0; i < list.length; i++) {
    if (path === list[i] || path.indexOf(list[i] + "/") === 0 || path.indexOf(list[i] + "?") === 0) return true;
  }
  return false;
}

function trim(name, max) {
  return caches.open(name).then(function (cache) {
    return cache.keys().then(function (keys) {
      var extra = keys.length - max;
      if (extra <= 0) return;
      return Promise.all(keys.slice(0, extra).map(function (k) { return cache.delete(k); }));
    });
  });
}

function offlinePage() {
  return caches.match(OFFLINE_URL).then(function (r) {
    return r || new Response("You're offline.", { status: 503, headers: { "Content-Type": "text/plain; charset=utf-8" } });
  });
}

function keepable(response) {
  if (!response || response.status !== 200 || response.type !== "basic" || response.redirected) return false;
  var cc = response.headers.get("Cache-Control") || "";
  return cc.indexOf("no-store") === -1 && (response.headers.get("Content-Type") || "").indexOf("text/html") === 0;
}

/* Pages fetched ahead: the finger touched a link (or the pointer rested on it), so the
   page asked this worker to start loading it (base.html). Kept a few seconds for that
   tap only. Any POST (a set logged, a setting changed, signing out) drops them all, so a
   tap never shows a page from before a change. */
var AHEAD_MS = 10000;
var ahead = new Map();

function aheadTake(href) {
  var hit = ahead.get(href);
  ahead.delete(href);
  return hit && Date.now() - hit.at <= AHEAD_MS ? hit.response : null;
}

self.addEventListener("message", function (event) {
  var data = event.data || {};
  if (data.type !== "prefetch" || typeof data.url !== "string") return;
  var url;
  try { url = new URL(data.url); } catch (e) { return; }
  if (url.origin !== self.location.origin || startsWithAny(url.pathname, NO_KEEP)) return;
  url.hash = "";
  var hit = ahead.get(url.href);
  if (hit && Date.now() - hit.at <= AHEAD_MS) return;
  var response = fetch(url.href, { credentials: "same-origin", headers: { "Purpose": "prefetch" } })
    .catch(function () { return null; });
  ahead.set(url.href, { at: Date.now(), response: response });
  if (event.waitUntil) event.waitUntil(response);
});

/* A kept copy handed out instead of the network (weak or no signal) says so: the page
   shows a small "Saved copy" note with a Refresh button (base.html). */
function markSaved(kept) {
  return kept.clone().text().then(function (html) {
    var headers = new Headers(kept.headers);
    headers.delete("Content-Length");
    headers.delete("Content-Encoding");
    return new Response(html.replace(/<html\b/i, "<html data-saved-copy"), {
      status: kept.status, statusText: kept.statusText, headers: headers
    });
  }).catch(function () { return kept; });
}

/* Weak signal: a page opened before shows its kept copy once the network has taken this
   long; the network answer still arrives in the background and is kept for next time. */
var SLOW_MS = 4000;

/* Pages: the page fetched ahead when there is one, else the network (the preloaded answer
   when there is one); keep a copy; with a weak signal, the kept copy after SLOW_MS; with no
   signal, the kept copy or the offline page. */
function page(event, url) {
  var preload = Promise.resolve(event.preloadResponse);
  var fromNetwork = function () {
    return preload.then(function (preloaded) { return preloaded || fetch(event.request); });
  };
  var early = aheadTake(url.href);
  var answer = fromNetwork;
  if (early) {
    event.waitUntil(preload.catch(function () {}));
    answer = function () {
      return early.then(function (r) {
        return r && r.ok && !r.redirected && r.type === "basic" ? r : fromNetwork();
      });
    };
  }
  var keeping = null;
  var network = answer().then(function (response) {
    if (keepable(response) && !startsWithAny(url.pathname, NO_KEEP)) {
      var copy = response.clone();
      keeping = caches.open(PAGES)
        .then(function (cache) { return cache.put(event.request, copy); })
        .then(function () { return trim(PAGES, MAX_PAGES); });
    }
    return response;
  });
  /* Keep the worker alive until the network answer is in and kept, even when the kept
     copy was shown first. */
  event.waitUntil(network.then(function () { return keeping; }, function () {}));
  var saved = function () { return caches.match(event.request, { cacheName: PAGES }); };
  return new Promise(function (resolve) {
    var done = false;
    var finish = function (response) { if (!done) { done = true; clearTimeout(slow); resolve(response); } };
    var slow = setTimeout(function () {
      saved().then(function (kept) { if (kept) finish(markSaved(kept)); }).catch(function () {});
    }, SLOW_MS);
    network.then(finish, function () {
      saved().then(function (kept) { finish(kept ? markSaved(kept) : offlinePage()); }, function () { finish(offlinePage()); });
    });
  });
}

/* Static files and Bootstrap: from the phone when kept, else fetch and keep. Versioned
   links (?v=) change on every deploy, so a kept file is never stale for long. */
function file(event) {
  return caches.match(event.request).then(function (kept) {
    if (kept) return kept;
    return fetch(event.request).then(function (response) {
      if (response && response.status === 200 && (response.type === "basic" || response.type === "cors")) {
        var copy = response.clone();
        event.waitUntil(
          caches.open(FILES)
            .then(function (cache) { return cache.put(event.request, copy); })
            .then(function () { return trim(FILES, MAX_FILES); })
        );
      }
      return response;
    });
  });
}

self.addEventListener("fetch", function (event) {
  var req = event.request;
  var url = new URL(req.url);
  var sameOrigin = url.origin === self.location.origin;

  if (req.method !== "GET") ahead.clear();  /* something changed: nothing fetched ahead is current */

  if (req.mode === "navigate" && req.method === "POST") {
    if (sameOrigin && startsWithAny(url.pathname, CLEAR_ON)) {
      event.waitUntil(caches.delete(PAGES));
    }
    /* A form sent with no signal: the offline page instead of the browser's error. */
    event.respondWith(fetch(req).catch(offlinePage));
    return;
  }
  if (req.method !== "GET") return;

  if (req.mode === "navigate" && sameOrigin) {
    event.respondWith(page(event, url));
    return;
  }
  if ((sameOrigin && url.pathname.indexOf("/static/") === 0) || req.url.indexOf(CDN) === 0) {
    event.respondWith(file(event));
  }
  /* Everything else (live counts, JSON) goes to the network as usual. */
});
{% endif %}
