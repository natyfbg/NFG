"""Pictures uploaded in Admin (uploads.py): in the database, and off the disk."""

import io

import pytest
import uploads
from PIL import Image
from werkzeug.datastructures import FileStorage
from werkzeug.security import generate_password_hash


def _picture(kind="PNG", size=(4, 4), **save):
    buf = io.BytesIO()
    Image.new("RGB", size, (200, 30, 30)).save(buf, format=kind, **save)
    return buf.getvalue()


def _upload(nfg_app, data, name):
    with nfg_app.app.test_request_context():
        return uploads.save(nfg_app.db, FileStorage(stream=io.BytesIO(data), filename=name))


@pytest.fixture
def disk(nfg_app):
    """The old disk with one picture on it."""
    root = uploads.folder(nfg_app.app.root_path)
    day = f"{root}/20260101"
    import os
    import shutil

    os.makedirs(day, exist_ok=True)
    with open(f"{day}/old.jpg", "wb") as f:
        f.write(_picture("JPEG"))
    with open(f"{day}/notes.txt", "w") as f:
        f.write("not a picture")
    yield root
    shutil.rmtree(day)


@pytest.fixture
def admin(client, nfg_app, monkeypatch):
    monkeypatch.setattr(nfg_app, "ADMIN_PASSWORD_HASH", generate_password_hash("pw"))
    client.post("/login", data={"username": "admin", "password": "pw"})
    return client


def test_kept_in_the_database_and_shown(client, nfg_app):
    data = _picture()
    url = _upload(nfg_app, data, "photo.jpg")  # a PNG, whatever it's called
    assert url.startswith("/media/2") and url.endswith(".png")
    shown = client.get(url)
    assert shown.data == data and shown.mimetype == "image/png"
    assert "immutable" in shown.headers["Cache-Control"] and "Set-Cookie" not in shown.headers
    again = client.get(url, headers={"If-None-Match": shown.headers["ETag"]})
    assert again.status_code == 304
    gone = client.get("/media/20260101/nothing.png")
    assert gone.status_code == 404 and "immutable" not in gone.headers.get("Cache-Control", "")


@pytest.mark.parametrize(
    "data,name",
    [
        (b"<?php echo 'hi'; ?>", "evil.png"),
        (_picture(), "image.svg"),
        (_picture(), "noending"),
        (_picture("BMP"), "old.png"),
        (_picture()[:40], "cut-off.png"),
        (b"", "empty.png"),
    ],
)
def test_only_real_pictures(nfg_app, data, name):
    assert _upload(nfg_app, data, name) is None
    assert nfg_app.db.uploads.count_documents({}) == 0


def test_a_photo_gets_smaller_and_forgets_where_it_was_taken(nfg_app):
    exif = Image.Exif()
    exif[0x0110] = "Nate's phone"  # the camera
    exif[0x0112] = 6  # held sideways
    url = _upload(nfg_app, _picture("JPEG", (4000, 3000), exif=exif), "IMG_1.JPG")
    doc = nfg_app.db.uploads.find_one({})
    kept = Image.open(io.BytesIO(doc["data"]))
    assert url.endswith(".webp") and kept.size == (1200, 1600) and not kept.getexif()
    assert b"phone" not in bytes(doc["data"]) and doc["size"] == len(doc["data"])


def test_see_through_and_moving_pictures_stay_that_way():
    see_through = io.BytesIO()
    Image.new("RGBA", (2000, 100), (0, 0, 0, 0)).save(see_through, "PNG")
    data, ending = uploads.prepare(see_through.getvalue())
    assert ending == "webp" and Image.open(io.BytesIO(data)).mode == "RGBA"
    moving = io.BytesIO()
    frames = [Image.new("P", (9, 9), i) for i in range(3)]
    frames[0].save(moving, "GIF", save_all=True, append_images=frames[1:])
    assert uploads.prepare(moving.getvalue()) == (moving.getvalue(), "gif")


def test_admin_copies_the_disk_and_then_it_can_go(admin, nfg_app, disk):
    import os

    assert admin.get("/media/20260101/old.jpg").status_code == 200  # still from the disk
    nfg_app.db.workouts.insert_one(
        {"name": "Old Lift", "images": ["/static/uploads/20260101/old.jpg", "/media/lost.png"]}
    )
    page = admin.get("/admin/uploads").get_data(as_text=True)
    assert "only on the disk" in page and "Old Lift" in page and "missing" in page
    admin.post("/admin/uploads/copy")
    admin.post("/admin/uploads/copy")  # twice changes nothing
    assert [d["_id"] for d in nfg_app.db.uploads.find({})] == ["20260101/old.jpg"]
    assert "Copy to the database" not in admin.get("/admin/uploads").get_data(as_text=True)
    os.remove(f"{disk}/20260101/old.jpg")
    assert admin.get("/media/20260101/old.jpg").status_code == 200
    # The address it had on the disk still leads there.
    moved = admin.get("/static/uploads/20260101/old.jpg")
    assert moved.status_code == 302 and moved.location == "/media/20260101/old.jpg"


def test_only_for_the_admin(client):
    assert client.get("/admin/uploads").status_code in (302, 401, 403)
    assert client.post("/admin/uploads/copy").status_code in (302, 401, 403)


def test_no_way_out_of_the_folder(client, disk):
    for name in ("../app.py", "..%2f..%2fapp.py", "20260101/../../app.py", "20260101/notes.txt"):
        got = client.get(f"/media/{name}")
        assert got.status_code in (302, 404) or b"def " not in got.data


def test_is_the_disk_there(tmp_path, monkeypatch):
    app_root, root = "/app", "/app/static/uploads"
    monkeypatch.setattr(uploads.os.path, "ismount", lambda p: p in ("/app", "/"))
    assert not uploads.attached(root, app_root)
    monkeypatch.setattr(uploads.os.path, "ismount", lambda p: p == "/app/static/uploads")
    assert uploads.attached(root, app_root) and uploads.attached(f"{root}/media", app_root)
