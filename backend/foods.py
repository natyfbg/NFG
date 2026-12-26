"""Looking a food up, so its numbers don't have to be typed.

By name: first our own short list of what people log every day (`food_basics.py`, USDA's
numbers), then USDA FoodData Central (public domain): plain foods, and brands sold in the US.
By barcode: Open Food Facts (made by volunteers, Open Database License: say where it comes
from, and keep it apart from other data), then USDA's brands.

They get the words or the barcode, never who asked. Both allow a limited number of
questions for the whole site, so every answer is kept for a month (`food_lookups`, one
document a question) and nothing is looked up while someone is still typing.

A food, as the pages and the app get it:
    {id, name, brand, source ("usda" | "off"), unit ("g" | "ml"),
     per: {kcal, protein, carbs, fat}   in 100 g or 100 ml,
     portions: [{label, amount}]        the first one is the likeliest}
"""

import datetime as dt
import gzip
import json
import logging
import re
import string
import threading
import time
import urllib.error
import urllib.request
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from typing import Callable, Deque, Dict, List, Optional, Tuple

from food_basics import BASICS

log = logging.getLogger("nfg.foods")

USDA = "https://api.nal.usda.gov/fdc/v1/foods/search"
OFF = "https://world.openfoodfacts.org/api/v3/product/{code}.json?fields={fields}"
OFF_FIELDS = (
    "code,product_name,product_name_en,brands,serving_size,serving_quantity,"
    "serving_quantity_unit,product_quantity_unit,nutriments"
)
PLAIN = ["Survey (FNDDS)", "Foundation", "SR Legacy"]
BRANDS = ["Branded"]
ASK = 25  # answers to choose from...
SHOWN = 12  # ...and how many are shown of each kind,
OURS = 6  # at most this many of them from our own list
SECONDS = 6
MOST_BYTES = 4_000_000
KEEP = dt.timedelta(days=30)
KEEP_NOTHING = dt.timedelta(days=2)  # nothing found: it may be there soon
MACROS = {"kcal": 1008, "protein": 1003, "carbs": 1005, "fat": 1004}  # USDA's numbers
OTHER_KCAL = (2048, 2047)  # how its newest entries give energy
PER_PERSON = (30, 300)  # questions we have no answer to yet, per seconds
OFF_PER_MINUTE = 5  # they allow 15 a minute from one address, and we run three workers

NO_KEY = "Food search isn't switched on yet. Scan a barcode or type the numbers in."
BUSY = "The food search is busy. Try again in a minute, or type the numbers in."
NOT_WHOLE = "That isn't a whole barcode. Check the digits under it."
UNKNOWN = "That one isn't in the food lists yet. Type in what's on the label."


class LookupFailed(Exception):
    """`code` for the app, the message for people, `name` when only the numbers are missing."""

    def __init__(self, code: str, message: str, name: str = ""):
        super().__init__(message)
        self.code, self.message, self.name = code, message, name


# --------------------------------------------------------------------------
# Barcodes
# --------------------------------------------------------------------------
def _adds_up(digits: str) -> bool:
    """The last digit of an EAN or UPC is worked out from the others."""
    total = sum(int(d) * (3 if i % 2 else 1) for i, d in enumerate(reversed(digits)))
    return total % 10 == 0


def _unfold(short: str) -> str:
    """UPC-E, the short one on small packs: the whole 12 digits."""
    first, d, check = short[0], short[1:7], short[7]
    if d[5] in "012":
        body = d[:2] + d[5] + "0000" + d[2:5]
    elif d[5] == "3":
        body = d[:3] + "00000" + d[3:5]
    elif d[5] == "4":
        body = d[:4] + "00000" + d[4]
    else:
        body = d[:5] + "0000" + d[5]
    return first + body + check


def clean_code(raw: str, kind: str = "") -> Optional[str]:
    """A barcode as Open Food Facts has it (13 digits, or 8 for a small EAN), or None."""
    code = re.sub(r"[\s-]", "", str(raw or ""))
    if not code.isascii() or not code.isdigit() or not code.strip("0"):
        return None
    if len(code) == 14 and code[0] == "0":
        code = code[1:]
    if len(code) == 8:
        whole = _unfold(code) if code[0] in "01" else ""
        if whole and _adds_up(whole) and (kind == "upc_e" or not _adds_up(code)):
            return "0" + whole
        return code if _adds_up(code) else None
    if len(code) == 12:
        code = "0" + code
    return code if len(code) == 13 and _adds_up(code) else None


# --------------------------------------------------------------------------
# Their answers, in our words
# --------------------------------------------------------------------------
def _number(value) -> Optional[float]:
    try:
        n = float(value)
    except (TypeError, ValueError):
        return None
    return n if n == n and abs(n) != float("inf") else None


def _per(values: Dict[str, Optional[float]]) -> Optional[Dict[str, float]]:
    """The four numbers for 100 g, or None when one is missing or they can't be right
    (one yogurt is listed at 750 kcal with 45 g of protein and 105 g of carbs)."""
    if any(v is None for v in values.values()):
        return None
    per = {k: round(max(0.0, v), 2) for k, v in values.items()}  # "carbs: -0.4" happens
    if per["protein"] + per["carbs"] + per["fat"] > 103 or per["kcal"] > 905:
        return None
    return per


def _tidy(text: str) -> str:
    text = " ".join(str(text or "").split())
    return text if text != text.upper() else text[:1] + text[1:].lower()


def _brand(text: str) -> str:
    text = " ".join(str(text or "").split(",")[0].split())
    return string.capwords(text) if text == text.upper() else text


def _portion(label: str, amount, unit: str) -> Optional[dict]:
    amount = _number(amount)
    if not amount or not 1 <= amount <= 2000:
        return None
    # "1 container (150 g)" is "1 container": the grams are shown beside it anyway.
    label = re.sub(r"\s*\([^)]*\d\s*(g|ml|oz)[^)]*\)", "", " ".join(str(label or "").split()))
    if not re.search(r"[a-z]{3}", label.lower()):
        label = "1 serving"
    return {"label": label[:60], "amount": round(amount, 1)}


def from_usda(food: dict) -> Optional[dict]:
    values = {n.get("nutrientId"): _number(n.get("value")) for n in food.get("foodNutrients") or []}
    found = {k: values.get(i) for k, i in MACROS.items()}
    if found["kcal"] is None:
        found["kcal"] = next((values[i] for i in OTHER_KCAL if values.get(i) is not None), None)
    per = _per(found)
    name = _tidy(food.get("description"))
    if not per or not name or not food.get("fdcId"):
        return None
    unit, portions = "g", []
    if food.get("dataType") in BRANDS:
        given = str(food.get("servingSizeUnit") or "").lower()
        unit = "ml" if given in ("ml", "mlt") else "g"
        if given in ("g", "grm", "ml", "mlt"):
            label = food.get("householdServingFullText") or "1 serving"
            portions = [_portion(_tidy(label), food.get("servingSize"), unit)]
    else:
        # "Milk, NFS" and "NS as to fat type" are the surveyors' "didn't say".
        name = re.sub(r", (NFS|NS as to [^,]*)", "", name)
        measures = food.get("foodMeasures") or []
        usual = {  # what they go by when someone didn't say how much
            m.get("gramWeight")
            for m in measures
            if str(m.get("disseminationText")).startswith("Quantity not")
        }
        measures = sorted(
            measures, key=lambda m: (m.get("gramWeight") not in usual, m.get("rank") or 99)
        )
        portions = [
            _portion(m.get("disseminationText"), m.get("gramWeight"), unit)
            for m in measures
            if not re.match(
                r"quantity not|guideline|1 (fl )?oz\b", str(m.get("disseminationText")), re.I
            )
        ]
    return {
        "id": f"usda-{food['fdcId']}",
        "name": name[:120],
        "brand": _brand(food.get("brandName") or food.get("brandOwner"))[:60],
        "source": "usda",
        "unit": unit,
        "per": per,
        "portions": [p for p in portions if p][:5],
    }


def from_off(product: dict) -> Optional[dict]:
    """A product, `per` None when its numbers are missing."""
    name = _tidy(product.get("product_name_en") or product.get("product_name"))
    if not name:
        return None
    n = product.get("nutriments") or {}
    kcal, kj = _number(n.get("energy-kcal_100g")), _number(n.get("energy_100g"))
    if kcal is None and kj is not None:
        kcal = kj / 4.184
    per = _per(
        {
            "kcal": kcal,
            "protein": _number(n.get("proteins_100g")),
            "carbs": _number(n.get("carbohydrates_100g")),
            "fat": _number(n.get("fat_100g")),
        }
    )
    given = product.get("serving_quantity_unit") or product.get("product_quantity_unit")
    unit = "ml" if given == "ml" else "g"
    portion = _portion(product.get("serving_size"), product.get("serving_quantity"), unit)
    return {
        "id": f"off-{product.get('code')}",
        "name": name[:120],
        "brand": _brand(product.get("brands"))[:60],
        "source": "off",
        "unit": unit,
        "per": per,
        "portions": [portion] if portion else [],
    }


def _words(text: str) -> List[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def _same(word: str, asked: str) -> bool:
    return (
        word == asked or word in (asked + "s", asked + "es") or asked in (word + "s", word + "es")
    )


def everyday(q: str, typing: bool = False) -> List[dict]:
    """The foods on our own list that have every word asked for. USDA has 666 kinds of "egg"
    and sends Egg Benedict first; a boiled one isn't in its first 50. For "potato": the
    potatoes, then what has it in its name (chips), then what goes by it (fries).
    `typing`: the last word may be only begun ("chick"); whole words still come first. The
    app does the same on the phone (mobile/src/lib/everyday.ts: change both)."""
    asked, found = _words(q), []

    def fits(word: str, i: int, begun: bool) -> bool:
        return _same(word, asked[i]) or (
            begun and i == len(asked) - 1 and word.startswith(asked[i])
        )

    def has_all(words: List[str], begun: bool) -> bool:
        return all(any(fits(w, i, begun) for w in words) for i in range(len(asked)))

    for place, (fdc, name, also, per, portions) in enumerate(BASICS):
        words, head = _words(name), _words(name.split(",")[0])
        every = words + also.split()
        begun = not has_all(every, False)
        if asked and (not begun or (typing and has_all(every, True))):
            # A word only begun can't tell chicken from chickpeas: the likelier goes first.
            itself = not begun and all(any(_same(w, a) for a in asked) for w in head)
            named = has_all(words, begun)
            food = {
                "id": f"usda-{fdc}",
                "name": name,
                "brand": "",
                "source": "usda",
                "unit": "g",
                "per": dict(zip(("kcal", "protein", "carbs", "fat"), per)),
                "portions": [{"label": label, "amount": amount} for label, amount in portions],
            }
            found.append((begun, 0 if itself else 1 if named else 2, place, food))
    return [food for *_, food in sorted(found, key=lambda f: f[:3])][:OURS]


def best_first(foods: List[dict], q: str) -> List[dict]:
    """USDA's order puts "Coconut milk" and "Crackers, milk" before "Milk, whole". Every word
    asked for, then starting with one of them, then those with a household measure ("1 cup"),
    then the plainest name; else their order."""
    asked = _words(q)

    def rank(pair: Tuple[int, dict]):
        i, food = pair
        name = _words(food["name"])
        missing = sum(1 for a in asked if not any(_same(w, a) for w in name))
        starts = any(name and _same(name[0], a) for a in asked)
        # "Chicken breast, grilled" is one; "Chicken breast tenders" is something else.
        head = _words(food["name"].split(",")[0])
        other = sum(1 for w in head if not any(_same(w, a) for a in asked))
        return (missing, not starts, other, not food["portions"], len(name), i)

    out, seen = [], set()
    for _, food in sorted(enumerate(foods), key=rank):
        # USDA has three "Broccoli, raw"; two bars by one maker can be different bars.
        brand = food["brand"].lower()
        sig = (food["name"].lower(), brand, round(food["per"]["kcal"]) if brand else 0)
        if sig not in seen:
            seen.add(sig)
            out.append(food)
    return out


# --------------------------------------------------------------------------
# Asking
# --------------------------------------------------------------------------
def _fetch(url: str, headers: Dict[str, str], body: Optional[dict] = None) -> Tuple[int, dict]:
    data = json.dumps(body).encode() if body is not None else None
    headers = dict(headers, **{"Accept": "application/json", "Accept-Encoding": "gzip"})
    if data:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=SECONDS) as resp:  # noqa: S310 (fixed hosts)
            status, raw = resp.status, resp.read(MOST_BYTES)
            zipped = resp.headers.get("Content-Encoding") == "gzip"
    except urllib.error.HTTPError as e:
        return e.code, {}
    return status, json.loads(gzip.decompress(raw) if zipped else raw)


class _Limit:
    """So many in so many seconds, for each key. In this process only: close enough."""

    def __init__(self, most: int, seconds: float):
        self.most, self.seconds = most, seconds
        self.seen: Dict[str, Deque[float]] = {}
        self.lock = threading.Lock()

    def take(self, key: str) -> bool:
        now = time.monotonic()
        with self.lock:
            if len(self.seen) > 5000:
                self.seen.clear()
            times = self.seen.setdefault(key, deque())
            while times and now - times[0] > self.seconds:
                times.popleft()
            if len(times) >= self.most:
                return False
            times.append(now)
            return True


class Foods:
    def __init__(self, db, *, usda_key: str = "", contact: str = "", fetch: Callable = _fetch):
        self.db, self.usda_key, self.fetch = db, usda_key, fetch
        self.agent = f"Qiltsim/1.0 ({contact or 'https://qiltsim.com'})"
        # Their bad day must not become ours: at most a few of our threads wait for them.
        self.slots = threading.BoundedSemaphore(3)
        self.pool = ThreadPoolExecutor(max_workers=6, thread_name_prefix="foods")
        self.person = _Limit(*PER_PERSON)
        self.off_minute = _Limit(OFF_PER_MINUTE, 60)
        self.rest_until = 0.0
        try:
            db.food_lookups.create_index("expires", expireAfterSeconds=0)
        except Exception as e:  # pragma: no cover - index creation is best effort
            log.warning("food_lookups index: %s", e)

    # ---- the month's memory ----------------------------------------------------
    def _known(self, key: str) -> Optional[dict]:
        row = self.db.food_lookups.find_one({"_id": key})
        return row["answer"] if row and row["expires"] > dt.datetime.utcnow() else None

    def _keep(self, key: str, answer: dict, found: bool) -> dict:
        until = dt.datetime.utcnow() + (KEEP if found else KEEP_NOTHING)
        self.db.food_lookups.replace_one(
            {"_id": key}, {"_id": key, "answer": answer, "expires": until}, upsert=True
        )
        return answer

    def _ask(self, who: str, question: Callable[[], dict]) -> dict:
        """Runs `question` if this person and this server may ask now."""
        if not self.person.take(who) or not self.slots.acquire(timeout=0.5):
            raise LookupFailed("busy", BUSY)
        try:
            return question()
        except LookupFailed:
            raise
        except Exception as e:  # no answer, a cut-off one, or not JSON
            log.warning("food lookup failed: %s", type(e).__name__)
            raise LookupFailed("busy", BUSY) from e
        finally:
            self.slots.release()

    def _usda(self, query: str, kinds: List[str], size: int = ASK) -> List[dict]:
        if time.monotonic() < self.rest_until:
            raise LookupFailed("busy", BUSY)
        headers = {"X-Api-Key": self.usda_key, "User-Agent": self.agent}
        body = {"query": query, "dataType": kinds, "pageSize": size}
        status, got = self.fetch(USDA, headers, body)
        if status == 429:
            self.rest_until = time.monotonic() + 600  # the hour's 1,000 are used up
        if status in (401, 403):
            log.error("USDA refused the key: check USDA_API_KEY")
            raise LookupFailed("off", NO_KEY)
        if status != 200:
            raise LookupFailed("busy", BUSY)
        return got.get("foods") or []

    # ---- what the pages and the app call -----------------------------------------
    def search(self, q: str, who: str) -> dict:
        """{"foods": plain ones, "brands": packaged ones} for some words."""
        words = " ".join(_words(q))[:60]
        if len(words) < 2:
            return {"foods": [], "brands": []}
        # "chick" and Enter: what the list showed while typing stays on top.
        ours = everyday(words) or everyday(words, typing=True)[:3]
        try:
            theirs = self._named(words, who)
        except LookupFailed:
            if not ours:
                raise
            theirs = {"foods": [], "brands": []}
        have = {f["id"] for f in ours} | {f["name"].lower() for f in ours}
        more = [f for f in theirs["foods"] if not have & {f["id"], f["name"].lower()}]
        return {"foods": (ours + more)[:SHOWN], "brands": theirs["brands"]}

    def _named(self, words: str, who: str) -> dict:
        """USDA's answer, from the month's memory if it's there. (`q2`: a new order means a
        new key, or people would see the old one for a month.)"""
        known = self._known(f"q2:{words}")
        if known:
            return known
        if not self.usda_key:
            raise LookupFailed("off", NO_KEY)

        def question():
            asked = [self.pool.submit(self._usda, words, kinds) for kinds in (PLAIN, BRANDS)]
            plain, brands = ([from_usda(f) for f in a.result(timeout=15)] for a in asked)
            return {
                "foods": best_first([f for f in plain if f], words)[:SHOWN],
                "brands": best_first([f for f in brands if f], words)[:SHOWN],
            }

        got = self._ask(who, question)
        return self._keep(f"q2:{words}", got, bool(got["foods"] or got["brands"]))

    def barcode(self, raw: str, who: str, kind: str = "") -> dict:
        """The food with this barcode. LookupFailed: "invalid", "not_found" (`name` if only
        its numbers are missing), "busy"."""
        code = clean_code(raw, kind)
        if not code:
            raise LookupFailed("invalid", NOT_WHOLE)
        got = self._known(f"b:{code}")
        if not got:
            got = self._ask(who, lambda: self._by_code(code))
            got = self._keep(f"b:{code}", got, bool(got.get("food")))
        if got.get("food"):
            return got["food"]
        name = got.get("name") or ""
        about = f"{name} is listed without its numbers. Type in what's on the label."
        raise LookupFailed("not_found", about if name else UNKNOWN, name)

    def _by_code(self, code: str) -> dict:
        food, asked = None, False
        if self.off_minute.take("all"):
            url = OFF.format(code=code, fields=OFF_FIELDS)
            try:
                status, got = self.fetch(url, {"User-Agent": self.agent})
                asked = status in (200, 404)
                food = (
                    from_off(dict(got.get("product") or {}, code=code)) if status == 200 else None
                )
            except Exception as e:  # USDA may still know it
                log.warning("Open Food Facts: %s", type(e).__name__)
        if food and food["per"]:
            return {"food": food}
        if self.usda_key:
            short = code.lstrip("0")
            forms = " ".join(short.zfill(n) for n in (12, 13, 14) if len(short) <= n)
            for row in self._usda(forms, BRANDS, 5):
                match = str(row.get("gtinUpc") or "").lstrip("0") == short and from_usda(row)
                if match:
                    return {"food": match}
        elif not asked:
            raise LookupFailed("busy", BUSY)
        return {"food": None, "name": food["name"] if food else ""}
