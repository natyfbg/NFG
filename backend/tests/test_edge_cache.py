"""Public files (CSS, scripts, images, uploads) can be kept by Cloudflare: no cookies,
no "Vary: Cookie", and a year of caching only for the version this server links to."""

import assets


def _sign_in(client, make_user):
    make_user()
    client.post("/account/login", data={"identity": "tester", "password": "password123"})


def _cookie_names(resp):
    return [h.split("=", 1)[0] for h in resp.headers.getlist("Set-Cookie")]


def test_static_files_never_carry_the_sign_in_cookie(client, make_user, nfg_app):
    _sign_in(client, make_user)
    for path in (
        f"/static/css/app.css?v={nfg_app.ASSET_VERSION}",
        f"/static/{assets.BOOTSTRAP_DIR}/bootstrap.bundle.min.js?v={assets.BOOTSTRAP_V}",
        "/static/img/brand/logo-128.png",
    ):
        resp = client.get(path)
        assert resp.status_code == 200, path
        assert _cookie_names(resp) == [], path
        assert "cookie" not in resp.headers.get("Vary", "").lower(), path
    # Pages still refresh the 30-day sign-in, and it survives the file requests.
    page = client.get("/account")
    assert "session" in _cookie_names(page) and page.status_code == 200
    assert "Sign out" in page.get_data(as_text=True)


def test_static_files_never_set_the_visitor_id(nfg_app):
    fresh = nfg_app.app.test_client()
    assert _cookie_names(fresh.get("/static/css/app.css")) == []
    assert "nfg_vid" in _cookie_names(fresh.get("/about"))


def test_only_the_linked_version_is_kept_for_a_year(client, nfg_app):
    current = client.get(f"/static/css/app.css?v={nfg_app.ASSET_VERSION}")
    assert "immutable" in current.headers["Cache-Control"]
    # Asked for a version this server doesn't link to (a deploy switching over):
    # the file is served, but nobody may keep it under that name.
    other = client.get("/static/css/app.css?v=not-this-one")
    assert other.status_code == 200 and other.headers["Cache-Control"] == "no-cache"
    bs = f"/static/{assets.BOOTSTRAP_DIR}/bootstrap.trimmed.min.css"
    assert "immutable" in client.get(f"{bs}?v={assets.BOOTSTRAP_V}").headers["Cache-Control"]
    assert client.get(f"{bs}?v={nfg_app.ASSET_VERSION}x").headers["Cache-Control"] == "no-cache"


def test_revalidation_keeps_the_year(client, nfg_app):
    url = f"/static/css/app.css?v={nfg_app.ASSET_VERSION}"
    etag = client.get(url).headers["ETag"]
    again = client.get(url, headers={"If-None-Match": etag})
    assert again.status_code == 304 and "immutable" in again.headers["Cache-Control"]


def test_a_drawings_address_changes_only_with_the_drawing(client, nfg_app, tmp_path, monkeypatch):
    with nfg_app.app.test_request_context():
        url = nfg_app.drawing_url("g-cardio.svg")
        assert nfg_app.drawing_url("no-such.svg").endswith("/no-such.svg")
    assert url in client.get("/workouts").get_data(as_text=True)
    kept = client.get(url)
    assert kept.status_code == 200 and "immutable" in kept.headers["Cache-Control"]
    assert "no-cache" == client.get(url[:-1] + "x").headers["Cache-Control"]
    assert client.get("/static/img/body/../../css/app.css?v=1").status_code in (200, 404)
    before = nfg_app._drawing_version("img/body/g-cardio.svg")
    file = tmp_path / "img" / "body" / "g-cardio.svg"
    file.parent.mkdir(parents=True)
    file.write_text("<svg/>")
    monkeypatch.setattr(nfg_app.app, "static_folder", str(tmp_path))
    monkeypatch.setattr(nfg_app, "_DRAWINGS", {})
    assert nfg_app._drawing_version("img/body/g-cardio.svg") not in ("", before)


def test_uploads_count_as_public_files(nfg_app, monkeypatch):
    monkeypatch.setattr(nfg_app, "MEDIA_ROOT", "/data/media")
    monkeypatch.setattr(nfg_app, "MEDIA_URL", "/media/")
    with nfg_app.app.test_request_context("/media/exercises/x.jpg"):
        assert nfg_app._is_public_file()
    with nfg_app.app.test_request_context("/mediacenter"):
        assert not nfg_app._is_public_file()
    monkeypatch.setattr(nfg_app, "MEDIA_ROOT", "")
    with nfg_app.app.test_request_context("/media/exercises/x.jpg"):
        assert not nfg_app._is_public_file()
