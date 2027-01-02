"""What the app gets ready in the database when it starts: indexes and first-time data.

None of it is needed to answer a visitor (the indexes have existed since the first start), so
none of it may stop or slow down a start: on 2027-01-01 one unguarded index meant that a start
while the database couldn't be reached ended the whole server, and waiting for each of them in
turn took a quarter of a minute. Now a start without the database skips them all, and they run
once it is back (`catch_up`, called by the health check)."""

import logging
import threading
from typing import Callable, List, Tuple

log = logging.getLogger(__name__)

database_up = True  # app.py says so after the first hello
_waiting: List[Tuple[str, Callable[[], None]]] = []
_lock = threading.Lock()


def run(name: str, prepare: Callable[[], None]) -> None:
    """Does it now, or once the database answers. Never raises."""
    if not database_up:
        _waiting.append((name, prepare))
        return
    try:
        prepare()
    except Exception as e:  # e.g. an index that differs from the one that's there
        log.warning("%s not ready: %s", name, type(e).__name__)


def catch_up() -> int:
    """The database answers: does what a start without it left. Returns how many."""
    global database_up
    if database_up:
        return 0
    with _lock:
        left, _waiting[:] = list(_waiting), []
        database_up = True
    for name, prepare in left:
        run(name, prepare)
    return len(left)
