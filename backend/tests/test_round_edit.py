"""RN-2 (owner, 2026-12-23: "once I define what to run, show a table of the parameters that are about to run, and maybe
let the user edit it"): the round about to be sent as a table - what is shown is what runs, for every way a round is
chosen; the user's changes are this round's only; nothing is written by looking."""
import json
import os

import pytest
from study_clock import no_waiting  # noqa: F401
from fastapi.testclient import TestClient

from app.main import app
from svcore import launcher as L
from svcore import loop, round_edit
from svcore import study as S
from test_launcher_by_number import _case

client = TestClient(app)


def _edit(s, change):
    d = json.loads(open(s.path, encoding="utf-8").read())
    change(d)
    with open(s.path, "w", encoding="utf-8") as f:
        json.dump(d, f)
    return S.load(s.path)


def _tree(folder):
    out = {}
    for b, _d, fs in os.walk(folder):
        for f in fs:
            p = os.path.join(b, f)
            out[p] = open(p, "rb").read()
    return out


def _values(rows):
    return [{**r["values"], "n": r["n"]} for r in rows if not r.get("off")]


def _sent(s, k):
    r = next(x for x in S.load(s.path).history if x.round == k)
    return [{**p.values, "n": p.extra["run_index"]} for p in r.proposals]


def _with(s, t, **edits):
    """The user's changes, as the page writes them."""
    return _edit(s, lambda d: d.setdefault("next", {}).update(edited_runs={"round": t["round"], "proposal": t["proposal"], **edits}))


@pytest.mark.parametrize("strategy", [None, "near", "pool", "genetic", "external", "manual"])
def test_the_runs_shown_are_the_runs_sent(tmp_path, strategy):
    s = _case(tmp_path, "bin_xml")
    k = 1
    if strategy:
        loop.run_round(s)
        k = 2

        def choose(d):
            n = d.setdefault("next", {})
            n["strategy"] = strategy
            n["batch"] = 3
            if strategy == "manual":
                n["manual"] = {"envelope": {"azimuth": "30, 50"}, "pick": {"how": "first", "n": 2}}
        s = _edit(s, choose)
    before = _tree(s.folder)
    t = loop.round_table(S.load(s.path))
    if strategy == "external":                       # looking never runs the user's program: it is asked by a press
        assert t["kind"] == "ask" and not t["rows"]
        assert _tree(s.folder) == before
        t = loop.round_table(S.load(s.path), ask=True)
        before = _tree(s.folder)
        assert loop.round_table(S.load(s.path))["rows"] == t["rows"]          # kept: the same answer again
    assert t["kind"] == "new" and t["round"] == k and t["rows"] and t["editable"] and not t["problems"]
    pv = loop.command_preview(S.load(s.path), k, "next", t["rows"][-1]["n"])["runs"][0]
    assert _tree(s.folder) == before                 # nothing written, saved or started
    out = loop.run_round(S.load(s.path), shown=t["proposal"])
    assert out["round"] == k and _sent(s, k) == _values(t["rows"])
    assert pv["command"][2:] == next(x["command"] for x in [L.commands_of(S.load(s.path), S.load(s.path).history[-1],
                                                                           [S.load(s.path).history[-1].proposals[-1]])["runs"][0]])[2:]


def test_changed_unticked_and_added_runs_are_what_runs_and_the_next_round_learns_from_them(tmp_path):
    s = _case(tmp_path, "bin_xml")
    t = loop.round_table(s)
    a, b, c = (t["rows"][i]["n"] for i in range(3))
    extra = {**t["rows"][3]["values"], "azimuth": 77}
    s = _with(s, t, set={str(a): {"azimuth": 42}}, off=[b], add=[{"values": extra}])
    e = loop.round_table(S.load(s.path))
    assert e["proposal"] == t["proposal"] and e["counts"] == {"runs": t["total"], "sets": 5, "changed": 1, "added": 1, "off": 1}
    # 5 different combinations go, of 4 before: the changed run and the added one are one each, and of 90 / 1250 nothing is left (its other wind is unticked)
    assert t["counts"]["sets"] == 4
    assert e["rows"][0]["changed"] == ["azimuth"] and e["rows"][1]["off"] and e["rows"][-1]["added"] and e["rows"][-1]["n"] == t["total"] + 1
    assert " azimuth 42 " in loop.command_preview(S.load(s.path), 1, "next", a)["runs"][0]["command_text"].replace("scen.xml:azimuth", "azimuth") + " "
    env = S.load(s.path).search
    out = loop.run_round(S.load(s.path), shown=t["proposal"])
    now = S.load(s.path)
    assert _sent(s, 1) == _values(e["rows"]) and out["status"]["counts"]["done"] == t["total"]
    assert {(p.values["azimuth"], p.values["distance"]) for p in now.history[0].proposals} == {(42, 1250), (40, 2250), (140, 750), (20, 1500), (77, 2250)}
    assert {p.values["azimuth"] for p in now.history[0].proposals} >= {42, 77} and c in [x["n"] for x in _sent(s, 1)]
    assert now.history[0].extra["edited"] == {"changed": 1, "added": 1, "off": 1}
    d = json.loads(open(s.path).read())
    assert "edited_runs" not in d["next"] and now.search == env        # this round's only; the envelope as it was
    for how in ("near", "genetic", "pool"):
        s2 = _edit(S.load(s.path), lambda x, h=how: x["next"].update(strategy=h))
        nxt = loop.round_table(s2)
        assert nxt["kind"] == "new" and nxt["rows"][0]["n"] == t["total"] + 2 and not nxt["stale"], how
    assert loop.run_round(S.load(s.path))["round"] == 2


def test_changes_made_on_another_proposal_are_not_used_and_said(tmp_path):
    s = _case(tmp_path, "bin_xml")
    t = loop.round_table(s)
    s = _with(s, t, set={str(t["rows"][0]["n"]): {"azimuth": 42}})
    s = _edit(s, lambda d: d["start"].update(pick={"how": "first", "n": 2}))
    e = loop.round_table(s)
    assert e["stale"] == 1 and e["counts"]["changed"] == 0 and e["proposal"] != t["proposal"]
    with pytest.raises(L.LauncherError, match="not the ones the table showed"):       # the page still showed the old one
        loop.run_round(S.load(s.path), shown=t["proposal"])
    assert not S.load(s.path).history
    loop.run_round(S.load(s.path), shown=e["proposal"])
    assert _sent(s, 1) == _values(e["rows"]) and "edited_runs" not in S.load(s.path).next.extra


@pytest.mark.parametrize("change, said", [
    ({"set": {"1": {"azimuth": "north"}}}, "Run 1: azimuth takes a number, not 'north'"),
    ({"set": {"2": {"wind": None}}}, "Run 2: wind has no value"),
    ({"add": [{"values": {}}]}, "has no value"),
    ({"off": list(range(1, 100))}, "No run is ticked")])
def test_a_wrong_run_is_refused_with_its_number(tmp_path, change, said):
    s = _case(tmp_path, "bin_xml")
    t = loop.round_table(s)
    s = _with(s, t, **change)
    if "off" not in change:
        assert loop.round_table(s)["problem_count"] == 1
    with pytest.raises(L.LauncherError, match=said):
        loop.run_round(s)
    assert not S.load(s.path).history


def test_the_same_run_twice_is_refused(tmp_path):
    s = _case(tmp_path, "bin_xml")
    t = loop.round_table(s)
    s = _with(s, t, add=[{"values": t["rows"][2]["values"]}])
    assert loop.round_table(s)["problems"] == [{"n": t["total"] + 1, "at": t["total"], "code": "same", "other": 3}]
    with pytest.raises(L.LauncherError, match="is the same as run 3"):
        loop.run_round(s)


def test_a_failed_round_can_be_changed_and_takes_its_own_place(tmp_path):
    s = _case(tmp_path, "bin_xml")
    good = list(s.launcher.submit)
    s = _edit(s, lambda d: d["launcher"]["submit"].__setitem__(1, "nothere.py"))
    assert any("nothere.py" in p for p in loop.command_preview(s)["problems"])
    with pytest.raises(loop.NotReady):               # a program that is not there: nothing is sent, no round is made
        loop.run_round(s)
    assert not S.load(s.path).history
    with open(os.path.join(s.folder, "bin", "fails.py"), "w", encoding="utf-8") as f:
        f.write("raise SystemExit('no licence')\n")
    s = _edit(s, lambda d: d["launcher"]["submit"].__setitem__(1, "fails.py"))
    with pytest.raises(L.LauncherError, match="No run of round 1"):
        loop.run_round(s)
    s = _edit(s, lambda d: d["launcher"].update(submit=good))
    sent = loop.round_table(s, "sent")
    assert sent["total"] == 8 and {r["run"]["state"] for r in sent["rows"]} == {"failed"} and sent["again"] == 8
    t = loop.round_table(s)
    assert t["kind"] == "again" and t["round"] == 1
    s = _with(s, t, off=[2])
    loop.run_round(S.load(s.path))
    now = S.load(s.path)
    assert len(now.history) == 1 and [p.extra["run_index"] for p in now.history[0].proposals] == [1, 3, 4, 5, 6, 7, 8]
    done = loop.round_table(now, "sent", limit=3, offset=3)
    assert done["total"] == 7 and len(done["rows"]) == 3 and all(r["run"]["state"] == "done" for r in done["rows"])
    assert loop.round_table(now, "sent", only="failed")["total"] == 0


def test_an_exact_list_of_runs_is_a_round_by_hand(tmp_path):
    s = _case(tmp_path, "bin_xml")
    v = loop.round_table(s)["rows"][0]["values"]
    r = loop.propose(S.load(s.path), manual={"runs": [{"values": {**v, "azimuth": 12, "wind": 3}}, {"values": {**v, "azimuth": 13}}]})
    assert r["runs"] == 2 and [x["azimuth"] for x in _sent(s, 1)] == [12, 13] and [x["n"] for x in _sent(s, 1)] == [1, 2]
    with pytest.raises(L.LauncherError, match="Run 2 is the same as run 1"):
        loop.propose(_edit(s, lambda d: d.update(history=[])), manual={"runs": [{"values": v}, {"values": v}]})
    with pytest.raises(L.LauncherError, match="gust is no input"):
        loop.propose(S.load(s.path), manual={"runs": [{"values": {**v, "gust": 1}}]})


def test_monte_carlo_seeds_are_a_column_and_stay_whole(tmp_path):
    s = _case(tmp_path, "own_format")
    t = loop.round_table(s)
    seed = next(c["name"] for c in t["columns"] if c["seed"])
    s = _with(s, t, set={"1": {seed: 900}})
    loop.write_next(s)                               # what is sent, without running it
    s = S.load(s.path)
    assert _sent(s, 1)[0][seed] == 900 and isinstance(_sent(s, 1)[0][seed], int)
    s2 = _case(tmp_path / "b", "own_format")
    s2 = _with(s2, loop.round_table(s2), set={"1": {seed: 1.5}})
    assert loop.round_table(s2)["problems"][0]["code"] == "whole"


def test_a_huge_round_is_paged_and_not_edited(tmp_path):
    s = _edit(_case(tmp_path, "bin_xml"), lambda d: (d["start"].update(pick={"how": "all"}),
                                                     d["search"]["params"].update(azimuth={"text": "0:0.01:300"}, distance={"text": "1500, 2000"})))
    t = loop.round_table(s, offset=100, limit=50)
    assert t["total"] == 30001 * 2 * 2 and t["shown"] == round_edit.BUILD_CAP and not t["editable"]
    assert len(t["rows"]) == 50 and t["rows"][0]["n"] == 101 and t["counts"]["runs"] == t["total"]


def test_a_csv_out_and_in_again(tmp_path):
    s = _case(tmp_path, "bin_xml")
    t = loop.round_table(s)
    out = str(tmp_path / "runs.csv")
    req = {"study": json.loads(open(s.path).read()), "study_path": s.path, "path": out}
    assert client.post("/api/sweeps/round/export", json=req).json()["rows"] == 8
    lines = open(out).read().splitlines()
    assert lines[0].split(",")[0] == "run" and set(lines[0].split(",")[1:]) == {"azimuth", "distance", "wind", "command"}
    again = client.post("/api/sweeps/round/import", json=req).json()["edits"]
    assert again == {"round": 1, "proposal": t["proposal"]}                       # nothing changed: no change
    az = lines[0].split(",").index("azimuth")
    row = lines[1].split(",")
    row[az] = "42"
    new = lines[2].split(",")
    new[0], new[az] = "", "55"
    open(out, "w").write("\n".join([lines[0], ",".join(row), *lines[3:], ",".join(new)]) + "\n")
    e = client.post("/api/sweeps/round/import", json=req).json()["edits"]
    assert e["set"] == {"1": {"azimuth": 42}} and e["off"] == [2] and e["add"][0]["values"]["azimuth"] == 55
    s = _with(s, t, **{k: v for k, v in e.items() if k in ("set", "off", "add")})
    assert loop.round_table(s)["counts"]["runs"] == 8
    # a file of the user's own: no run column, ; between the values, the names in any case
    open(out, "w").write("Azimuth;Distance;Wind\n10;1500;0\n20;1500;0\n")
    e = client.post("/api/sweeps/round/import", json=req).json()["edits"]
    assert len(e["off"]) == 6
    for text, said in (("azimuth,distance\n1,2\n", "Line 1: there is no column wind"), ("azimuth,distance,wind,gust\n1,2,3,4\n", "Line 1: gust is no input"),
                       ("azimuth,distance,wind\n1,2,3\n1,2\n", "Line 3 has 2 values"), ("azimuth,distance,wind\n", "has no runs")):
        open(out, "w").write(text)
        r = client.post("/api/sweeps/round/import", json=req)
        assert r.status_code == 409 and said in r.json()["detail"], r.text


def test_the_written_files_are_the_runs_shown(tmp_path):
    s = _case(tmp_path, "bin_xml")
    t = loop.round_table(s)
    s = _with(s, t, off=[1])
    r = client.post("/api/sweeps/next-runs", json={"study_path": s.path, "write": True, "as_shown": True})
    assert r.status_code == 200, r.text
    assert r.json()["counts"]["runs"] == 7 and _sent(s, 1) == [x for x in _values(t["rows"]) if x["n"] != 1]
    assert len(open(os.path.join(s.folder, r.json()["files"][0])).read().splitlines()) == 8


def test_the_routes_answer_the_page(tmp_path):
    s = _case(tmp_path, "bin_xml")
    d = json.loads(open(s.path).read())
    r = client.post("/api/sweeps/round", json={"study": d, "study_path": s.path, "limit": 2})
    assert r.status_code == 200 and len(r.json()["rows"]) == 2 and r.json()["total"] == 8
    d["launcher"]["submit"] = []                                                  # no command yet: the runs are known all the same
    assert client.post("/api/sweeps/round", json={"study": d}).json()["total"] == 8
    d["shared"], d["search"] = [], {"params": {}}
    none = client.post("/api/sweeps/round", json={"study": d}).json()
    assert none["kind"] == "none" and "varies no parameter" in none["error"]
    pv = client.post("/api/sweeps/launcher/commands", json={"study_path": s.path, "view": "next", "run": 3}).json()
    assert pv["runs"][0]["run_index"] == 3 and pv["program"]["found"] is True and pv["program"]["path"].endswith("program.py")


def test_a_template_of_the_study_has_no_changes_of_one_round(tmp_path):
    from svcore import study_templates
    s = _case(tmp_path, "bin_xml")
    s = _with(s, loop.round_table(s), off=[1])
    assert "edited_runs" not in study_templates._strip(json.loads(open(s.path).read()))["next"]


def test_the_study_file_with_changes_fits_its_schema(tmp_path):
    jsonschema = pytest.importorskip("jsonschema")
    s = _case(tmp_path, "bin_xml")
    t = loop.round_table(s)
    s = _with(s, t, set={"1": {"azimuth": 42}}, off=[2], add=[{"values": t["rows"][0]["values"]}])
    schema = json.load(open(os.path.join(os.path.dirname(__file__), "..", "..", "docs", "dev", "study.schema.json"), encoding="utf-8"))
    jsonschema.validate(json.loads(open(s.path).read()), schema)


def test_several_tables_with_names_of_their_own(tmp_path):
    from test_loop import _my_study
    path = _my_study(tmp_path)
    t = loop.round_table(S.load(path), limit=500)
    assert len(t["tables"]) == 3 and t["total"] == len(t["rows"])
    names = {c["name"]: c for c in t["columns"]}
    assert set(names["mass"]["tables"]) == {"B"} and set(names["Kp"]["tables"]) == {"A", "B", "C"}
    b = next(r for r in t["rows"] if r["table"] == "B")
    s = _with(S.load(path), t, set={str(b["n"]): {"Kp": 4.5}}, off=[1], add=[{"table": "C", "values": {**next(r for r in t["rows"] if r["table"] == "C")["values"], "Kp": 3.3}}])
    shown = loop.round_table(s, limit=500)
    assert not shown["problems"] and loop.round_table(s)["counts"]["runs"] == t["total"]
    out = loop.run_round(s, shown=t["proposal"])
    s = S.load(path)
    assert out["status"]["counts"]["done"] == t["total"]
    maps = {x.id: x.rename for x in s.tables}
    sent = {p.extra["run_index"]: (p.table, {maps[p.table].get(c, c): v for c, v in p.values.items()}) for p in s.history[0].proposals}
    assert sent == {r["n"]: (r["table"], r["values"]) for r in shown["rows"] if not r.get("off")}
    assert sent[b["n"]][1]["Kp"] == 4.5 and sent[t["total"] + 1][0] == "C"


def test_design_choices_keep_their_empty_cells(tmp_path):
    s = _case(tmp_path, "options")
    t = loop.round_table(s, limit=500)
    assert t["kind"] == "new" and any(None in r["values"].values() for r in t["rows"]) and not t["problems"]
    r = next(r for r in t["rows"] if None in r["values"].values())
    col = next(c for c, v in r["values"].items() if isinstance(v, float) and v)
    e = loop.round_table(_with(s, t, set={str(r["n"]): {col: r["values"][col] * 1.01}}))
    assert not e["problems"] and e["counts"]["changed"] == 1
