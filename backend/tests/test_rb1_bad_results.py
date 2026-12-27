"""RB-1: one result file that is not a result does not break the round. A file of junk bytes made
/api/sweeps/launcher/status answer 500 and left the good runs uncollected; a cut-off row (fewer values than the
header) or a row with no output value counted as a finished run. Now each such run is FAILED with the reason (the
file, what is wrong, what to do) and the others are collected."""
import json
import sys

import pandas as pd
import pytest
from study_clock import no_waiting, time  # noqa: F401

from svcore import launcher as L
from svcore import loop
from svcore import study as S

# one run: a = 1 a good row, 2 junk bytes, 3 a cut-off row, 4 a row with no output value
RUN = r'''
import json, os, sys
p = json.load(open(sys.argv[1]))
os.makedirs(os.path.dirname(p["out"]), exist_ok=True)
a = p["a"]
if a == 2:
    open(p["out"], "wb").write(bytes(range(256)) * 12)
elif a == 3:
    open(p["out"], "w").write("a,y,z,run_id\n3,6")
elif a == 4:
    open(p["out"], "w").write("a,y,z,run_id\n4,,,%s\n" % p["run_id"])
else:
    open(p["out"], "w").write("a,y,z,run_id\n%s,%s,1,%s\n" % (a, a * 2, p["run_id"]))
'''


def _study(tmp, results):
    (tmp / "run.py").write_text(RUN)
    d = {"version": 1, "name": "bad", "tables": [{"id": "T1", "paths": ["next/round_*/collected_T1.csv"], "roles": {"y": "output", "z": "output"},
                                                  "objective": {"expr": "y", "sense": "min"}}],
         "shared": [{"name": "a"}], "search": {"params": {"a": {"text": "1, 2, 3, 4, 5"}}},
         "start": {"grid": 5, "scenarios": {"T1": {}}, "pick": {"how": "all"}},
         "launcher": {"params_name": "{{table}}/{{run_id}}.json",
                      "params_template": '{"run_id": "{{run_id}}", "a": {{a}}, "out": "{{results_file}}"}',
                      "submit": [sys.executable, str(tmp / "run.py"), "{{params_file}}"], "submit_mode": "run", "results": results}}
    path = tmp / "bad.svstudy.json"
    path.write_text(json.dumps(d))
    loop.start_round(S.load(str(path)))
    s = S.load(str(path))
    L.submit(s, wait=True)
    return s


@pytest.mark.parametrize("results", [{"glob": "results/{{table}}/{{run_id}}.csv"},
                                     {"dir": "{{round_dir}}/results", "name": "stat_{{run_id}}.csv", "pattern": "stat_*.csv"}])
def test_bad_result_files_fail_their_runs_and_the_good_ones_are_collected(tmp_path, results):
    s = _study(tmp_path, results)
    t0 = time.time()
    code, st = L.wait(S.load(s.path), timeout=30, poll=0.1)
    assert time.time() - t0 < 30
    by_a = {p.values["a"]: p.run_id for p in S.load(s.path).history[-1].proposals}
    runs = {x["run_id"]: x for x in st["runs"]}
    assert [runs[by_a[a]]["state"] for a in (1, 2, 3, 4, 5)] == ["done", "failed", "failed", "failed", "done"]
    junk, cut, empty = (runs[by_a[a]]["reason"] for a in (2, 3, 4))
    assert by_a[2] in junk and "binary data" in junk and "run it again" in junk
    assert by_a[3] in cut and "cut off" in cut and "2 of 4 values" in cut
    assert by_a[4] in empty and "no output value" in empty
    assert st["counts"]["done"] == 2 and st["counts"]["failed"] == 3
    got = pd.read_csv(tmp_path / "next" / "round_1" / "collected_T1.csv")
    assert sorted(got["a"]) == [1, 2, 3, 4, 5]        # the kept table: every run sent, the bad ones with no outputs
    good = got[got["state"] == "done"]
    assert sorted(good["a"]) == [1, 5] and sorted(good["y"]) == [2, 10]
    assert set(got["state"][got["y"].isna()]) == {"failed"}
    again = L.status(S.load(s.path))                 # asked again (the page polls): the same answer, no error
    assert again["counts"] == st["counts"]


def test_read_small_csvs_names_the_file_and_skips_a_cut_row_beside_whole_ones(tmp_path):
    good, part, junk = tmp_path / "g.csv", tmp_path / "p.csv", tmp_path / "j.csv"
    good.write_bytes(b"a,y\n1,2\n")
    part.write_bytes(b"a,y\n3,4\n5\n")
    junk.write_bytes(b"a,y\n1,2,3,4\n")
    bad = {}
    df = L.read_small_csvs([str(good), str(part), str(junk)], source=True, bad=bad, cut=True)
    assert sorted(df["a"]) == [1, 3] and list(bad) == [str(junk)] and "not a readable table" in bad[str(junk)]
    assert df.attrs["skipped"]["rows"] == 1 and df.attrs["skipped"]["where"][0]["lines"] == [3]
    with pytest.raises(L.LauncherError, match="j.csv"):
        L.read_small_csvs([str(good), str(junk)])
