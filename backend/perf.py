"""Where a page's time goes: database calls vs everything else.

- `DB_TIMER` is a pymongo command listener, registered (install()) before app.py makes its
  Mongo client, so every database call made while answering a request is counted and
  timed on Flask's `g`. Calls outside a request (background threads, start-up) are ignored.
- Every response gets `Server-Timing: db;dur=…;desc="N queries", app;dur=…`, which Chrome
  DevTools shows under Network → Timing, and app.py's request log line gains db=…ms/Nq.
- Requests slower than SLOW_MS are logged as a warning with the same numbers.
- Admin → Speed (/admin/speed) groups the last RING_SIZE requests this worker answered by
  route: how many, median and slowest time, median database time and queries. Each
  Gunicorn worker keeps its own sample in memory: no database writes, nothing per person.
"""

from __future__ import annotations

import statistics
import threading
import time
from collections import deque
from time import perf_counter
from typing import Dict, List, Optional

from flask import g, has_request_context, render_template, request
from pymongo import monitoring

RING_SIZE = 600
SLOW_MS = 800
SKIP_PREFIXES = ("/static/", "/healthz", "/sw.js", "/manifest.webmanifest", "/favicon")


class DbTimer(monitoring.CommandListener):
    """Adds each database call's duration to the current request (sync pymongo calls
    publish events on the thread that made the call)."""

    def _add(self, event) -> None:
        if not has_request_context():
            return
        g._db_ms = getattr(g, "_db_ms", 0.0) + event.duration_micros / 1000.0
        g._db_n = getattr(g, "_db_n", 0) + 1

    def started(self, event) -> None:  # durations arrive with the end events
        return None

    def succeeded(self, event) -> None:
        self._add(event)

    def failed(self, event) -> None:
        self._add(event)


DB_TIMER = DbTimer()
_ring: deque = deque(maxlen=RING_SIZE)
_lock = threading.Lock()


def install() -> None:
    """Call before any MongoClient is created (listeners attach to new clients)."""
    monitoring.register(DB_TIMER)


def db_stats() -> tuple:
    """(database ms, database calls) so far in this request."""
    return getattr(g, "_db_ms", 0.0), getattr(g, "_db_n", 0)


def record(rule: str, method: str, status: int, total_ms: float, db_ms: float, db_n: int) -> None:
    with _lock:
        _ring.append((time.time(), method, rule, status, total_ms, db_ms, db_n))


def summary(rows: Optional[List[tuple]] = None) -> dict:
    """Per-route numbers from the ring buffer, slowest median first."""
    if rows is None:
        with _lock:
            rows = list(_ring)
    groups: Dict[str, list] = {}
    for _, method, rule, status, total, db_ms, db_n in rows:
        groups.setdefault(f"{method} {rule}", []).append((total, db_ms, db_n, status))
    routes = []
    for key, items in groups.items():
        totals = sorted(i[0] for i in items)
        routes.append(
            {
                "route": key,
                "count": len(items),
                "median": statistics.median(totals),
                "slowest": totals[-1],
                "db_median": statistics.median(i[1] for i in items),
                "queries": statistics.median(i[2] for i in items),
                "errors": sum(1 for i in items if i[3] >= 500),
            }
        )
    routes.sort(key=lambda r: r["median"], reverse=True)
    all_totals = [r[4] for r in rows]
    all_db = [r[5] for r in rows]
    return {
        "routes": routes,
        "count": len(rows),
        "minutes": int((time.time() - rows[0][0]) // 60) if rows else None,
        "median": statistics.median(all_totals) if rows else None,
        "db_median": statistics.median(all_db) if rows else None,
        "db_share": (sum(all_db) / sum(all_totals)) if rows and sum(all_totals) else None,
    }


def register(app) -> None:
    @app.before_request
    def _perf_start():
        g._perf_t0 = perf_counter()

    @app.after_request
    def _perf_finish(resp):
        try:
            total = (perf_counter() - getattr(g, "_perf_t0", perf_counter())) * 1000.0
            db_ms, db_n = db_stats()
            resp.headers["Server-Timing"] = (
                f'db;dur={db_ms:.1f};desc="{db_n} quer{"y" if db_n == 1 else "ies"}", '
                f"app;dur={max(0.0, total - db_ms):.1f}"
            )
            path = request.path
            if not path.startswith(SKIP_PREFIXES):
                rule = request.url_rule.rule if request.url_rule else "(no route)"
                record(rule, request.method, resp.status_code, total, db_ms, db_n)
                if total >= SLOW_MS:
                    app.logger.warning(
                        "SLOW %s %s %d %.0fms db=%.0fms/%dq",
                        request.method,
                        rule,
                        resp.status_code,
                        total,
                        db_ms,
                        db_n,
                    )
        except Exception:  # timing must never break a page
            pass
        return resp

    def speed():
        return render_template("admin_speed.html", s=summary(), slow_ms=SLOW_MS, ring=RING_SIZE)

    app.add_url_rule("/admin/speed", "admin_speed", speed)
