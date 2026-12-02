"""CP4 (owner, 2026-11-22: "a good way to throw an interactive plot from the app straight to Confluence, the easiest
way"): Send to Confluence - the page attached and its macro added through Confluence's REST API, against a stand-in
(fake_confluence.py). The token never goes back to the page; a page's link of any form; sent again: a new version of
the attachment, the page left as it is; the errors say what to do."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from fake_confluence import TOKEN, Fake  # noqa: E402

client = TestClient(app)


@pytest.fixture()
def conf(monkeypatch, tmp_path):
    monkeypatch.delenv("SV_OFFLINE", raising=False)
    f = Fake()
    yield f
    f.close()
    client.post("/api/confluence", json={"url": "", "user": "", "token": ""})


@pytest.fixture()
def run(tmp_path):
    p = tmp_path / "bench.csv"
    p.write_text("time,speed\n" + "".join("%g,%g\n" % (i * 0.1, i % 7) for i in range(200)), encoding="utf-8")
    r = client.post("/api/files/open", json={"paths": [str(p)]}).json()["opened"][0]
    yield r
    client.delete(f"/api/runs/{r['id']}")


def _plot(run):
    return {"name": "", "plots": [{"mode": "time", "title": "Speed", "signals": [{"id": f"{run['id']}/speed", "label": "speed",
            "color": "#e33", "width": 1.5, "scale": 1, "offset": 0, "state": False, "tOffset": 0}]}]}


def test_send_to_confluence_attaches_and_adds_the_macro_once(conf, run):
    # not set up: said, with where to set it
    r = client.post("/api/export/confluence", json={"page": conf.url + "/pages/viewpage.action?pageId=4711", "tabs": [_plot(run)]})
    assert r.status_code == 400 and "Settings" in r.json()["detail"]
    s = client.post("/api/confluence", json={"url": conf.url + "/display/ENG/Bench+run+7", "token": TOKEN}).json()
    assert s == {"url": conf.url, "user": "", "hasToken": True, "recent": []}          # the server's address, no token back
    assert TOKEN not in client.get("/api/confluence").text
    assert client.post("/api/confluence/test").json() == {"user": "Dana Tester"}
    # sent, by the page's /display/ link: the attachment, then the HTML macro at the page's end
    body = {"page": conf.url + "/display/ENG/Bench+run+7", "title": "Speed", "tabs": [_plot(run)]}
    out = client.post("/api/export/confluence", json=body).json()
    assert out["page"] == "Bench run 7" and out["added"] and not out["updated"] and out["name"] == "Speed.html"
    assert out["url"] == conf.url + "/display/ENG/Bench+run+7"
    a = conf.attachments["Speed.html"]
    assert b'id="sv-data"' in a["data"] and a["data"].startswith(b"<!doctype html>")
    assert conf.page["version"] == 4 and conf.page["body"].startswith("<p>The bench run.</p>")
    assert '<ac:structured-macro ac:name="html"' in conf.page["body"] and 'data-name="Speed.html"' in conf.page["body"]
    assert 'data-page="4711"' in conf.page["body"]        # copied to another page, it still shows the file from this one
    # sent again (by its pageId link): a new version of the attachment, the page as it was
    again = client.post("/api/export/confluence", json={**body, "page": conf.url + "/pages/viewpage.action?pageId=4711"}).json()
    assert again["updated"] and not again["added"] and a["versions"] == 2 and conf.page["version"] == 4
    # the user macro's way, another plot: its markup in the storage format
    out = client.post("/api/export/confluence", json={**body, "title": "Speed 2", "macro": "user",
                                                       "page": conf.url + "/spaces/ENG/pages/4711/Bench+run+7"}).json()
    assert out["added"] and '<ac:structured-macro ac:name="signalviewer"' in conf.page["body"]
    assert '<ac:parameter ac:name="file">Speed 2.html</ac:parameter>' in conf.page["body"]
    assert [x["title"] for x in client.get("/api/confluence").json()["recent"]][:1] == ["Bench run 7"]


def test_confluence_errors_say_what_to_do(conf, run):
    client.post("/api/confluence", json={"url": conf.url, "token": "wrong"})
    r = client.post("/api/confluence/test")
    assert r.status_code == 400 and "refused the token" in r.json()["detail"]
    client.post("/api/confluence", json={"token": TOKEN})
    r = client.post("/api/export/confluence", json={"page": conf.url + "/pages/viewpage.action?pageId=99", "tabs": [_plot(run)]})
    assert r.status_code == 400 and "no such page" in r.json()["detail"]
    r = client.post("/api/export/confluence", json={"page": "https://example.com/some/thing", "tabs": [_plot(run)]})
    assert r.status_code == 400 and "not a link to a Confluence page" in r.json()["detail"]
    assert client.post("/api/confluence", json={"url": "confluence.example.com"}).status_code == 400
    client.post("/api/confluence", json={"url": "http://127.0.0.1:9/confluence"})
    r = client.post("/api/confluence/test")
    assert r.status_code == 400 and "could not be reached" in r.json()["detail"]


def test_sv_offline_sends_nothing(monkeypatch, conf, run):
    client.post("/api/confluence", json={"url": conf.url, "token": TOKEN})
    monkeypatch.setenv("SV_OFFLINE", "1")
    r = client.post("/api/confluence/test")
    assert r.status_code == 400 and "SV_OFFLINE" in r.json()["detail"] and not conf.calls


def test_confluence_cloud_gets_a_link(monkeypatch, conf, run):
    """Cloud (*.atlassian.net) has neither the HTML macro nor user macros: the page gets a link to the attachment."""
    from app import confluence
    monkeypatch.setattr(confluence, "is_cloud", lambda c: True)
    client.post("/api/confluence", json={"url": conf.url, "token": TOKEN})
    out = client.post("/api/export/confluence", json={"page": "4711", "title": "Speed", "tabs": [_plot(run)]}).json()
    assert out["link"] and out["added"]
    assert '<ri:attachment ri:filename="Speed.html" />' in conf.page["body"] and "ac:structured-macro" not in conf.page["body"]


def test_is_cloud():
    from app import confluence
    assert confluence.is_cloud({"url": "https://acme.atlassian.net/wiki"})
    assert not confluence.is_cloud({"url": "https://confluence.acme.local"})


def test_where_on_the_page(conf, run):
    """CP6 (owner, 2026-11-22: "how do I control where on the page it goes?"): under a heading the user picks, or in
    place of a marker the page holds ([[signalviewer]] / [[signalviewer: its title]]) - the marker wins, no question."""
    client.post("/api/confluence", json={"url": conf.url, "token": TOKEN})
    conf.page["body"] = "<h2>Setup</h2><p>rig</p><h3>Sensors</h3><p>s</p><h2>Results</h2><p>r</p><p>[[signalviewer: Speed]]</p><h2>Notes</h2>"
    o = client.post("/api/confluence/outline", json={"page": "4711", "title": "Other"}).json()
    assert o["page"] == "Bench run 7" and not o["shows"] and o["marker"] is None
    assert [h["text"] for h in o["headings"]] == ["Setup", "Sensors", "Results", "Notes"]
    assert client.post("/api/confluence/outline", json={"page": "4711", "title": "Speed"}).json()["marker"] == "[[signalviewer: Speed]]"
    # under "Setup": after its section (its sub-heading Sensors too), before Results
    client.post("/api/export/confluence", json={"page": "4711", "title": "Other", "where": "after:0", "tabs": [_plot(run)]})
    b = conf.page["body"]
    assert b.index("<p>s</p>") < b.index('data-name="Other.html"') < b.index("<h2>Results</h2>")
    # the marker: replaced (its paragraph), whatever "where" says
    client.post("/api/export/confluence", json={"page": "4711", "title": "Speed", "where": "end", "tabs": [_plot(run)]})
    b = conf.page["body"]
    assert "[[signalviewer" not in b and b.index("<p>r</p>") < b.index('data-name="Speed.html"') < b.index("<h2>Notes</h2>")
    assert client.post("/api/confluence/outline", json={"page": "4711", "title": "Speed"}).json()["shows"]


def test_send_the_whole_report(conf, run):
    """TB2 (owner, 2026-12-02): the written report - text and plots, the page its .html file is - attached to the
    Confluence page and shown in one frame there; where as for a plot (a marker wins); sent again, the page stays."""
    client.post("/api/confluence", json={"url": conf.url, "token": TOKEN})
    plots = {"kind": "plots", "plots": [_plot(run)["plots"][0]]}
    body = {"page": "4711", "title": "Bench report", "text": "# Bench report\n\nThe run was calm.\n\n\u27e60\u27e7",
            "items": [plots], "replay": {"t": 0}}
    out = client.post("/api/export/confluence/report", json=body).json()
    assert out["added"] and out["name"] == "Bench report.html"
    page = conf.attachments["Bench report.html"]["data"]
    assert page.startswith(b"<!doctype html>") and b"The run was calm." in page and b'id="sv-data"' in page
    assert b'class="replay"' not in page and b'class="live"' not in page      # no play bar of its own inside Confluence
    assert 'data-name="Bench report.html"' in conf.page["body"] and "height:980px" in conf.page["body"]
    v = conf.page["version"]
    again = client.post("/api/export/confluence/report", json=body).json()
    assert again["updated"] and not again["added"] and conf.page["version"] == v
    # nothing to send, a LaTeX report, no page: said what to do
    r = client.post("/api/export/confluence/report", json={**body, "text": "  "})
    assert r.status_code == 400 and "Report panel" in r.json()["detail"]
    r = client.post("/api/export/confluence/report", json={**body, "text": "\\documentclass{article}\n\\begin{document}x\\end{document}"})
    assert r.status_code == 400 and "LaTeX" in r.json()["detail"]
    assert client.post("/api/export/confluence/report", json={**body, "page": ""}).status_code == 400
