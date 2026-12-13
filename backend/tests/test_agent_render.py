"""AG10: a saved session's report made without a window (`render`) - the app's own page run headless on a private
server. The server's part (the job, the answer, nothing of the user's written) always; the whole way through only
where a browser and a built UI are (frontend/dist: `npm run build`)."""
import json
import os

import pytest
from fastapi.testclient import TestClient

from signalviewer import browser
from signalviewer.cli import main

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")
CSV = os.path.abspath(os.path.join(ROOT, "examples", "report_demo", "mission_ref.csv"))


def session(tmp_path, runs=None):
    sig = lambda n: {"sig": f"r1/{n}", "color": "#0072B2", "width": 1.5, "scale": 1, "offset": 0}   # noqa: E731
    tabs = [{"id": "t1", "name": "Altitude", "rows": 1, "cols": 1, "active": 0, "linkX": True,
             "plots": [{"id": "p1", "title": "Altitude", "signals": [sig("ctrl.alt_cmd [m]"), sig("ctrl.alt [m]")]}]},
            {"id": "t2", "name": "Attitude", "rows": 1, "cols": 1, "active": 0, "linkX": True,
             "plots": [{"id": "p2", "title": "Roll", "signals": [sig("ctrl.roll [deg]")]}]}]
    doc = "# Mission check\n\nThe altitude followed its command.\n\n[[Altitude]]\n\nHighest: {{ max(ctrl.alt) }}\n"
    s = {"format": "signalviewer-session", "version": 3, "ws": {"tabs": tabs, "activeTab": "t1", "report": {"doc": {"v": 1, "text": doc}}},
         "runs": runs or [{"id": "r1", "path": CSV, "name": "mission_ref.csv", "importSettings": {}, "timeOffset": 0}],
         "derived": [], "ui": {}}
    p = tmp_path / "work.svsession"
    p.write_text(json.dumps(s), encoding="utf-8")
    return str(p)


def test_a_private_server_answers_the_job_and_writes_nothing_of_the_users(tmp_path, monkeypatch):
    from app import common
    from app.main import app
    job = tmp_path / "job.json"
    job.write_text(json.dumps({"session": "s.svsession", "out": "o.html", "format": "html"}), encoding="utf-8")
    c = TestClient(app)
    assert c.get("/api/render/job").status_code == 404           # an app a person opened makes no file
    monkeypatch.setenv("SV_RENDER_JOB", str(job))
    assert c.get("/api/render/job").json()["out"] == "o.html"
    before = os.path.getmtime(common.AUTOSAVE) if os.path.exists(common.AUTOSAVE) else None
    assert c.post("/api/autosave", json={"ws": {"tabs": []}}).json() == {"ok": True}
    assert (os.path.getmtime(common.AUTOSAVE) if os.path.exists(common.AUTOSAVE) else None) == before
    assert c.get("/api/autosave").json() == {"state": None}      # the user's last work is not opened either
    assert c.post("/api/render/done", json={"ok": True, "path": "o.html"}).json() == {"ok": True}
    assert json.loads((tmp_path / "job.result.json").read_text(encoding="utf-8"))["path"] == "o.html"


def test_wrong_requests_are_said_before_anything_starts(tmp_path, capsys):
    s = session(tmp_path)
    assert main(["render", str(tmp_path / "none.svsession"), "--out", str(tmp_path / "a.html")]) != 0
    assert main(["render", s, "--out", str(tmp_path / "a.txt")]) != 0
    assert main(["render", s, "--out", str(tmp_path / "a.pdf"), "--tab", "1"]) != 0
    err = capsys.readouterr().err
    assert "No such session" in err and ".html" in err


whole_way = pytest.mark.skipif(browser.find() is None or not os.path.isfile(os.path.join(ROOT, "frontend", "dist", "index.html")),
                               reason="needs a Chrome / Edge / Chromium and the built UI (cd frontend && npm run build)")


@whole_way
def test_the_sessions_report_and_a_tab_are_made_as_the_app_makes_them(tmp_path, capsys):
    s = session(tmp_path)
    out = tmp_path / "report.html"
    assert main(["render", s, "--out", str(out), "--check", "--json"]) == 0
    d = json.loads(capsys.readouterr().out)
    assert d["check"]["ok"] and d["missingFiles"] == 0 and not d["problems"]
    page = out.read_text(encoding="utf-8")
    assert "Mission check" in page and "The altitude followed its command." in page and "121.1" in page
    assert main(["render", s, "--out", str(tmp_path / "roll.html"), "--tab", "Attitude", "--json"]) == 0
    assert "Roll" in (tmp_path / "roll.html").read_text(encoding="utf-8")
    assert main(["render", s, "--out", str(tmp_path / "x.html"), "--tab", "9"]) == 1
    assert "1. Altitude, 2. Attitude" in capsys.readouterr().err
    assert main(["render", s, "--out", str(tmp_path / "report.docx"), "--json"]) == 0
    assert (tmp_path / "report.docx").stat().st_size > 10_000


@whole_way
def test_a_file_the_session_cannot_find_is_said(tmp_path, capsys):
    s = session(tmp_path, runs=[{"id": "r1", "path": str(tmp_path / "gone.csv"), "name": "gone.csv", "importSettings": {}, "timeOffset": 0}])
    assert main(["render", s, "--out", str(tmp_path / "r.html"), "--json"]) == 1      # made, but not whole
    d = json.loads(capsys.readouterr().out)
    assert d["missingFiles"] == 1 and any("ctrl.alt" in p for p in d["problems"]) and os.path.isfile(d["out"])
