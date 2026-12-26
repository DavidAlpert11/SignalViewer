"""Every size and moment a finding says, worked out again from the recording's own columns with nothing of the app: what a person reads with the
cursor. "Up to 7.18 at 222.6 s" read 7.28 there, 7.99 at 225 and 13 at 201: it was the largest of what was left after the loop's usual answer. Over the
matrix of recordings and random ones (SV_ALL=1: thirty)."""
import os
import re
import sys

import numpy as np
import pandas as pd
import pytest

from app.departures import departures, front, text_of
from app.reportparts_chain import run_chain
from app.store import Store

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "tools", "recordings"))
import make  # noqa: E402
import variants  # noqa: E402

N = r"(-?\d+(?:\.\d+)?(?:e[-+]?\d+)?)"
FEW = [0, 7, 14, 19, 22, 31] if not os.environ.get("SV_ALL") else list(range(30))


@pytest.fixture(scope="module")
def matrix(tmp_path_factory):
    d = tmp_path_factory.mktemp("matrix")
    was, make.H = make.H, str(d)
    try:
        make.main()
    finally:
        make.H = was
    return {p.name[:2]: str(p) for p in sorted(d.rglob("*.*")) if p.is_file() and p.name[:2].isdigit()}


def _near(said, true, what):
    """The said number is the true one, to the digits it was said with."""
    digits = len(said.split("e")[0].replace("-", "").replace(".", "").lstrip("0")) or 1
    v = float(said)
    assert abs(v - true) <= 0.6 * 10 ** (np.floor(np.log10(abs(true))) - digits + 1) + 1e-9 if true else abs(v) < 1e-6, (what, said, true)


def _check(path):
    s = Store()
    rid = s.open_file(path).id
    col = lambda n: tuple(np.asarray(v, float) for v in s.signal(rid + "/" + n))                 # noqa: E731
    done = 0
    for q in [x for it in departures(s, rid)["items"] for x in [it, *it["with"]]]:
        said = re.sub("[\u2066-\u2069*]", "", text_of({**q, "with": []}))
        if q["kind"] not in ("loop", "stopped", "slowed", "element", "nav") or len(q["signals"]) < 2 and q["kind"] != "slowed":
            continue
        if q["kind"] == "nav" or q["t0"] is None or q["t1"] is None:
            continue
        a, b = (col(n) for n in q["signals"][-2:]) if len(q["signals"]) > 1 else (None, col(q["signals"][0]))
        t, y = b
        c = np.interp(t, *a) if a else None
        w = (t >= q["t0"] - 1e-6) & (t <= q["t1"] + 1e-6)
        e = y - c
        turn = max(np.nanmax(y) - np.nanmin(y), np.nanmax(c) - np.nanmin(c))
        if 300 < turn <= 361 and re.search("heading|course|yaw", q["signals"][-1], re.I):
            e = (e + 180) % 360 - 180
        m = re.search(r"(?:was up to|off its command by up to) " + N + r".*?(?:at|, at) " + N + " s", said)
        if m and q["kind"] in ("loop", "element") and "command" in said:
            if q["kind"] == "element":
                w = np.ones(len(t), bool) if "times" in said else w
            _near(m.group(1), np.nanmax(np.abs(e[w])), (path, said))
            k = np.argmin(np.abs(t - float(m.group(2))))
            assert np.nanmax(np.abs(e[w & (np.abs(t - t[k]) <= 0.06)])) >= 0.995 * np.nanmax(np.abs(e[w])), (path, said)
            done += 1
        m = re.search(r"stood about " + N + r".*?(above|below) its command", said)
        if m:
            _near(m.group(1), abs(np.nanmedian(e[w])), (path, said))
            assert (np.nanmedian(e[w]) > 0) == (m.group(2) == "above")
            done += 1
        if q["kind"] == "slowed":
            v, m = np.abs(np.diff(y) / np.diff(t)), re.search("no faster than " + N + ".*?up to " + N, said)
            _near(m.group(1), v[t[1:] > q["t0"]].max(), (path, said))
            _near(m.group(2), v[t[1:] <= q["t0"]].max(), (path, said))
            done += 1
        if q["kind"] == "stopped":
            v, mid = float(re.search(r"(?:stood at|ran to) " + N, said).group(1)), float(np.nanmedian(y[w]))
            assert abs(v - mid) <= 0.02 * abs(mid) + float(np.nanstd(y[w])), (path, said, mid)
            m = re.search(r"up to " + N, said)
            if m:
                _near(m.group(1), np.nanmax(np.abs(c[w] - np.nanmedian(y[w]))), (path, said))
            done += 1
    return done


@pytest.mark.parametrize("k", ["03", "04", "05", "07", "08", "12", "15", "16"])
def test_the_matrix_says_what_its_columns_hold(matrix, k):
    assert _check(matrix[k]) >= 1


@pytest.mark.parametrize("k", FEW)
def test_a_random_recording_says_what_its_columns_hold(tmp_path, k):
    f = tmp_path / "r.csv"
    variants.faulty(500 + k)[3].iloc[::2].to_csv(f, index=False, float_format="%.6f")
    _check(str(f))


def test_an_offset_is_said_as_one(matrix):
    s = Store()
    q = departures(s, s.open_file(matrix["16"]).id)["items"][0]
    said = re.sub("[\u2066-\u2069*]", "", text_of(q))
    assert "stood about 5.7" in said and "above its command, from 110.0 s to the end" in said and "up to" not in said, said


@pytest.mark.parametrize("k", ["02", "05", "07", "08"])
def test_the_fastest_of_an_actuator_is_of_its_samples(matrix, k):
    """A fin that went from 0.504 to 1.940 deg in 10 ms was said to have moved at 8.2 deg/s at most."""
    s = Store()
    rid = s.open_file(matrix[k]).id
    chain = run_chain(s, rid, None, "en")
    rows = front(s, rid, "en", chain)["cards"]["actuators"]["rows"]
    assert rows
    for r in rows:
        t, y = (np.asarray(v, float) for v in s.signal(r["ids"][-1]))
        ok = np.isfinite(y)
        true = float(np.max(np.abs(np.diff(y[ok]) / np.diff(t[ok]))))
        said = re.sub("[\u2066-\u2069]", "", r["cells"][2])
        _near(re.search(N, said).group(1), true, (k, r["cells"]))


def _apart(s, rid, a):
    """The horizontal distance of the first solution from what it is compared with, from the columns: against a receiver at its own fixes."""
    from app.reportparts import detect_objects
    at = {c["name"]: c for c in detect_objects(s, [rid], nowhere=True)}
    get = lambda o, k: tuple(np.asarray(v, float) for v in s.signal(at[o]["picks"][k]["id"]))         # noqa: E731
    (t, la), (_t, lo), (u, ra), (_u, ro) = (get(o, k) for o in (a["nav"][0]["name"], a["ref"]) for k in ("lat", "lon"))
    ok, hold = np.isfinite(ra) & np.isfinite(ro), np.isfinite(la) & np.isfinite(lo)
    t, la, lo, u, ra, ro = t[hold], la[hold], lo[hold], u[ok], ra[ok], ro[ok]
    new = np.r_[True, (np.diff(ra) != 0) | (np.diff(ro) != 0)] if a["kind"] != "truth" else np.ones(len(u), bool)
    u, ra, ro = u[new], ra[new], ro[new]
    x = t if a["kind"] == "truth" else u
    x = x[(x >= max(t[0], u[0])) & (x <= min(t[-1], u[-1]))]
    f = np.radians(np.median(ra))
    north = np.radians(np.interp(x, t, la) - np.interp(x, u, ra)) * 6335439.327 / (1 - 0.00669438 * np.sin(f) ** 2) ** 1.5
    east = np.radians(np.interp(x, t, lo) - np.interp(x, u, ro)) * 6378137 / np.sqrt(1 - 0.00669438 * np.sin(f) ** 2) * np.cos(f)
    return x, np.hypot(north, east)


@pytest.mark.parametrize("k", ["01", "02", "03", "04", "06", "12", "13", "16"])
def test_the_navigation_says_what_the_distance_reads(matrix, k):
    """ "Up to 0.4 m" beside a table that gave 0.654 (in 3D), "at 8 s" for a peak at 7.56."""
    from app.run_nav import navigation
    s = Store()
    rid = s.open_file(matrix[k]).id
    a = navigation(s, rid)
    said = re.sub("[\u2066-\u2069]", "", a["said"]["head"])
    x, d = _apart(s, rid, a)
    m = re.search(r"(?:up to|within) " + N + r" m.*?at " + N + " s", said)
    assert "horizontal" in said and m, said
    i = int(np.argmax(d))
    assert float(m.group(1)) == pytest.approx(d[i], rel=0.012), (said, d[i])
    assert float(m.group(2)) == pytest.approx(x[i], abs=0.051), (said, x[i])
    if a["kind"] == "truth" and not a["nav"][0]["beyond"]:
        assert "stayed within" in said                   # a healthy navigation is not "off"


# ------------------------------------------------------------------ the kinds with a place, a clock or a motion in them

def _cols(path):
    """The file's own columns by a plain reading, and their names."""
    if path.endswith(".h5"):
        import h5py
        with h5py.File(path, "r") as f:
            out = {}
            f.visititems(lambda n, x: out.update({n: np.asarray(x, float)}) if isinstance(x, h5py.Dataset) and x.ndim == 1 and x.dtype.kind in "fi" else None)
        return out
    with open(path, encoding="utf-8") as f:
        skip = 0
        while f.readline().startswith("#"):
            skip += 1
    df = pd.read_csv(path, skiprows=skip)
    return {c: pd.to_numeric(df[c], errors="coerce").to_numpy(float) for c in df.columns}


def _metres(lat, lon, lat0, lon0):
    f = np.radians(lat0)
    k = 1 - 0.00669438 * np.sin(f) ** 2
    return np.radians(lat - lat0) * 6335439.327 / k ** 1.5, np.radians(lon - lon0) * 6378137 / np.sqrt(k) * np.cos(f)


def _finding(path, start):
    s = Store()
    rid = s.open_file(path).id
    every = [x for it in departures(s, rid)["items"] for x in [it, *it["with"]]]
    q = next(x for x in every if x["id"].startswith(start))
    return q, re.sub("[\u2066-\u2069*]", "", text_of({**q, "with": []}))


def _numbers(said, pattern):
    m = re.search(pattern.replace("#", N), said)
    assert m, (said, pattern)
    return [float(x) for x in m.groups()]


def test_a_lost_gnss_says_when_and_how_far_the_navigation_went(matrix):
    c = _cols(matrix["01"])
    _q, said = _finding(matrix["01"], "missing")
    dur, a, b, far = _numbers(said, r"no samples, for # s \(# – # s\).*horizontal error of nav reached # m")
    t = c["time"][np.isfinite(c["gnss.lat"])]
    k = int(np.argmax(np.diff(t)))
    assert (a, b) == (pytest.approx(t[k], abs=0.051), pytest.approx(t[k + 1], abs=0.051)) and dur == pytest.approx(t[k + 1] - t[k], abs=0.51), said
    n, e = (x - y for x, y in zip(*(_metres(c[o + ".lat"], c[o + ".lon"], c["phys.lat"][0], c["phys.lon"][0]) for o in ("nav", "phys"))))
    w = (c["time"] >= t[k]) & (c["time"] <= t[k + 1] + 1)
    assert far == pytest.approx(np.nanmax(np.hypot(n, e)[w]), rel=0.012), said


def test_a_late_gnss_says_its_delay_and_what_is_left_without_it(matrix):
    c = _cols(matrix["13"])
    _q, said = _finding(matrix["13"], "late")
    lag, d, rest = _numbers(said, r"is # s late.*the place # m back.*it is # m off")
    of = lambda o, x: next(v for n, v in c.items() if n.startswith(o) and n.endswith(x))              # noqa: E731
    (t, la, lo), (u, ra, ro) = ((of(o, "time"), of(o, "lat"), of(o, "lon")) for o in ("truth", "gnss"))
    north, east = _metres(la, lo, la[0], lo[0])
    gn, ge = _metres(ra, ro, la[0], lo[0])

    def off(x):
        w = u - x >= t[0]
        return float(np.median(np.hypot(gn - np.interp(u - x, t, north), ge - np.interp(u - x, t, east))[w]))
    best = min(np.arange(0, 3, 0.01), key=off)
    assert lag == pytest.approx(best, abs=0.05) and d == pytest.approx(off(0), rel=0.02) and rest == pytest.approx(off(best), rel=0.05), (said, best, off(0), off(best))


def test_a_missed_target_says_the_nearest_it_came_and_when(matrix):
    c = {re.sub(r" \[.*", "", k): v for k, v in _cols(matrix["05"]).items()}
    _q, said = _finding(matrix["05"], "target")
    d, up, t = _numbers(said, r"missed by # m, # m too high, at # s")
    far = np.sqrt(sum((c["Physics.ned." + k] - c["Target.ned." + k]) ** 2 for k in "xyz"))
    k = int(np.nanargmin(far))
    assert up == pytest.approx(c["Target.ned.z"][k] - c["Physics.ned.z"][k], rel=0.006), said          # (down is positive)
    assert d == pytest.approx(far[k], rel=0.006) and t == pytest.approx(c["Time"][k], abs=0.051), (said, far[k], c["Time"][k])


def test_a_way_off_its_line_says_the_widest(matrix):
    c = _cols(matrix["09"])
    q, said = _finding(matrix["09"], "way")
    k, d, t = _numbers(said, r"waypoint # went # m off its line, at # s")
    lat0, lon0 = c["sixdof.lat"][0], c["sixdof.lon"][0]
    n, e = _metres(c["sixdof.lat"], c["sixdof.lon"], lat0, lon0)
    wn, we = _metres(c["gdn.wp.lat"], c["gdn.wp.lon"], lat0, lon0)
    new = np.flatnonzero(np.r_[True, (np.diff(wn) != 0) | (np.diff(we) != 0)])
    i = int(np.argmin(np.abs(c["time"] - t)))
    j = int(np.searchsorted(new, i, "right")) - 1
    a = (wn[new[j - 1]], we[new[j - 1]]) if j else (n[0], e[0])
    b = (wn[i], we[i])
    side = np.abs((b[0] - a[0]) * (e - a[1]) - (b[1] - a[1]) * (n - a[0])) / np.hypot(b[0] - a[0], b[1] - a[1])
    w = (c["time"] >= q["t0"]) & (c["time"] <= q["t1"])
    assert d == pytest.approx(side[w].max(), rel=0.012) and t == pytest.approx(c["time"][w][np.argmax(side[w])], abs=0.051), (said, side[w].max())


def test_a_height_that_left_says_from_what_to_what(matrix):
    c = _cols(matrix["14"])
    _q, said = _finding(matrix["14"], "left")
    a, b, t0, t1 = _numbers(said, r"went from # m to # m off true, between # and # s")
    t = next(iter(c.values()))
    of = lambda o: next(v for n, v in c.items() if n.startswith(o + "_pos_u"))                        # noqa: E731
    e = of("est") - of("true")
    before, after = np.median(e[t < t0]), np.median(e[t > t1])
    assert abs(a) == pytest.approx(abs(before), abs=0.15) and abs(b) == pytest.approx(abs(after), rel=0.05), (said, before, after)
    go = np.abs(e - before) / abs(after - before)
    assert np.median(go[(t > t0 - 5) & (t < t0)]) < 0.3 and np.median(go[(t > t1) & (t < t1 + 5)]) > 0.75, said


def test_a_solution_that_left_the_others_says_how_far_and_when(matrix):
    c = _cols(matrix["11"])
    _q, said = _finding(matrix["11"], "nav")
    d, t, rest = _numbers(said, r"INS2 left the other solutions, up to # m from the middle of them horizontally, at # s.*within # m of each other")
    P = {k: _metres(c[k + ".lat"], c[k + ".lon"], c["INS1.lat"][0], c["INS1.lon"][0]) for k in ("INS1", "INS2", "INS3")}
    far = np.hypot(*(P["INS2"][i] - (P["INS1"][i] + P["INS3"][i]) / 2 for i in (0, 1)))
    k = int(np.nanargmax(far))
    assert d == pytest.approx(far[k], rel=0.012) and t == pytest.approx(c["time"][k], abs=0.051), (said, far[k])
    assert rest == pytest.approx(np.nanmax(np.hypot(*(P["INS1"][i] - P["INS3"][i] for i in (0, 1)))), rel=0.012), said


def _mean(y, n):
    return np.convolve(y, np.ones(n) / n, "same")


def test_a_velocity_against_its_imu_says_the_most_between_them(matrix):
    """A rate of change is read over a second (the plot of the navigation page): the sentence says so."""
    c = _cols(matrix["01"])
    q, said = _finding(matrix["01"], "el:")
    n, t0, d = _numbers(said, r"accelerations: # times, from # s, by up to # m/s² \(averaged over 1 s\)")
    t = c["time"]
    r, p, y = (np.radians(c["nav.att." + k]) for k in ("roll", "pitch", "yaw"))
    f = [c["imu.acc_" + k] for k in "xyz"]
    f = [np.interp(t, t[np.isfinite(x)], x[np.isfinite(x)]) for x in f]
    x1, y1, z1 = f[0], np.cos(r) * f[1] - np.sin(r) * f[2], np.sin(r) * f[1] + np.cos(r) * f[2]
    x2, z2 = np.cos(p) * x1 + np.sin(p) * z1, -np.sin(p) * x1 + np.cos(p) * z1
    imu = (np.cos(y) * x2 - np.sin(y) * y1, np.sin(y) * x2 + np.cos(y) * y1, z2 + 9.80665)
    k = int(round(1 / np.median(np.diff(t))))
    e = np.sqrt(sum((_mean(np.gradient(c["nav.vel." + a], t), k) - _mean(b, k)) ** 2 for a, b in zip("ned", imu)))
    e[:k] = e[-k:] = 0
    assert d == pytest.approx(e.max(), rel=0.02) and e[(t >= t0 - 0.1) & (t < t0 + 3)].max() > 0.3 * d, (said, e.max())


def test_a_position_against_its_own_velocity_says_the_most_between_them(matrix):
    c = _cols(matrix["10"])
    q, said = _finding(matrix["10"], "posvel")
    d, = _numbers(said, r"up to # m/s between them \(averaged over 1 s\)")
    t = c["time"]
    n, e = _metres(c["model_latitude"], c["model_longitude"], c["model_latitude"][0], c["model_longitude"][0])
    k = int(round(1 / np.median(np.diff(t))))
    r = np.sqrt(sum((_mean(np.gradient(a, t), k) - _mean(c["model_vel_" + b], k)) ** 2 for a, b in ((n, "n"), (e, "e"), (-c["model_altitude"], "d"))))
    w = (t >= q["t0"]) & (t <= q["t1"])
    assert d == pytest.approx(r[w].max(), rel=0.05), (said, r[w].max())


def test_a_fin_that_ran_away_and_the_acceleration_that_went_the_other_way(matrix):
    """ "Stopped moving ... from 12.5 s" was read as frozen in its place: the fin had gone from 0.1 to 4.01 deg against its command first."""
    q, said = _finding(matrix["05"], "stopped")
    c = {re.sub(r" \[.*", "", k): v for k, v in _cols(matrix["05"]).items()}
    v, t = _numbers(said, r"fin2 ran to # deg against its command at # s, and stayed there to the end")
    e = c["Fins.fin2"] - c["Fins.fin2_cmd"]
    off = c["Time"][np.argmax(np.abs(e) > 0.2)]
    assert v == pytest.approx(c["Fins.fin2"][-1], abs=0.006) and t == pytest.approx(off, abs=0.06), (said, off)
    q, said = _finding(matrix["05"], "against")
    a, b, d = _numbers(said, r"acc_z went the other way than its command at [\d.]+ s, from # m/s\^2 to # m/s\^2, while its command stood at its limit, # m/s\^2")
    w = (c["Time"] >= q["t0"]) & (c["Time"] <= q["t1"])
    assert b > a and d < a and d == pytest.approx(c["Guidance.acc_z_cmd"][w].min(), rel=0.01) and b <= c["Guidance.acc_z"][w].max() * 1.01, said


def test_linked_moments_are_said_in_the_order_they_came(matrix):
    """One sentence under the headline, by the clock and with no cause: what ran away, whose command met its limit, how the target was missed."""
    s = Store()
    d = departures(s, s.open_file(matrix["05"]).id)
    said = re.sub("[\u2066-\u2069]", "", d["meanwhile"])
    assert said.startswith("In time order: at 12.4 s Fins.fin2 against its command, Guidance.acc_z against its command; at 12.8 s the command of Guidance.acc_z at its limit, -200"), said
    assert "Target missed, 81.8 m too high" in said and not re.search("because|caused|led to|due to", said)
    times = [float(x) for x in re.findall(r"at ([\d.]+) s", said)]
    assert times == sorted(times) and len(times) == 3
    c = {re.sub(r" \[.*", "", k): v for k, v in _cols(matrix["05"]).items()}
    assert times[1] == pytest.approx(c["Time"][np.argmax(c["Guidance.acc_z_cmd"] <= -200)], abs=0.06)
    for k in ("07", "14", "16"):                         # one finding alone has no order
        assert "In time order" not in departures(s, s.open_file(matrix[k]).id)["meanwhile"]
