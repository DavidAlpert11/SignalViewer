"""A clock that starts again (owner, 2026-12-31): where it does, and reading the file by its parts."""
import json

import numpy as np
import pytest

from svcore import clock_parts

S = np.arange(500) * 0.01


def parts(t):
    got = clock_parts.find(np.asarray(t, dtype=np.float64))
    return None if got is None else [tuple(p["rows"]) for p in got["parts"]]


@pytest.mark.parametrize("t", [
    np.r_[S, S, S],                                  # starts at 0 again
    np.r_[S + 100, S + 3, S + 50],                   # parts may start anywhere
    np.r_[S * 1000, S * 1000, S * 1000],             # a clock in ms
    np.r_[S + 1.7e9, S + 1.7e9, S + 1.7e9],          # dates
])
def test_every_kind_of_restart_is_found(t):
    assert len(parts(t)) in (2, 3) and parts(t)[0] == (0, 500)


@pytest.mark.parametrize("t", [
    np.r_[S[:100], S[98], S[100:]],                                  # one sample back
    [0, 1, 2, 3, 7, 4, 5, 6, 8, 9, 10, 11, 12, 13, 14, 15],          # a few out of order
    S,
])
def test_a_disorder_is_not_a_part(t):
    assert parts(t) is None


def test_repeats_nan_and_resets_in_a_row():
    r = np.repeat(np.arange(100.0), 10)
    assert parts(np.r_[r, r]) == [(0, 1000), (1000, 2000)]
    assert parts(np.r_[S, np.nan, np.nan, S]) == [(0, 500), (502, 1002)]
    got = clock_parts.find(np.r_[S, S[:3], S[:3], S])               # two resets in a row: the short pieces are no parts
    assert len(got["parts"]) == 2 and got["total"] - got["inside"] == 3


def test_a_stretch_that_falls_is_left_out():
    got = clock_parts.find(np.r_[S, S[::-1], S])
    assert [p["n"] for p in got["parts"]] == [503, 503] and got["inside"] == 1006 and got["restarts"] == 1


NOISE = np.random.default_rng(5).uniform(0, 100, 300)
SPOILT = S.copy()
SPOILT[50::100] = [40.0, -3.0, 77.0, 12.0, 60.0]                     # 1 % of the samples out of place


@pytest.mark.parametrize("t, found, inside", [
    (np.r_[NOISE, S + 20], [(300, 800)], 500),                       # jumps, then a rise
    (np.r_[NOISE, S + 20, NOISE], [(300, 800)], 500),                # noise, a rise, noise
    (np.r_[S, np.arange(400) * 0.5], [(0, 500), (500, 900)], 900),   # two rises with different steps
    (SPOILT, [(0, 500)], 495),
    (np.r_[np.full(300, 7.0), 7 + S], [(295, 800)], 505),            # a column that stood still, then rises
])
def test_the_stretches_that_rise_steadily_are_found(t, found, inside):
    got = clock_parts.find(t)
    assert [tuple(p["rows"]) for p in got["parts"]] == found and got["inside"] == inside
    row = clock_parts.arrange(t, {"part_rows": [p["rows"] for p in got["parts"]], "part_join": True})
    assert len(row["time"]) == inside and np.all(np.diff(row["time"]) >= 0)


@pytest.mark.parametrize("t", [
    np.sin(np.arange(2000) / 100), np.sin(np.arange(5000) / 10) * 10, np.sin(np.arange(5000) / 300),
    np.cumsum(np.random.default_rng(1).normal(0, 1, 5000)),          # a walk
    NOISE, np.full(100, 3.0),
    S + np.random.default_rng(1).normal(0, 0.03, 500),               # jitter larger than the step
])
def test_a_column_that_is_no_clock_has_no_parts(t):
    assert not (clock_parts.find(t) or {"parts": []})["parts"]


def test_marked_by_hand_what_rises_inside_is_used():
    t = np.sin(np.arange(2000) / 100)                                # nothing is found by itself
    got = clock_parts.find(t, [[0, 400]])["parts"][0]
    assert 157 <= got["n"] <= 190 and got["length"] == pytest.approx(1.0, abs=0.01)
    read = clock_parts.arrange(t, {"part_rows": [[0, 400]], "segment": 0})
    assert np.all(np.diff(read["time"]) >= 0) and read["report"]["notRising"] > 200


@pytest.mark.parametrize("t, wrap", [
    (np.arange(0, 200000, 7) % 65536, 65536),
    ((np.arange(0, 3_000_000, 1000) + 2 ** 32 - 1_000_000) % 2 ** 32, 2 ** 32),
    ((86390 + S * 4) % 86400, 86400),                               # a time of day over midnight
])
def test_a_counter_that_wraps_is_offered_as_one_clock(t, wrap):
    assert clock_parts.find(np.asarray(t, float))["wrap"] == wrap
    read = clock_parts.arrange(t, {"time_unwrap": wrap})
    assert np.all(np.diff(read["time"]) > 0) and len(read["time"]) == len(t)


def test_more_than_thirty_parts_the_longest_are_offered():
    t = np.concatenate([np.arange(20 + i) * 0.1 for i in range(33)])
    got = clock_parts.find(t)
    assert len(got["parts"]) == 33 and [i for i, p in enumerate(got["parts"]) if not p["offered"]] == [0, 1, 2]


def test_one_part_and_all_in_a_row():
    t = np.r_[S, S, S]
    one = clock_parts.arrange(t, {"time_part": 2})
    assert one["rows"][[0, -1]].tolist() == [500, 999] and one["settings"]["segment"] == 1
    row = clock_parts.arrange(t, {"time_part": "row"})
    assert np.allclose(np.diff(row["time"]), 0.01) and row["part"][[0, 500, 1499]].tolist() == [1, 2, 3]
    with pytest.raises(clock_parts.ClockError, match="1 to 3"):
        clock_parts.arrange(t, {"time_part": 4})
    with pytest.raises(clock_parts.ClockError, match="no parts"):
        clock_parts.arrange(S, {"time_part": 1})


def _write(path, t, v):
    if path.suffix == ".csv":
        rows = [f"{a:.2f},{b:g},{'IDLE' if b == 2 else 'RUN'}" for a, b in zip(t, v)]
        path.write_bytes(("Time,v,mode\n" + "\n".join(rows) + "\n").encode())
    elif path.suffix == ".mat":
        import scipy.io
        scipy.io.savemat(path, {"time": t, "v": v})
    else:
        pa = pytest.importorskip("pyarrow")
        import pyarrow.parquet as pq
        pq.write_table(pa.table({"time": t, "v": v}), path)


@pytest.mark.parametrize("ext", ["csv", "mat", "parquet"])
def test_a_file_of_three_parts(tmp_path, ext):
    from app.store import Store
    s = np.arange(300) * 0.01
    p = tmp_path / f"run.{ext}"
    _write(p, np.r_[s, s, s], np.repeat([1.0, 2, 3], 300))
    st = Store()
    whole = st.open_file(str(p))
    assert whole.load_report["clock"]["restarts"] == 2
    part = st.open_file(str(p), {"time_part": 2, "part_signal": "קטע"})
    assert part.name.endswith("· קטע 2") and set(part.run.signals["v"].data) == {2.0}
    assert np.allclose(part.run.time[[0, -1]], [0, 2.99]) and part.run.import_settings["segment"] == 1
    assert st.reload(part.id).name == part.name and len(st.get(part.id).run.time) == 300     # read again the same
    row = st.open_file(str(p), {"time_part": "row"})
    assert len(row.run.time) == 900 and np.all(np.diff(row.run.time) > 0)
    assert sorted(set(row.run.signals["part"].data)) == [1, 2, 3]
    if ext == "csv":
        assert part.run.signals["mode"].labels[int(part.run.signals["mode"].data[0])] == "IDLE"


def test_another_column_as_the_clock_one_part_and_back(tmp_path):
    """The owner's case: a column that rose, was reset and rose again, chosen as the time."""
    from app.store import Store
    s = np.arange(300) * 0.01
    p = tmp_path / "run.csv"
    p.write_bytes(("n,clk\n" + "\n".join(f"{i},{a:.2f}" for i, a in enumerate(np.r_[s, s, s])) + "\n").encode())
    st = Store()
    lr = st.open_file(str(p))
    got = st.check_time_axis(lr.id, "clk")["clock"]
    assert [x["rows"] for x in got["parts"]] == [[0, 300], [300, 600], [600, 900]]
    res = st.set_time_axis(lr.id, "clk", 1.0, 1.0, 0.0, parts={"part_rows": [[300, 600]], "segment": 0, "part_signal": "part"})
    assert st.get(lr.id).name == "run.csv · part 1" and len(st.get(lr.id).run.time) == 300
    assert st.get(lr.id).run.signals["n"].data[0] == 300 and res["before"]["parts"] == {}
    cut = st.check_time_axis(lr.id, None, [[0, 450], [450, None]])["clock"]          # the person's own cuts, measured
    assert [x["n"] for x in cut["parts"]] == [300, 300]             # of each mark, what rises inside it
    st.set_time_axis(lr.id, res["before"]["column"], 1.0, 1.0, 0.0, parts=res["before"]["parts"])
    assert st.get(lr.id).name == "run.csv" and len(st.get(lr.id).run.time) == 900


def test_a_session_of_1_65_opens_as_it_did(tmp_path):
    """`segment` alone (saved by 1.65.1) keeps its meaning; no part settings: the rows sorted together, as then."""
    from app.store import Store
    s = np.arange(50) / 10
    p = tmp_path / "old.csv"
    _write(p, np.r_[s, s, s], np.repeat([1.0, 2, 3], 50))
    st = Store()
    assert st.open_file(str(p), {"segment": 1, "time_scale": 1.0}).name.endswith("(2/3)")
    assert len(st.open_file(str(p), {"time_scale": 1.0}).run.time) == 150


def test_the_command_line_and_scripts_ask_for_a_part(tmp_path, capsys):
    import json
    import signalviewer as sv
    from signalviewer.cli import main
    s = np.arange(300) * 0.01
    p = tmp_path / "run.csv"
    p.write_bytes(("n,clk\n" + "\n".join(f"{i},{a:.2f}" for i, a in enumerate(np.r_[s, s, s])) + "\n").encode())
    assert sv.load(str(p), time_column="clk", time_part=2).signal("n")[1][[0, -1]].tolist() == [300, 599]
    assert "part" in sv.load(str(p), time_column="clk", time_part="row").signals
    capsys.readouterr()
    assert main(["info", str(p), "--time-column", "clk", "--time-part", "3", "--json"]) == 0
    got = json.loads(capsys.readouterr().out)
    assert got["signals"][0]["samples"] == 300 and got["signals"][0]["min"] == 600
    checks = tmp_path / "c.json"
    checks.write_text(json.dumps({"checks": [{"signal": "n", "hi": 299}]}), encoding="utf-8")
    assert main(["check", str(p), "--checks", str(checks), "--time-column", "clk", "--time-part", "1"]) == 0
    assert main(["check", str(p), "--checks", str(checks), "--time-column", "clk", "--time-part", "2"]) == 1
    capsys.readouterr()
    assert main(["compare", str(p), str(p), "--time-column", "clk", "--golden-part", "1", "--time-part", "2", "--json"]) == 0
    assert "300" in capsys.readouterr().out                      # part 2 is 300 above part 1 in every sample
    assert main(["info", str(p), "--time-column", "clk", "--time-part", "7"]) == 1
    assert "1 to 3" in capsys.readouterr().err
    assert main(["info", str(p)]) == 0                           # nothing of a call stays for the next


def test_when_nothing_rises_the_columns_that_do_are_named(tmp_path):
    from app.store import Store
    p = tmp_path / "run.csv"
    p.write_bytes(("n,flat,k\n" + "\n".join(f"{i},3,{i * 2}" for i in range(100)) + "\n").encode())
    st = Store()
    got = st.check_time_axis(st.open_file(str(p)).id, "flat")
    assert got["clock"]["parts"] == [] and got["rising"] == ["k"]


@pytest.mark.parametrize("ext", ["csv", "mat", "parquet"])
def test_a_stretch_marked_where_nothing_rises_is_still_read(tmp_path, ext):
    """What rises inside it is used and the rest is said: never an error with no way on."""
    from app.store import Store
    p = tmp_path / f"noise.{ext}"
    _write(p, np.random.default_rng(1).normal(size=600), np.arange(600.0))
    lr = Store().open_file(str(p), {"time_column": "Time" if ext == "csv" else "time", "part_rows": [[100, 500]], "segment": 0})
    rep = lr.load_report
    assert 5 < len(lr.run.time) < 150 and np.all(np.diff(lr.run.time) >= 0)
    assert rep["notRising"] == 400 - len(lr.run.time) and rep["timeFalls"] > 0 and rep["largestFall"] > 0


def test_every_command_that_looks_at_one_file_takes_a_part(tmp_path, capsys):
    from signalviewer import cli
    s = np.arange(300) * 0.01
    p = tmp_path / "run.csv"
    _write(p, np.r_[s, s], np.repeat([1.0, 5], 300))
    part = ["--time-part", "2"]
    assert cli.main(["stats", str(p), "--signals", "v", "--json", *part]) == 0
    got = json.loads(capsys.readouterr().out)
    assert '"min": 5' in json.dumps(got) and '"min": 1' not in json.dumps(got)
    assert cli.main(["when", str(p), "v < 3", *part]) == 3                       # (never: that is the first part)
    assert cli.main(["when", str(p), "v < 3", "--time-part", "1"]) == 0
    assert cli.main(["overview", str(p), *part]) == 0
    assert cli.main(["plot", str(p), "--signals", "v", "--out", str(tmp_path / "p.svg"), *part]) == 0 and (tmp_path / "p.svg").exists()


# ---- what an independent reading of the change found (2026-12-31): rows that moved, or went without a word

LEG = np.arange(300) * 0.01
CLK, N = np.r_[LEG, LEG, LEG], np.arange(900.0)


def _table(path, head, *cols, extra=""):
    rows = [",".join("" if np.isnan(x) else f"{x:.10g}" for x in r) for r in zip(*cols)]
    path.write_bytes((head + "\n" + extra + "\n".join(rows) + "\n").encode())
    return str(path)


def _part_of(st, lr, column, k):
    """The rows (the signal n) that part k of this column reads, as the dialog asks for it."""
    rows = [p["rows"] for p in st.check_time_axis(lr.id, column)["clock"]["parts"]]
    st.set_time_axis(lr.id, column, 1, 1, 0, parts={"part_rows": rows, "segment": k, "part_signal": "part"})
    return st.get(lr.id).run.signals["n"].data[[0, -1]].tolist()


def test_a_row_of_units_does_not_move_the_parts(tmp_path):
    from app.store import Store
    p = _table(tmp_path / "units.csv", "time,n,clk", N, N, CLK, extra="s,count,s\n")
    for k in range(3):
        st = Store()
        assert _part_of(st, st.open_file(p), "clk", k) == [300 * k, 300 * k + 299]


def test_rows_with_no_time_do_not_move_the_parts_of_a_file_read_from_the_cache(tmp_path, monkeypatch):
    from app.store import Store
    from svcore import csv_loader
    monkeypatch.setattr(csv_loader, "CACHE_MIN_BYTES", 1)
    t = N * 0.1
    t[5:45] = np.nan
    p = _table(tmp_path / "gone.csv", "time,n,clk", t, N, CLK)
    Store().open_file(p)
    st = Store()
    lr = st.open_file(p)
    assert lr.load_report.get("fromCache") and _part_of(st, lr, "clk", 1) == [300, 599]


def test_undo_gives_back_the_part_of_an_old_session(tmp_path):
    from app.store import Store
    st = Store()
    lr = st.open_file(_table(tmp_path / "leg.csv", "time,n", CLK, N), {"segment": 1})
    b = st.set_time_axis(lr.id, None, 1, 1, 5.0)["before"]
    st.set_time_axis(lr.id, b["column"], b["scale"], b["ownScale"], b["offset"], parts=b["parts"])
    now = st.get(lr.id)
    assert now.name == "leg.csv (2/3)" and now.run.signals["n"].data[[0, -1]].tolist() == [300, 599]


UNEVEN = np.r_[np.arange(500) * 0.01, 5 + np.arange(300) * 0.1]
SOLVER = np.cumsum(np.random.default_rng(0).lognormal(0, 1.5, 2000))


def test_a_time_that_only_rises_is_a_time_whatever_its_steps():
    assert parts(UNEVEN) is None and parts(SOLVER) is None and parts(np.logspace(-3, 2, 500)) is None
    assert parts(np.r_[UNEVEN, UNEVEN]) == [(0, 800), (800, 1600)]
    assert parts(np.r_[SOLVER, SOLVER]) == [(0, 2000), (2000, 4000)]


def test_a_glitch_is_no_turn_of_the_counter():
    v = (np.arange(0, 200000, 7) % 65536).astype(float)
    true = np.arange(0, 200000, 7)
    v[8000] = 0
    at = int(np.flatnonzero(np.diff(v) < -60000)[0])
    v[[at, at + 1]] = v[[at + 1, at]]                                 # and two samples change places just where it wraps
    assert clock_parts.find(v)["wrap"] == 65536
    read = clock_parts.arrange(v, {"time_unwrap": 65536.0})
    assert read["time"].tolist() == np.delete(true, 8000).tolist() and read["report"] == {"unwrapped": 3, "notRising": 1}


@pytest.mark.parametrize("ext", ["csv", "mat", "parquet"])
def test_a_signal_with_a_time_of_its_own_is_cut_with_the_file(tmp_path, ext):
    from app.store import Store
    p = tmp_path / f"pairs.{ext}"
    if ext == "csv":
        _table(p, "time,speed,speed_time,n", CLK, N, CLK + 0.002, N)
    elif ext == "mat":
        import scipy.io
        scipy.io.savemat(p, {"time": CLK, "speed": N, "speed_time": CLK + 0.002, "n": N})
    else:
        pa = pytest.importorskip("pyarrow")
        import pyarrow.parquet as pq
        pq.write_table(pa.table({"time": CLK, "speed": N, "speed_time": CLK + 0.002, "n": N}), p)
    st = Store()
    two = st.open_file(str(p), {"time_part": 2}).run
    assert two.signals["speed"].data.tolist() == N[300:600].tolist()
    row = st.open_file(str(p), {"time_part": "row"}).run
    sp = row.signals["speed"]
    assert sp.data.tolist() == N.tolist()
    if sp.time is not None:
        assert np.allclose(sp.time, row.time + 0.002)


def test_a_part_that_is_gone_is_not_another_one(tmp_path):
    from app.filecheck import LoadError
    from app.store import Store
    st = Store()
    p = tmp_path / "shorter.csv"
    lr = st.open_file(_table(p, "time,n", CLK, N), {"time_part": 3})
    _table(p, "time,n", CLK[:600], N[:600])
    with pytest.raises(LoadError, match="Part 3"):
        st.reload(lr.id)
    assert st.get(lr.id).run.signals["n"].data[0] == 600                 # what is open stays
    with pytest.raises(LoadError, match="nothing rises"):
        st.open_file(_table(tmp_path / "falls.csv", "time,n", LEG[::-1], LEG), {"part_rows": [[0, 200]], "segment": 0})


def test_a_part_of_a_file_that_has_none_is_an_error(tmp_path, capsys):
    from signalviewer import cli
    h5py = pytest.importorskip("h5py")
    p = str(tmp_path / "x.h5")
    with h5py.File(p, "w") as f:
        f["time"], f["v"] = CLK, N
    assert cli.main(["stats", p]) == 0
    assert cli.main(["stats", p, "--time-part", "2"]) != 0 and "CSV, MAT or Parquet" in capsys.readouterr().err


def test_thousands_of_turns_are_counted_and_the_longest_told():
    got = clock_parts.find(np.tile(np.arange(0, 360, 10.0), 3000))
    assert len(got["parts"]) == clock_parts.LISTED and got["more"] == 3000 - clock_parts.LISTED


def test_only_the_ending_the_app_gave_is_taken_off_a_name(tmp_path):
    from app.store import Store
    st = Store()
    lr = st.open_file(_table(tmp_path / "r.csv", "time,n", CLK, N))
    st.rename(lr.id, "Bench · day 4")
    st.set_time_axis(lr.id, None, 1, 1, 0, parts={"part_rows": [[0, 300]], "segment": 0, "part_signal": "part"})
    assert st.get(lr.id).name == "Bench · day 4 · part 1"
    st.set_time_axis(lr.id, None, 1, 1, 0, parts={})
    assert st.get(lr.id).name == "Bench · day 4"


def test_a_part_against_a_whole_golden_run_keeps_the_clock_of_both(tmp_path, capsys):
    from signalviewer import cli
    gold = _table(tmp_path / "gold.csv", "time,n", 100 + LEG, N[:300])
    twice = _table(tmp_path / "twice.csv", "time,n", 100 + np.r_[LEG, LEG], np.r_[N[:300], N[:300]])
    assert cli.main(["compare", gold, twice, "--time-part", "2"]) == 0, capsys.readouterr().err


@pytest.mark.parametrize("ext", ["csv", "mat"])
def test_a_time_of_its_own_that_ran_on_is_left_as_it_is(tmp_path, ext):
    from app.store import Store
    p, own = tmp_path / f"on.{ext}", 100 + N * 0.01
    if ext == "csv":
        _table(p, "time,speed,speed_time,n", CLK, N, own, N)
    else:
        import scipy.io
        scipy.io.savemat(p, {"time": CLK, "speed": N, "speed_time": own, "n": N})
    sp = Store().open_file(str(p), {"time_part": "row"}).run.signals["speed"]
    assert np.allclose(sp.time, own) and sp.data.tolist() == N.tolist()


def test_a_new_rate_or_a_stop_is_no_turn_of_the_counter():
    a = np.arange(0, 140000, 7.0)
    for true in (np.r_[a, a[-1] + 70 * np.arange(1, 700)], np.r_[a, np.full(30, a[-1]), a[-1] + 70 * np.arange(1, 700)]):
        read = clock_parts.arrange(true % 65536, {"time_unwrap": 65536.0})
        assert read["time"][-1] == true[-1] and np.isin(read["time"], true).all()


def test_rows_with_no_time_that_came_live_do_not_move_the_parts(tmp_path):
    from app.store import Store
    st = Store()
    p = _table(tmp_path / "live.csv", "time,n,clk", N[:600], N[:600], CLK[:600])
    lr = st.open_file(p)
    with open(p, "ab") as f:
        f.write("".join(f",{i},{i}\n" for i in range(20)).encode() + "".join(f"{600 + i},{600 + i},{CLK[i]:.10g}\n" for i in range(300)).encode())
    from svcore.csv_loader import append_new_rows
    assert append_new_rows(lr.run) == 300
    assert _part_of(st, lr, "clk", len(st.check_time_axis(lr.id, "clk")["clock"]["parts"]) - 1)[1] == 899
