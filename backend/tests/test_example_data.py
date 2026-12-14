"""Owner, 2026-11-18: the packages carry no heavy example recordings - svcore/example_data writes them on first use.

The generators must write the recordings in git (the demos, the docs and the tests rely on their numbers), and
an installation without them must still offer and open every example."""
import os
import shutil
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from svcore import example_data  # noqa: E402

EXAMPLES = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "examples"))
client = TestClient(app)


def _same(a: str, b: str) -> bool:
    """The same recording. A CSV the same text but for the last printed digit of a number (its values are rounded as
    they are written, and macOS arm64's math library tips some of them the other way - the v1.51.0 build); a binary file
    (.bin, .parquet, .mat) read back by the app: the same signals, the same times and values to the precision
    the file keeps - on Windows the math library's last bit differs from Linux, and so do the bytes (CI,
    2026-11-18); a .mat's header also carries its creation date."""
    x, y = open(a, "rb").read(), open(b, "rb").read()
    if x == y:
        return True
    if a.endswith(".csv"):
        return _same_csv(x, y)
    if a.endswith(".log"):
        return _same_frames(x, y)
    import numpy as np
    import signalviewer as sv
    ra, rb = sv.load(a), sv.load(b)
    if list(ra.signals) != list(rb.signals):
        return False
    for n in ra.signals:
        (ta, ya), (tb, yb) = ra.signal(n), rb.signal(n)
        if ta.shape != tb.shape or not np.allclose(ta, tb, rtol=1e-12, atol=1e-9):
            return False
        if not np.allclose(ya, yb, rtol=1e-5, atol=1e-6, equal_nan=True):        # float32 fields: ~7 digits
            return False
    return True


def _same_csv(x: bytes, y: bytes) -> bool:
    """The same rows and columns, every text field the same, every number within two counts of its last printed digit."""
    la, lb = x.split(b"\n"), y.split(b"\n")
    if len(la) != len(lb) or la[0] != lb[0]:
        return False
    for p, q in zip(la, lb):
        if p == q:
            continue
        fp, fq = p.split(b","), q.split(b",")
        if len(fp) != len(fq):
            return False
        for u, v in zip(fp, fq):
            if u == v:
                continue
            try:
                a, b = float(u), float(v)
            except ValueError:
                return False
            dec = max(len(w.split(b".")[1]) if b"." in w else 0 for w in (u.split(b"e")[0], v.split(b"e")[0]))
            if abs(a - b) > 2.01 * 10.0 ** -dec + 1e-6 * abs(a):
                return False
    return True


def test_a_csv_one_last_digit_away_is_the_same_recording_and_anything_more_is_not():
    a = b"time,mode,x\n0,IDLE,1.2345\n0.1,RUN,-0.0391\n"
    assert _same_csv(a, a.replace(b"1.2345", b"1.2346").replace(b"-0.0391", b"-0.039"))
    assert not _same_csv(a, a.replace(b"1.2345", b"1.2349"))
    assert not _same_csv(a, a.replace(b"RUN", b"IDLE"))
    assert not _same_csv(a, a + b"0.2,RUN,1\n")


def _same_frames(x: bytes, y: bytes) -> bool:
    """A CAN log (candump text): the same frames at the same times, and a payload that differs only by one count of
    one of its signals. A raw count is a rounded value: where the value sits on half a count (a ramp with a
    0.5 factor) the math library's last bit decides the side - Python 3.13 + numpy 2.5 wrote 33 of 32 635 frames one
    count away and this test failed on a clean checkout (the outside review, OR-S8). One count of a signal is a
    power of two in the frame's 64 bits, whatever its place and length (the test knows no DBC: a signal that moved by
    2, 4, 8 … counts passes too - three, five or two signals at once do not)."""
    la, lb = x.split(b"\n"), y.split(b"\n")
    if len(la) != len(lb):
        return False
    for p, q in zip(la, lb):
        if p == q:
            continue
        (hp, dp), (hq, dq) = p.rsplit(b"#", 1), q.rsplit(b"#", 1)
        if hp != hq or len(dp) != len(dq):
            return False
        for order in ("little", "big"):                       # an Intel signal, or a Motorola one
            d = abs(int.from_bytes(bytes.fromhex(dp.decode()), order) - int.from_bytes(bytes.fromhex(dq.decode()), order))
            if bin(d).count("1") == 1:
                break
        else:
            return False
    return True


def test_a_can_log_one_count_away_is_the_same_recording_and_anything_more_is_not():
    a = b"(1.000000) can0 110#306CFF0000000000\n(1.100000) can0 110#306C330100000000\n"
    assert _same_frames(a, a.replace(b"306CFF00", b"306C0001").replace(b"306C3301", b"306C3201"))   # 255 -> 256, 307 -> 306
    assert not _same_frames(a, a.replace(b"306CFF00", b"306C0201"))                                # three counts
    assert not _same_frames(a, a.replace(b"(1.100000)", b"(1.100001)"))                            # another time
    assert not _same_frames(a, a.replace(b"110#306C33", b"111#306C33"))                            # another message
    assert not _same_frames(a, a + b"(1.200000) can0 110#00\n")


def test_every_generated_file_is_in_git_and_written_again_the_same(tmp_path):
    assert example_data.REPO_EXAMPLES == EXAMPLES
    for rel in example_data.GENERATED:
        assert os.path.isfile(os.path.join(EXAMPLES, rel)), rel
    example_data.write(list(example_data.GENERATED), str(tmp_path))
    differ = [r for r in example_data.GENERATED if not _same(os.path.join(EXAMPLES, r), str(tmp_path / r))]
    assert differ == [], "the generators no longer write the recordings in git: run tools/make_*.py and commit"


def test_an_installation_without_them_offers_and_opens_every_example(monkeypatch, tmp_path):
    from app.routes import fs as m
    shipped = tmp_path / "shipped"                                     # what a package carries
    shutil.copytree(EXAMPLES, shipped, ignore=lambda d, names: [
        n for n in names if os.path.relpath(os.path.join(d, n), EXAMPLES).replace(os.sep, "/") in example_data.GENERATED])
    assert not (shipped / "copter_flight.bin").exists() and (shipped / "bench" / "checks.json").exists()
    monkeypatch.setattr(m, "EXAMPLES", str(shipped))
    monkeypatch.setattr(m, "EXAMPLES_MADE", str(tmp_path / "made"))
    listed = client.get("/api/examples").json()
    assert [x["id"] for x in listed] == [e["id"] for e in m.EXAMPLE_SETS]        # every card is still offered
    for ex in listed:
        r = client.post(f"/api/examples/{ex['id']}/prepare")
        assert r.status_code == 200, r.text
        got = r.json()["paths"]
        assert all(os.path.isfile(p) for p in ex["paths"] + got), ex["id"]
        if any(e.get("work") for e in m.EXAMPLE_SETS if e["id"] == ex["id"]):     # EV7: opened from a copy of its own
            assert [os.path.basename(p) for p in got] == [os.path.basename(p) for p in ex["paths"]] and "examples_work" in got[0]
        else:
            assert got == ex["paths"], ex["id"]
    made = tmp_path / "made"
    assert (made / "folder_of_flights" / "measures.json").exists()             # the small files beside them
    assert (made / "bench" / "checks.json").exists() and (made / "sim_vs_flight" / "tolerances.json").exists()
    assert _same(os.path.join(EXAMPLES, "copter_flight.bin"), str(made / "copter_flight.bin"))
    assert client.post("/api/examples/nope/prepare").status_code == 404


def test_homework_example_tells_the_story_its_report_tells():
    """RL / student review N2: the homework's numbers, as its report quotes them - the model meets the four
    requirements; the measurement fails the overshoot (about 20 %) and the settling (about 1.73 s), its rise and
    steady-state error hold; the Inspector's Step response finds the step at 1 s by the command u beside y."""
    import json
    import pytest
    from app.checks import run_checks
    from app.store import Store
    from svcore.stepinfo import step_info
    folder = os.path.join(EXAMPLES, "homework")
    checks = json.load(open(os.path.join(folder, "checks.json"), encoding="utf-8"))["checks"]
    got = {f: {r["kind"]: r for r in run_checks(os.path.join(folder, f), checks)["results"]} for f in ("step_sim.mat", "step_measured.csv")}
    assert {k: r["status"] for k, r in got["step_sim.mat"].items()} == {"overshoot": "pass", "rise": "pass", "settle": "pass", "sserror": "pass"}
    assert {k: r["status"] for k, r in got["step_measured.csv"].items()} == {"overshoot": "fail", "rise": "pass", "settle": "fail", "sserror": "pass"}
    sim, meas = got["step_sim.mat"], got["step_measured.csv"]
    assert sim["overshoot"]["value"] == pytest.approx(9.48, abs=0.01) and sim["rise"]["value"] == pytest.approx(0.372, abs=0.002)
    assert sim["settle"]["value"] == pytest.approx(1.19, abs=0.01)
    assert meas["overshoot"]["value"] == pytest.approx(20.2, abs=0.3) and meas["settle"]["value"] == pytest.approx(1.73, abs=0.02)
    assert meas["rise"]["value"] == pytest.approx(0.31, abs=0.01) and meas["sserror"]["value"] == pytest.approx(0.005, abs=0.001)
    st = Store()
    lr = st.open_file(os.path.join(folder, "step_measured.csv"))
    assert sorted(lr.run.signals) == ["u", "y"]
    t, y = st.signal(f"{lr.id}/y")
    si = step_info(t, y, step_at=1.0)
    assert si["peak"] == pytest.approx(1.202, abs=0.002) and si["peakTime"] == pytest.approx(0.74, abs=0.01)
    assert sorted(st.open_file(os.path.join(folder, "step_sim.mat")).run.signals) == ["u", "y"]
