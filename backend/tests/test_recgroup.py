"""RG1 / RG2: several files that are one recording - joined (linked signals, no copy), read by the reports and the
chain in place of their files, and found by themselves."""
import os

import numpy as np
import pytest

from app.store import Store
from svcore import recgroup

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")
GNC = os.path.join(ROOT, "examples", "gnc_end_to_end", "mission_run.csv")
PARTS = {"6dof": ("6dof.",), "sensors": ("imu.", "gps.", "baro.", "mag.", "airspeed."), "nav": ("ins.", "ekf."),
         "guidance": ("mode", "gdn.", "wp.", "target."), "control": ("ctrl.", "act.", "mix.")}


def _write(path, cols, rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(",".join(cols) + "\n")
        for r in rows:
            f.write(",".join(r) + "\n")


def split_gnc(folder, stem="mission"):
    """The end-to-end example's one file written as five, one per part (the way a simulation often writes them)."""
    lines = open(GNC, encoding="utf-8").read().splitlines()
    head = lines[0].split(",")
    rows = [ln.split(",") for ln in lines[1:]]
    out = []
    for part, pre in PARTS.items():
        keep = [0] + [i for i, n in enumerate(head) if i and n.startswith(pre)]
        p = os.path.join(folder, "%s_%s.csv" % (stem, part))
        step = 1 if part in ("6dof", "control") else 2           # other rates: each file its own clock
        _write(p, [head[i] for i in keep], [[r[i] for i in keep] for r in rows[::step]])
        out.append(p)
    return out


@pytest.fixture()
def opened(tmp_path):
    st = Store()
    paths = split_gnc(str(tmp_path))
    ids = [st.open_file(p).id for p in paths]
    return st, ids


def test_part_labels_and_stem():
    assert recgroup.part_labels(["mission_6dof.csv", "mission_nav.csv"]) == ["6dof", "nav"]
    assert recgroup.part_labels(["6dof_run12.csv", "nav_run12.csv"]) == ["6dof", "nav"]
    assert recgroup.stem_of(["mission_6dof.csv", "mission_nav.csv"]) == "mission"
    assert recgroup.stem_of(["a.csv", "b.csv"]) == ""
    assert recgroup.part_labels(["x.csv", "x.csv"]) == ["part1", "part2"]


def test_joined_recording_links_without_copy(opened):
    st, ids = opened
    st.set_groups([{"id": "gmission", "name": "mission", "members": ids}])
    g = st.get("gmission")
    assert st.describe(g)["format"] == "group" and st.describe(g)["group"]["labels"] == list(PARTS)
    # every signal of every file, under its own name ("time" is the clock, not a signal)
    assert "6dof.lat" in g.run.signals and "ins.lat" in g.run.signals and "ctrl.roll_cmd" in g.run.signals
    t, y = st.signal("gmission/6dof.lat")
    t0, y0 = st.signal(ids[0] + "/6dof.lat")
    assert np.shares_memory(y, y0) and np.array_equal(t, t0)      # the values stay the file's
    ts, _ = st.signal("gmission/gps.lat")
    assert len(ts) < len(t)                                         # each file keeps its own rate
    span = st.describe(g)
    assert span["start"] == pytest.approx(float(t0[0])) and span["end"] == pytest.approx(float(t0[-1]))


def test_a_name_in_two_files_gets_its_part(tmp_path):
    st = Store()
    a, b = tmp_path / "run_nav.csv", tmp_path / "run_gps.csv"
    _write(str(a), ["time", "lat", "speed"], [["0", "1", "5"], ["1", "2", "6"]])
    _write(str(b), ["time", "lat", "fix"], [["0", "1.5", "3"], ["1", "2.5", "3"]])
    ia, ib = st.open_file(str(a)).id, st.open_file(str(b)).id
    st.set_groups([{"id": "g1", "name": "run", "members": [ia, ib]}])
    names = set(st.get("g1").run.signals)
    assert names == {"nav.lat", "gps.lat", "speed", "fix"}


def test_offsets_versions_and_closing(opened):
    st, ids = opened
    st.set_groups([{"id": "g", "name": "m", "members": ids}])
    v0 = st.version("g/6dof.lat")
    st.set_time_offset(ids[0], 2.0)                                  # a file's own shift reaches the joined one
    t, _ = st.signal("g/6dof.lat")
    t0, _ = st.signal(ids[0] + "/6dof.lat")
    assert np.allclose(t, t0) and st.version("g/6dof.lat") != v0
    st.set_time_offset("g", 1.0)                                     # and the joined one's own on top
    assert np.allclose(st.signal("g/6dof.lat")[0], t0 + 1.0)
    st.reload(ids[0])                                                # a file read again is followed
    assert len(st.signal("g/6dof.lat")[1]) == len(st.signal(ids[0] + "/6dof.lat")[1])
    st.remove(ids[1])                                                # closing one of its files closes it
    assert "g" not in st.runs and "g" not in st.groups


def test_set_groups_is_idempotent_undo_and_redo(opened):
    st, ids = opened
    st.set_groups([{"id": "g", "name": "m", "members": ids}])
    run = st.get("g").run
    assert st.set_groups([{"id": "g", "name": "m", "members": ids}]) == []
    assert st.get("g").run is run                                    # nothing made again
    assert st.set_groups([]) == ["g"] and "g" not in st.runs           # Undo
    st.set_groups([{"id": "g", "name": "m", "members": ids}])        # Redo
    assert "g" in st.order
    # members that do not exist, a single member, an id that is a file's: refused
    assert st.set_groups([{"id": "x", "members": ids[:1]}, {"id": ids[0], "members": ids}]) == ["g"]
    assert not st.groups


def test_reports_read_the_group_in_place_of_its_files(opened):
    from app import reportparts
    st, ids = opened
    before = reportparts.scan(st)
    assert len(before["files"]) == 5 and "mission" not in before["chain"]      # each file is checked by the stages it has (GEN 1)
    st.set_groups([{"id": "g", "name": "mission", "members": ids}])
    after = reportparts.scan(st)
    assert [f["id"] for f in after["files"]] == ["g"]
    assert after["chain"] == ["mission"]                             # joined: the whole chain, one recording
    assert st.collapse_groups([ids[0]]) == ["g"]
    # the model file kept beside the files is found for the joined recording
    import shutil
    shutil.copy(os.path.join(os.path.dirname(GNC), "mission_run.model.json"), os.path.join(os.path.dirname(st.get(ids[0]).run.file_path), "mission.model.json"))
    from svcore import chain as ch
    assert ch.find_model_file(st.get("g").run.beside)


def test_suggest_finds_one_recording_and_the_flights(tmp_path):
    st = Store()
    a, b = tmp_path / "A", tmp_path / "B"
    a.mkdir()
    b.mkdir()
    ids_a = [st.open_file(p).id for p in split_gnc(str(a), "scenA")]
    ids_b = [st.open_file(p).id for p in split_gnc(str(b), "scenB")]
    s = st.group_suggestions()
    assert sorted(sorted(g["ids"]) for g in s["groups"]) == sorted([sorted(ids_a), sorted(ids_b)])
    assert {g["name"] for g in s["groups"]} == {"scenA", "scenB"}
    assert len(s["flights"]) == 1 and len(s["flights"][0]) == 2       # the two scenarios: two flights of one kind
    st.set_groups([{"id": "ga", "name": "scenA", "members": ids_a}])
    assert [sorted(g["ids"]) for g in st.group_suggestions()["groups"]] == [sorted(ids_b)]   # a joined one not offered again


def test_suggest_in_one_folder_splits_the_scenarios(tmp_path):
    fs = []
    for sc in "AB":
        for part, names in (("6dof", ["6dof.lat", "6dof.lon"]), ("nav", ["ins.lat", "ins.lon"]), ("ctrl", ["ctrl.roll", "ctrl.roll_cmd"])):
            fs.append({"id": sc + part, "name": "scen_%s_%s.csv" % (sc, part), "path": "/x/scen_%s_%s.csv" % (sc, part),
                       "start": 0, "end": 100, "names": ["time"] + names, "stages": []})
    s = recgroup.suggest(fs)
    assert sorted(g["ids"] for g in s["groups"]) == [["A6dof", "Anav", "Actrl"], ["B6dof", "Bnav", "Bctrl"]]
    # files of different times, or the same signals: never one recording
    fs2 = [{"id": "1", "name": "r_a.csv", "path": "/x/r_a.csv", "start": 0, "end": 10, "names": ["x"], "stages": []},
           {"id": "2", "name": "r_b.csv", "path": "/x/r_b.csv", "start": 50, "end": 60, "names": ["y"], "stages": []},
           {"id": "3", "name": "r_c.csv", "path": "/x/r_c.csv", "start": 0, "end": 10, "names": ["x"], "stages": []}]
    assert recgroup.suggest(fs2)["groups"] == []


def test_two_whole_runs_are_no_parts_of_one_recording():
    """ "2 files look like they go together" was asked of a missile's shot and an aeroplane's flight: shot_17.csv, shot_18.csv."""
    whole = ["sixdof", "navigation", "guidance", "actuators"]
    f = lambda i, name, end, names, stages: {"id": i, "name": name, "path": "/x/" + name, "start": 0, "end": end, "names": names, "stages": stages}      # noqa: E731
    assert recgroup.suggest([f("a", "shot_17.csv", 14, ["p.x", "n.x"], whole), f("b", "shot_18.csv", 230, ["s.lat", "i.lat"], whole + ["control"])])["groups"] == []
    assert recgroup.suggest([f("a", "shot_17.csv", 14, ["p"], []), f("b", "shot_18.csv", 14, ["q"], [])])["groups"] == []
    assert recgroup.suggest([f("a", "bench_a.csv", 100, ["m.lat", "g.x"], whole), f("b", "bench_b.csv", 100, ["s.lat", "i.lat"], whole)])["groups"] == []
    assert len(recgroup.suggest([f("a", "mission_nav.csv", 100, ["n.lat"], ["navigation"]), f("b", "mission_ctrl.csv", 100, ["c.p"], ["control"])])["groups"]) == 1


EXAMPLE = os.path.join(ROOT, "examples", "gnc_split")


def test_the_example_is_three_recordings_of_one_kind():
    from app import reportparts
    st = Store()
    paths = sorted(os.path.join(EXAMPLE, f) for f in os.listdir(EXAMPLE) if f.endswith(".csv"))
    assert len(paths) == 15
    for p in paths:
        st.open_file(p)
    s = st.group_suggestions()
    assert sorted(g["name"] for g in s["groups"]) == ["faults", "gusty", "nominal"]
    assert all(sorted(g["labels"]) == ["6dof", "control", "guidance", "nav", "sensors"] for g in s["groups"])
    assert len(s["flights"]) == 1 and len(s["flights"][0]) == 3
    st.set_groups([{"id": "g" + g["name"], "name": g["name"], "members": g["ids"]} for g in s["groups"]])
    scan = reportparts.scan(st)
    assert sorted(scan["chain"]) == ["faults", "gusty", "nominal"]
    from svcore import chain as ch
    assert ch.find_model_file(st.get("gnominal").run.beside).endswith("nominal.model.json")


def test_the_command_line_joins_them(tmp_path, capsys):
    from signalviewer import cli
    paths = [os.path.join(EXAMPLE, "nominal_%s.csv" % p) for p in PARTS]
    out = tmp_path / "r.html"
    assert cli.main(["report", "--auto", *paths, "--out", str(out)]) == 0
    assert 'joined into one recording "nominal"' in capsys.readouterr().err
    assert cli._report_units(paths, "auto") == [paths] or sorted(cli._report_units(paths, "auto")[0]) == sorted(paths)
    assert cli._report_units(paths, "none") == [[p] for p in paths]
