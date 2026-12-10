#!/usr/bin/env python3
"""A lecture example for exterior ballistics: a point-mass model checked in the app, then explained with its views
and a report the app writes.

One generic 155 mm class shell (43.5 kg, 800 m/s, 45 deg, azimuth 285 deg) fired from sea level on a generic range
over the sea, flown by `ballistic_model.py` (copied beside the recordings so the students have the source) four ways:

    vacuum.csv          no air - the analytic check case: the parabola (analytic.*) and the difference (check.*)
    model_nominal.csv   the model under test: drag from the Cd(Mach) table, the standard atmosphere, no wind;
                        target.* the point it aims at (its own predicted impact)
    radar_track.csv     the firing as measured: the same model with the TRUE conditions (a head-and-cross wind, a shell
                        that drags 3 % more, a muzzle velocity 5 m/s lower, the Earth's rotation) plus a tracking
                        radar's noise; impact.* where it landed; miss.* / miss_met.* the radar minus each model at the
                        same time of flight
    model_with_met.csv  the model given the measured wind (and the Earth's rotation): most of the gap closes, what is
                        left is the drag / muzzle-velocity error; met_impact.* its predicted impact
    firing_table.csv    a firing table for Sweeps: elevation x muzzle velocity x atmosphere (standard / uniform sea-level
                        air) -> range, time of flight, apex, impact speed and angle, drift; with its study
                        firing_table.svsweep (the best elevation for range, across the muzzle velocities)

and the lecture's layout and report: lecture.template.json / lecture.template.he.json (a Signal Viewer template: the
tabs, the map's objects and the written report) and lecture_report.md / lecture_report.he.md (the same report text, for
`signalviewer-cli report --doc`). Deterministic: a fixed seed, fixed number formats.

    python tools/make_ballistics.py              # writes examples/ballistics/
"""
import json
import math
import os
import random
import shutil
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from . import REPO_EXAMPLES
from . import ballistic_model as bm

LAT0, LON0, ALT0 = 32.60, 34.60, 0.0        # the muzzle: a generic range over the sea, at sea level
AZIMUTH, ELEVATION, V0 = 285.0, 45.0, 800.0
DT, EVERY = 0.01, 5                          # the integration step and a sample every 5 steps: 20 Hz
SEED = 20261209

# the true conditions of the firing (what the radar sees) - the model under test knows none of them
TRUE_WIND_FROM, TRUE_WIND_SPEED = 250.0, 15.0          # deg (where it blows FROM), m/s
TRUE_CD_SCALE, TRUE_V0 = 1.02, 796.0
RADAR_POS_SIGMA, RADAR_POS_TAU, RADAR_VEL_SIGMA = 3.0, 2.0, 0.3     # m, s, m/s (each axis)

FILES = ["vacuum.csv", "model_nominal.csv", "radar_track.csv", "model_with_met.csv"]
COLORS = {"vacuum": "#8B949E", "model": "#3D8BFD", "radar": "#E5534B", "met": "#4CC38A"}
AXES = [("downrange", "#3D8BFD"), ("crossrange", "#F2A93B"), ("alt", "#B083F0")]      # the miss's three axes, a colour each


def wind_vector(frm: float, speed: float) -> Tuple[float, float]:
    """(east, north) of a wind blowing FROM `frm` degrees."""
    to = math.radians(frm + 180.0)
    return speed * math.sin(to), speed * math.cos(to)


def to_lla(east: np.ndarray, north: np.ndarray, up: np.ndarray):
    """The local frame on the WGS-84 ellipsoid's radii at the muzzle (flat Earth: the model's own assumption)."""
    a, e2 = 6378137.0, 6.69437999014e-3
    s = math.sin(math.radians(LAT0))
    rn = a * (1 - e2) / (1 - e2 * s * s) ** 1.5           # meridian radius
    re = a / math.sqrt(1 - e2 * s * s)                     # prime vertical radius
    return LAT0 + np.degrees(north / rn), LON0 + np.degrees(east / (re * math.cos(math.radians(LAT0)))), ALT0 + up


def shell(v0: float = V0, cd_scale: float = 1.0, elevation: float = ELEVATION) -> bm.Shell:
    return bm.Shell(v0=v0, elevation=elevation, azimuth=AZIMUTH, cd_scale=cd_scale)


def object_columns(p: str, tr: bm.Trajectory, sh: bm.Shell, cond: bm.Conditions) -> Dict[str, np.ndarray]:
    """One flight as a map object named `p` (lat / lon / alt, its pitch and yaw along the velocity, its velocity
    north / east / down) and the quantities a lecture looks at."""
    ch = bm.channels(tr, sh, cond)
    lat, lon, alt = to_lla(ch["east"], ch["north"], ch["up"])
    return {
        f"{p}.lat": lat, f"{p}.lon": lon, f"{p}.alt [m]": alt,
        f"{p}.att.pitch [deg]": ch["gamma"], f"{p}.att.yaw [deg]": ch["heading"],
        f"{p}.vel.n [m/s]": ch["vel_n"], f"{p}.vel.e [m/s]": ch["vel_e"], f"{p}.vel.d [m/s]": -ch["vel_u"],
        f"{p}.speed [m/s]": ch["speed"], f"{p}.mach": ch["mach"], f"{p}.cd": ch["cd"], f"{p}.rho [kg/m3]": ch["rho"],
        f"{p}.qbar [Pa]": ch["qbar"], f"{p}.drag [N]": ch["drag"], f"{p}.decel [m/s2]": ch["decel"],
        f"{p}.energy [J/kg]": ch["energy"], f"{p}.energy_resid [J/kg]": ch["energy_resid"],
        f"{p}.downrange [m]": ch["downrange"], f"{p}.crossrange [m]": ch["crossrange"],
    }


def aim_point(p: str, n: int, east: float, north: float) -> Dict[str, np.ndarray]:
    """A point aimed at (target / impact), held for the whole recording: the map draws it as a point."""
    lat, lon, _ = to_lla(np.array([east]), np.array([north]), np.array([0.0]))
    return {f"{p}.lat": np.full(n, lat[0]), f"{p}.lon": np.full(n, lon[0]), f"{p}.alt [m]": np.full(n, ALT0)}


def _fmt(name: str) -> str:
    base = name.split(" [")[0]
    if base == "time":
        return "%.4f"
    if base.endswith((".lat", ".lon")):
        return "%.8f"
    if base == "check.range_analytic":
        return "%.4f"
    if base.startswith("check.") or base.endswith("energy_resid"):
        return "%.3e"
    if base.endswith((".mach", ".cd")):
        return "%.4f"
    if base.endswith(".rho"):
        return "%.5f"
    if base.endswith((".qbar", ".drag")):
        return "%.1f"
    return "%.3f"


def write_csv(path: str, t: np.ndarray, cols: Dict[str, np.ndarray]) -> None:
    names = ["time"] + list(cols)
    data = [t] + [np.asarray(v, dtype=np.float64) for v in cols.values()]
    fm = [_fmt(n) for n in names]
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(",".join(names) + "\n")
        for i in range(len(t)):
            f.write(",".join(_cell(c[i], fo) for c, fo in zip(data, fm)) + "\n")


def _cell(v: float, fo: str) -> str:
    """a value as written: empty when there is none, never a negative zero"""
    if not np.isfinite(v):
        return ""
    x = fo % v
    return fo % 0.0 if float(x) == 0 else x


def flights() -> Dict[str, Tuple[bm.Trajectory, bm.Shell, bm.Conditions]]:
    """The four flights of the lecture."""
    we, wn = wind_vector(TRUE_WIND_FROM, TRUE_WIND_SPEED)
    out = {}
    for key, sh, cond in (
            ("vacuum", shell(), bm.Conditions(drag=False, latitude=LAT0)),
            ("model", shell(), bm.Conditions(latitude=LAT0)),
            ("truth", shell(TRUE_V0, TRUE_CD_SCALE), bm.Conditions(we, wn, coriolis=True, latitude=LAT0)),
            ("met", shell(), bm.Conditions(we, wn, coriolis=True, latitude=LAT0))):
        out[key] = (bm.fly(sh, cond, DT, EVERY), sh, cond)
    return out


def _miss(a: Dict[str, np.ndarray], pa: str, b: Dict[str, np.ndarray], pb: str, n: int, p: str) -> Dict[str, np.ndarray]:
    """a minus b at the same time of flight (both sampled on one 20 Hz grid from the muzzle; the impact samples, off
    the grid, and the time after the shorter flight are left empty)."""
    k = min(len(a[f"{pa}.alt [m]"]), len(b[f"{pb}.alt [m]"])) - 1
    out = {}
    for q, unit in (("downrange", " [m]"), ("crossrange", " [m]"), ("alt", " [m]")):
        d = np.full(n, np.nan)
        d[:k] = a[f"{pa}.{q}{unit}"][:k] - b[f"{pb}.{q}{unit}"][:k]
        out[f"{p}.{q}{unit}"] = d
    return out


def recordings(folder: str) -> Dict[str, Dict[str, float]]:
    """Writes the four recordings; returns each flight's facts (for the tests and the docs)."""
    fl = flights()
    facts = {k: bm.facts(tr, sh) for k, (tr, sh, _) in fl.items()}

    # the vacuum and its analytic parabola: downrange = v0 cos(th) t, height = v0 sin(th) t - g t^2 / 2
    tr, sh, cond = fl["vacuum"]
    vac = {k: v for k, v in object_columns("vacuum", tr, sh, cond).items()       # no air: no Cd, density or drag to show
           if k.split(" [")[0].rsplit(".", 1)[1] not in ("cd", "rho", "qbar", "drag", "decel")}
    th = math.radians(ELEVATION)
    xa, ha = V0 * math.cos(th) * tr.t, V0 * math.sin(th) * tr.t - 0.5 * bm.G0 * tr.t ** 2
    vac.update({"analytic.downrange [m]": xa, "analytic.alt [m]": ALT0 + ha,
                "check.d_downrange [m]": vac["vacuum.downrange [m]"] - xa, "check.d_alt [m]": vac["vacuum.alt [m]"] - ALT0 - ha,
                "check.range_analytic [m]": np.full(len(tr.t), V0 ** 2 * math.sin(2 * th) / bm.G0)})
    vac["check.range_error [m]"] = np.full(len(tr.t), facts["vacuum"]["range"] - vac["check.range_analytic [m]"][0])
    write_csv(os.path.join(folder, "vacuum.csv"), tr.t, vac)

    tr, sh, cond = fl["model"]
    mod = object_columns("model", tr, sh, cond)
    mod.update(aim_point("target", len(tr.t), tr.r[-1, 0], tr.r[-1, 1]))
    write_csv(os.path.join(folder, "model_nominal.csv"), tr.t, mod)

    tr, sh, cond = fl["met"]
    met = object_columns("met", tr, sh, cond)
    met.update(aim_point("met_impact", len(tr.t), tr.r[-1, 0], tr.r[-1, 1]))
    write_csv(os.path.join(folder, "model_with_met.csv"), tr.t, met)

    # the radar: the true flight, its position and velocity with noise (seeded); the rest computed from them as a
    # tracking radar's software would, in the standard atmosphere (it knows no wind)
    tr, sh, cond = fl["truth"]
    rnd = random.Random(SEED)
    n = len(tr.t)
    # a tracking radar's position error wanders slowly (its filter): a first-order Gauss-Markov process from zero at
    # the muzzle; its Doppler velocity has white noise
    k = math.exp(-DT * EVERY / RADAR_POS_TAU)
    err = np.zeros((n, 3))
    for i in range(1, n):
        err[i] = [k * err[i - 1, j] + math.sqrt(1 - k * k) * rnd.gauss(0, RADAR_POS_SIGMA) for j in range(3)]
    noisy_r = tr.r + err
    noisy_r[:, 2] = np.maximum(noisy_r[:, 2], 0.0)          # never below the ground it lands on
    noisy_r[-1, 2] = 0.0
    noisy_v = tr.v + np.array([[rnd.gauss(0, RADAR_VEL_SIGMA) for _ in range(3)] for _ in range(n)])
    seen = bm.Trajectory(tr.t, noisy_r, noisy_v, np.zeros(n))
    ch = bm.channels(seen, sh, bm.Conditions(latitude=LAT0))
    lat, lon, alt = to_lla(ch["east"], ch["north"], ch["up"])
    rad = {"radar.lat": lat, "radar.lon": lon, "radar.alt [m]": alt,
           "radar.att.pitch [deg]": ch["gamma"], "radar.att.yaw [deg]": ch["heading"],
           "radar.vel.n [m/s]": ch["vel_n"], "radar.vel.e [m/s]": ch["vel_e"], "radar.vel.d [m/s]": -ch["vel_u"],
           "radar.speed [m/s]": ch["speed"], "radar.mach": ch["mach"], "radar.energy [J/kg]": ch["energy"],
           "radar.downrange [m]": ch["downrange"], "radar.crossrange [m]": ch["crossrange"]}
    rad.update(aim_point("impact", n, noisy_r[-1, 0], noisy_r[-1, 1]))
    rad.update(_miss(rad, "radar", mod, "model", n, "miss"))
    rad.update(_miss(rad, "radar", met, "met", n, "miss_met"))
    write_csv(os.path.join(folder, "radar_track.csv"), tr.t, rad)
    return facts


# ------------------------------------------------------------------------------------------------ the firing table

TABLE_ELEV = [round(15 + 2.5 * k, 1) for k in range(25)]     # 15 ... 75 deg
TABLE_V0 = [200.0, 400.0, 600.0, 800.0, 1000.0]
TABLE_AIR = ["standard", "uniform"]
TABLE_DT = 0.05                                               # RK4 at 0.05 s: the range within millimetres of 0.01 s


def firing_table(path: str) -> None:
    """Every elevation x muzzle velocity x atmosphere: the facts of the flight (Coriolis on, no wind). 'uniform' is
    sea-level air at every height - drag alone, without the thinning air that lets a fast shell carry further up."""
    cols = ["run_id", "atmosphere", "v0_mps", "elevation_deg", "range_m", "tof_s", "apex_m", "impact_speed_mps",
            "impact_angle_deg", "drift_m", "range_vacuum_m", "range_ratio"]
    lines = [",".join(cols)]
    k = 0
    for air in TABLE_AIR:
        for v0 in TABLE_V0:
            for el in TABLE_ELEV:
                k += 1
                sh = shell(v0, elevation=el)
                f = bm.facts(bm.fly(sh, bm.Conditions(coriolis=True, latitude=LAT0, uniform_air=air == "uniform"), TABLE_DT, 1), sh)
                vac = v0 ** 2 * math.sin(math.radians(2 * el)) / bm.G0
                lines.append(",".join([str(k), air, "%g" % v0, "%g" % el, "%.1f" % f["range"], "%.2f" % f["tof"], "%.1f" % f["apex"],
                                       "%.1f" % f["impact_speed"], "%.2f" % f["impact_angle"], "%.2f" % f["drift"], "%.1f" % vac,
                                       "%.4f" % (f["range"] / vac)]))
    with open(path, "w", encoding="utf-8", newline="\n") as out:
        out.write("\n".join(lines) + "\n")


def sweep_study() -> dict:
    """firing_table.svsweep: the most range, for each muzzle velocity and atmosphere (Results > Across a column)."""
    roles = [("run_id", "id", "linear"), ("atmosphere", "hold", "category"), ("v0_mps", "hold", "ordinal"),
             ("elevation_deg", "param", "linear")] + \
        [(c, "output", "linear") for c in ("range_m", "tof_s", "apex_m", "impact_speed_mps", "impact_angle_deg", "drift_m",
                                           "range_vacuum_m", "range_ratio")]
    goal = {"column": "range_m", "direction": "max"}
    return {
        "kind": "signalviewer-sweep", "version": 1, "path": "firing_table.csv",
        "columns": [{"name": n, "role": r, "scale": s} for n, r, s in roles],
        "question": {"holdValues": {}, "goal": goal, "conditions": [], "derived": [], "outputAgg": "mean",
                     "objectives": [], "exclude": [], "active": 0, "combine": "and", "removed": [],
                     "goals": [{"name": "1", "conditions": [], "combine": "and", "optimize": [{**goal, "weight": 1}]}],
                     "across": {"column": "v0_mps", "top": 1, "robust": False}},
        "view": {"mode": "sets", "axes": ["atmosphere", "v0_mps", "elevation_deg", "range_m", "tof_s", "apex_m", "impact_angle_deg", "#goal", "#rank"],
                 "colorBy": "#holds", "filters": {}, "reversed": {}, "scales": {}, "hideConstant": True, "hideFlat": False,
                 "rerun": [], "onlyMissing": False, "center": "across", "mapX": None, "mapY": None, "scatterX": None, "scatterY": None,
                 "left": "question", "step": "results", "follow": False, "scope": {"key": "", "steps": []}},
        "merged": [], "log": [], "iterations": [],
    }


# ------------------------------------------------------------------------------------------------ the layout and report

WORDS: Dict[str, Dict[str, Any]] = {
    "en": {
        "name": "Exterior ballistics - a model against a firing (lecture)",
        "desc": "The lecture's tabs: the trajectories on the map, the side view, speed and drag, the model against the radar, the model's checks - and its written report.",
        "slots": {"vacuum": "Vacuum (no air)", "model": "The model under test", "radar": "The firing as measured (radar)", "met": "The model with the met message"},
        "tabs": ["Trajectory", "Side view", "Speed and drag", "Model vs measured", "Model checks"],
        "map": "The four flights",
        "side": {"vacuum": "Vacuum: height over downrange", "model": "Model: height over downrange", "radar": "Radar: height over downrange", "met": "Model + met: height over downrange"},
        "speed": "Speed", "mach": "Mach number", "cd": "Drag coefficient Cd", "drag": "Drag force", "qbar": "Dynamic pressure", "rho": "Air density",
        "alt": "Height over time", "down": "Downrange over time", "miss": "Radar minus model", "miss_met": "Radar minus model + met",
        "analytic": "Vacuum minus the analytic parabola", "resid": "Energy balance residual", "energy": "Specific energy", "gamma": "Flight-path angle",
    },
    "he": {
        "name": "בליסטיקה חיצונית - מודל מול ירי (הרצאה)",
        "desc": "הלשוניות של ההרצאה: המסלולים על המפה, מבט מהצד, מהירות וגרר, המודל מול המכ\"ם, בדיקות המודל - והדוח הכתוב.",
        "slots": {"vacuum": "ריק (בלי אוויר)", "model": "המודל הנבדק", "radar": "הירי כפי שנמדד (מכ\"ם)", "met": "המודל עם מברק המטאו"},
        "tabs": ["מסלול", "מבט מהצד", "מהירות וגרר", "מודל מול מדידה", "בדיקות המודל"],
        "map": "ארבעת המעופים",
        "side": {"vacuum": "ריק: גובה מול טווח", "model": "מודל: גובה מול טווח", "radar": "מכ\"ם: גובה מול טווח", "met": "מודל + מטאו: גובה מול טווח"},
        "speed": "מהירות", "mach": "מספר מאך", "cd": "מקדם גרר Cd", "drag": "כוח גרר", "qbar": "לחץ דינמי", "rho": "צפיפות האוויר",
        "alt": "גובה לאורך הזמן", "down": "טווח לאורך הזמן", "miss": "מכ\"ם פחות מודל", "miss_met": "מכ\"ם פחות מודל + מטאו",
        "analytic": "ריק פחות הפרבולה האנליטית", "resid": "שארית מאזן האנרגיה", "energy": "אנרגיה סגולית", "gamma": "זווית מסלול",
    },
}


def _sig(name: str, slot: str, color: Optional[str] = None) -> dict:
    return {"name": name, "slot": slot, **({"color": color} if color else {}), "width": 1.5}


def _plot(title: str, sigs: Sequence[dict], **kw) -> dict:
    return {"title": title, "signals": list(sigs), **kw}


def _object(p: str, slot: str, cls: str, track: str = "line") -> dict:
    roles = {r: {"name": f"{p}.{n}", "slot": slot} for r, n in (("lat", "lat"), ("lon", "lon"), ("alt", "alt"), ("pitch", "att.pitch"), ("yaw", "att.yaw"))}
    return {"name": p, "kind": "missile", "color": COLORS[slot], "roles": roles, "angleUnit": "deg", "altRef": "msl", "trail": True,
            "cls": cls, "track": track}


def _aim(p: str, slot: str, aim: str) -> dict:
    return {"name": p, "kind": "missile", "color": COLORS[slot], "aim": aim, "trail": False,
            "roles": {r: {"name": f"{p}.{r}", "slot": slot} for r in ("lat", "lon", "alt")}}


def template(lang: str) -> dict:
    """The lecture's layout as a Signal Viewer template (version 2): signals by name from four file slots - it opens on
    these recordings, or on another firing recorded with the same names - and the written report."""
    W = WORDS[lang]
    each = ("vacuum", "model", "radar", "met")

    def over(q: str, who: Sequence[str]) -> List[dict]:
        return [_sig(f"{w}.{q}", w, COLORS[w]) for w in who]
    tabs = [
        {"name": W["tabs"][0], "rows": 1, "cols": 1, "linkX": True, "plots": [
            {"title": W["map"], "mode": "3d", "signals": [], "objects": [
                _object("model", "model", "truth"), _object("radar", "radar", "receiver", "points"), _object("met", "met", "other", "dash"),
                _object("vacuum", "vacuum", "other", "dash"),
                _aim("target", "model", "target"), _aim("impact", "radar", "impact"), _aim("met_impact", "met", "impact")]}]},
        {"name": W["tabs"][1], "rows": 2, "cols": 2, "linkX": False, "plots": [
            _plot(W["side"][w], [_sig(f"{w}.alt", w, COLORS[w])], mode="xy", xSignal=f"{w}.downrange", xSlot=w) for w in each]},
        {"name": W["tabs"][2], "rows": 3, "cols": 2, "linkX": True, "plots": [
            _plot(W["speed"], over("speed", each)), _plot(W["mach"], over("mach", ("model", "radar", "met"))),
            _plot(W["cd"], over("cd", ("model", "met"))), _plot(W["drag"], over("drag", ("model", "met"))),
            _plot(W["qbar"], over("qbar", ("model", "met"))), _plot(W["rho"], over("rho", ("model",)))]},
        {"name": W["tabs"][3], "rows": 2, "cols": 2, "linkX": True, "plots": [
            _plot(W["alt"], over("alt", ("model", "radar", "met"))), _plot(W["down"], over("downrange", ("model", "radar", "met"))),
            _plot(W["miss"], [_sig(f"miss.{q}", "radar", c) for q, c in AXES]),
            _plot(W["miss_met"], [_sig(f"miss_met.{q}", "radar", c) for q, c in AXES])]},
        {"name": W["tabs"][4], "rows": 2, "cols": 2, "linkX": True, "plots": [
            _plot(W["analytic"], [_sig("check.d_downrange", "vacuum", AXES[0][1]), _sig("check.d_alt", "vacuum", AXES[2][1])]),
            _plot(W["resid"], over("energy_resid", ("vacuum", "model", "met"))),
            _plot(W["energy"], over("energy", ("vacuum", "model", "radar"))),
            _plot(W["gamma"], over("att.pitch", ("vacuum", "model", "radar")))]},
    ]
    return {"version": 2, "id": f"ballistics-lecture-{lang}", "name": W["name"], "description": W["desc"],
            "slots": [{"id": w, "name": W["slots"][w], "file": f} for w, f in zip(each, FILES)],
            "tabs": tabs, "report": {"v": 1, "text": REPORT[lang]}}


REPORT_EN = r"""# Exterior ballistics: a model checked against a firing

**What you will learn:** how a point-mass model of a shell is checked - first as a program (the vacuum case, its energy), then as a prediction against a measured firing - and what the miss that remains says about the wind, the drag and the muzzle velocity.

**The answer:** the model is right as a program but incomplete as a prediction: without the wind it misses the measured range by {{ abs(final({radar.downrange [m]}) - final({model.downrange [m]})) :,.0f }} m; given the met message, by {{ abs(final({radar.downrange [m]}) - final({met.downrange [m]})) :,.0f }} m.

## What is checked, and how

A point-mass model of a shell's flight (`ballistic_model.py`, beside the recordings) is run four ways and compared:

1. **In vacuum** - the same integrator with no air: it must reproduce the analytic parabola to round-off.
2. **The model under test** - drag from a table of Cd against Mach, the standard atmosphere, no wind.
3. **The firing as measured** - a tracking radar's record of the real flight. (Here it is simulated: a head-and-cross wind of 15 m/s, a shell that drags 2 % more than the table, a muzzle velocity 4 m/s lower, the Earth's rotation, radar noise.)
4. **The model with the met message** - the model given the measured wind and the Earth's rotation.

The shell: 43.5 kg, calibre 155 mm, fired at 800 m/s and 45° elevation toward azimuth 285°, from sea level. A generic shell on a generic range - textbook numbers, not a real system.

### The model in words

- The shell is a point of mass $m$. Its acceleration is gravity, a drag force along its velocity relative to the air $\mathbf{w}$, and (optionally) the Coriolis term:

$$\dot{\mathbf{v}} = -\frac{\rho(h)\, S\, C_D(M)}{2m}\,|\mathbf{v}-\mathbf{w}|\,(\mathbf{v}-\mathbf{w}) + \mathbf{g} - 2\,\Omega \times \mathbf{v}, \qquad \dot{\mathbf{r}} = \mathbf{v}$$

- $\rho$ and the speed of sound $a$ come from the International Standard Atmosphere; $M = |\mathbf{v}-\mathbf{w}|\,/\,a(h)$; $S = \pi d^2/4$.
- $C_D(M)$ is a table: low and flat below Mach 0.8, a steep rise through the sound barrier, a slow fall above it.
- Integrated with fourth-order Runge-Kutta at 0.01 s; the last step is shortened so the flight ends exactly on the ground.

### Assumptions

- A flat Earth; constant gravity; wind constant with height.
- No lift, no yaw of repose, no spin drift; the body points along its velocity (its pitch is the flight-path angle).

## The trajectories on the map

[[trajectory]]

## Key numbers

| | Vacuum | Model | Measured (radar) | Model + met |
|---|---|---|---|---|
| Range [m] | {{ final({vacuum.downrange [m]}) :,.0f }} | {{ final({model.downrange [m]}) :,.0f }} | {{ final({radar.downrange [m]}) :,.0f }} | {{ final({met.downrange [m]}) :,.0f }} |
| Time of flight [s] | {{ duration({vacuum.speed [m/s]}) :.1f }} | {{ duration({model.speed [m/s]}) :.1f }} | {{ duration({radar.speed [m/s]}) :.1f }} | {{ duration({met.speed [m/s]}) :.1f }} |
| Apex [m] | {{ max({vacuum.alt [m]}) :,.0f }} | {{ max({model.alt [m]}) :,.0f }} | {{ max({radar.alt [m]}) :,.0f }} | {{ max({met.alt [m]}) :,.0f }} |
| Impact speed [m/s] | {{ final({vacuum.speed [m/s]}) :.0f }} | {{ final({model.speed [m/s]}) :.0f }} | {{ final({radar.speed [m/s]}) :.0f }} | {{ final({met.speed [m/s]}) :.0f }} |
| Impact angle [°] | {{ -final({vacuum.att.pitch [deg]}) :.1f }} | {{ -final({model.att.pitch [deg]}) :.1f }} | {{ -final({radar.att.pitch [deg]}) :.1f }} | {{ -final({met.att.pitch [deg]}) :.1f }} |
| Drift, right + [m] | {{ final({vacuum.crossrange [m]}) :.0f }} | {{ final({model.crossrange [m]}) :.0f }} | {{ final({radar.crossrange [m]}) :.0f }} | {{ final({met.crossrange [m]}) :.0f }} |

The air takes away about two thirds of the vacuum range: the model lands at {{ final({model.downrange [m]}) / final({vacuum.downrange [m]}) * 100 :.0f }} % of it, and arrives at {{ final({model.speed [m/s]}) :.0f }} m/s instead of 800 m/s.

[[plot xy model.downrange, model.alt]]

## How the flight unfolds

The speed falls fast while the shell is supersonic and the air is dense. It crosses the sound barrier on the way up - $C_D$ peaks there, near Mach 1.05 - flies over the apex subsonic in thin air, and gains speed again on the way down, back toward Mach 1.

[[plot model.speed, radar.speed]]

[[plot model.mach]]

[[plot model.cd]]

[[plot model.drag]]

## The model against the measurement

| | Model | Model + met |
|---|---|---|
| Miss in range: radar − model [m] | {{ final({radar.downrange [m]}) - final({model.downrange [m]}) :+,.0f }} | {{ final({radar.downrange [m]}) - final({met.downrange [m]}) :+,.0f }} |
| Miss in drift: radar − model [m] | {{ final({radar.crossrange [m]}) - final({model.crossrange [m]}) :+,.0f }} | {{ final({radar.crossrange [m]}) - final({met.crossrange [m]}) :+,.0f }} |
| Time of flight: radar − model [s] | {{ duration({radar.speed [m/s]}) - duration({model.speed [m/s]}) :+.2f }} | {{ duration({radar.speed [m/s]}) - duration({met.speed [m/s]}) :+.2f }} |

Why the model misses:

- **The wind.** The model flew in still air; the firing had a 15 m/s wind from 250° - a head wind that shortens the range and a cross wind that pushes the shell to the right. Given the measured wind (the met message), the model closes most of the gap in range and nearly all of it in drift.
- **The drag and the muzzle velocity.** What is left after the met correction is the shell itself: it drags 2 % more than the table and left the muzzle 4 m/s slower. Both shorten the range; the met message cannot see them - a calibration firing can.
- **The Earth's rotation.** Coriolis moves the impact by a few tens of metres at this range - small, but not zero.

The gap along the flight (the radar minus each model at the same time of flight):

[[plot miss.downrange, miss.crossrange, miss.alt]]

[[plot miss_met.downrange, miss_met.crossrange, miss_met.alt]]

## The model's own checks

- **Against the analytic parabola.** In vacuum the range is $R = v_0^2 \sin 2\theta\,/\,g$ = {{ first({check.range_analytic [m]}) :,.2f }} m; the model's is {{ final({vacuum.downrange [m]}) :,.2f }} m (a difference of {{ first({check.range_error [m]}) :.1e }} m). Along the whole flight the largest difference is {{ absmax({check.d_downrange [m]}) :.1e }} m in range and {{ absmax({check.d_alt [m]}) :.1e }} m in height.
- **The energy balance.** The specific energy $e = v^2/2 + g\,h$ falls only by the work of the drag, $e(t) - e(0) - W_{drag}(t) = 0$; the residual stays at {{ absmax({model.energy_resid [J/kg]}) :.1e }} J/kg of {{ first({model.energy [J/kg]}) :,.0f }} J/kg.
- **The step.** Halving the step (0.01 → 0.005 s) changes the range by less than a millimetre (the example's tests check it).

[[plot check.d_downrange, check.d_alt]]

[[plot vacuum.energy_resid, model.energy_resid, met.energy_resid]]

## Conclusions, and questions for the students

- The model is right as a program: it meets the analytic case and conserves energy to round-off.
- It is incomplete as a prediction: without the wind it misses by {{ final({radar.downrange [m]}) - final({model.downrange [m]}) :+,.0f }} m in range and {{ final({radar.crossrange [m]}) - final({model.crossrange [m]}) :+,.0f }} m in drift; with the met message by {{ final({radar.downrange [m]}) - final({met.downrange [m]}) :+,.0f }} m and {{ final({radar.crossrange [m]}) - final({met.crossrange [m]}) :+,.0f }} m.

Questions:

1. Why does the speed fall fastest in the first seconds, and why does the shell speed up again after the apex for a while?
2. $C_D$ is largest near 22 s, yet the drag force is largest at the muzzle. Why? Where is the dynamic pressure largest?
3. Estimate by hand how much of the remaining miss the 2 % drag error explains, and how much the 4 m/s - then check it with `ballistic_model.py`.
4. In the firing table (Sweeps), which elevation gives the most range at each muzzle velocity? Why is it below 45° in uniform air, and above 45° for a fast shell in the standard atmosphere?
5. Which measurement would you add to the firing to separate the drag error from the muzzle-velocity error?
"""

REPORT_HE = r"""# בליסטיקה חיצונית: מודל שנבדק מול ירי

**מה לומדים:** איך בודקים מודל נקודת-מסה של פגז - קודם כתוכנה (המקרה בריק, האנרגיה שלו), אחר כך כחיזוי מול ירי שנמדד - ומה ההחטאה שנשארת מספרת על הרוח, על הגרר ועל מהירות הלוע.

**התשובה:** המודל נכון כתוכנה אבל חלקי כחיזוי: בלי הרוח הוא מחטיא את הטווח שנמדד ב-{{ abs(final({radar.downrange [m]}) - final({model.downrange [m]})) :,.0f }} מ'; עם מברק המטאו ב-{{ abs(final({radar.downrange [m]}) - final({met.downrange [m]})) :,.0f }} מ'.

## מה נבדק, ואיך

מודל נקודת-מסה של מעוף פגז (`ballistic_model.py`, ליד ההקלטות) מורץ בארבע דרכים ומושווה:

1. **בריק** - אותו אינטגרטור בלי אוויר: הוא חייב לשחזר את הפרבולה האנליטית עד שגיאת העיגול.
2. **המודל הנבדק** - גרר מטבלת Cd מול מאך, האטמוספרה התקנית, בלי רוח.
3. **הירי כפי שנמדד** - רישום של מכ"ם עוקב של המעוף האמיתי. (כאן הוא מדומה: רוח פנים וצד של 15 מ'/ש', פגז שגוררו גדול ב-2% מהטבלה, מהירות לוע נמוכה ב-4 מ'/ש', סיבוב כדור הארץ, רעש מכ"ם.)
4. **המודל עם מברק המטאו** - המודל כשנותנים לו את הרוח שנמדדה ואת סיבוב כדור הארץ.

הפגז: 43.5 ק"ג, קוטר 155 מ"מ, נורה ב-800 מ'/ש' ובהגבהה של 45° לאזימוט 285°, מגובה פני הים. פגז כללי בטווח כללי - מספרים של ספר לימוד, לא מערכת אמיתית.

### המודל במילים

- הפגז הוא נקודה בעלת מסה $m$. התאוצה שלו היא כובד, כוח גרר לאורך המהירות ביחס לאוויר $\mathbf{w}$, ו(לבחירה) איבר קוריוליס:

$$\dot{\mathbf{v}} = -\frac{\rho(h)\, S\, C_D(M)}{2m}\,|\mathbf{v}-\mathbf{w}|\,(\mathbf{v}-\mathbf{w}) + \mathbf{g} - 2\,\Omega \times \mathbf{v}, \qquad \dot{\mathbf{r}} = \mathbf{v}$$

- $\rho$ ומהירות הקול $a$ באים מהאטמוספרה התקנית הבינלאומית; $M = |\mathbf{v}-\mathbf{w}|\,/\,a(h)$; $S = \pi d^2/4$.
- $C_D(M)$ הוא טבלה: נמוך ושטוח מתחת למאך 0.8, עלייה תלולה במעבר מחסום הקול, ירידה איטית מעליו.
- האינטגרציה ברונגה-קוטה מסדר רביעי בצעד 0.01 ש'; הצעד האחרון מקוצר כך שהמעוף נגמר בדיוק על הקרקע.

### הנחות

- כדור ארץ שטוח; כובד קבוע; רוח קבועה עם הגובה.
- אין עילוי, אין זווית התקפה, אין סחיפת סיבוב; הגוף מצביע לאורך מהירותו (העלרוד שלו הוא זווית המסלול).

## המסלולים על המפה

[[trajectory]]

## המספרים העיקריים

| | ריק | מודל | נמדד (מכ"ם) | מודל + מטאו |
|---|---|---|---|---|
| טווח [מ'] | {{ final({vacuum.downrange [m]}) :,.0f }} | {{ final({model.downrange [m]}) :,.0f }} | {{ final({radar.downrange [m]}) :,.0f }} | {{ final({met.downrange [m]}) :,.0f }} |
| זמן מעוף [ש'] | {{ duration({vacuum.speed [m/s]}) :.1f }} | {{ duration({model.speed [m/s]}) :.1f }} | {{ duration({radar.speed [m/s]}) :.1f }} | {{ duration({met.speed [m/s]}) :.1f }} |
| שיא הגובה [מ'] | {{ max({vacuum.alt [m]}) :,.0f }} | {{ max({model.alt [m]}) :,.0f }} | {{ max({radar.alt [m]}) :,.0f }} | {{ max({met.alt [m]}) :,.0f }} |
| מהירות פגיעה [מ'/ש'] | {{ final({vacuum.speed [m/s]}) :.0f }} | {{ final({model.speed [m/s]}) :.0f }} | {{ final({radar.speed [m/s]}) :.0f }} | {{ final({met.speed [m/s]}) :.0f }} |
| זווית פגיעה [°] | {{ -final({vacuum.att.pitch [deg]}) :.1f }} | {{ -final({model.att.pitch [deg]}) :.1f }} | {{ -final({radar.att.pitch [deg]}) :.1f }} | {{ -final({met.att.pitch [deg]}) :.1f }} |
| סחיפה, ימינה + [מ'] | {{ final({vacuum.crossrange [m]}) :.0f }} | {{ final({model.crossrange [m]}) :.0f }} | {{ final({radar.crossrange [m]}) :.0f }} | {{ final({met.crossrange [m]}) :.0f }} |

האוויר לוקח בערך שני שלישים מטווח הריק: המודל נוחת ב-{{ final({model.downrange [m]}) / final({vacuum.downrange [m]}) * 100 :.0f }}% ממנו, ומגיע במהירות {{ final({model.speed [m/s]}) :.0f }} מ'/ש' במקום 800 מ'/ש'.

[[plot xy model.downrange, model.alt]]

## איך המעוף מתפתח

המהירות יורדת מהר כל עוד הפגז על-קולי והאוויר צפוף. הוא חוצה את מחסום הקול בדרך למעלה - שם $C_D$ בשיאו, סביב מאך 1.05 - עובר את שיא הגובה בתת-קולי באוויר דליל, ומאיץ שוב בדרך למטה, חזרה לעבר מאך 1.

[[plot model.speed, radar.speed]]

[[plot model.mach]]

[[plot model.cd]]

[[plot model.drag]]

## המודל מול המדידה

| | מודל | מודל + מטאו |
|---|---|---|
| החטאה בטווח: מכ"ם − מודל [מ'] | {{ final({radar.downrange [m]}) - final({model.downrange [m]}) :+,.0f }} | {{ final({radar.downrange [m]}) - final({met.downrange [m]}) :+,.0f }} |
| החטאה בסחיפה: מכ"ם − מודל [מ'] | {{ final({radar.crossrange [m]}) - final({model.crossrange [m]}) :+,.0f }} | {{ final({radar.crossrange [m]}) - final({met.crossrange [m]}) :+,.0f }} |
| זמן מעוף: מכ"ם − מודל [ש'] | {{ duration({radar.speed [m/s]}) - duration({model.speed [m/s]}) :+.2f }} | {{ duration({radar.speed [m/s]}) - duration({met.speed [m/s]}) :+.2f }} |

למה המודל מחטיא:

- **הרוח.** המודל טס באוויר שקט; בירי נשבה רוח של 15 מ'/ש' מ-250° - רוח פנים שמקצרת את הטווח ורוח צד שדוחפת את הפגז ימינה. כשנותנים למודל את הרוח שנמדדה (מברק המטאו), רוב הפער בטווח נסגר וכמעט כל הפער בסחיפה.
- **הגרר ומהירות הלוע.** מה שנשאר אחרי תיקון המטאו הוא הפגז עצמו: הוא גורר 2% יותר מהטבלה ויצא מהלוע לאט יותר ב-4 מ'/ש'. שניהם מקצרים את הטווח; מברק המטאו לא רואה אותם - ירי כיול כן.
- **סיבוב כדור הארץ.** קוריוליס מזיז את נקודת הפגיעה בכמה עשרות מטרים בטווח הזה - מעט, אבל לא אפס.

הפער לאורך המעוף (המכ"ם פחות כל מודל באותו זמן מעוף):

[[plot miss.downrange, miss.crossrange, miss.alt]]

[[plot miss_met.downrange, miss_met.crossrange, miss_met.alt]]

## הבדיקות של המודל עצמו

- **מול הפרבולה האנליטית.** בריק הטווח הוא $R = v_0^2 \sin 2\theta\,/\,g$ = {{ first({check.range_analytic [m]}) :,.2f }} מ'; של המודל {{ final({vacuum.downrange [m]}) :,.2f }} מ' (הפרש של {{ first({check.range_error [m]}) :.1e }} מ'). לאורך כל המעוף ההפרש הגדול ביותר הוא {{ absmax({check.d_downrange [m]}) :.1e }} מ' בטווח ו-{{ absmax({check.d_alt [m]}) :.1e }} מ' בגובה.
- **מאזן האנרגיה.** האנרגיה הסגולית $e = v^2/2 + g\,h$ יורדת רק בעבודת הגרר, $e(t) - e(0) - W_{drag}(t) = 0$; השארית נשארת {{ absmax({model.energy_resid [J/kg]}) :.1e }} ג'אול/ק"ג מתוך {{ first({model.energy [J/kg]}) :,.0f }} ג'אול/ק"ג.
- **הצעד.** חציית הצעד (0.01 ← 0.005 ש') משנה את הטווח בפחות ממילימטר (הבדיקות של הדוגמה בודקות זאת).

[[plot check.d_downrange, check.d_alt]]

[[plot vacuum.energy_resid, model.energy_resid, met.energy_resid]]

## מסקנות, ושאלות לסטודנטים

- המודל נכון כתוכנה: הוא עומד במקרה האנליטי ושומר אנרגיה עד שגיאת העיגול.
- הוא חלקי כחיזוי: בלי הרוח הוא מחטיא ב-{{ final({radar.downrange [m]}) - final({model.downrange [m]}) :+,.0f }} מ' בטווח וב-{{ final({radar.crossrange [m]}) - final({model.crossrange [m]}) :+,.0f }} מ' בסחיפה; עם מברק המטאו ב-{{ final({radar.downrange [m]}) - final({met.downrange [m]}) :+,.0f }} מ' וב-{{ final({radar.crossrange [m]}) - final({met.crossrange [m]}) :+,.0f }} מ'.

שאלות:

1. למה המהירות יורדת הכי מהר בשניות הראשונות, ולמה הפגז מאיץ שוב לזמן מה אחרי שיא הגובה?
2. $C_D$ הכי גדול סביב 22 ש', אבל כוח הגרר הכי גדול ביציאה מהלוע. למה? היכן הלחץ הדינמי הכי גדול?
3. העריכו ביד כמה מההחטאה שנשארה מסביר הגרר העודף של 2%, וכמה ה-4 מ'/ש' - ואז בדקו עם `ballistic_model.py`.
4. בטבלת הירי (Sweeps), איזו הגבהה נותנת את הטווח הגדול ביותר בכל מהירות לוע? למה היא מתחת ל-45° באוויר אחיד, ומעל 45° לפגז מהיר באטמוספרה התקנית?
5. איזו מדידה הייתם מוסיפים לירי כדי להפריד בין שגיאת הגרר לשגיאת מהירות הלוע?
"""

REPORT = {"en": REPORT_EN, "he": REPORT_HE}


def main(out: Optional[str] = None) -> Dict[str, Dict[str, float]]:
    folder = out or os.path.join(REPO_EXAMPLES, "ballistics")
    os.makedirs(folder, exist_ok=True)
    # the source beside the data - from the repository's copy (a package ships examples/ballistics/ballistic_model.py
    # as it is, and its own module may be compiled); the tests keep the two the same
    if os.path.isfile(bm.__file__) and bm.__file__.endswith(".py") and not out:
        shutil.copyfile(bm.__file__, os.path.join(folder, "ballistic_model.py"))
    facts = recordings(folder)
    firing_table(os.path.join(folder, "firing_table.csv"))
    with open(os.path.join(folder, "firing_table.svsweep"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(sweep_study(), f, indent=1)
        f.write("\n")
    for lang, suffix in (("en", ""), ("he", ".he")):
        with open(os.path.join(folder, f"lecture.template{suffix}.json"), "w", encoding="utf-8", newline="\n") as f:
            json.dump(template(lang), f, indent=1, ensure_ascii=False)
            f.write("\n")
        with open(os.path.join(folder, f"lecture_report{suffix}.md"), "w", encoding="utf-8", newline="\n") as f:
            f.write(REPORT[lang])
    for k, v in facts.items():
        print(f"{k:>7}: " + ", ".join(f"{n} {x:.2f}" for n, x in v.items()))
    print(folder)
    return facts


if __name__ == "__main__":
    main()
