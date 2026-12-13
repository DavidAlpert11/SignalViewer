"""AG12: what the user sees in the app now, read from the app's own record of its work (autosave.json)."""
import json
import os

from signalviewer.cli import main

CSV = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "examples", "report_demo", "mission_ref.csv"))


def test_view_tells_the_files_tabs_time_shown_cursor_and_notes(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    assert main(["view"]) == 1                                       # no work yet: said, with what to do
    assert "open a file" in capsys.readouterr().err
    d = tmp_path / ".signalviewer"
    d.mkdir()
    sig = lambda n: {"sig": f"r1/{n}", "color": "#000", "width": 1, "scale": 1, "offset": 0}   # noqa: E731
    state = {"ws": {"activeTab": "t2", "notes": [{"id": "n1", "t": 182.5, "text": "the drop"}], "tabs": [
        {"id": "t1", "name": "Speed", "linkX": True, "plots": [{"id": "p1", "title": "", "signals": [sig("ctrl.speed [m/s]")]}]},
        {"id": "t2", "name": "Altitude", "linkX": True, "plots": [{"id": "p2", "title": "Alt", "signals": [sig("ctrl.alt [m]"), sig("ctrl.alt_cmd [m]")]},
                                                                  {"id": "p3", "title": "", "signals": []}]}]},
             "runs": [{"id": "r1", "path": CSV, "name": "mission_ref.csv"}], "derived": [],
             "view": {"ranges": {"t2": [170, 200]}, "cursor": {"on": True, "dual": False, "t1": 181.0, "t2": None}},
             "sessionPath": "/w/flight.svsession", "unsaved": True}
    (d / "autosave.json").write_text(json.dumps(state), encoding="utf-8")
    assert main(["view", "--json"]) == 0
    v = json.loads(capsys.readouterr().out)
    assert not v["running"] and v["session"] == "/w/flight.svsession" and v["unsaved"]
    act = [t for t in v["tabs"] if t["active"]][0]
    assert act["name"] == "Altitude" and len(act["plots"]) == 1 and act["plots"][0]["shown"] == [170, 200]
    assert act["plots"][0]["signals"][0] == {"signal": "ctrl.alt [m]", "file": CSV}
    assert v["cursor"] == {"t1": 181.0} and v["notes"][0]["text"] == "the drop"
    # the ready next step runs as it is: the numbers of the plot on screen, in the time shown
    cmd = v["next"][0]
    assert "--t0 170 --t1 200" in cmd
    assert main(["stats", CSV, "--signals", "ctrl.alt [m],ctrl.alt_cmd [m]", "--t0", "170", "--t1", "200", "--json"]) == 0
    capsys.readouterr()
    assert main(["view"]) == 0
    out = capsys.readouterr().out
    assert "> tab 2: Altitude" in out and "cursor: t1 = 181 s" in out and "note at 182.5 s" in out
