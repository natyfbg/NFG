"""Where our numbers come from (sources.py): the page, and the same words in the app."""

import importlib.util
import pathlib

import app as nfg_app
import macros as mx
import pytest
import sources


@pytest.fixture()
def client():
    nfg_app.app.config.update(TESTING=True)
    return nfg_app.app.test_client()


def everything():
    return [item for section in sources.sections() for item in section["items"]]


def test_every_number_has_somewhere_to_check_it():
    items = everything()
    assert len({i["title"] for i in items}) == len(items)
    for item in items:
        assert item["links"], item["title"]
        for link in item["links"]:
            assert link["url"].startswith("https://") and link["name"], item["title"]


def test_the_page_says_the_numbers_the_calculator_uses():
    said = {i["title"]: i["text"] for i in everything()}
    assert "20% under" in said["To lose fat"] and mx.GOALS["cut"]["adjust"] == -0.20
    assert "500 kcal a day" in said["To lose fat"]
    assert "10% over" in said["To build muscle"]
    assert "1.2 to 1.9" in said["What you burn in a day"]
    for g in mx.GOALS.values():
        assert f"{g['protein_per_kg']} g" in said["Protein"]
    assert "25% to 30%" in said["Fat and carbs"]
    assert "1,200 kcal" in said["The lowest we go"] and "1,500" in said["The lowest we go"]
    assert "7,700 kcal" in said["Where your weight is going"]


def test_the_page_and_the_ways_to_it(client):
    page = client.get("/sources")
    assert page.status_code == 200
    html = page.get_data(as_text=True)
    assert "Where our numbers come from" in html and "not medical advice" in html
    assert html.count('rel="noopener"') >= sum(len(i["links"]) for i in everything())
    for path in ("/macros", "/about", "/terms", "/"):
        assert 'href="/sources"' in client.get(path).get_data(as_text=True), path
    assert "/sources" in client.get("/sitemap.xml").get_data(as_text=True)


def test_the_app_says_the_same():
    mobile = pathlib.Path(__file__).resolve().parents[2] / "mobile"
    if not mobile.exists():
        pytest.skip("only the backend is here")
    spec = importlib.util.spec_from_file_location("s", mobile / "scripts" / "make_sources.py")
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    kept = script.OUT.read_text(encoding="utf-8")
    assert kept == script.text(), "Run python mobile/scripts/make_sources.py"
