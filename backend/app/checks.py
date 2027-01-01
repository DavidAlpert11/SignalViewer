"""
Checks from the command line (T57): pass / fail of recordings against limits, for test benches
and CI - the app's limits (T13, svcore/limits.py) without the window.

    signalviewer-cli check runs/*.csv --checks checks.json [--junit results.xml]
    signalviewer-cli check flight.bin --template "My limits"      # the limits saved in a template

A checks file:
    {"checks": [
      {"signal": "EngineTemp", "hi": 90},
      {"name": "Speed while cruising", "signal": "Speed", "lo": 20, "hi": 80,
       "during": {"state": "DriveMode", "value": "CRUISE"}},           # every CRUISE stretch
      {"signal": "ATT.Roll", "lo": -30, "hi": 30, "t0": 5, "t1": 120,
       "scale": 1, "offset": 0}
    ]}
`names` (FI 13, optional): the requirement's name in another language - {"name": "Pressure below 25 bar",
"names": {"he": "..."}}: a Hebrew report and the app in Hebrew show it; CI, JUnit and the measures keep `name`.
`during.occurrence`: 1 = the first stretch, 2 = the second..., -1 = the last; left out = all.
CC11 - requirements of other kinds (`"kind"`; without one a check is a range, as always - old files read the same):
      {"kind": "settle", "signal": "Pos", "target": 10, "band_pct": 2, "by": 1.5, "t0": 5},
      {"kind": "overshoot", "signal": "Pos", "ref": "Pos_cmd", "max_pct": 20},
      {"kind": "rise", ...  "within": 0.4}, {"kind": "sserror", ... "max": 0.05, "last": 1},
      {"kind": "rate", "signal": "Valve", "max": 40}, {"kind": "track", "signal": "Pos", "ref": "Pos_cmd", "abs": 0.5},
      {"kind": "order", "first": {"signal": "Cmd", "above": 0.5}, "then": {"signal": "Pos", "above": 0.1}}
      {"kind": "places", "signal": "Vib", "like": "knock", "at_most": 0}       # or "at_least"; the shape: top "shapes"
(svcore/requirements.py says what each measures.) The app writes a "places" check without "kind" and with a "during"
no file has (NEWER): 1.65 and earlier then judge the rest of the file and say this one needs a newer version, instead of
refusing the whole file for a kind they do not know. Never a silent pass.
Signal names as in the API (the unit may be left out). The values checked are scale * y + offset,
as plotted in the app. `"unit"` (OR-N6, optional): the unit the limits are written in - a signal that names another
unit of the same kind ("Pressure [bar]" against limits in "mbar") is converted; one that names none is compared as it
is, and the result says so.

Against a golden run (T58):
    signalviewer-cli compare golden.csv new/*.csv --tol-pct 2 [--tolerances tol.json] [--junit r.xml]
"""
import contextlib
import json
import os
import sys
from typing import Any, Dict, List, Optional, Tuple
from xml.sax.saxutils import escape, quoteattr

import numpy as np

from app.on_the_line import seen_range
from app.reportparts_investigate import noise_said
from svcore.compare import loop_angle_period
from svcore.limits import check_limits, passed_sides
from svcore.naming import SignalNameError, resolve_signal_name
from svcore import requirements as req
from svcore import shape as sh


class ChecksError(ValueError):
    """The checks themselves are wrong (file, template) - nothing was checked."""


CHECKS_NEXT_TO = "checks.json"
NEWER = "(places like a shape: needs Signal Viewer 2.0)"


def checks_file_for(path: str) -> Optional[str]:
    """The checks file the app uses for a recording: `<name>.checks.json` beside it, else a `checks.json` in its
    folder (the CLI's `--checks` file kept with the runs it checks)."""
    base = os.path.splitext(path)[0] + ".checks.json"
    if os.path.isfile(base):
        return base
    near = os.path.join(os.path.dirname(path), CHECKS_NEXT_TO)
    return near if os.path.isfile(near) else None


def load_checks(path: str) -> List[dict]:
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
    except OSError as e:
        raise ChecksError(f"Cannot read the checks file {path}: {e.strerror or e}.") from None
    except ValueError as e:
        raise ChecksError(f"The checks file {path} is not valid JSON: {e}.") from None
    items = d.get("checks") if isinstance(d, dict) else d
    if not isinstance(items, list) or not items:
        raise ChecksError(f'{path}: expected {{"checks": [ ... ]}} with at least one check.')
    shapes = d.get("shapes") if isinstance(d, dict) else None
    items = [_places_check(c, shapes if isinstance(shapes, dict) else {}) for c in items]
    for i, c in enumerate(items, 1):
        if not isinstance(c, dict) or (not c.get("signal") and c.get("kind") != "order"):
            raise ChecksError(f"{path}: check {i} has no \"signal\".")
        bad = req.validate(c)                            # CC11: a range (lo / hi) or a requirement of another kind
        if bad:
            raise ChecksError(f"{path}: check {i} ({c.get('name') or c.get('signal') or c.get('kind')}): {bad}.")
        if c.get("names") is not None and not (isinstance(c["names"], dict) and all(isinstance(v, str) for v in c["names"].values())):
            raise ChecksError(f'{path}: check {i}: "names" is the name per language, e.g. {{"he": "..."}}.')
        if c.get("kind") == "places" and not c.get("_shape"):
            raise ChecksError(f'{path}: check {i}: there is no shape named "{c.get("like")}" under "shapes" in this file.')
        if c.get("kind") == "places":
            try:
                sh.clean(c["_shape"])
            except sh.ShapeError as e:
                raise ChecksError(f'{path}: check {i}: the shape "{c["like"]}" under "shapes" is damaged. {e}') from None
        dur = c.get("during")
        if dur is not None and (not isinstance(dur, dict) or not dur.get("state") or "value" not in dur):
            raise ChecksError(f"{path}: check {i}: \"during\" needs \"state\" and \"value\".")
    return items


def _places_check(c: Any, shapes: dict) -> Any:
    """A check of places like a shape as it is judged: its kind and the shape of its name, without what older versions read."""
    if not isinstance(c, dict) or not c.get("like") or c.get("kind", "places") != "places":
        return c
    out = {k: v for k, v in c.items() if not (k == "hi" or (k == "during" and isinstance(v, dict) and v.get("state") == NEWER))}
    return {**out, "kind": "places", "_shape": shapes.get(c["like"])}


def in_language(checks: List[dict], lang: Optional[str]) -> List[dict]:
    """FI 13: the checks with each requirement's name in `lang` where the file gives one (`names`), else as written."""
    out = []
    for c in checks:
        alt = (c.get("names") or {}).get(lang) if lang and isinstance(c.get("names"), dict) else None
        # the name as written stays as `_name`: a check's id (results.json, regression) never depends on the language
        out.append({**c, "name": alt, "_name": c.get("name")} if isinstance(alt, str) and alt.strip() else c)
    return out


def template_checks(template_ref: str, path: str) -> List[dict]:
    """The limits saved in a template, as checks for one file (the template matched to the file
    the way the app does). Each plotted signal with limits is a check, with its scale / offset."""
    from app import batch
    from app.store import Store
    from svcore import templates as tplm
    all_ = batch.all_templates()
    t = batch.find_template(template_ref, all_)
    e = tplm.expand(t, all_)
    st = Store()
    with contextlib.redirect_stdout(sys.stderr):
        st.open_file(os.path.abspath(path))
    runs = st.list()
    resolved = tplm.resolve(t, all_, tplm.auto_bind(e, runs), runs)
    how = tplm.changes(t, all_)
    out, seen = [], set()
    for tab in resolved["tabs"]:
        for p in tab["plots"]:
            for s in p["signals"]:
                lim = s.get("limits") or {}
                if lim.get("lo") is None and lim.get("hi") is None:
                    continue
                name = s["sig"].split("/", 1)[-1]
                key = (name, lim.get("lo"), lim.get("hi"), s.get("scale"), s.get("offset"))
                if key in seen:                       # the same signal and limits in two plots
                    continue
                seen.add(key)
                tf = how.get(name) or {}
                if tf.get("expr"):
                    raise ChecksError(f'"{name}" was changed by a formula ({tf["expr"]}) when the template was saved and its limits are of the '
                                      "changed signal: write them in a checks file, or judge the recording in the app.")
                k = s.get("scale") if s.get("scale") is not None else 1      # limits of a converted signal (rpm) are not rad/s's
                s = {**s, "scale": k * tf.get("scale", 1), "offset": k * tf.get("offset", 0) + (s.get("offset") or 0)}
                out.append({"signal": name, "lo": lim.get("lo"), "hi": lim.get("hi"),
                            "scale": s.get("scale") if s.get("scale") is not None else 1, "offset": s.get("offset") or 0})
    if not out:
        raise ChecksError(f'The template "{t.get("name")}" has no limits on the signals of {os.path.basename(path)} '
                          "(set them in the app: a signal's properties > Limits, then save the template).")
    return out


def _windows(store, run_id: str, names: List[str], c: dict, where: str) -> Tuple[List[Tuple[Optional[float], Optional[float]]], str]:
    """The time windows a check covers, and how to say them."""
    t0, t1 = c.get("t0"), c.get("t1")
    dur = c.get("during")
    if not dur:
        say = "" if t0 is None and t1 is None else f"{'start' if t0 is None else _sec(t0)} – {'end' if t1 is None else _sec(t1)} s"
        return [(t0, t1)], say
    from app.routes.data import _stretches
    state = resolve_signal_name(names, str(dur["state"]), where)
    sid = f"{run_id}/{state}"
    st, sy = store.signal(sid)
    value = dur["value"]
    if isinstance(value, str):
        labels = store.labels(sid) or {}
        hit = [k for k, v in labels.items() if str(v).casefold() == value.casefold()]
        if not hit:
            known = ", ".join(sorted({str(v) for v in labels.values()})[:12]) or "none - give the number"
            raise SignalNameError(f"{state} has no value {value!r} in {where} (its values: {known}).")
        value = hit[0]
    parts = [(a, b) for a, b, v in _stretches(sid, np.asarray(st, dtype=np.float64), sy, where=store) if v == float(value)]
    if t0 is not None or t1 is not None:                # both given: the stretches inside the window
        lo, hi = (-np.inf if t0 is None else t0), (np.inf if t1 is None else t1)
        parts = [(max(a, lo), min(b, hi)) for a, b in parts if b > lo and a < hi]
    occ = dur.get("occurrence")
    say = f"while {state} = {dur['value']}"
    if occ not in (None, "all"):
        k = int(occ) - 1 if int(occ) > 0 else len(parts) + int(occ)
        parts = [parts[k]] if 0 <= k < len(parts) else []
        say += f" (stretch {occ})"
    return parts, say


def run_checks(path: str, checks: List[dict], store: Any = None, run_id: Optional[str] = None) -> Dict[str, Any]:
    """Every check on one file: {file, results: [{name, status: pass|fail|error|skipped, ...}]}.
    store + run_id: the file already open in the app (its Checks view - the same verdict as the CLI's)."""
    where = os.path.basename(path)
    out: Dict[str, Any] = {"file": path, "results": []}
    if store is not None and run_id is not None:
        lr = store.runs[run_id]
    else:
        from app.store import Store
        store = Store()
        try:
            with contextlib.redirect_stdout(sys.stderr):  # the readers print progress
                lr = store.open_file(os.path.abspath(path))
        except Exception as e:                           # unreadable: every check is an error
            msg = str(e) or e.__class__.__name__
            out["error"] = msg
            out["results"] = [{"name": c.get("name") or c["signal"], "status": "error", "message": msg} for c in checks]
            return out
    names = list(lr.run.signals.keys())
    for c in checks:
        if c.get("kind", "range") != "range":            # CC11: settle, overshoot, rise, sserror, rate, track, order
            out["results"].append(_requirement(store, lr.id, names, c, where))
            continue
        res: Dict[str, Any] = {"name": c.get("name") or c["signal"], "lo": c.get("lo"), "hi": c.get("hi")}
        try:
            full = resolve_signal_name(names, str(c["signal"]), where)
            res["signal"] = full
            wins, say = _windows(store, lr.id, names, c, where)
            res["window"] = say
            if not c.get("name") and say:
                res["name"] = f"{c['signal']} {say}"
            if not wins:
                res.update(status="skipped", message=f"no stretch {say} in {where}")
                out["results"].append(res)
                continue
            t, y = store.signal(f"{lr.id}/{full}")
            t = np.asarray(t, dtype=np.float64)
            y = np.asarray(y, dtype=np.float64) * float(c.get("scale", 1) or 1) + float(c.get("offset", 0) or 0)
            note = ""
            if c.get("unit"):                            # OR-N6: limits written in a unit - the signal brought to it
                from svcore import reportparts as rp
                from svcore import units as un
                cu, su = str(c["unit"]).strip(), un.unit_of(full, rp.units_of(lr.id))
                if not su:
                    note = f"{full} names no unit: compared with limits in {cu} as it is"
                elif not un.same_unit(su, cu):
                    if not un.conversion(su, cu):
                        raise ValueError(f"{full} is in {su} and the limits in {cu}: these do not convert into each "
                                         f"other - give the limits in {su}, or the signal's unit in the names file")
                    y = un.convert(y, su, cu)
                    note = f"{full} converted from {su} to {cu}"
                res["unit"] = cu
            windows = [(None, None) if a is None and b is None else (-np.inf if a is None else a, np.inf if b is None else b) for a, b in wins]
            parts = [check_limits(t, y, c.get("lo"), c.get("hi"), a, b) for a, b in windows]
            failed = [p for p in parts if not p["pass"]]
            res["samples"] = sum(p["samples"] for p in parts)
            if not res["samples"]:
                res.update(status="skipped", message=f"{full} has no samples {say or 'in the file'}")
            elif failed:
                worst = max(failed, key=lambda p: abs(p["worst"]))
                res.update(status="fail", violations=sum(p["violations"] for p in failed),
                           timeOutside=sum(p["timeOutside"] for p in failed),
                           first=min(p["first"] for p in failed), last=max(p["last"] for p in failed),
                           worst=worst["worst"], worstT=worst["worstT"])
                # C1: in words, not the file's field names ("above hi"); a time to the ms without trailing zeros
                side = "above the upper limit" if worst["worst"] > 0 else "below the lower limit"
                res["message"] = (f"{full}: {res['violations']} {'time' if res['violations'] == 1 else 'times'} outside, first at {_sec(res['first'])} s; "
                                  f"worst {abs(worst['worst']):.4g} {side} at {_sec(worst['worstT'])} s")
                if note:
                    res["message"] += f" ({note})"
            else:
                res["status"] = "pass"
                near = min((p for p in parts if p.get("margin") is not None), key=lambda p: p["margin"], default=None)
                if near is not None:                     # TM4: how close the pass came (the results file, the Results table)
                    res.update(closest=near["closest"], closestT=near["closestT"], margin=near["margin"], near=near["near"])
                if note:
                    res["message"] = note
            if res["status"] in ("pass", "fail"):         # where on the signal it was read, for its picture
                part = worst if failed else near
                if part is not None and len(t):
                    sides = [passed_sides(t, y, c.get("lo"), c.get("hi"), a, b) for (a, b), p in zip(windows, parts) if not p["pass"]]
                    res["seen"] = seen_range(part, wins, sides, (float(t[0]), float(t[-1])))
                    if c.get("unit") and su and note:      # drawn in the unit it was judged in: what that does to the signal's own values
                        z = un.convert(np.array([0.0, 1.0]) * float(c.get("scale", 1) or 1) + float(c.get("offset", 0) or 0), su, cu)
                        res["seen"].update(unit=cu, scale=float(z[1] - z[0]), offset=float(z[0]))
        except (KeyError, ValueError) as e:          # a signal / state / value not in this file
            res.update(status="error", message=str(e))
        out["results"].append(res)
    for c, r in zip(checks, out["results"]):
        if c.get("waived"):                              # TM8 (spec ★ A1): listed, never judged - the CLI, the panel and
            r.update(judged=r.get("status"), status="waived", message="waived: %s" % c["waived"])   # the report agree
    return out


def _deciding(verdicts: List[Dict[str, Any]], kind: str) -> Dict[str, Any]:
    """The window that decides, of all a requirement covers: the farthest beyond what is allowed; none beyond: the one with the least room.
    (A count - places - has no such measure: the first that failed.)"""
    bad = [v for v in verdicts if not v["pass"]]
    if kind == "places" or len(verdicts) < 2:
        return (bad or verdicts)[0]

    def beyond(v: Dict[str, Any]) -> float:
        if v["value"] is None:                               # never settled, never rose
            return float("inf") if not v["pass"] else float("-inf")
        return -v["seen"]["room"] if v["pass"] and "room" in (v.get("seen") or {}) else v["value"] - v["limit"]
    return max(bad or verdicts, key=beyond)


def _requirement(store, run_id: str, names: List[str], c: dict, where: str) -> Dict[str, Any]:
    """CC11: one requirement of a kind other than a range, on every window it covers (the worst one decides)."""
    kind = c["kind"]
    res: Dict[str, Any] = {"name": c.get("name") or f"{c.get('signal') or ''} {kind}".strip(), "kind": kind}
    try:
        def samples(name: str):
            full = resolve_signal_name(names, str(name), where)
            t, y = store.signal(f"{run_id}/{full}")
            return full, np.asarray(t, dtype=np.float64), np.asarray(y, dtype=np.float64)

        def cut(t, y, a, b):
            k = np.ones(len(t), bool) if a is None and b is None else \
                (t >= (-np.inf if a is None else a)) & (t <= (np.inf if b is None else b))
            return t[k], y[k]

        if kind == "order":
            (fa, ta, ya), (fb, tb, yb) = samples(c["first"]["signal"]), samples(c["then"]["signal"])
            a, b = c.get("t0"), c.get("t1")
            (ta, ya), (tb, yb) = cut(ta, ya, a, b), cut(tb, yb, a, b)
            v = req.order(req.moment(ta, ya, c["first"]), req.moment(tb, yb, c["then"]), fa, fb)
            res["signal"] = fa
        else:
            full, t, y = samples(c["signal"])
            unit = None
            if kind == "places":              # the file's own values and unit: a change made on the screen changes nothing
                t, y = store.own_signal(f"{run_id}/{full}")
                unit = store.file_unit(f"{run_id}/{full}")
            y = y * float(c.get("scale", 1) or 1) + float(c.get("offset", 0) or 0)
            res["signal"] = full
            wins, say = _windows(store, run_id, names, c, where)
            res["window"] = say
            if not wins:
                res.update(status="skipped", message=f"no stretch {say} in {where}")
                return res
            ref = samples(c["ref"]) if c.get("ref") else None
            # a heading over north: 359 and 1 are 2 apart (the rule of the automatic check and the report's pairs)
            period = (loop_angle_period(full, [y, ref[2]]) or loop_angle_period(ref[0], [y, ref[2]])) if kind == "track" and ref is not None else None
            verdicts = []
            for a, b in wins:
                tw, yw = cut(t, y, a, b)
                target = c.get("target")
                if target is None and ref is not None:      # the reference's final value in this window
                    rt, ry = cut(ref[1], ref[2], a, b)
                    if not len(ry):
                        raise req.RequirementError(f"{ref[0]} has no samples {say or 'in the window'}")
                    target = float(ry[-1])
                verdicts.append(req.judge(c, tw, yw, None if target is None else float(target),
                                          (ref[1], ref[2]) if ref is not None else None, unit, period))
            v = _deciding(verdicts, kind)
        res.update(status="pass" if v["pass"] else "fail", value=v["value"], limit=v["limit"], message=f"{res['signal']}: {v['message']}")
        if v["at"] is not None:
            res["first"] = v["at"]                     # where the app takes the cursor
        if v.get("seen"):                              # where on the signal it was read, for its picture (app/on_the_line.py)
            res["seen"] = {**v["seen"], "file": [float(t[0]), float(t[-1])]}
            if ref is not None:
                res["ref"] = ref[0]
    except req.RequirementError as e:
        res.update(status="skipped", message=f"{c.get('signal') or kind}: {e}")
    except (KeyError, ValueError) as e:                # a signal / state / value not in this file
        res.update(status="error", message=str(e))
    return res



def _sec(t: float) -> str:
    """120.800 -> "120.8", 121.0 -> "121": to the millisecond, as short as it reads"""
    return f"{t:.3f}".rstrip("0").rstrip(".")


REQ_ALL = "requirements met"
REQ_COUNT = "requirements met (count)"


def verdict_columns(store: Any, run_id: str, path: str) -> Dict[str, Optional[float]]:
    """CC13: a run's requirements as columns of the runs table - one per requirement (1 met, 0 not met, empty: not
    judged), `value: <name>` (what was measured, M1), `requirements met` (1 when every judged one is) and how many are
    met (`requirements met (count)`) - from its own checks file, as Checks judges it.
    No checks file (or one made for other recordings): no columns."""
    cf = checks_file_for(path)
    if not cf:
        return {}
    try:
        res = run_checks(path, load_checks(cf), store, run_id)["results"]
    except ChecksError:
        return {}
    judged = [r for r in res if r["status"] in ("pass", "fail")]
    if not judged:
        return {}
    out: Dict[str, Optional[float]] = {f"req: {r['name']}": (1.0 if r["status"] == "pass" else 0.0) if r in judged else None for r in res}
    # M1 (lecturer's review): a grade sheet needs the number measured beside the verdict, and how many are met
    for r in judged:
        if r.get("value") is not None:
            out[f"value: {r['name']}"] = float(r["value"])
    out[REQ_COUNT] = float(sum(r["status"] == "pass" for r in judged))
    out[REQ_ALL] = 1.0 if all(r["status"] == "pass" for r in judged) else 0.0          # last, as before
    return out


def junit_xml(files: List[Dict[str, Any]]) -> str:
    """JUnit XML: one testsuite per file, one testcase per check (CI shows it as test results)."""
    rows = ['<?xml version="1.0" encoding="UTF-8"?>']
    total = {k: 0 for k in ("tests", "failures", "errors", "skipped")}
    suites = []
    for f in files:
        rs = f["results"]
        n = {"tests": len(rs), "failures": sum(r["status"] == "fail" for r in rs),
             "errors": sum(r["status"] == "error" for r in rs), "skipped": sum(r["status"] in ("skipped", "waived") for r in rs)}
        for k in total:
            total[k] += n[k]
        name = os.path.basename(f["file"])
        cases = []
        for r in rs:
            open_ = f'    <testcase classname={quoteattr(name)} name={quoteattr(r["name"])}'
            msg = quoteattr(r.get("message", ""))
            if r["status"] == "pass":
                cases.append(open_ + "/>")
            elif r["status"] in ("info", "observation", "noted"):          # TM8: an observation is never a failure
                cases.append(open_ + f'>\n      <system-out>{escape(r.get("message", ""))}</system-out>\n    </testcase>')
            elif r["status"] == "fail":
                cases.append(open_ + f'>\n      <failure message={msg} type="limit"/>\n    </testcase>')
            elif r["status"] == "error":
                cases.append(open_ + f'>\n      <error message={msg}/>\n    </testcase>')
            else:
                cases.append(open_ + f'>\n      <skipped message={msg}/>\n    </testcase>')
        suites.append(f'  <testsuite name={quoteattr(name)} tests="{n["tests"]}" failures="{n["failures"]}" '
                      f'errors="{n["errors"]}" skipped="{n["skipped"]}">\n' + "\n".join(cases) + "\n  </testsuite>")
    rows.append(f'<testsuites name="signalviewer check" tests="{total["tests"]}" failures="{total["failures"]}" '
                f'errors="{total["errors"]}" skipped="{total["skipped"]}">')
    rows += suites + ["</testsuites>", ""]
    return "\n".join(rows)


# --- T58: a run against a golden run -------------------------------------------------------

def load_tolerances(path: Optional[str], tol_abs: Optional[float], tol_pct: Optional[float],
                    allow_outside: Optional[float] = None, tol_time: Optional[float] = None,
                    tol_range: Optional[float] = None) -> Dict[str, Any]:
    """{"default": {"abs": 0.5, "pct": 2}, "signals": {"Speed": {"abs": 1}, "Gear": {"skip": true}}}
    - the command line's --tol-abs / --tol-pct / --allow-outside are the default when given.
    T65: "outside_pct" (default 0) is the share of samples, in %, that may be outside the tolerance
    and still pass - a spike or a few samples at a step must not fail a run that otherwise matches."""
    d: Dict[str, Any] = {"default": {}, "signals": {}}
    if path:
        try:
            with open(path, encoding="utf-8") as f:
                d = json.load(f)
        except OSError as e:
            raise ChecksError(f"Cannot read the tolerances file {path}: {e.strerror or e}.") from None
        except ValueError as e:
            raise ChecksError(f"The tolerances file {path} is not valid JSON: {e}.") from None
        if not isinstance(d, dict):
            raise ChecksError(f'{path}: expected {{"default": {{...}}, "signals": {{...}}}}.')
        d.setdefault("default", {}); d.setdefault("signals", {})
    dflt = dict(d.get("default") or {})
    if tol_abs is not None:
        dflt["abs"] = tol_abs
    if tol_pct is not None:
        dflt["pct"] = tol_pct
    if tol_range is not None:
        dflt["pct_range"] = tol_range             # CMP-1: % of how much the golden signal moves around each moment
    if allow_outside is not None:
        dflt["outside_pct"] = allow_outside
    if tol_time is not None:
        dflt["time"] = tol_time                   # 1.21: seconds the run may be early / late
    d["default"] = dflt
    return d


def _outside_allowed(tol: Dict[str, Any]) -> Optional[float]:
    """T65: the tolerance's "outside_pct" as a number from 0 to 100; ValueError says what is wrong."""
    v = tol.get("outside_pct")
    if v is None:
        return None
    try:
        x = float(v)
    except (TypeError, ValueError):
        x = float("nan")
    if not 0.0 <= x <= 100.0:
        raise ValueError(f"outside_pct is the share of samples allowed outside, from 0 to 100 (%), not {v!r}")
    return x


def _share(pct: float) -> str:
    """A share in % for a message: never "0.0" for samples that are outside (0.04 % of 50 000 is 20)."""
    if pct <= 0.0:
        return "0"
    if pct < 0.1:
        return f"{pct:.2g}"
    if 99.9 < pct < 100.0:                    # nor "100.0" while some samples are inside
        return "over 99.9"
    return f"{pct:.1f}"


def _align_auto(store, g, n, pairs: List[Tuple[str, str]]) -> Optional[Dict[str, Any]]:
    """C13: the time shift that lines `n` up with the golden run `g` - cross-correlation of the
    given (golden, run) pairs (the app's *Align* by signal), the best-correlated pair wins."""
    from svcore.sync import _xcorr_delta
    best = None
    for ga, nb in pairs:
        ta, ya = (np.asarray(x, dtype=np.float64) for x in store.signal(f"{g.id}/{ga}"))
        tb, yb = (np.asarray(x, dtype=np.float64) for x in store.signal(f"{n.id}/{nb}"))
        if not (np.nanstd(ya) > 0 and np.nanstd(yb) > 0):
            continue
        r = _xcorr_delta(ta, ya, tb, yb)
        if r and (best is None or r[1] > best["corr"]):
            best = {"seconds": float(r[0]), "corr": float(r[1]), "pair": [ga, nb]}
    return best


UNCOVERED = 5.0          # % of the golden run's time a run may lack (it was stopped a moment sooner) and still pass


def run_compare(golden: str, path: str, tolerances: Dict[str, Any], signals: Optional[List[str]] = None,
                align: Optional[str] = None, align_on: Optional[str] = None, store: Any = None,
                ids: Optional[Tuple[str, str]] = None, golden_settings: Optional[dict] = None) -> Dict[str, Any]:
    """Every signal of `path` that the golden run also has, compared with svcore/compare (the
    Compare panel's numbers: RMS / max |difference|, correlation; angles wrap). With a tolerance
    a signal passes when every sample is within it (or all but "outside_pct" % of them, T65);
    without one the row is information only.

    C13 - a simulation against a flight, two loggers, two formats:
      * names match with or without their unit ("ATT.Roll" in a .mat is "ATT.Roll [deg]" in a .bin);
        a tolerance entry {"as": "name in the run"} pairs differently named signals, and its "gain" / "offset"
        put the run's signal on the golden run's scale (run * gain + offset - Compare's *Pair signals*);
      * align: None (the times as recorded), a number of seconds added to the run's time, or "auto"
        (cross-correlation, like the app's *Align*; align_on names the golden signal to use, else
        the best-correlated of the compared signals). The shift used is the first result row."""
    from app.store import Store
    from svcore import against_noise
    from svcore.tolerances import compared, has_limit
    out: Dict[str, Any] = {"file": path, "golden": golden, "results": []}
    if store is not None and ids is not None:            # TM6: the two runs already open (the report's [[fidelity]])
        g, n = store.get(ids[0]), store.get(ids[1])
    else:
        store = Store()
        try:
            with contextlib.redirect_stdout(sys.stderr):
                g = store.open_file(os.path.abspath(golden), golden_settings)
                n = store.open_file(os.path.abspath(path))
        except Exception as e:
            msg = str(e) or e.__class__.__name__
            out.update(error=msg, results=[{"name": "(open the files)", "status": "error", "message": msg}])
            return out
    gnames, nnames = list(g.run.signals.keys()), list(n.run.signals.keys())
    where = os.path.basename(golden)
    per: Dict[str, dict] = {}
    for key, v in (tolerances.get("signals") or {}).items():
        try:
            per[resolve_signal_name(gnames, key, where)] = v or {}
        except KeyError as e:                         # a tolerance for a signal the golden run lacks
            out["results"].append({"name": key, "status": "error", "message": f"tolerances: {e}"})
    def in_run(name: str) -> Optional[str]:
        """The run's signal for the golden signal `name`: {"as": ...} in the tolerances, the same name,
        or the same name without its unit - one match only, never a guess."""
        want = (per.get(name) or {}).get("as") or name
        try:
            return resolve_signal_name(nnames, str(want), os.path.basename(path))
        except KeyError:
            return None
    if signals:
        wanted = []
        for s in signals:
            try:
                wanted.append(resolve_signal_name(gnames, s, where))
            except KeyError as e:
                out["results"].append({"name": s, "status": "error", "message": str(e)})
    else:
        wanted = [x for x in gnames if in_run(x)]
    shift = 0.0
    if align not in (None, "", "none"):
        if str(align).lower() == "auto":
            if align_on:
                try:
                    on = resolve_signal_name(gnames, align_on, where)
                except KeyError as e:
                    out["results"].append({"name": "(time alignment)", "status": "error", "message": str(e)})
                    return out
                cand = [on]
            else:
                cand = [x for x in wanted if not (per.get(x) or {}).get("skip")]
            pairs = [(x, m) for x in cand for m in [in_run(x)] if m is not None]
            got = _align_auto(store, g, n, pairs[:12]) if pairs else None
            if got is None or got["corr"] < 0.5:
                out["results"].append({"name": "(time alignment)", "status": "error",
                                       "message": "could not align the runs in time"
                                       + (f" (best correlation {got['corr']:.2f} on {got['pair'][0]})" if got else "")
                                       + " - give --align SECONDS, or --align-on a signal that moves in both"})
                return out
            shift = got["seconds"]
            out["shift"] = {"method": "auto", **got}
            msg = f"{os.path.basename(path)} moved by {shift:+.3f} s (correlation {got['corr']:.3f} on {got['pair'][0]})"
        else:
            try:
                shift = float(align)
            except ValueError:
                out["results"].append({"name": "(time alignment)", "status": "error",
                                       "message": f"--align takes auto or a number of seconds, not {align!r}"})
                return out
            out["shift"] = {"method": "given", "seconds": shift}
            msg = f"{os.path.basename(path)} moved by {shift:+.3f} s (given)"
        out["results"].append({"name": "(time alignment)", "status": "info", "message": msg})
    rows = []
    covers, whole = store.covers([g.id, n.id], [0.0, shift]), store.covers([g.id])
    # CMP-1 (a): a run that stops early was judged on what there was of it, and passed: 6 s of 60
    short = 100.0 * (1 - (covers[1] - covers[0]) / (whole[1] - whole[0])) if covers and whole and whole[1] > whole[0] else 0.0
    # (lined up on purpose, a simulation of one manoeuvre against a whole flight is judged on the manoeuvre: said, and no more)
    lacks = short > UNCOVERED and align in (None, "", "none")
    if short > 1:
        out["uncoveredPct"] = round(short, 1)
        out["results"].append({"name": "(time covered)", "status": "info", "message": f"{os.path.basename(path)} covers {covers[1] - covers[0]:.6g} of the golden run's {whole[1] - whole[0]:.6g} s"
                               + (": what would pass cannot be told" if lacks else "")})
    for name in wanted:
        tol = {**tolerances.get("default", {}), **per.get(name, {})}
        if tol.get("skip"):
            continue
        res: Dict[str, Any] = {"name": name}
        try:
            allowed = _outside_allowed(tol)
        except ValueError as e:
            res.update(status="error", message=f"tolerances: {e}")
            rows.append(res)
            continue
        other = in_run(name)
        if other is None:
            res.update(status="error", message=f"{name} is in the golden run but not in {os.path.basename(path)}")
            rows.append(res)
            continue
        if other != name:
            res["as"] = other
        ta, ya = store.signal(f"{g.id}/{name}")
        tb, yb = store.signal(f"{n.id}/{other}")
        tb = np.asarray(tb, dtype=np.float64) + shift
        try:                                           # Compare's *Pair signals*: the run's signal on the baseline's scale
            gain = float(tol["gain"]) if tol.get("gain") not in (None, "") else 1.0
            off = float(tol["offset"]) if tol.get("offset") not in (None, "") else 0.0
        except (TypeError, ValueError):
            res.update(status="error", message=f"tolerances: gain / offset are numbers, not {tol.get('gain')!r} / {tol.get('offset')!r}")
            rows.append(res)
            continue
        if gain != 1.0 or off != 0.0:
            yb = np.asarray(yb, dtype=np.float64) * gain + off
            res["gain"], res["offset"] = gain, off
        pair = [(np.asarray(t, dtype=np.float64), np.asarray(y, dtype=np.float64)) for t, y in ((ta, ya), (tb, yb))]
        try:
            r = compared([("g/" + name, *pair[0]), ("n/" + name, *pair[1])], "g/" + name, {**tol, "outside_pct": allowed}, name=name, files=covers)
        except (ValueError, IndexError) as e:
            res.update(status="error", message=str(e) or "no samples to compare")
            rows.append(res)
            continue
        m = r["rows"][0] if r["rows"] else {}
        if not m.get("valid"):
            res.update(status="skipped", message="fewer than two samples where both have data")
            rows.append(res)
            continue
        res.update({k: m.get(k) for k in ("rmsDiff", "rmsPct", "maxAbsDiff", "maxAt", "meanDiff", "correlation", "withinPct")})
        res.update({k: m[k] for k in ("within", "missingPct", "missing", "belowNoise", "brief") if k in m})
        # CMP-1 (f): the same or not, against the signal's own noise - beside the tolerance, never hidden by it
        res["noise"] = against_noise.with_missing(against_noise.verdict(pair[0], pair[1], name), m.get("missingPct"))
        res["overlap"] = r["overlap"]
        res["tol"] = {k: tol[k] for k in ("abs", "pct", "pct_range", "time") if tol.get(k) not in (None, "")}   # TM6: the row's limit
        res["tol"]["outside_pct"] = allowed                # the share declared allowed outside (not the one measured)
        share = f" ({m['rmsPct']:.2f} % of range)" if m["rmsPct"] is not None else ""       # (an all-zero golden signal has no range)
        say = f"RMS {m['rmsDiff']:.4g}{share}, max |Δ| {m['maxAbsDiff']:.4g}, r {m['correlation']:.3f}"
        if m.get("within") is not None:                    # (an angle with a time tolerance alone has none: angles take no time tolerance)
            outside = m["outsidePct"]
            # what cannot be told is a check that could not be made: never a silent pass (exit code 2)
            res["status"] = {"pass": "pass", "fail": "fail", "unknown": "error"}[m["within"]]
            res["outsidePct"] = outside
            if lacks and res["status"] == "pass":
                res["status"] = "error"
            if outside > 0:
                lim = " / ".join(x for x in (f"±{tol['abs']}" if tol.get("abs") is not None else "",
                                             f"±{tol['pct']} %" if tol.get("pct") is not None else "",
                                             f"±{tol['pct_range']} % of its range there" if tol.get("pct_range") is not None else "",
                                             f"±{tol['time']} s" if tol.get("time") else "") if x)
                also = f", {allowed:g} % allowed" if allowed is not None else ""
                say = f"{_share(outside)} % of samples outside {lim}{also}; " + say
            if m.get("brief"):
                b = m["brief"]
                say = (f"a single spike at {b['t']:.6g} s; " if b["count"] == 1 else f"{b['count']} spikes, the first at {b['t']:.6g} s; ") + say
            if m.get("belowNoise") is not None:
                say += f"; the tolerance is smaller than the noise: judged by the noise, ±{m['belowNoise']:.3g}"
            if lacks and m["within"] == "pass":
                say = f"cannot tell: the run covers only {_share(100 - short)} % of the golden run's time; " + say
        else:
            res["status"] = "info"
        if m.get("missingPct"):
            say = f"{'cannot tell: ' if res['status'] == 'error' else ''}{_share(m['missingPct'])} % of the time has no data in one of them; " + say
        res["message"] = say if res["noise"]["why"] == "missing" else say + "; " + noise_said(res["noise"])
        rows.append(res)
    def rank(x: dict) -> float:                        # errors first, then the most different
        v = x.get("rmsPct")
        if v is None and (x.get("rmsDiff") or 0) > 0:
            return -1e17                               # against all zeros: no percent, and nothing is further
        return -float(v) if v is not None else (-1e18 if x["status"] == "error" else 1.0)
    rows.sort(key=rank)
    if not out.get("shift"):                     # IV10: not lined up as asked - a shift in time is one of the differences
        said = _shift_found(store, g, n, rows, os.path.basename(golden), os.path.basename(path))
        if said:
            out["timeShift"], msg = said
            out["results"].append({"name": "(time alignment)", "status": "info", "message": msg})
    out["results"] += rows
    return out


def _shift_found(store: Any, g: Any, n: Any, rows: List[Dict[str, Any]], gname: str,
                 nname: str) -> Optional[Tuple[Dict[str, Any], str]]:
    """IV10: whether the run is the golden run shifted in time (svcore/time_shift.py `between`: several signals agree
    and moving it takes their differences away) - on the most different rows compared, at most VOTERS. Said, never
    applied: (the finding, its line)."""
    from svcore.time_shift import VOTERS, between
    pairs: List[Tuple[str, Any, Any]] = []
    for r in rows:
        if r.get("rmsDiff") is None or not r["rmsDiff"] > 0 or len(pairs) >= VOTERS:
            continue
        pairs.append((r["name"], store.signal(f"{g.id}/{r['name']}"), store.signal(f"{n.id}/{r.get('as', r['name'])}")))
    got = between(pairs)
    if got is None:
        return None
    later, unc = got["later"], got["uncertainty"]
    msg = (f"{nname} looks like {gname} {abs(later):.3g} s {'later' if later > 0 else 'earlier'} (± {unc:.2g} s; "
           f"{len(got['signals'])} signals agree: {', '.join(got['signals'][:6])}) - not applied: --align {-later:.6g} "
           f"compares them lined up that way")
    return got, msg
