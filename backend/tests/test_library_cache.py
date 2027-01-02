"""The library in memory: one download, then only when something changed; nobody waits for
a slow database, and nothing is lost when it stops answering (outage of 2026-12-22)."""

import datetime
import threading
import time

import content_sync as cs
import library_cache
import mongomock
import pytest
from pymongo.errors import PyMongoError
from test_tidy import LIBRARY, ex

DAY = datetime.datetime(2026, 12, 22)


def wait_for(check, seconds=3):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if check():
            return True
        time.sleep(0.01)
    return False


class Fake:
    """A library source that counts downloads and can be slow, changed or down."""

    def __init__(self):
        self.docs = [{"slug": "a"}, {"slug": "b", "publish_status": "draft"}]
        self.mark = (2,)
        self.downloads = self.checks = 0
        self.gate = threading.Event()
        self.gate.set()
        self.down = False
        self.cache = library_cache.LibraryCache(self.load, self.stamp)

    def load(self):
        self.downloads += 1
        self.gate.wait(5)
        if self.down:
            raise PyMongoError("down")
        return list(self.docs)

    def stamp(self):
        self.checks += 1
        if self.down:
            raise PyMongoError("down")
        return self.mark


@pytest.fixture
def fake():
    return Fake()


def test_visitors_and_admins_share_one_download(fake):
    assert [d["slug"] for d in fake.cache.get(False, 60)] == ["a"]
    assert [d["slug"] for d in fake.cache.get(True, 60)] == ["a", "b"]
    assert fake.downloads == 1


def test_a_due_check_downloads_nothing_when_nothing_changed(fake):
    fake.cache.get(False, 60)
    for _ in range(5):
        fake.cache.get(False, -1)  # always due
        assert wait_for(lambda: not fake.cache._checking.locked())
    assert fake.checks > 1 and fake.downloads == 1


def test_a_visitor_never_waits_for_a_slow_download(fake):
    fake.cache.get(False, 60)
    fake.docs, fake.mark = fake.docs + [{"slug": "c"}], (3,)
    fake.gate.clear()  # the database takes forever
    start = time.monotonic()
    assert [d["slug"] for d in fake.cache.get(False, -1)] == ["a"]
    assert [d["slug"] for d in fake.cache.get(False, -1)] == ["a"]
    assert time.monotonic() - start < 0.5
    fake.gate.set()
    assert wait_for(lambda: len(fake.cache.get(False, 60)) == 2)
    assert fake.downloads == 2


def test_many_first_readers_share_the_first_download(fake):
    fake.gate.clear()
    got = []
    readers = [
        threading.Thread(target=lambda: got.append(fake.cache.get(False, 60))) for _ in range(6)
    ]
    for t in readers:
        t.start()
    time.sleep(0.05)
    fake.gate.set()
    for t in readers:
        t.join(3)
    assert len(got) == 6 and fake.downloads == 1


def test_the_copy_in_memory_survives_a_database_that_is_down(fake):
    fake.cache.get(False, 60)
    fake.down = True
    fake.cache.expire()
    assert [d["slug"] for d in fake.cache.get(False, 60)] == ["a"]
    assert fake.cache.get(True, 60, check_now=True)
    fake.down, fake.mark, fake.docs = False, (1,), [{"slug": "z"}]
    assert [d["slug"] for d in fake.cache.get(True, 60, check_now=True)] == ["z"]


def test_first_download_failing_is_an_error_then_recovers(fake):
    fake.down = True
    with pytest.raises(PyMongoError):
        fake.cache.get(False, 60)
    fake.down = False
    assert fake.cache.get(False, 60)


def test_the_stamp_notices_every_kind_of_change():
    col = mongomock.MongoClient().db.workouts
    marks = [library_cache.stamp(col)]

    def moved():
        marks.append(library_cache.stamp(col))
        return marks[-1] != marks[-2]

    one = col.insert_one({"slug": "a", "created_at": DAY}).inserted_id
    assert moved() and not moved()
    col.update_one({"_id": one}, {"$set": {"updated_at": DAY + datetime.timedelta(hours=1)}})
    assert moved()
    col.update_one({"_id": one}, {"$set": {"content_synced_at": DAY}})
    assert moved()
    col.insert_one({"slug": "old, no dates"})
    assert moved()
    col.delete_one({"_id": one})
    assert moved()


# --------------------------------------------------------------------------
# In the app
# --------------------------------------------------------------------------
@pytest.fixture
def cached(nfg_app, monkeypatch):
    monkeypatch.setattr(nfg_app, "LIBRARY_CACHE_SECONDS", 60)
    nfg_app._library.clear()
    cs.apply_sync(nfg_app.db, cs.plan_sync(nfg_app.db, LIBRARY))
    yield nfg_app
    nfg_app._library.clear()


@pytest.fixture
def full_reads(cached, monkeypatch):
    """Every time the library is downloaded, or a list of whole exercises is read."""
    reads = []
    load = cached._library._load
    monkeypatch.setattr(cached._library, "_load", lambda: reads.append("library") or load())
    original = mongomock.collection.Collection.find

    def find(self, *args, **kwargs):
        query = args[0] if args else kwargs.get("filter")
        projection = args[1] if len(args) > 1 else kwargs.get("projection")
        # {} is the library itself (counted above; mongomock's aggregate also reads that
        # way); one exercise by its slug is fine.
        if self.name == "workouts" and projection is None and query and "slug" not in str(query):
            reads.append(query)
        return original(self, *args, **kwargs)

    monkeypatch.setattr(mongomock.collection.Collection, "find", find)
    return reads


PAGES = (
    "/",
    "/workouts",
    "/workouts/all",
    "/workouts/mix?p=push",
    "/workouts/browse",
    "/workouts/browse?group=chest&sort=recent",
    "/workouts/browse?q=row",
    "/search?q=press",
    f"/workouts/{LIBRARY[0]['slug']}",
)


def test_no_page_downloads_the_library_again(client, cached, full_reads):
    client.get("/")
    full_reads.clear()
    for page in PAGES:
        assert client.get(page).status_code == 200, page
    assert full_reads == []


def test_nor_does_an_admin_page(client, cached, full_reads, monkeypatch):
    from werkzeug.security import generate_password_hash

    monkeypatch.setattr(cached, "ADMIN_PASSWORD_HASH", generate_password_hash("pw"))
    client.post("/login", data={"username": "admin", "password": "pw"})
    client.get("/")
    full_reads.clear()
    for page in PAGES:
        assert client.get(page).status_code == 200, page
    assert full_reads == []
    draft = {**ex("draft-press", "Draft Press", ["chest"]), "status": "draft"}
    cs.apply_sync(cached.db, cs.plan_sync(cached.db, LIBRARY + [draft]))
    assert "Draft Press" in client.get("/workouts/all").get_data(as_text=True)  # at once


def test_browse_finds_an_exercise_the_copy_does_not_have_yet(client, cached):
    client.get("/workouts/browse")
    cs.apply_sync(
        cached.db, cs.plan_sync(cached.db, LIBRARY + [ex("new-press", "New Press", ["chest"])])
    )
    assert "New Press" in client.get("/workouts/browse?q=new").get_data(as_text=True)


def test_the_site_stays_up_when_the_library_cannot_be_checked(client, cached, monkeypatch):
    client.get("/workouts")

    def broken(collection):
        raise PyMongoError("throttled")

    monkeypatch.setattr(library_cache, "stamp", broken)
    cached._library.expire()
    html = client.get("/workouts").get_data(as_text=True)
    assert "Muscle groups" in html and "Chest" in html
