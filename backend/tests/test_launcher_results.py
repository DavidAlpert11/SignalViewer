"""EV3: the results folder and matching (svcore/launcher.py) - where the runs write (a folder and a pattern, any file
names, one row or many per file), emptied before a round (ask / always / never; only a folder inside the study's
folder), and each row given to its run: its {{results_file}} -> the run's id in the file name -> a run_id column ->
the inputs within match_tol. Rows that match no run are kept (matched = 0) and counted. The owner's shape:
statistics_1.csv, statistics_2.csv ... with Kp,Ki,Kd,wind,overshoot,...,run_id - the program's own run_id."""
import json
import os
import sys

import pandas as pd
import pytest
from study_clock import no_waiting  # noqa: F401

from svcore import launcher as L
from svcore import loop
from svcore import study as S

COLS = "Kp,Ki,Kd,wind,overshoot,settling_time,motor_sat,energy,phase_margin,run_id"


def _study(tmp, **results):
    d = {"version": 1, "name": "pid", "tables": [{"id": "T1", "paths": ["next/round_*/collected_T1.csv"],
                                                  "roles": {"overshoot": "output", "energy": "output"},
                                                  "objective": {"expr": "energy", "sense": "min"}}],
         "shared": [{"name": "Kp"}, {"name": "Ki"}], "search": {"params": {"Kp": {"text": "1, 2"}, "Ki": {"text": "0.1:0.1:0.3"}}},
         "start": {"grid": 2, "scenarios": {"T1": {"wind": [0, 5]}}, "pick": {"how": "all"}},
         "launcher": {"submit": [sys.executable, "-c", "pass", "{{params_file}}"], "submit_mode": "run", "local_workers": 1,
                      "params_template": '{"run_id": "{{run_id}}", "Kp": {{Kp}}, "Ki": {{Ki}}, "wind": {{wind}}, "out": "{{results_file}}"}',
                      "params_name": "{{table}}/{{run_id}}.json",
                      "results": {"dir": "{{round_dir}}/results", "pattern": "*.csv", **results}}}
    path = tmp / "pid.svstudy.json"
    path.write_text(json.dumps(d))
    s = S.load(str(path))
    loop.start_round(s)
    return S.load(str(path))


def _props(s):
    return s.history[-1].proposals


def _row(p, i, kd=0.5, rnd=None):
    v = dict(p.values)
    f = (lambda x: round(x, rnd)) if rnd is not None else (lambda x: x)
    return f"{f(v['Kp'])},{f(v['Ki'])},{kd},{v['wind']},{i * 0.5},{i},0,{10 + i},50,{i}\n"


def _collected(s):
    return pd.read_csv(os.path.join(L.round_dir(s, s.history[-1]), "collected_T1.csv"))


def test_the_folder_and_the_file_of_a_run(tmp_path):
    s = _study(tmp_path)
    rdir = L.round_dir(s, s.history[-1])
    p = _props(s)[0]
    assert L.results_dir(s, "T1", 1) == os.path.join(rdir, "results")
    assert L.results_file(s, "T1", p.run_id, 1) == os.path.join(rdir, "results", p.run_id + ".csv")
    s.launcher.results.extra["pattern"] = "statistics_*.csv"
    assert L.results_file(s, "T1", p.run_id, 1) == os.path.join(rdir, "results", f"statistics_{p.run_id}.csv")
    L.submit(s, dry_run=True)
    params = json.load(open(os.path.join(rdir, "T1", p.run_id + ".json")))
    assert params["out"] == os.path.join(rdir, "results", f"statistics_{p.run_id}.csv")


def test_statistics_files_with_the_programs_own_run_id(tmp_path):
    """statistics_1.csv, statistics_2.csv ...: names and run_ids of the program's own - matched by the inputs."""
    s = _study(tmp_path)
    res = os.path.join(L.round_dir(s, s.history[-1]), "results")
    os.makedirs(res)
    props = _props(s)
    assert len(props) == 12                                  # 2 Kp x 3 Ki x 2 wind
    for i, p in enumerate(props, 1):
        with open(os.path.join(res, f"statistics_{i}.csv"), "w") as f:
            f.write(COLS + "\n" + _row(p, i))
    st = L.status(s)
    assert st["counts"]["done"] == 12 and st["unmatched"] == 0 and st["duplicates"] == 0
    df = _collected(s)
    assert len(df) == 12 and "matched" not in df.columns
    assert sorted(df["program_run_id"]) == list(range(1, 13))           # the program's own ids kept beside the study's
    assert set(df["run_id"]) == {p.run_id for p in props}
    one = df[df["run_id"] == props[4].run_id].iloc[0]
    assert one["energy"] == 15 and one["Kp"] == props[4].values["Kp"]


def test_one_merged_file_of_many_rows(tmp_path):
    """A wrapper (or a merge program) wrote ONE file with every run: each row matched by its run_id column, the rest
    by inputs; a row of no run is kept (matched = 0) and counted; a second row of the same run in the same file is a
    second sample of it (B3: kept - a Monte Carlo run writes a row per sample), not a duplicate."""
    s = _study(tmp_path)
    res = os.path.join(L.round_dir(s, s.history[-1]), "results")
    os.makedirs(res)
    props = _props(s)
    lines = [COLS]
    for i, p in enumerate(props[:6], 1):                    # these name the study's run_id
        lines.append(_row(p, i).rstrip("\n").rsplit(",", 1)[0] + "," + p.run_id)
    for i, p in enumerate(props[6:], 7):                    # these: inputs only
        lines.append(_row(p, i).rstrip("\n"))
    lines.append("9,9,9,0,1,1,0,1,50,99")                   # a run nobody asked for
    lines.append(_row(props[7], 30).rstrip("\n"))           # props[7] again: its second sample
    with open(os.path.join(res, "all_runs.csv"), "w") as f:
        f.write("\n".join(lines) + "\n")
    st = L.status(s)
    assert st["counts"]["done"] == 12 and st["unmatched"] == 1 and st["duplicates"] == 0
    df = _collected(s)
    assert len(df) == 14 and df["matched"].sum() == 13
    assert list(df[df["run_id"] == props[7].run_id]["settling_time"]) == [8, 30]       # both, in the file's order
    stray = df[df["matched"] == 0].iloc[0]
    assert stray["Kp"] == 9 and pd.isna(stray["run_id"]) and stray["program_run_id"] == 99


def test_rounded_inputs_within_the_tolerance(tmp_path):
    """The program wrote its inputs rounded (Ki 0.1 + 0.2 = 0.30000000000000004 -> 0.3 is exact enough; 3 digits of
    a finer value are not) - matched within match_tol; outside it the rows are kept unmatched."""
    s = _study(tmp_path)
    for p in _props(s):
        p.values["Ki"] = p.values["Ki"] + 0.000123          # a value the program will round to 3 digits
    S.save(s)
    res = os.path.join(L.round_dir(s, s.history[-1]), "results")
    os.makedirs(res)
    for i, p in enumerate(_props(s), 1):
        with open(os.path.join(res, f"statistics_{i}.csv"), "w") as f:
            f.write(COLS + "\n" + _row(p, i, rnd=3))
    st = L.status(S.load(s.path))
    assert st["counts"]["done"] == 0 and st["unmatched"] == 12             # default 1e-6: not the same inputs
    s = S.load(s.path)
    s.launcher.results.extra["match_tol"] = 0.01
    S.save(s)
    st = L.status(S.load(s.path))
    assert st["counts"]["done"] == 12 and st["unmatched"] == 0


def test_by_its_results_file_and_by_its_id_in_the_name(tmp_path):
    """A file at the run's {{results_file}} is that run's whatever its rows say (no inputs, many rows); a file whose
    name holds the run's id is that run's."""
    s = _study(tmp_path)
    props = _props(s)
    a, b = props[0], props[1]
    os.makedirs(os.path.dirname(L.results_file(s, "T1", a.run_id, 1)))
    with open(L.results_file(s, "T1", a.run_id, 1), "w") as f:
        f.write("t,energy\n0,5\n1,6\n")                     # two rows, no inputs: both a's
    with open(os.path.join(os.path.dirname(L.results_file(s, "T1", a.run_id, 1)), f"out_{b.run_id}_final.csv"), "w") as f:
        f.write("energy\n7\n")
    st = L.status(s)
    assert st["counts"]["done"] == 2 and st["unmatched"] == 0
    df = _collected(s)
    assert sorted(df[df["run_id"] == a.run_id]["energy"]) == [5, 6]
    assert list(df[df["run_id"] == b.run_id]["energy"]) == [7]


def test_empty_the_folder_before_the_round(tmp_path):
    s = _study(tmp_path, clean="ask")
    res = os.path.join(L.round_dir(s, s.history[-1]), "results")
    os.makedirs(res)
    for n in ("old_1.csv", "old_2.csv", "notes.txt"):
        (tmp_path / "next" / "round_1" / "results" / n).write_text("x\n1\n")
    pv = L.clean_preview(s)
    assert pv["clean"] == "ask" and pv["files"] == 2 and pv["dirs"][0]["allowed"] and pv["dirs"][0]["path"] == res
    L.submit(s, dry_run=True)                               # ask: nothing deleted unless the answer says so
    L.submit(S.load(s.path), wait=True)
    assert len(os.listdir(res)) == 4                         # and the round's json (SM-E7)
    s = S.load(s.path)
    for p in s.history[-1].proposals:
        p.state = "pending"
    S.save(s)
    out = L.submit(S.load(s.path), wait=True, clean=True)
    assert out["emptied"] == 2 and sorted(os.listdir(res)) == ["notes.txt", "round_1_runs.json"]        # only what the pattern finds
    s = S.load(s.path)
    s.launcher.results.extra["clean"] = "always"
    (tmp_path / "next" / "round_1" / "results" / "old_3.csv").write_text("x\n1\n")
    for p in s.history[-1].proposals:
        p.state = "pending"
    S.save(s)
    assert L.submit(S.load(s.path), wait=True)["emptied"] == 1


@pytest.mark.parametrize("folder, says", [("{{study_dir}}", "not inside"), ("..", "not inside"),
                                          ("{{round_dir}}", "round's own files"), ("next", "round's own files")])
def test_a_folder_that_is_never_emptied(tmp_path, folder, says):
    s = _study(tmp_path, clean="always", dir=folder)
    pv = L.clean_preview(s)
    assert not pv["dirs"][0]["allowed"] and says in pv["dirs"][0]["reason"]
    with pytest.raises(L.LauncherError, match=says):
        L.submit(s, wait=True)
    assert os.path.isfile(s.path)


def test_the_loop_reads_the_folder(tmp_path):
    """The whole path: a program that writes statistics_<n>.csv with its own run_id into {{results_dir}}."""
    prog = tmp_path / "prog.py"
    prog.write_text("import json, os, sys\np = json.load(open(sys.argv[1]))\nd = os.path.dirname(p['out'])\n"
                    "os.makedirs(d, exist_ok=True)\nn = len(os.listdir(d)) + 1\n"
                    f"open(os.path.join(d, 'statistics_%d_%s.csv' % (n, os.getpid())), 'w').write('{COLS}\\n%s,%s,0.5,%s,1,2,0,%s,50,%d\\n' "
                    "% (p['Kp'], p['Ki'], p['wind'], p['Kp'] * 10 + p['Ki'], n))\n")
    s = _study(tmp_path, clean="always")
    s.launcher.submit = [sys.executable, str(prog), "{{params_file}}"]
    S.save(s)
    L.submit(S.load(s.path), wait=True)
    code, st = L.wait(S.load(s.path), timeout=60)
    assert code == 0 and st["counts"]["done"] == 12
    assert loop.progress(S.load(s.path))["launcher"]["results"] == "{{round_dir}}/results/*.csv"


def test_the_preview_of_the_next_round(tmp_path):
    """The loop proposes a new round: its preview is that round's folder, not the last one's (round 2's folder is
    empty though round 1's holds results - nothing to ask)."""
    from fastapi.testclient import TestClient
    from app.main import app
    s = _study(tmp_path, clean="ask")
    res = os.path.join(L.round_dir(s, s.history[-1]), "results")
    os.makedirs(res)
    (tmp_path / "next" / "round_1" / "results" / "a.csv").write_text("x\n1\n")
    c = TestClient(app)
    # round 1 is only written, nothing ran: the round the next press sends is round 1 itself, and what is in its folder is told
    first = c.post("/api/sweeps/launcher/clean-preview", json={"study_path": s.path, "next": True}).json()
    assert (first["round"], first["files"]) == (1, 1) and first["dirs"][0]["path"].endswith(os.path.join("round_1", "results"))
    # ... and it ran: the next is round 2
    for p in s.history[-1].proposals:
        p.state = "done"
    S.save(s)
    last = c.post("/api/sweeps/launcher/clean-preview", json={"study_path": s.path}).json()
    nxt = c.post("/api/sweeps/launcher/clean-preview", json={"study_path": s.path, "next": True}).json()
    assert (last["round"], last["files"]) == (1, 1) and (nxt["round"], nxt["files"]) == (2, 0)
    assert nxt["dirs"][0]["path"].endswith(os.path.join("round_2", "results"))
