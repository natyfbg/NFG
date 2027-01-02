"""What a password has to be: long enough, and not one of those people try first.

No "one capital, one number, one symbol": that gives Password1! and nothing better, and the
US standard (NIST SP 800-63B, revision 4) forbids asking for it. Length counts, and a list of
the passwords most people use. The same rules answer while someone types, without the list:
static/js/password.js on the site, mobile/src/lib/password.ts in the app. All three are
tested with tests/password_cases.json.

common_passwords.txt.gz: the 20,000 most used ones, from Django (BSD license), collected by
Royce Williams from leaked passwords.
"""

from __future__ import annotations

import gzip
import re
from functools import lru_cache
from pathlib import Path
from typing import FrozenSet, Iterable

MIN_LENGTH = 8
MAX_LENGTH = 200
STRONG_LENGTH = 15

_LIST = Path(__file__).resolve().parent / "common_passwords.txt.gz"
# Keys next to each other, and the alphabet; also backwards.
_ROWS = (
    "abcdefghijklmnopqrstuvwxyz",
    "01234567890123456789",
    "qwertyuiopasdfghjklzxcvbnm",
)
_ROWS += tuple(row[::-1] for row in _ROWS)
# "soccer2027!", "1football": a word from the list with a number or a sign on one end.
_WORD_AND_TAIL = re.compile(r"^[\W\d_]{0,5}([a-z]{4,})[\W\d_]{0,5}$")

TRY_THIS = "Three random words work well."


@lru_cache(maxsize=1)
def _common() -> FrozenSet[str]:
    with gzip.open(_LIST, "rt", encoding="utf-8") as f:
        return frozenset(f.read().split("\n"))


def _names(username: str, email: str) -> Iterable[str]:
    for name in (username, (email or "").split("@")[0], "qiltsim"):
        name = (name or "").strip().lower()
        if len(name) >= 4:
            yield name


def problem(password: str, username: str = "", email: str = "") -> str:
    """What's wrong with a new password, in a sentence for the person, or ""."""
    password = (password or "").strip()
    if len(password) < MIN_LENGTH:
        return f"Use at least {MIN_LENGTH} characters for your password."
    if len(password) > MAX_LENGTH:
        return f"Use at most {MAX_LENGTH} characters for your password."
    low = password.lower()
    if len(set(low)) < 4:
        return f"That password repeats the same few characters. {TRY_THIS}"
    if any(low in row for row in _ROWS):
        return f"That password is keys in a row. {TRY_THIS}"
    for name in _names(username, email):
        if name in low and len(low) - len(name) < 5:
            return f"Leave your name and email out of your password. {TRY_THIS}"
    word = _WORD_AND_TAIL.match(low)
    if low in _common() or (word and word[1] in _common()):
        return f"That password is one of the first that people try. {TRY_THIS}"
    return ""
