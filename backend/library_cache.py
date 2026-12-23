"""The exercise library, kept in memory by each worker.

Nearly every page needs all of it, and it is about 0.6 MB: downloading it again every
minute (and on every admin page) used up the database plan's weekly data allowance, the
database slowed to a crawl and the site went down (2026-12-22). So now:

- The library is downloaded once, then only when it has changed. A check asks the database
  for a `stamp` (how many exercises, and when the last one was added, edited or synced):
  one tiny reply instead of the whole library.
- Visitors never wait for a check: they get the copy in memory while one background thread
  looks. Admins check first (once per request), so they always see their own edits.
- If the database can't answer, the copy in memory keeps the site up.
- RELOAD_EVERY downloads it anyway now and then, for a change that leaves no trace in the
  stamp (someone editing the database by hand).
"""

from __future__ import annotations

import threading
from time import monotonic
from typing import Callable, List, Optional, Tuple

RELOAD_EVERY = 6 * 3600  # seconds


def stamp(collection) -> Tuple:
    """Changes whenever an exercise is added, edited, synced or deleted."""
    fields = ("created_at", "updated_at", "content_synced_at")
    group = {"_id": None, "n": {"$sum": 1}}
    group.update({f: {"$max": f"${f}"} for f in fields})
    row = next(iter(collection.aggregate([{"$group": group}])), None) or {}
    return (row.get("n", 0),) + tuple(row.get(f) for f in fields)


class LibraryCache:
    """`load()` returns every exercise, drafts included; `read_stamp()` returns the stamp."""

    def __init__(self, load: Callable[[], List[dict]], read_stamp: Callable[[], Tuple], log=None):
        self._load, self._read_stamp, self._log = load, read_stamp, log
        self._lock = threading.Lock()  # one download at a time; the others wait for it
        self._checking = threading.Lock()  # one background check at a time
        self.clear()

    def clear(self) -> None:
        """Forget everything: the next reader downloads it."""
        self._docs: Optional[List[dict]] = None
        self._public: List[dict] = []
        self._stamp: Optional[Tuple] = None
        self._checked = self._loaded = 0.0
        self._must_check = False

    def expire(self) -> None:
        """Something may have changed: the next reader checks before answering."""
        self._must_check = True

    def _download(self, mark: Optional[Tuple] = None) -> None:
        # The stamp is read first: a change made during the download is caught next time.
        mark = self._read_stamp() if mark is None else mark
        docs = self._load()
        self._public = [d for d in docs if d.get("publish_status") != "draft"]
        self._docs, self._stamp = docs, mark
        self._loaded = monotonic()

    def _check(self) -> None:
        """Download again if the stamp moved. The copy in memory stays if this fails."""
        with self._lock:
            self._must_check = False
            self._checked = monotonic()  # also after a failure: don't ask on every request
            try:
                mark = self._read_stamp()
                if mark != self._stamp or monotonic() - self._loaded > RELOAD_EVERY:
                    self._download(mark)
            except Exception as e:
                if self._log:
                    self._log("Library check failed, keeping the copy in memory: %s", e)

    def _check_in_background(self) -> None:
        if not self._checking.acquire(blocking=False):
            return

        def run():
            try:
                self._check()
            finally:
                self._checking.release()

        threading.Thread(target=run, name="library-check", daemon=True).start()

    def get(self, drafts: bool, check_every: float, check_now: bool = False) -> List[dict]:
        """The library (shared: copy a doc before changing it). Raises only when there's no
        copy yet and the database can't be reached."""
        if self._docs is None:
            with self._lock:
                if self._docs is None:
                    self._download()
                    self._checked, self._must_check = monotonic(), False
        elif check_now or self._must_check:
            self._check()
        elif monotonic() - self._checked > check_every:
            self._check_in_background()
        return self._docs if drafts else self._public
