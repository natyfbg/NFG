"""Pictures uploaded in Admin. They live in the database (`uploads`) and show at /media/<name>.

They used to be on a disk at Render. A service with a disk can't keep its old copy running while
a new one starts, so every push took the site down for about half a minute. Pictures from then
are still found on the disk as long as it's there; Admin → Uploads copies them over, and after
that the disk can go. Content pictures (sketches, muscle maps) are files in static/ and have
nothing to do with this.
"""

from __future__ import annotations

import datetime as dt
import io
import mimetypes
import os
import re
import uuid
from typing import Dict, List, Optional, Tuple

from bson.binary import Binary
from flask import abort, flash, redirect, render_template, request, send_from_directory, url_for
from PIL import Image, ImageOps, UnidentifiedImageError

URL = "/media/"
MAX_SIDE = 1600  # a bigger picture is made smaller: a phone never shows more
MAX_BYTES = 600_000  # and a heavier one is saved again as WebP
KINDS = {"PNG": "png", "JPEG": "jpg", "GIF": "gif", "WEBP": "webp"}  # Pillow's name -> ending
ENDINGS = {*KINDS.values(), "jpeg"}
CONTENT = (
    "workouts",
    "programs",
    "program_weeks",
    "program_items",
    "home_plans",
    "recipes",
    "curated_collections",
)
_NAME = re.compile(r"(?:/media/|/static/uploads/)([\w./-]+)")
mimetypes.add_type("image/webp", ".webp")  # Python 3.11 doesn't know it on its own


def folder(root_path: str) -> str:
    """Where the disk is (or was)."""
    base = (os.getenv("MEDIA_ROOT") or os.getenv("UPLOAD_FOLDER") or "static/uploads").strip()
    return base if os.path.isabs(base) else os.path.join(root_path, base)


def prepare(data: bytes) -> Optional[Tuple[bytes, str]]:
    """(what to keep, its ending), or None when it isn't a picture we take. The ending comes
    from what's in the file, never from its name."""
    try:
        with Image.open(io.BytesIO(data), formats=list(KINDS)) as img:
            kind = img.format or ""
            img.verify()
        if kind == "GIF":  # may move: leave it alone
            return data, "gif"
        with Image.open(io.BytesIO(data), formats=list(KINDS)) as img:
            # Where and with what a photo was taken is nobody's business: saved without it.
            if max(img.size) <= MAX_SIDE and len(data) <= MAX_BYTES and not img.getexif():
                return data, KINDS[kind]
            img.draft("RGB", (MAX_SIDE, MAX_SIDE))
            small = ImageOps.exif_transpose(img)
            small.thumbnail((MAX_SIDE, MAX_SIDE))
            out = io.BytesIO()
            mode = "RGBA" if small.mode in ("RGBA", "LA", "P", "PA") else "RGB"
            small.convert(mode).save(out, "WEBP", quality=85)
            return out.getvalue(), "webp"
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, SyntaxError, ValueError):
        return None


def save(db, file) -> Optional[str]:
    """Keeps one uploaded file; its address, or None (and says why)."""
    name = getattr(file, "filename", "") or ""
    if not file or name.rsplit(".", 1)[-1].lower() not in ENDINGS or "." not in name:
        return None
    ready = prepare(file.read())
    if not ready:
        flash(f"Skipped '{name}': not a valid PNG, JPEG, GIF or WebP image.", "warning")
        return None
    data, ending = ready
    now = dt.datetime.utcnow()
    key = f"{now:%Y%m%d}/{uuid.uuid4().hex}.{ending}"
    db.uploads.insert_one({"_id": key, "data": Binary(data), "size": len(data), "created_at": now})
    return URL + key


def on_disk(root: str) -> Dict[str, int]:
    """{name: bytes} of the pictures still on the disk."""
    found = {}
    for where, _, files in os.walk(root):
        for file in files:
            if file.rsplit(".", 1)[-1].lower() in ENDINGS:
                path = os.path.join(where, file)
                found[os.path.relpath(path, root).replace(os.sep, "/")] = os.path.getsize(path)
    return found


def in_use(db) -> Dict[str, List[str]]:
    """{name: where it's shown}, from everything that can have a picture."""
    used: Dict[str, List[str]] = {}
    for collection in CONTENT:
        for doc in db[collection].find({}):
            label = str(doc.get("name") or doc.get("title") or doc.get("slug") or collection)
            for name in set(_NAME.findall(str(doc))):
                used.setdefault(name, []).append(label)
    return used


def overview(db, root: str) -> List[dict]:
    """Every picture: where it is and what shows it, the ones that need something first."""
    disk, used = on_disk(root), in_use(db)
    kept = {doc["_id"]: doc.get("size") or 0 for doc in db.uploads.find({}, {"size": 1})}
    rows = [
        {
            "name": name,
            "size": kept.get(name) or disk.get(name) or 0,
            "where": "database" if name in kept else "disk" if name in disk else "missing",
            "used": used.get(name, []),
        }
        for name in {*disk, *kept, *used}
    ]
    order = ("missing", "disk", "database")
    return sorted(rows, key=lambda r: (order.index(r["where"]), not r["used"], r["name"]))


def copy_over(db, root: str) -> int:
    """The disk's pictures into the database, exactly as they are. Nothing is deleted, and
    what's there already stays."""
    done = 0
    for name, size in on_disk(root).items():
        if db.uploads.find_one({"_id": name}, {"_id": 1}):
            continue
        with open(os.path.join(root, name), "rb") as f:
            data = f.read()
        now = dt.datetime.utcnow()
        db.uploads.insert_one({"_id": name, "data": Binary(data), "size": size, "created_at": now})
        done += 1
    return done


def attached(root: str, app_root: str) -> bool:
    """Is the disk still there? (It's mounted on this folder, or on one above it.)"""
    while root not in (app_root, os.path.dirname(root)):
        if os.path.ismount(root):
            return True
        root = os.path.dirname(root)
    return False


def register(app, db) -> None:
    root = folder(app.root_path)
    os.makedirs(root, exist_ok=True)

    @app.get(f"{URL}<path:name>")
    def media(name: str):
        doc = db.uploads.find_one({"_id": name})
        if doc:
            kind = mimetypes.guess_type(name)[0] or "application/octet-stream"
            resp = app.response_class(bytes(doc["data"]), mimetype=kind)
            resp.add_etag()
            resp = resp.make_conditional(request)
        elif os.path.isfile(os.path.join(root, *name.split("/"))):
            resp = send_from_directory(root, name, conditional=True)
        else:
            abort(404)
        # A name is never used twice, so a phone and Cloudflare can keep it.
        resp.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return resp

    @app.get("/admin/uploads")
    def admin_uploads():
        rows = overview(db, root)
        disk = attached(root, app.root_path)
        return render_template("admin_uploads.html", rows=rows, attached=disk)

    @app.post("/admin/uploads/copy")
    def admin_uploads_copy():
        n = copy_over(db, root)
        flash(f"Copied {n} picture{'' if n == 1 else 's'} to the database.", "success")
        return redirect(url_for("admin_uploads"))
