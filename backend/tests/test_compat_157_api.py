"""BC1 (1.58.0 release check): the backend reads the files Signal Viewer 1.57.0 saved (tests/e2e/data/compat157, made by
the 1.57.0 app) as 1.57.0 did - every session finds its files beside it (relPath) with their saved tags and colours,
and the user templates resolve to the same plots, colours and styles. The 1.57.0 backend's answers are in expect.json
(make_fixtures.py, recorded with it); the UI side is tests/e2e/test_compat_157.py."""
import glob
import json
import os

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)
FIX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tests", "e2e", "data", "compat157")
with open(os.path.join(FIX, "expect.json"), encoding="utf-8") as f:
    EXPECT = json.load(f)


def test_every_1_57_session_restores_its_files_with_their_tags_and_colours():
    names = sorted(os.path.basename(f)[:-10] for f in glob.glob(os.path.join(FIX, "*.svsession")))
    assert names == sorted(EXPECT["restore"])
    for n in names:
        st = client.post("/api/session/load", json={"path": os.path.join(FIX, n + ".svsession")}).json()["state"]
        r = client.post("/api/session/restore", json={"runs": st["runs"]}).json()
        assert not r["missing"], n
        assert sorted([x["name"], x.get("tag"), (x.get("color") or "").upper()] for x in r["restored"]) == EXPECT["restore"][n], n
        for x in r["restored"]:
            client.delete("/api/runs/" + x["id"])


def test_the_1_57_user_templates_resolve_as_they_did():
    data = os.path.join(FIX, "data")
    r = client.post("/api/session/restore", json={"runs": [{"id": "ra", "path": os.path.join(data, "rec_a.csv"), "name": "rec_a.csv"},
                                                             {"id": "rb", "path": os.path.join(data, "rec_b.csv"), "name": "rec_b.csv"}]}).json()
    try:
        for n, want in EXPECT["resolve"].items():
            with open(os.path.join(FIX, "templates", n + ".json"), encoding="utf-8") as f:
                t = json.load(f)
            bind = {s["id"]: ("ra" if i == 0 else "rb") for i, s in enumerate(t["slots"])}
            got = client.post("/api/templates/resolve", json={"template": t, "all": [t], "bind": bind, "chosen": None, "extraTabs": []}).json()
            tabs = [[tb["name"], tb["rows"], tb["cols"], [[[s["sig"], (s.get("color") or "").upper(), s.get("axis"), s.get("state"), s.get("lineStyle")]
                                                           for s in p["signals"]] for p in tb["plots"]]] for tb in got["tabs"]]
            assert {"tabs": tabs, "missing": got["missing"]} == {"tabs": want["tabs"], "missing": want["missing"]}, n
            # 1.57 also named a grid's empty cell ("Engine › ") as left out; that was never a plot, so it is no longer said.
            # Anything else it named must still be named, and nothing new may be.
            assert set(got["dropped"]) <= set(want["dropped"]), n
            assert all(d.rstrip().endswith("›") for d in set(want["dropped"]) - set(got["dropped"])), n
    finally:
        for x in r["restored"]:
            client.delete("/api/runs/" + x["id"])
