"""Google Play readiness, server side: deleting an account (or a guest's data) from the
app, downloading it, the public page that explains deletion, and the links the app shows."""


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _member(client, make_user):
    user_id = make_user()
    resp = client.post("/api/v1/auth/login", json={"identity": "tester", "password": "password123"})
    return user_id, _auth(resp.get_json()["token"])


def test_the_app_gets_the_legal_links(client):
    links = client.get("/api/v1").get_json()["links"]
    for key in ("privacy", "terms", "delete_account", "feedback", "support"):
        assert links[key].startswith(("http://", "https://", "mailto:")), key
    assert links["delete_account"].endswith("/delete-account")


def test_a_member_deletes_the_account_from_the_app(client, make_user, nfg_app):
    user_id, h = _member(client, make_user)
    owner = f"user:{user_id}"
    nfg_app.db.food_log.insert_one({"viewer_id": owner, "name": "Toast", "kcal": 200})
    nfg_app.db.training_sessions.insert_one({"viewer_id": owner, "status": "done"})
    wrong = client.post("/api/v1/me/delete", json={"password": "not-it"}, headers=h)
    assert wrong.status_code == 403 and wrong.get_json()["error"]["code"] == "wrong_password"
    assert nfg_app.db.users.count_documents({"_id": user_id}) == 1  # nothing deleted
    ok = client.post("/api/v1/me/delete", json={"password": "password123"}, headers=h)
    assert ok.get_json() == {"deleted": True}
    assert nfg_app.db.users.count_documents({}) == 0
    assert nfg_app.db.food_log.count_documents({"viewer_id": owner}) == 0
    assert nfg_app.db.training_sessions.count_documents({"viewer_id": owner}) == 0
    assert nfg_app.db.api_tokens.count_documents({}) == 0
    assert client.get("/api/v1/me", headers=h).status_code == 401


def test_deleting_shares_the_password_throttle(client, make_user, nfg_app):
    _, h = _member(client, make_user)
    codes = [
        client.post("/api/v1/me/delete", json={"password": "nope"}, headers=h).status_code
        for _ in range(12)
    ]
    assert codes[0] == 403 and codes[-1] == 429
    assert nfg_app.db.users.count_documents({}) == 1
    nfg_app.db.login_failures.delete_many({})


def test_a_guest_deletes_its_data_from_the_app(client, nfg_app):
    token = client.post("/api/v1/auth/guest").get_json()["token"]
    owner = nfg_app.db.api_tokens.find_one({"kind": "guest"})["owner"]
    nfg_app.db.food_log.insert_one({"viewer_id": owner, "name": "Toast", "kcal": 200})
    resp = client.post("/api/v1/me/delete", headers=_auth(token))
    assert resp.get_json() == {"deleted": True}
    assert nfg_app.db.food_log.count_documents({"viewer_id": owner}) == 0
    assert client.get("/api/v1/me", headers=_auth(token)).status_code == 401


def test_download_my_data_from_the_app(client, make_user, nfg_app):
    user_id, h = _member(client, make_user)
    nfg_app.db.food_log.insert_one({"viewer_id": f"user:{user_id}", "name": "Toast", "kcal": 200})
    data = client.get("/api/v1/me/export", headers=h).get_json()
    assert data["account"]["username"] == "tester"
    assert [e["name"] for e in data["food_log"]] == ["Toast"]
    assert "password_hash" not in str(data) and "viewer_id" not in str(data)
    guest = client.post("/api/v1/auth/guest").get_json()["token"]
    mine = client.get("/api/v1/me/export", headers=_auth(guest)).get_json()
    assert "account" not in mine and mine["food_log"] == []
    me = client.get("/api/v1/me", headers=h).get_json()
    assert "theme" in me["training_profile"]
    nfg_app.db.food_log.delete_many({})


def test_the_public_deletion_page(client, nfg_app):
    page = client.get("/delete-account")
    assert page.status_code == 200
    html = page.get_data(as_text=True)
    assert "Delete my account" in html and f"{nfg_app.BACKUP_KEEP_DAYS} days" in html
    assert "Forget this device" in html
    assert "Only some of it?" in html  # Play's form asks how to delete part of the data
    assert "/delete-account" in client.get("/sitemap.xml").get_data(as_text=True)


def test_the_privacy_page_matches_how_the_site_runs(client, nfg_app):
    html = client.get("/privacy").get_data(as_text=True)
    assert "jsDelivr" not in html  # Bootstrap comes from our own domain since #34
    assert "passes every visit through its network" in html  # Cloudflare proxies the site
    assert f"up to {nfg_app.BACKUP_KEEP_DAYS} days" in html and "/delete-account" in html
    assert nfg_app.PRIVACY_UPDATED in html
    assert nfg_app.TERMS_UPDATED in client.get("/terms").get_data(as_text=True)
    assert "jsdelivr" not in client.get("/sw.js").get_data(as_text=True)
