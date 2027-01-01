"""RE2 (owner, 2026-11-19): the report's ready-made parts - `[[tracking]]`, `[[navigation]]`, `[[states]]`,
`[[trajectory]]`, `[[differences]]`, `[[summary]]`. Each looks at the open files, finds what it needs by the
signals' names (commanded / measured pairs, map objects, state signals, the same signal in several files),
computes on every sample (svcore/reportparts.py, svcore/objcompare.py) and writes ordinary Markdown - a sentence,
tables, plots - that replaces the part's marker before the document is parsed. So the page, the PDF and Word
draw it with the code that draws everything else, and *Expand to text* hands the same Markdown to the user.

Generic on purpose: nothing here knows a log format; the names' rules are the app's (desired.ts, objectDetect.ts)
and a part that finds nothing says so in one line.
"""
import os
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from svcore import against_noise as an
from svcore import reportparts as rp
from svcore.time_axis import is_clock, say_clocks
from svcore.naming import without_unit
from svcore.verdicts import fmt_row
from app.reportparts_base import (dist, fmt, hold_names, over_text, KNOWN, NumberError, WordsError, _label, _name, options, PALETTE, Part, PartError, run_color, pct, _runs, run_label, run_tag, S,
                                  secs, _sig, sig_line, table, UNITS)
from app.reportparts_messages import (byte_streams, find_streams, messages)
from app import on_the_line, reportparts_gaps as _gaps
from app import reportparts_verdicts as _rv
from app.reportparts_fidelity import fidelity as _fidelity
from app import reportparts_campaign as _campaign
from app import reportparts_investigate as _investigate
from app.objecttrack import in_metres
from app.sites import vehicle_drawn
from app.reportparts_investigate import answer_sentence, noise_said

# ------------------------------------------------------------------------------------------------ tracking

def _named(st, sid: str) -> str:
    """A signal's name in a table, with the unit the file gives beside it (its numbers are in it)."""
    from app.report import _unit_beside
    name, unit = rp.bare(sid.split("/", 1)[1]), _unit_beside(st, sid)
    return "%s [%s]" % (name, unit) if unit else name


def tracking(p: Part, rids: List[str], arg: str, o: Dict):
    st, S_ = p.store, p.S
    ids = [f"{rid}/{n}" for rid in rids for n in st.get(rid).run.signals]
    pairs = rp.setpoint_pairs(ids)
    flt = arg.strip().lower()
    if flt:
        pairs = [q for q in pairs if flt in q["setpoint"].lower() or flt in q["measured"].lower()]
    for sk in o.get("skip", []):
        pairs = [q for q in pairs if sk.lower() not in q["setpoint"].lower() and sk.lower() not in q["measured"].lower()]
    if not pairs:
        p.say("*%s*" % S_["none_trk"])
        return
    tol, outside = o.get("tol"), o.get("outside", 0.0)
    rows = []
    copies = []
    for q in pairs:
        r = _tracking(p, q, tol)
        if not r.get("error") and r.get("max") == 0 and r.get("rms") == 0:
            copies.append(q)                 # TM2 (spec ★ A4): a signal against itself proves nothing - said, not judged
            continue
        rows.append((q, r))
    rows.sort(key=lambda x: -(x[1].get("score") or 0))
    if copies:
        p.say("*%s*" % S_["trk_copy"].format(list=", ".join("%s = %s" % (rp.bare(q["measured"].split("/", 1)[1]), rp.bare(q["setpoint"].split("/", 1)[1])) for q in copies)))
    if not rows:
        return
    listed = sum(1 for _q, r in rows if not r.get("error"))     # what the table lists: not the copies, not a pair that could not be compared
    p.say(S_["trk_intro1" if listed == 1 else "trk_intro"].format(n=listed))
    head = ([S_["file"]] if len(rids) > 1 else []) + S_["trk_head"] + ([h.format(tol=fmt(tol)) for h in S_["trk_tol"]] if tol else [])
    body = []
    for q, r in rows:
        if r.get("error"):
            continue
        fails = tol is not None and (r.get("outside") or 0) > outside * 100
        sett = r.get("settling")
        read = r.get("read")                             # (steps too small, or begun before the last one was over: none to read)
        settle = "—" if not read else S_["not_settled"].format(n=r["unsettled"]) if sett is None else secs(sett)
        row = ([_name(st, q["measured"].split("/")[0])] if len(rids) > 1 else []) + [
            rp.bare(q["setpoint"].split("/", 1)[1]), _named(st, q["measured"]), *fmt_row([r["rms"], r["max"]]), secs(r["tmax"]),
            fmt_row([r["bias"], r["rms"], r["max"]])[0], secs(r.get("delay")), str(r.get("steps") or 0),
            over_text(r, p.lang), settle]
        if tol:
            row += ["%.2g %%" % r["outside"], S_["fail"] if fails else S_["pass"]]
        body.append(row)
        m, s = rp.bare(q["measured"].split("/", 1)[1]), rp.bare(q["setpoint"].split("/", 1)[1])
        if len(rids) > 1:
            m = "%s: %s" % (_name(st, q["measured"].split("/")[0]), m)
        if fails:
            p.hl("fail", 10 + (r.get("outside") or 0), S_["trk_hl_fail"].format(m=m, tol=fmt(tol), out="%.2g" % r["outside"]))
        else:
            if not (r.get("max") or 0) > 0:                          # followed exactly: nothing to look at (the table says it)
                continue
            p.hl("warn" if r["score"] > 0.1 and not r.get("maxIsStep") else "info", r["score"], S_["trk_hl"].format(m=m, s=s, rms=fmt(r["rms"]), max=fmt(r["max"]), t=secs(r["tmax"])), key="trk:%s/%s" % (q["measured"].split("/")[0], rp.bare(q["measured"].split("/", 1)[1])),
                 t=(r["tmax"], r["tmax"]) if r.get("tmax") is not None else None, run=q["measured"].split("/")[0])
    p.say(table(head, body))
    if any(r.get("read") and r.get("settling") is None for _q, r in rows if not r.get("error")):
        p.say("*%s*" % S_["trk_legend"])                 # the cell's "(n)" explained once
    for q, r in rows:                                    # OR-N6: what was done with the units, said under the table
        u = r.get("units") or {}
        key = {"converted": "trk_units_conv", "one": "trk_units_one", "different": "trk_units_diff"}.get(u.get("how") or "")
        if key and not r.get("error"):
            p.say("*%s*" % S_[key].format(m=rp.bare(q["measured"].split("/", 1)[1]), s=rp.bare(q["setpoint"].split("/", 1)[1]),
                                          a=u.get("a") or "", b=u.get("b") or "", u=u.get("a") or u.get("b") or ""))
    if o.get("table"):
        return
    for k, (q, r) in enumerate([x for x in rows if not x[1].get("error")][:o.get("top", 4)]):
        m = q["measured"].split("/", 1)[1]
        # what the one list says of this loop comes first: the largest error is often its command's own step, and no departure
        from app.departures import text_of
        from app.reportparts_verdicts import doc_departures
        off = next((x for z in doc_departures(p, q["measured"].split("/")[0])["items"] for x in [z, *z["with"]] if m in x["signals"]), None)
        cap = ("%s " % text_of({**off, "with": []}, p.lang, bold=False) if off else "") + S_["trk_cap_jump" if r.get("maxIsStep") else "trk_cap"].format(max=fmt(r["max"]), t=secs(r["tmax"]), rms=fmt(r["rms"]))
        if r.get("read"):
            cap += S_["trk_cap_steps1" if r["steps"] == 1 else "trk_cap_steps"].format(n=r["steps"], o=over_text(r, p.lang), to=secs(r["tOvershoot"]))
        e = p.series(S_["error"], *r["e"])
        msl = p.series(_label(st, q["measured"], rids), *r["ms"]) if "ms" in r else q["measured"]
        p.plot(S_["trk_plot"].format(m=_label(st, q["measured"], rids)),
               [sig_line(msl, _label(st, q["measured"], rids), 0),
                sig_line(q["setpoint"], _label(st, q["setpoint"], rids), 1, style="dash"),
                sig_line(e, S_["error"], 3, axis="right", width=1)] + _gaps.mode_line(p, q["measured"].split("/")[0]), caption=cap)
        del r["e"]


# ------------------------------------------------------------------------------------------------ objects

def detect_objects(store, rids: Sequence[str], nowhere: bool = False) -> List[dict]:
    """The addable map objects of these files, best first ("file:name" where two files share a name). `nowhere`: also positions in local
    metres that nothing places on the Earth - for the distances between them (svcore/objects.for_distances), never for a map."""
    from svcore.objects import addable, apply_names, find_objects, held_point
    cands = []
    read = lambda sid: _sig(store, sid)                                    # noqa: E731
    for rid in rids:
        lr = store.get(rid)
        # N1: the frame by the values; INS-L3: local metres placed by the site file beside the recording
        d = find_objects([(f"{rid}/{n}", n) for n in lr.run.signals], rid, lr.name, read, lr.run.beside or lr.run.file_path)
        d = apply_names(d, rp.NAMES_OF(rid) if rp.NAMES_OF else None, rid, list(lr.run.signals))   # REV-S3
        # N10: a waypoint / target that holds its position is not a track
        cands += [dict(c) for c in d["candidates"] if (addable(c) or nowhere and c.get("pos") in ("ned", "enu") and not c.get("badUnit")) and not held_point(c, read)]
    names = [c["name"] for c in cands]
    for c in cands:
        if len(rids) > 1 and names.count(c["name"]) > 1:
            c["name"] = "%s:%s" % (store.get(c["runId"]).name, c["name"])
    return cands


def placed(p: Part, objs: Sequence[dict]) -> List[dict]:
    """INS-L3: the objects with a latitude / longitude - one in local metres made into one, its place as series of the report."""
    from svcore.objects import as_lla
    out = []
    for c in objs:
        got = as_lla(c, lambda sid: _sig(p.store, sid))
        if not got:
            continue
        q, read = got
        if q.get("local"):
            q = {**q, "picks": {**q["picks"], **{r: {"id": p.series("%s %s" % (c["name"], r), *read(q["picks"][r]["id"]))} for r in ("lat", "lon", "alt")}}}
        out.append(q)
    return out


GUESS = {"truth": 0, "receiver": 1, "navigation": 2, "other": 3}
FLOWN = {"truth": 0, "navigation": 1, "receiver": 2, "other": 3}


def reference_among(store, rid: str, objs: Sequence[dict], read=None) -> Dict[str, Any]:
    """What the navigation of one recording is compared with (svcore/reference.choose, the person's own choice first):
    {obj: one of `objs` or None, kind}"""
    from app.run_nav import reference_of
    from svcore.reference import choose
    return choose(objs, read or (lambda sid: _sig(store, sid)), [f"{rid}/{n}" for n in store.get(rid).run.signals], reference_of(store, rid))


def flown_object(objs: Sequence[dict]) -> Optional[dict]:
    """The object a report is drawn about where only one is asked - its way, its speed: the truth (simulation / model), else
    the navigation (a receiver's noise made a 25 m/s aircraft fly at 98), else a receiver. What a navigation is COMPARED with is `reference_among`'s."""
    return min(objs, key=lambda c: FLOWN.get(c.get("cls", "other"), 3)) if objs else None


def navigation(p: Part, rids: List[str], arg: str, o: Dict):
    """Each object against the reference. Several files and no reference chosen: inside each file, against its own
    guessed reference (a truth in run A is not the reference of run B's estimate)."""
    st, S_ = p.store, p.S
    want = o.get("ref") or arg.strip()
    groups = [rids] if want or len(rids) < 2 else [[r] for r in rids]
    done = False
    acc: Dict[Tuple[str, str], List] = {}
    refs: List[str] = []
    for g in groups:
        objs = detect_objects(st, g)
        if len(objs) < 2:
            continue
        if want:
            ref = next((c for c in objs if c["name"].lower() == want.lower()), None) or next((c for c in objs if want.lower() in c["name"].lower()), None)
            if ref is None:
                raise PartError(S_["no_ref"].format(r=want, list=", ".join(c["name"] for c in objs)))
            why = S_["nav_chosen"]
        else:
            got: Dict[str, Any] = reference_among(st, g[0], objs) if len(g) == 1 else {"obj": None, "kind": "none"}
            ref = got["obj"] or flown_object(objs)
            assert ref is not None                       # two objects or more
            if not got["obj"] and ref["cls"] == "navigation":     # solutions of one vehicle: their differences, nobody's error
                why = S_["nav_alone"] + p.hint("ref")
            else:
                why = S_["nav_guess"].format(cls=S_["nav_cls"].get(got["kind"], ref["cls"]), h=p.hint("ref"))
        _navigation(p, objs, ref, why, o, st.get(g[0]).name if len(groups) > 1 else "", acc)
        refs.append(ref["name"])
        done = True
    if not done:
        p.say("*%s*" % S_["none_nav"])
        return
    if not o.get("table"):
        # one plot per axis (owner: every component on one plot cannot be read): in it every compared object - of
        # every file, so two runs' errors are seen together; horizontal / vertical are left to the tables
        for (q, c), lines in acc.items():
            # the noisiest underneath, the smooth ones on top - a receiver's noise must not hide an estimate's error
            lines = sorted(lines, key=lambda x: -float(np.nanstd(np.diff(np.asarray(x[1][1], dtype=np.float64)))) if len(x[1][1]) > 2 else 0.0)
            p.plot(S_["nav_axis"].format(c=S_["nav_comp"].get(c, c), q=S_["qty"][q], u=UNITS[q], ref=" / ".join(dict.fromkeys(refs))),
                   [sig_line(p.series("%s %s" % (lab, S_["nav_comp"].get(c, c)), *ts), lab, k) for k, (lab, ts) in enumerate(lines)] + (_gaps.mode_line(p, rids[0]) if len(rids) == 1 else []))


def _navigation(p: Part, objs: List[dict], ref: dict, why: str, o: Dict, file: str, acc: Dict[Tuple[str, str], List]):
    from svcore.objcompare import compare
    st, S_ = p.store, p.S
    what = o.get("what") or ["position", "velocity", "attitude"]
    res = compare(lambda sid: _sig(st, sid), objs, ref["name"], None, what, "ned")
    named = (lambda n: "%s: %s" % (file, n)) if file else (lambda n: n)
    far = {} if ref["cls"] == "truth" else S_["nav_far"]     # from what is no truth it is a distance, not an error
    comp = lambda c: far.get(c) or S_["nav_comp"].get(c, c)                # noqa: E731  (the library's names are English; the page says them in its language)
    p.say(S_["nav_intro_from" if ref["cls"] != "truth" else "nav_intro"].format(ref=named(ref["name"]), why=why, n=S_["nav_n1"] if len(objs) == 2 else S_["nav_n"].format(n=len(objs) - 1)))
    for q in what:
        rows = [r for r in res["stats"] if r["qty"] == q]
        if not rows:
            continue
        u = UNITS[q]
        p.say("**%s** [%s]" % (S_["qty"][q], u))
        p.say(table([S_["nav_head"][0], S_["nav_what"] if far else S_["nav_head"][1], *S_["nav_head"][2:]], [[named(r["object"]), comp(r["comp"]), fmt(r["rms"]), fmt(r["mean"]), fmt(r["p95_abs"]), fmt(r["max_abs"]), secs(r["t_max_abs"])] for r in rows]))
        # a highlight per object (its largest component); the worst object of this quantity plotted
        by: Dict[str, List[dict]] = {}
        for r in rows:
            by.setdefault(r["object"], []).append(r)
        for obj, rs in by.items():
            w = max(rs, key=lambda r: r["max_abs"] or 0)
            p.hl("info", 0.5 + (w["p95_abs"] or 0) / (1 + abs(w["p95_abs"] or 0)) * 0.1,
                 S_["nav_hl"].format(o=named(obj), q=S_["qty_far"].get(q, S_["qty"][q]), max=fmt(w["max_abs"]), u=u, t=secs(w["t_max_abs"]), p95=fmt(w["p95_abs"])))
        # the plots come after every file's tables (navigation): one plot per axis, each object a line
        obs = sorted(by, key=lambda ob: -max(r["rms"] or 0 for r in by[ob]))[:o.get("top", 4)]
        for c in [c for c in res["errors"][q][obs[0]] if c not in ("horizontal error", "vertical error")]:
            for ob in obs:
                if c in res["errors"][q][ob]:
                    acc.setdefault((q, c), []).append((named(ob), res["errors"][q][ob][c]))
    why_ = lambda o, c: S_["nav_no"][c].format(o="\u2068%s\u2069" % o)            # noqa: E731
    left = [why_(x["object"], x["code"]) for q in res.get("left_out", {}).values() for x in q]
    reasons = ["%s: %s" % (S_["qty"].get(q, q), why_(ref["name"], c)) for q, c in res.get("codes", {}).items()]
    if left or reasons:
        p.say(S_["nav_left"].format(list="; ".join(reasons + left)))


# ------------------------------------------------------------------------------------------------ states

def state_signals(store, rids: Sequence[str]) -> List[str]:
    """The state signals worth a timeline: the run's mode / phase signal first (overview.phase_signal), then any
    signal with text values (a status, a mode by another name), then the numeric states named like a mode / phase."""
    from svcore.overview import PHASE_NAMES, free_text, phase_signal
    out: List[str] = []
    for rid in rids:
        names = list(store.get(rid).run.signals)
        lab = [(n, bool(store.labels(f"{rid}/{n}")) and not free_text(store.labels(f"{rid}/{n}"))) for n in names]
        first = phase_signal(lab)
        # then any text-valued signal (a status, a mode by another name) and the numeric states named like a mode
        texts = [n for n, has in lab if has and n != first and len(store.labels(f"{rid}/{n}") or {}) <= 50]
        named = [n for n in names if n != first and n not in texts and PHASE_NAMES.search(n) and store.is_state(f"{rid}/{n}")]
        cands = ([first] if first else []) + texts + named
        out += [f"{rid}/{n}" for n in cands]
    return out


def states(p: Part, rids: List[str], arg: str, o: Dict):
    st, S_ = p.store, p.S
    cands = state_signals(st, rids)
    flt = arg.strip().lower()
    if flt:
        cands = [c for c in cands if flt in c.split("/", 1)[1].lower()] or \
            [f"{rid}/{n}" for rid in rids for n in st.get(rid).run.signals if flt in n.lower()]
    if not cands:
        # RP: a few whole-number levels not named like a mode (Gear) are states too - said, with how to show one
        levels = list(dict.fromkeys(n for rid in rids for n in st.get(rid).run.signals if not flt and st.is_state(f"{rid}/{n}")))
        p.say("*%s*" % (S_["none_st_levels"].format(names=", ".join(levels[:6]), first=levels[0]) if levels else S_["none_st"]))
        return
    mn = o.get("min", 0.0)
    steady: List[str] = []
    seen: Dict[Tuple, str] = {}                         # a file's stretches -> the state that showed them first
    same: List[str] = []
    meaned: set = set()                                 # the files whose first state has its table of means
    for sid in cands[:8]:
        rid = sid.split("/")[0]
        t, y = _sig(st, sid)
        run = st.get(rid).run
        end = max(float(t[-1]) if len(t) else 0.0, float(run.end_time or 0.0) + float(run.time_offset or 0.0))
        tl = rp.timeline(t, y, st.labels(sid), end)
        if not tl:
            continue
        if len(tl) == 1 and not flt:                    # never changes: one line, no table and no plot
            steady.append("%s: %s" % (_label(st, sid, rids), tl[0]["label"]))
            continue
        name = _label(st, sid, rids)
        # 1.50: a state written twice (a mode's name and its number: MODE.Mode / MODE.ModeNum) is shown once
        stretches = (rid,) + tuple((round(s["a"], 6), round(s["b"], 6)) for s in tl)
        if stretches in seen and not flt:
            same.append(S_["st_same"].format(name=name, other=seen[stretches]))
            continue
        seen[stretches] = name
        shown = [s for s in tl if s["b"] - s["a"] >= mn]
        dropped = len(tl) - len(shown)
        p.say(S_["st_intro"].format(name=name, n=len(tl), c=max(0, len(tl) - 1),
                                    dropped=S_["st_dropped"].format(n=dropped, min=secs(mn)) if dropped else ""))
        track = _track_of(st, rid)
        rows = []
        for k, s in enumerate(shown[:200]):
            where = "—"
            if track:
                lat = rp.at(track["t"], track["lat"], s["a"]); lon = rp.at(track["t"], track["lon"], s["a"])
                alt = rp.at(track["t"], track["alt"], s["a"]) if track.get("alt") is not None else None
                if lat is not None and lon is not None:
                    d = float(rp.distance_m(track["lat0"], track["lon0"], np.array([lat]), np.array([lon]))[0])
                    where = S_["st_where"].format(alt=fmt(alt) if alt is not None else "—", d=dist(d, p.lang))
            rows.append([str(k + 1), s["label"], secs(s["a"]), secs(s["b"]), secs(s["b"] - s["a"]), where])
        head = S_["st_head"]
        if all(r[-1] == "—" for r in rows):              # no position in the file: a column of dashes says nothing
            head, rows = head[:-1], [r[:-1] for r in rows]
        p.say(table(head, rows))
        tot: Dict[str, float] = {}
        for s in tl:
            tot[s["label"]] = tot.get(s["label"], 0.0) + (s["b"] - s["a"])
        whole = sum(tot.values()) or 1.0
        most = max(tot, key=lambda k: tot[k])
        ch: Dict[str, int] = {}
        for a, b in zip(tl, tl[1:]):
            key = "%s → %s" % (a["label"], b["label"])
            ch[key] = ch.get(key, 0) + 1
        top = sorted(ch.items(), key=lambda kv: -kv[1])[:6]
        said = ", ".join("%s ×%d" % kv for kv in top) + (", " + S_["st_more"].format(n=len(ch) - len(top)) if len(ch) > len(top) else "")
        p.say(S_["st_most"].format(s=most, p="%.0f" % (tot[most] / whole * 100), list=said if top else "—"))
        p.hl("info", 0.3, S_["st_hl"].format(name=name, n=max(0, len(tl) - 1), s=most, p="%.0f" % (tot[most] / whole * 100)))
        p.fact("mode", "%s (%.0f %%)" % (most, tot[most] / whole * 100), 60)
        if not o.get("table"):
            p.plot(name, [sig_line(sid, name, 0, state=True)])
        if rid not in meaned and not o.get("times") and 2 <= len(tot) <= 12:
            meaned.add(rid)
            _state_means(p, rid, sid, name, tl, tot)
    if same:
        p.say(" ".join(same))
    if steady:
        p.say(S_["st_steady"].format(list=", ".join(steady)))


def _state_means(p: Part, rid: str, sid: str, name: str, tl: List[Dict], tot: Dict[str, float]):
    """1.50 (owner: "how it looks on a general recording"): what every signal does in each state - a test's phases,
    a machine's modes - as one table: the mean of each numeric signal in each state, on all its samples, weighted
    by time. The states in the order they first come; the first 12 signals (counters and byte streams left out)."""
    st, S_ = p.store, p.S
    run = st.get(rid).run
    streams = set(byte_streams(st, rid))
    nums = [n for n in run.signals if f"{rid}/{n}" != sid and n not in streams and not st.is_state(f"{rid}/{n}") and not _COUNTER.search(n)]
    order = list(dict.fromkeys(s["label"] for s in tl))
    cols = [c for c in order if c in tot][:8]
    rows = []
    for n in nums[:12]:
        t_, y_ = _sig(st, f"{rid}/{n}")
        m = rp.state_means(tl, t_, y_, rp.wraps(n, y_))       # OR-S6: an angle that wraps - its mean direction
        if m:
            # A9: a mean far below the signal's own span (rounding noise, 4e-09 for a command at 0) reads 0, never an exponent
            import numpy as _np
            fin = _np.asarray(y_, dtype=float)
            fin = fin[_np.isfinite(fin)]
            span = float(_np.ptp(fin)) if fin.size else 0.0
            def cell(v):                                 # below a thousandth of the span: 0; else plain digits
                if v is None:
                    return "—"
                if abs(v) < span * 1e-3:
                    return "0"
                s_ = fmt(v)
                return s_ if "e" not in s_ else ("%.6f" % v).rstrip("0").rstrip(".")
            rows.append([n] + [cell(m.get(c)) for c in cols])
    if not rows:
        return
    p.say(S_["st_means"].format(name=name) + (" " + S_["st_means_more"].format(n=len(rows), m=len(nums)) if len(nums) > len(rows) else "")
          + (" " + S_["st_means_cols"].format(n=len(cols), m=len(order)) if len(order) > len(cols) else ""))
    p.say(table([S_["st_means_sig"]] + cols, rows))


def _track_of(store, rid: str) -> Optional[dict]:
    """the recording's own way over the Earth - one in local metres placed as the map places it (INS-L3)"""
    from svcore.objects import as_lla
    c = flown_object(detect_objects(store, [rid]))
    got = as_lla(c, lambda sid: _sig(store, sid)) if c else None
    if c is None or got is None:
        return None
    pk, read = got[0]["picks"], got[1]
    t, lat = read(pk["lat"]["id"])
    tl, lon = read(pk["lon"]["id"])
    if len(lon) != len(lat):
        lon = np.interp(t, tl, lon)
    alt = None
    if "alt" in pk:
        ta, a = read(pk["alt"]["id"])
        a = in_metres(store, pk["alt"]["id"], a)[0]
        alt = np.interp(t, ta, a) if len(ta) > 1 else None
    ok = np.flatnonzero(np.isfinite(lat) & np.isfinite(lon) & ~((np.abs(lat) < 1e-9) & (np.abs(lon) < 1e-9)))
    if not len(ok):
        return None
    return {"name": c["name"], "t": t, "lat": lat, "lon": lon, "alt": alt, "lat0": float(lat[ok[0]]), "lon0": float(lon[ok[0]])}


def trajectory(p: Part, rids: List[str], arg: str, o: Dict):
    """Each file's track (its reference object: the truth, else the receiver...) - its facts - and one map with every
    file's track, so two runs of one route are seen together."""
    st, S_ = p.store, p.S
    tracks: List[dict] = []
    for rid in rids:
        objs = placed(p, detect_objects(st, [rid]))
        if arg.strip():
            objs = [c for c in objs if arg.strip().lower() in c["name"].lower()]
        if not objs:
            continue
        c = (flown_object(objs) if not arg.strip() else None) or objs[0]
        tr = _track_of_obj(_Series(p), c)
        f = rp.path_facts(tr["t"], tr["lat"], tr["lon"], tr["alt"]) if tr else {}
        if not f:
            continue
        name = c["name"] if len(rids) < 2 or ":" in c["name"] else "%s: %s" % (_name(st, rid), c["name"])
        if o.get("map"):                                 # RG8: the tracks together - their facts are said in each flight's section
            tracks.append({"name": name, "color": run_color(st, rid, len(tracks)) if len(rids) > 1 else PALETTE[len(tracks) % len(PALETTE)], "lat": c["picks"]["lat"]["id"], "lon": c["picks"]["lon"]["id"],
                           "alt": c["picks"]["alt"]["id"] if "alt" in c["picks"] else None, "track": None})
            if len(rids) == 1:                           # WA-9: one recording - every object of it, its attitude, its states
                _scene3d(p, rid, objs, c, tr, False)
                return
            tracks[-1].update(vehicle_drawn(st, rid, c["picks"]["lat"]["id"], c["name"]))
            continue
        p.say(S_["tr_intro"].format(o=c["name"], f=_name(st, rid), t0=secs(f["t0"]), t1=secs(f["t1"])))
        rows = [[S_["tr_dur"], secs(f["t1"] - f["t0"]) + (" s" if p.lang == "en" else " ש'"), ""],
                [S_["tr_trav"], dist(f["travelled"], p.lang), ""],
                [S_["tr_far"], dist(f["farthest"], p.lang), secs(f["tFarthest"])]]
        m, ms = (" m", " m/s") if p.lang == "en" else (" מ'", " מ'/ש'")       # the report's language, as the facts
        alt = tr.get("alt") if tr else None
        a0 = rp.at(tr["t"], alt, f["t0"]) if alt is not None and tr else None        # where the track starts (a fix)
        start = a0 is not None and np.isfinite(a0)
        rel = (lambda v: " (%s)" % S_["tr_above"].format(v=fmt(v - a0) + m)) if start else (lambda v: "")   # noqa: E731
        if "highest" in f:
            rows += [[S_["tr_high"], fmt(f["highest"]) + m + rel(f["highest"]), secs(f["tHighest"])],
                     [S_["tr_low"], fmt(f["lowest"]) + m + rel(f["lowest"]), ""]]
        if "speed" in f:
            rows.append([S_["tr_speed"], fmt(f["speed"]) + ms, ""])
        p.say(table(S_["tr_head"], rows))
        p.hl("info", 0.2, S_["tr_hl"].format(o=name, d=dist(f["travelled"], p.lang), far=dist(f["farthest"], p.lang)))
        p.fact("trav", dist(f["travelled"], p.lang), 20)
        p.fact("far", dist(f["farthest"], p.lang), 25)
        if "highest" in f and start and a0 is not None:
            p.fact("high", fmt(f["highest"] - a0) + m, 30)     # above the start: an absolute altitude says little
        if "speed" in f:
            p.fact("speed", fmt(f["speed"]) + ms, 40)
        pk = c["picks"]
        tracks.append({"name": name, "color": run_color(st, rid, len(tracks)) if len(rids) > 1 else PALETTE[len(tracks) % len(PALETTE)], "lat": pk["lat"]["id"], "lon": pk["lon"]["id"],
                       "alt": pk["alt"]["id"] if "alt" in pk else None, "track": None})
        tracks[-1].update(vehicle_drawn(st, rid, pk["lat"]["id"], c["name"]))
        if (o.get("3d") or len(rids) == 1) and not o.get("table"):
            _scene3d(p, rid, objs, c, tr, len(rids) > 1)
    if not tracks:
        p.say("*%s*" % S_["none_tr"])
        return
    if not o.get("table") and not o.get("3d") and len(rids) > 1:
        # tracks too far apart are two dots on one map: a map for each place, and that is said
        from app.report_kinds import places
        where = places({q["name"]: {"lat": _Series(p).signal(q["lat"])[1], "lon": _Series(p).signal(q["lon"])[1]} for q in tracks})
        if len(where) > 1:
            p.say(S_["tr_apart"].format(n=len(where)))
        for some in where or [[q["name"] for q in tracks]]:
            mine = [q for q in tracks if q["name"] in some]
            p.map(S_["tr_map"] if len(mine) > 1 else S_["tr_plot"].format(o=mine[0]["name"]), mine)


# RG6: the objects' colours by what they are - the truth dark, a navigation solution orange, a receiver green
_CLS_COLOR = {"truth": "#1f2937", "navigation": "#e69f00", "receiver": "#009e73", "other": "#0072b2"}
_CLS_MORE = ("#d55e00", "#cc79a7", "#56b4e9", "#f0e442")


def _scene3d(p: Part, rid: str, objs: List[dict], ref: dict, tr: Optional[dict], prefix: bool):
    """RG6 (owner, 2026-12-16): the recording's trajectory in 3D - every object with a position (the 6-DOF truth, each
    navigation solution, the GPS) at its own position and attitude, and the dots where the state changed, on the
    reference's track. The page gets the live scene (three.js, offline: app/scene3d.py), PDF and Word its picture."""
    S_ = p.S
    st = p.store
    ordered = sorted(objs, key=lambda c: GUESS.get(c.get("cls", "other"), 3))[:5]
    scene, used = [], set()
    from app.sites import heights_drawn, heights_each
    high = heights_drawn(st, rid, ref["picks"]) if str(ref.get("runId") or rid) == rid else {"ref": "msl", "base": 0.0}
    each = heights_each(st, rid, ordered, str(high["ref"]))
    for c in ordered:
        pk = c["picks"]
        col = _CLS_COLOR.get(c.get("cls", "other"), _CLS_COLOR["other"])
        if col in used:                                  # two navigation solutions: two colours
            col = next((x for x in _CLS_MORE if x not in used), col)
        used.add(col)
        ob: Dict[str, Any] = {"name": ("%s: %s" % (_name(st, rid), c["name"])) if prefix else c["name"], "color": col, **vehicle_drawn(st, rid, pk["lat"]["id"], c["name"]),
                              "lat": pk["lat"]["id"], "lon": pk["lon"]["id"], "alt": pk["alt"]["id"] if "alt" in pk else None,
                              # seen from where the whole track is seen: the vehicle small, what follows it smaller - they stand on one spot
                              "size": 16 if c is ref else 9, "cls": c.get("cls") or "", "track": "points" if c.get("cls") == "receiver" else None}
        for a in ("roll", "pitch", "yaw"):
            if a in pk:
                ob[a] = pk[a]["id"]
        if high["ref"] == "ground":
            ob["alt"] = None                             # it drives: on the ground, wherever its heights begin
        elif each.get(pk["lat"]["id"], high["ref"]) != "msl":
            ob["altRef"] = each.get(pk["lat"]["id"], high["ref"])
            if high.get("guess") and ob["altRef"] == "home":
                ob["altGuess"] = True
        scene.append(ob)
    states, sname = [], ""
    cands = state_signals(st, [rid])
    if cands and tr is not None and len(tr["t"]) > 1:
        sid = cands[0]
        sname = rp.bare(sid.split("/", 1)[1])
        t, y = _sig(st, sid)
        tt = np.asarray(tr["t"], dtype=np.float64)
        for x in rp.timeline(t, y, st.labels(sid))[:40]:     # where each state began, on the reference's own track
            if tt[0] <= float(x["a"]) <= tt[-1]:
                states.append([float(x["a"]), str(x.get("label") or fmt(x.get("value")))])
        on_ = next((q for q in scene if q["lat"] == tr["latId"]), None)
        if on_ is not None:
            on_["states"] = states
    # the reference against a navigation solution where there is one - else the scene's own first two
    nav = next((q["name"] for q in scene if q["cls"] == "navigation" and q["lat"] != (tr or {}).get("latId")), None)
    first = next((q["name"] for q in scene if q["lat"] == (tr or {}).get("latId")), None)
    names = [x["name"] for x in scene]
    who = ", ".join(names[:4]) + ((" " + S_["tr_3d_more"].format(n=len(names) - 4)) if len(names) > 4 else "")
    cap = S_["tr_3d_cap"].format(o=ref["name"], s=sname, n=len(states)) if states else S_["tr_3d_cap0"]
    from app.sites import solids_of
    aims, at = _marks(p, rid, scene, tr)
    for q in aims:                                       # the points it was sent to, by the same heights
        if q.get("alt") is not None and high["ref"] != "msl":
            if high["ref"] == "home":
                q["alt"] += high["base"]
            else:
                del q["alt"]
    own = p.app_maps.get(rid)
    if isinstance(own, dict) and (own.get("scene") or {}).get("objects"):
        # the map the person made in the app: theirs whole - its layer, camera, Tools and objects; the report adds only the aims
        # the map does not show by itself, and the time it opens on where the app's cursor is off
        geo = dict(own.get("geo") or {})
        shows_aims = any(o.get("aim") for o in own["scene"]["objects"])
        geo["places"] = list(geo.get("places") or []) + [q for q in aims if not (shows_aims and str(q["id"]).startswith("aim"))]
        if geo.get("cursor") is None and at is not None:
            geo["cursor"] = at[0]
        p.items.append({"kind": "plots", "plots": [{**own, "title": S_["tr_3d"].format(objs=who), "caption": own.get("caption") or cap, "geo": geo}], "table": "none", "tab": "", "auto": True})
        p.md.append("\u27e6%d\u27e7" % (len(p.items) - 1))
        return
    if at is not None:
        cap = S_["tr_3d_at"].format(what=at[1], t=secs(at[0]))
    solids = solids_of(st, rid) + aims                              # INS-L: flown at a site - the structure is in the scene
    p.map(S_["tr_3d"].format(objs=who), scene, caption=cap, scene={"relief": True, "brief": {"t": at[0], "what": at[1]} if at else {}, **({"primary": first, "secondary": nav} if first and nav else {}), **({"cursor": at[0]} if at else {})},
          places=solids, min_span=40.0 if len(solids) > len(aims) else 200.0)


def _marks(p: Part, rid: str, scene: List[dict], tr: Optional[dict]) -> Tuple[List[dict], Optional[Tuple[float, str]]]:
    """What the run was judged by, in its scene: the points it was sent to (a missed one red, with how far), the target, and
    where the report's first departures happened, by the numbers they have on its first page. And the moment the scene opens
    on: the first departure's."""
    from app.departure_marks import MISSED, OFF, place
    from app.reportparts_verdicts import doc_departures
    try:
        dep = doc_departures(p, rid)["items"]
    except Exception:
        return [], None
    out: List[dict] = []
    AIM = "#7c5cff"

    def put(name: str, lat, lon, alt, color: str, num: int = 0) -> None:
        if lat is not None and lon is not None and np.isfinite(lat) and np.isfinite(lon):
            out.append({"id": "%s%d" % (color == OFF and "mark" or "aim", len(out)), "kind": "point", "name": name, "lat": float(lat), "lon": float(lon), "color": color, **({"num": num} if num else {}),
                        **({"alt": float(alt)} if alt is not None and np.isfinite(alt) else {})})
    S_ = p.S
    try:
        from app.reportparts_chain import doc_chain
        r = doc_chain(p, rid, p.lang) if _chain_files(p.store, [rid]) else {"stages": {}}
        el = next((e for e in (r["stages"].get("guidance") or {}).get("elements") or [] if e.get("element") == "waypoints"), None)
        legs = ((el or {}).get("numbers") or {}).get("legs") or []
        numbers = {q.get("k"): q["n"] for q in dep if q["kind"] == "aim"}      # its number on the first page
        missed = set(numbers)
        for lg in legs if len(legs) <= 40 else [x for x in legs if x["k"] in missed]:      # a survey's hundred points: only what was missed
            alt = lg.get("altPlan") if lg.get("altPlan") is not None else lg.get("alt")
            put(("%d · " % numbers[lg["k"]] if numbers.get(lg["k"], 9) <= 3 else "") + S_["tr_wp"].format(k=lg["k"]) + (" - " + S_["tr_wp_missed"].format(d=dist(lg["pass"], p.lang)) if lg["k"] in missed else ""), lg.get("lat"), lg.get("lon"), alt, MISSED if lg["k"] in missed else AIM,
                numbers.get(lg["k"], 0) if numbers.get(lg["k"], 9) <= 3 else 0)
        # (a "target" the vehicle began at is its home, or moves with it: svcore/chain_answer._end)
        for o in ((r.get("_plan") or {}).get("targets") or [])[:3] if (r.get("answer") or {}).get("end") else []:
            pk = o.get("picks") or {}
            if "lat" not in pk or "lon" not in pk:
                continue
            vals = [_sig(p.store, pk[k]["id"])[1] if k in pk else None for k in ("lat", "lon", "alt")]
            if vals[2] is not None:
                vals[2] = in_metres(p.store, pk["alt"]["id"], vals[2])[0]
            last = [None if v is None or not np.isfinite(v).any() else float(np.asarray(v)[np.isfinite(v)][-1]) for v in vals]
            if any(np.ptp(np.asarray(v)[np.isfinite(v)]) * 111e3 > 50 for v in vals[:2] if v is not None and np.isfinite(v).any()):
                continue                                 # it moves: a point would be a place it was for a moment
            put(S_["tr_target"], last[0], last[1], last[2], AIM)
    except Exception:                                    # a recording the chain was not written for has no aims to draw
        pass
    lead = next((q for q in dep if q["at"] is not None and q["t0"] is not None), None)
    if tr is not None:
        for q in dep[:3]:
            m = place(q, tr) if q["kind"] != "aim" else None
            if m:
                put(str(m["n"]), m["lat"], m["lon"], m["alt"], m["color"], m["n"])
    return out, (float(lead["at"]), lead["what"]) if lead else None


class _Series:
    """signals of the recordings and the series a part made (a local track placed on the Earth: `placed`), read alike"""
    def __init__(self, p: Part):
        self.p = p

    def signal(self, sid: str):
        return self.p.extra[sid] if sid in self.p.extra else self.p.store.signal(sid)


def _track_of_obj(store, c: dict) -> Optional[dict]:
    pk = c["picks"]
    t, lat = _sig(store, pk["lat"]["id"])
    tl, lon = _sig(store, pk["lon"]["id"])
    if len(tl) != len(t):
        lon = np.interp(t, tl, lon)
    alt = None
    if "alt" in pk:
        ta, a = _sig(store, pk["alt"]["id"])
        a = in_metres(store, pk["alt"]["id"], a)[0]
        alt = np.interp(t, ta, a) if len(ta) > 1 else None
    return {"t": t, "lat": lat, "lon": lon, "alt": alt, "latId": pk["lat"]["id"], "lonId": pk["lon"]["id"]}


# ------------------------------------------------------------------------------------------------ overview

def _constant(ss: Dict) -> bool:
    """A signal with no variation (or no number at all): nothing to see in a plot."""
    return ss.get("min") is None or ss.get("min") == ss.get("max")


def _num(v) -> float:
    return float(v) if isinstance(v, (int, float)) and np.isfinite(v) else float("nan")


def overview(p: Part, rids: List[str], arg: str, o: Dict):
    """Any recording, whatever it holds (owner, 2026-11-19: not only flight logs): each file's size and rate, its data
    quality (svcore/quality.py, the Quality dialog's checks), every numeric signal's statistics on all its samples,
    its state signals, and its first signals plotted - one plot each."""
    from svcore.ops import compute_signal_stats
    from svcore.quality import run_quality
    st, S_ = p.store, p.S
    shown: Dict[str, List[str]] = {}
    ranges: Dict[str, Tuple[float, float]] = {}
    left = 0
    slots: List[Tuple[int, str, List[List[str]], int]] = []      # where each file's table goes: (place in p.md, file, rows, signals)
    if len(rids) > 1:
        p.fact("files", str(len(rids)), 0)
    for rid in rids:
        rows_of: Dict[str, Dict] = {}
        lr = st.get(rid)
        run = lr.run
        names = list(run.signals)
        flt = arg.strip().lower()
        if flt:
            names = [n for n in names if flt in n.lower()]
        nums: List[str] = []
        states_: List[str] = []
        streams = set(byte_streams(st, rid))
        for n in names:
            if n not in streams:
                (states_ if st.is_state(f"{rid}/{n}") else nums).append(n)
        t0, t1 = float(run.start_time + (run.time_offset or 0)), float(run.end_time + (run.time_offset or 0))
        rate = (len(run.time) - 1) / (run.end_time - run.start_time) if run.end_time > run.start_time and len(run.time) > 1 else None
        p.fact("dur", secs(t1 - t0) + (" s" if p.lang == "en" else " ש'"), 10)
        tag = run_tag(st, rid) if len(rids) > 1 else ""          # several recordings: each said with its tag (A run_a.csv)
        p.say(S_["ov_intro"].format(f=("%s %s" % (tag, lr.name)) if tag else lr.name, n=_count(S_, "n_sigs", len(names)), d=secs(t1 - t0), t0=secs(t0), t1=secs(t1),
                                    r=(", " + S_["ov_rate"].format(r=fmt(rate))) if rate else ""))
        if (lr.load_report or {}).get("clockStart") and not (run.time_offset or 0):
            p.say(S_["ov_clock"].format(t=lr.load_report["clockStart"]))
        read = sum(len(run.signals[n].data) for n in names if n not in streams)
        if read:                                          # OR-N8: nothing was sampled - the reader can see how much was read
            p.say(S_["ov_samples"].format(n="{:,}".format(read)))
        q = {"signals": [], "count": {}} if o.get("noQuality") else run_quality(
            (n, sg.time if sg.time is not None else run.time, sg.data, st.is_state(f"{rid}/{n}")) for n, sg in ((n, run.signals[n]) for n in names))
        from svcore.off_state import off_in
        off = off_in(run) if any("missing" in r["issues"] for r in q["signals"]) else {}
        for r in q["signals"]:                            # not recorded while a mode has it off: said with the modes, not a fault
            if r["name"] in off and "missing" in r["issues"]:
                r["issues"] = [k for k in r["issues"] if k != "missing"]
                q["count"]["missing"] -= 1
        bad = [r for r in q["signals"] if r["issues"]]
        if bad:
            kinds = ", ".join("%s %d" % (S_["ov_kind"].get(k, k), c) for k, c in q["count"].items() if c)
            one_kind = len(bad) > 1 and sum(1 for c in q["count"].values() if c) == 1       # the kind is in the sentence already: names only
            p.say(S_["ov_quality1" if len(bad) == 1 else "ov_quality"].format(n=_count(S_, "n_sigs", len(bad)), kinds=kinds, list=", ".join(
                r["name"] if one_kind else "%s (%s)" % (r["name"], ", ".join(S_["ov_kind"].get(k, k) for k in r["issues"]))
                for r in bad[:8]) + (" …" if len(bad) > 8 else "")))
            p.hl("warn", 2.0, S_["ov_hl"].format(f=lr.name, n=_count(S_, "n_sigs", len(bad)), kinds=kinds))
        elif not o.get("noQuality"):                      # | no quality: [[quality]] says it in this report
            skipped_ = (lr.load_report or {}).get("skippedColumns") or []
            if not skipped_:
                p.say(S_["ov_clean"])
        empty_ = [str(x) for x in ((lr.load_report or {}).get("skippedColumns") or [])]
        if empty_:                                          # the loader left out columns with no values: say so, never "nothing to say"
            p.say(S_["ov_empty"][len(empty_) != 1].format(n=len(empty_), list=", ".join(empty_[:8]) + (" …" if len(empty_) > 8 else "")))
            p.hl("warn", 2.0, S_["ov_hl_empty"].format(f=lr.name, n=len(empty_), list=", ".join(empty_[:3])))
        rows = []
        circular: List[str] = []
        for n in nums[:o.get("top", 60)]:
            t, y = _sig(st, f"{rid}/{n}")
            ss = compute_signal_stats(t, y) or {}
            rows_of[n] = ss
            tmax = None
            if len(y) and np.isfinite(y).any():
                tmax = float(t[int(np.nanargmax(y))])
            mean = ss.get("mean")
            if isinstance(mean, (int, float)) and ss.get("std") and abs(mean) < 1e-6 * abs(ss["std"]):
                mean = 0                                  # rounding noise (1.5e-11 beside a std of 0.13) is a zero
            per = rp.wraps(n, y)
            if per:                                       # OR-S6: 359 and 1 average to 0, not 180 - the mean direction
                cs = rp.circular_stats(t, y, per)         # and the spread around it (the table says so under it)
                if cs:
                    mean, ss = cs["mean"], {**ss, "std": cs["std"]}
                    circular.append(n)
            # TM1 (spec ★ A9): one signal's numbers the same way - noise under the row's resolution reads 0, never 1e-09
            rows.append([n + (" " + S_["ov_const"] if _constant(ss) else "")]
                        + fmt_row([ss.get("min"), ss.get("max"), mean, ss.get("std")]) + [secs(tmax)])
        if rows:
            slots.append((len(p.md), rid, rows, len(nums)))
            p.say("")                                      # filled after the loop: one table for files with the same signals
        if circular:
            p.say("*%s*" % S_["ov_circular"].format(list=", ".join(rp.bare(n) for n in circular[:6]) + (" …" if len(circular) > 6 else "")))
        if streams:
            p.say(S_["ov_streams"].format(list=", ".join(n for n in names if n in streams)))
        if states_:
            p.say(S_["ov_states"].format(list=", ".join("%s (%d)" % (n, len(st.labels(f"{rid}/{n}") or {}) or
                                                                     len(np.unique(_sig(st, f"{rid}/{n}")[1][np.isfinite(_sig(st, f"{rid}/{n}")[1])])))
                                                         for n in states_[:20])))
        def stats_of(n: str) -> Dict:
            if n not in rows_of:
                rows_of[n] = compute_signal_stats(*_sig(st, f"{rid}/{n}")) or {}
            return rows_of[n]

        varying = [n for n in nums if not _constant(stats_of(n))]       # a signal that never moves takes no plot (the table lists it)
        if "trajectory" in p.doc_parts:                  # AR 2: a latitude / longitude is the map's - two lines say nothing
            on_map = {c["picks"][k]["id"].split("/", 1)[1] for c in detect_objects(st, [rid])
                      for k in ("lat", "lon", "px", "py") if k in c["picks"]}
            varying = [n for n in varying if n not in on_map]
        cap = o.get("plots", 4 if len(rids) > 1 else len(varying))
        for n in varying[:cap]:
            shown.setdefault(n, []).append(f"{rid}/{n}")
            ranges.setdefault(n, (_num(rows_of[n].get("min")), _num(rows_of[n].get("max"))))
        left = len(varying) - min(len(varying), cap)
    _overview_tables(p, slots)
    if o.get("table"):
        return
    if len(rids) > 1:
        # several files: the first signals, one plot each - every file's line of a signal in one plot
        for n, ids in shown.items():
            p.plot(n, [sig_line(i, run_label(st, i, rids), k) for k, i in enumerate(ids)])
        return
    # 1.50: one file - the recording at a glance: its signals in the file's order, those of one unit that show in one
    # range together (svcore plot_groups), `plots N` plots (8)
    groups = rp.plot_groups([(n, *ranges[n]) for n in shown])
    most = o.get("plots", 8)
    for g in groups[:most]:
        p.plot(", ".join(rp.bare(n) for n in g) if len(g) > 1 else g[0], [sig_line(shown[n][0], n, k) for k, n in enumerate(g)])
    rest = sum(len(g) for g in groups[most:]) + left
    if rest > 0:
        p.say("*%s*" % S_["ov_plots_more1" if rest == 1 else "ov_plots_more"].format(n=rest, h=p.hint("plots")))


def _overview_tables(p: Part, slots: List[Tuple[int, str, List[List[str]], int]]) -> None:   # (place, run id, rows, signals)
    """The statistics tables of the overview: files that have the same signals share one table with a column group per
    file; files with different signals each have their own, in place."""
    S_ = p.S
    more = lambda rows, total: S_["ov_more"].format(n=len(rows), m=total, h=p.hint("top")) if total > len(rows) else ""
    first = slots[0][2] if slots else []
    if len(slots) > 1 and all(sorted(r[0] for r in s[2]) == sorted(r[0] for r in first) and s[3] == slots[0][3] for s in slots):
        from app.reportparts_base import short_names
        rids_ = [s[1] for s in slots]
        marks = [run_tag(p.store, r) for r in rids_]
        # the columns by the recordings' tags (A, B, C - as the app's legend) with a key under the table; no tags: names
        tags = marks if all(marks) and len(set(marks)) == len(marks) else short_names([_name(p.store, r) for r in rids_])
        by = [{r[0]: r[1:] for r in s[2]} for s in slots]
        head = [S_["ov_head"][0]] + ["%s · %s" % (h, tag) for tag in tags for h in S_["ov_head"][1:]]
        rows = [[r[0]] + [c for b in by for c in b[r[0]]] for r in first]
        key = " · ".join("**%s** %s" % (m, _name(p.store, r)) for m, r in zip(marks, rids_)) if tags is marks else ""
        text = table(head, rows) + ("\n\n" + key if key else "") + ("\n\n*%s*" % more(first, slots[0][3]) if more(first, slots[0][3]) else "")
        p.md[slots[0][0]] = text
        for s in slots[1:]:
            p.md[s[0]] = None  # type: ignore[call-overload]
    else:
        for at, _name_, rows, total in slots:
            p.md[at] = table(S_["ov_head"], rows) + ("\n\n" + more(rows, total) if more(rows, total) else "")
    p.md[:] = [x for x in p.md if x is not None and x != ""]


# ------------------------------------------------------------------------------------------------ moments

# how much a flag of the recording weighs in What to look at: a signal at its limit or frozen before a gap or a spike
FLAG_WEIGHT = {"dip": 3.5, "saturated": 3.0, "stuck": 2.5, "gap": 2.0, "spike": 1.5}


def _run_moments(p: Part, rids: List[str], o: Dict):
    """`| run`: what happened, in time order - where the mode changed, each departure's beginning and (a long one's) end, a
    position that jumped, leaving the ground and coming back. The sizes are the departures' table's: said once, there."""
    from app.reportparts_verdicts import doc_departures
    st, S_, M = p.store, p.S, p.S["mo"]
    said = False
    for rid in rids:
        rows: List[Tuple[float, str, str]] = []
        ov = st.overview(rid)
        for s_ in (ov.get("phases") or [])[1:]:
            rows.append((s_["a"], M["phase"].format(s=s_["label"]), ""))
        crowded = len(rows) > 40                             # a mode that changes all the time: its table is in the reference
        rows = [] if crowded else rows
        kinds = ["phase"] if rows else []
        run = st.get(rid).run
        end = float(run.end_time) + float(run.time_offset or 0.0)
        got = doc_departures(p, rid)
        for q in got["items"][:12]:
            if q["t0"] is None or q["t1"] - q["t0"] >= 0.999 * (end - float(run.start_time) - float(run.time_offset or 0.0)):
                continue                                     # all along: no moment of it
            long = q["t1"] - q["t0"] >= 1.0
            kinds.append("left")
            rows.append((q["t0"], q["what"] + (" - " + S_["mo_begins"] if long else ""), ""))
            if long and not q["open"]:                       # (one that was still so when the recording ended did not end)
                rows.append((q["t1"], q["what"] + " - " + S_["mo_ends"], ""))
        try:
            from app.reportparts_chain import doc_chain
            nav = (doc_chain(p, rid, p.lang)["stages"].get("navigation") or {}).get("elements") or [] if _chain_files(st, [rid]) else []
        except Exception:                                    # a recording the chain was not written for has no solutions either
            nav = []
        for el in nav:
            v = next((v for c, v in el.get("why") or [] if c == "navJumps"), None)
            if v:
                kinds.append("jump")
                rows.append((v["t"], S_["mo_jump"].format(o=el["element"], v=fmt(v["v"])), S_["mo_jump_det"]))
        from app.validity import active_window
        win = active_window(st, rid)
        if win and win["how"] == "airborne" and rows:
            kinds.append("air" if win["t1"] < end - 1.0 else "up")          # (it may end in the air)
            rows.append((win["t0"], M["takeoff"], ""))
            if win["t1"] < end - 1.0:
                rows.append((win["t1"], M["landing"], ""))
        if len(rows) < 2:                                    # one line is the departures' table's
            continue
        said = True
        rows.sort(key=lambda r: r[0])
        p.say(S_["mo_run"].format(f=_name(st, rid), n=len(rows), what=", ".join(S_["mo_what"][k] for k in dict.fromkeys(kinds))))
        head = S_["mo_head"] if any(r[2] for r in rows) else S_["mo_head"][:2]
        p.say(table(head, [[secs(r[0]), r[1], r[2]][:len(head)] for r in rows[:o.get("top", 60)]]))
    if not said and not o.get("quiet"):
        p.say("*%s*" % S_["mo_none"])


def moments(p: Part, rids: List[str], arg: str, o: Dict):
    """The moments of each file worth a look, as one time line: the scenario's phases, every change of another
    state (a receiver LOST and back), leaving and returning to the ground, the highest and the farthest points, the
    largest tracking errors, and the recording's own flags (a stuck or saturated signal, a gap, a spike -
    svcore/overview.py, the overview strip's)."""
    if o.get("run"):
        _run_moments(p, rids, o)
        return
    st, S_ = p.store, p.S
    M, D = S_["mo"], S_["mo_det"]
    any_found = False
    for rid in rids:
        rows: List[Tuple] = []           # (t, moment, detail, level[, weight in What to look at])
        ov = st.overview(rid)
        # RP-1 (`flags`): only what the recording flags - the states' changes are [[states]]'s, the highest and farthest
        # points [[trajectory]]'s, the largest errors [[tracking]]'s (and none of them is computed again here)
        if not o.get("flags"):
            ph = ov.get("phaseSignal")
            for s_ in (ov.get("phases") or [])[1:]:
                rows.append((s_["a"], M["phase"].format(s=s_["label"]), "", "info"))
            for sid in state_signals(st, [rid]):
                name = sid.split("/", 1)[1]
                if name == ph:
                    continue
                t, y = _sig(st, sid)
                tl = rp.timeline(t, y, st.labels(sid))
                if len(tl) > 1 and {round(float(b["a"]), 3) for b in tl[1:]} == {round(float(x["a"]), 3) for x in (ov.get("phases") or [])[1:]}:
                    continue                                 # the same stretches as the phase signal (ModeNum beside Mode): said once
                for a, b in list(zip(tl, tl[1:]))[:40]:
                    # a change of state is a moment, not a problem (review 2026-11-25: a log's boot messages filled What to
                    # look at, ahead of a saturated motor)
                    rows.append((b["a"], M["state"].format(name=name, a=a["label"], b=b["label"]), "", "info"))
            tr = _track_of(st, rid)
            if tr is not None and tr.get("alt") is not None:
                alt = np.asarray(tr["alt"], dtype=np.float64)
                t = tr["t"]
                ok = np.isfinite(alt)
                if ok.sum() > 10:
                    base = float(alt[ok][0])
                    up = (alt - base > 5.0) & ok
                    runs = [(a, b) for a, b in rp._stretches(up) if t[min(b, len(t) - 1)] - t[a] >= 3.0]
                    if runs:
                        a0, b0 = runs[0][0], runs[-1][1]
                        rows.append((float(t[a0]), M["takeoff"], D["takeoff"].format(v="5"), "info"))
                        if b0 < len(t):
                            rows.append((float(t[min(b0, len(t) - 1)]), M["landing"], "", "info"))
                f = rp.path_facts(t, tr["lat"], tr["lon"], tr["alt"])
                if "tHighest" in f:
                    rows.append((f["tHighest"], M["highest"], D["highest"].format(v=fmt(f["highest"])), "info"))
                if "tFarthest" in f:
                    rows.append((f["tFarthest"], M["farthest"], D["farthest"].format(v=dist(f["farthest"], p.lang)), "info"))
            ids = [f"{rid}/{n}" for n in st.get(rid).run.signals]
            errs = []
            for q in rp.setpoint_pairs(ids):
                tk = _tracking(p, q, None)
                if tk.get("tmax") is not None and (tk.get("max") or 0) > 0 and not tk.get("maxIsStep"):      # followed exactly: no largest error to show
                    ts_, ys_ = _sig(st, q["setpoint"])
                    errs.append((tk["score"], tk["tmax"], rp.bare(q["measured"].split("/", 1)[1]), tk["max"], rp.at(ts_, ys_, tk["tmax"])))
            for sc, tm, m, mx, c in sorted(errs, reverse=True)[:3]:
                rows.append((tm, M["error"].format(m=m), D["error"].format(v=fmt(mx), c=fmt(c)), "warn" if sc > 0.1 else "info", 1.0, "trk:%s/%s" % (rid, m)))
        # TM2 (spec ★ A6): the recording's flags count while the vehicle worked - a glitch on the ground before takeoff
        # is not a finding (the window is said in the method)
        from app.validity import active_window
        w = active_window(st, rid)
        flags = [fl for fl in ov.get("flags") or [] if not w or (fl["b"] >= w["t0"] and fl["a"] <= w["t1"])]
        merged = _merged_spikes(flags)
        burst: List[dict] = []           # RP-1 (`flags`): signals spiking within SPIKE_GAP of each other are one moment

        def close():
            if len({f.get("signal", "") for f in burst}) >= 3:
                sigs = list(dict.fromkeys(rp.bare(f.get("signal", "")) for f in burst))
                rows.append((burst[0]["a"], M["burst"].format(n=len(sigs)), S_["mo_burst"].format(
                    k=sum(f["n"] for f in burst), b=secs(max(f["b"] for f in burst)), list=", ".join(sigs[:6]) + (" …" if len(sigs) > 6 else "")), "warn"))
            else:
                for f in burst:
                    one(f)
            burst.clear()

        def one(fl: dict):
            k = fl["kind"]
            dur = secs(fl["b"] - fl["a"])
            title = M[k].format(sig=fl.get("signal", ""), edge=S_["edge"].get(fl.get("edge", ""), ""))
            det = (D["spikes"].format(v=fmt(fl.get("value")), n=fl["n"], b=secs(fl["b"])) if fl.get("n", 1) > 1 else
                   D[k].format(v=fmt(fl.get("value")), d=dur))
            rows.append((fl["a"], title, det, "warn"))

        for fl in merged:
            if not o.get("flags") or fl["kind"] != "spike":
                one(fl)
                continue
            if burst and fl["a"] - max(f["b"] for f in burst) > SPIKE_GAP:
                close()
            burst.append(fl)
        close()
        if arg.strip():
            rows = [r for r in rows if arg.strip().lower() in (r[1] + " " + r[2]).lower()]
        if not rows:
            continue
        any_found = True
        rows.sort(key=lambda r: r[0])
        f_name = _name(st, rid)
        p.say(S_["mo_intro1" if len(rows) == 1 else "mo_intro"].format(f=f_name, n=len(rows)))
        p.say(table(S_["mo_head"], [[secs(r[0]), r[1], r[2]] for r in rows[:o.get("top", 60)]]))
        for r in rows:
            if r[3] == "warn" and len(r) > 5:        # a largest error: [[tracking]] says it with its numbers (weak)
                p.hl("warn", 1.0, S_["mo_hl"].format(f=f_name, what=r[1], t=secs(r[0])), key=r[5], weak=True, t=(r[0], r[0]), run=rid)
        _flag_highlights(p, f_name, flags, rid)
    if not any_found and not o.get("quiet"):
        p.say("*%s*" % S_["mo_none"])


SPIKE_GAP = 2.0                   # s: spikes of one signal this close are one moment (the opening's rule for one event)


def _merged_spikes(flags: Sequence[dict]) -> List[dict]:
    """The flags as the moments' table lists them: a signal's spikes within SPIKE_GAP of each other are one row - from
    the first to the last, with the largest value and how many (`n`). Twenty rows of one event hid the others; every
    spike still counts (the row says how many), and What to look at reads the flags themselves."""
    out: List[dict] = []
    last: Dict[str, dict] = {}
    for fl in sorted(flags, key=lambda f: f["a"]):
        g = last.get(fl.get("signal", "")) if fl["kind"] == "spike" else None
        if g is not None and fl["a"] - g["b"] <= SPIKE_GAP:
            g["b"] = max(g["b"], fl["b"])
            g["n"] += 1
            v, w = fl.get("value"), g.get("value")
            if v is not None and (w is None or abs(v) > abs(w)):
                g["value"] = v
            continue
        g = {**fl, "n": 1}
        out.append(g)
        if fl["kind"] == "spike":
            last[fl.get("signal", "")] = g
    return out


def _flag_highlights(p: Part, f_name: str, flags: List[dict], rid: str = ""):
    """1.50: What to look at was filled by one event - a signal spiking five times in four seconds, or six signals
    spiking in the same second, took its seven lines. The flags of one kind are said together: a signal's repeats in
    one line (how many, from when to when), and signals flagged within 2 s of each other in one line (which)."""
    S_ = p.S
    M = S_["mo"]
    for kind in dict.fromkeys(f["kind"] for f in flags):
        fs = sorted((f for f in flags if f["kind"] == kind), key=lambda f: f["a"])
        w = FLAG_WEIGHT.get(kind, 1.0)
        per: Dict[str, List[dict]] = {}
        for f in fs:
            per.setdefault(str(f.get("signal", "")), []).append(f)
        once: List[Tuple[float, float, str, int]] = []      # (from, to, the signal's words, how many)
        for sig, g in per.items():
            edges = list(dict.fromkeys(str(f.get("edge", "")) for f in g))
            what = M[kind].format(sig=sig, edge=" / ".join(S_["edge"].get(e, "") for e in edges))
            once.append((g[0]["a"], g[-1]["a"], what if len(g) == 1 else S_["mo_times"].format(what=what, n=len(g)), len(g)))
        once.sort()
        k = 0
        while k < len(once):
            j = k + 1
            while j < len(once) and once[j][0] - once[j - 1][0] <= 2.0:
                j += 1
            grp = once[k:j]
            a, b = grp[0][0], max(x[1] for x in grp)
            when = secs(a) if b - a < 0.05 else "%s – %s" % (secs(a), secs(b))
            if len(grp) == 1 or not grp[0][2] or kind == "gap":
                for x in grp:
                    p.hl("warn", w, S_["mo_hl"].format(f=f_name, what=x[2], t=secs(x[0]) if x[1] - x[0] < 0.05 else "%s – %s" % (secs(x[0]), secs(x[1]))),
                         t=(x[0], x[1]), run=rid)
            else:
                names = [x[2] for x in grp]
                p.hl("warn", w + 0.1 * min(len(grp), 5), S_["mo_hl_many"].format(
                    f=f_name, n=len(grp), list=", ".join(names[:4]) + (" …" if len(names) > 4 else ""), t=when), t=(a, b), run=rid)
            k = j


# ------------------------------------------------------------------------------------------------ differences

_COUNTER = re.compile(r"(^|[._ \[])(time|timestamp|timeus|time_us|timems|time_boot_ms|t|tow|gms|gwk|lineno|seq|counter|index|sample)($|[._ \]])", re.I)


_BASE_WORDS = re.compile(r"(^|[^a-z])(ref|reference|base|baseline|golden|gold|nominal|master|expected)([^a-z]|$)", re.I)


def guess_base(store, rids: Sequence[str]) -> str:
    """The baseline an engineer would take: the file whose name says so (ref, baseline, golden, nominal...), else
    the first opened."""
    return next((r for r in rids if _BASE_WORDS.search(os.path.splitext(store.get(r).name)[0])), rids[0])


def pick_base(store, rids: Sequence[str], want: str, lang: str = "en") -> str:
    if not want:
        return guess_base(store, rids)
    w = want.lower()
    hit = next((r for r in rids if store.get(r).name.lower() == w), None) or next((r for r in rids if w in store.get(r).name.lower()), None)
    if hit is None:
        raise PartError(S.get(lang, S["en"])["no_base"].format(b=want, list=", ".join(store.get(r).name for r in rids)))
    return hit


def _shift_note(p: Part, base: str, others: List[str], names: List[str], other_id) -> None:
    """IV10: a file that is the base file shifted in time (svcore/time_shift.py `between`, on the signals that differ
    most) - said before the differences, which stay those of the times as recorded."""
    from svcore.time_shift import VOTERS, between
    st = p.store
    for r in others:
        pairs = [(n, _sig(st, f"{base}/{n}"), _sig(st, other_id(r, n))) for n in names[:VOTERS]]
        got = between(pairs)
        if got:
            later = got["later"]
            p.say(p.S["diff_shift"].format(other=st.get(r).name, base=st.get(base).name, s="%.3g" % abs(later),
                                           u="%.2g" % got["uncertainty"], n=len(got["signals"]),
                                           when=p.S["diff_later" if later > 0 else "diff_earlier"]))


def _parted(store, base: str, other: str) -> Tuple[Optional[Dict], Dict[str, Dict]]:
    """(Where `other` parted from `base`, its judged signals by the base's name) on the times as recorded - the answer of
    the app's *Where they parted*; (None, {}) when the two cannot be asked (no name in common, no common time)."""
    from svcore.investigate_runs import PartedRequest, RequestError, where_parted
    try:
        res = where_parted(store._source(), PartedRequest(runsA=[base], runsB=[other], align="aligned", cols=1, spark=1))
    except RequestError:
        return None, {}
    mine = {x["name"]: x["a"] for x in res.get("pairedAs") or []}
    return res, {mine.get(x["name"], x["name"]): x for k in ("ranked", "already", "same") for x in res[k] if not x.get("pseudo")}


def _comparable(p: Part, rids: List[str]) -> bool:
    """Are these recordings runs of one system? If not, that is said, and nothing is compared: "no signal differs" of a navigation
    log and a servo's bench was true of the one signal they shared."""
    from app.report_kinds import kinds
    groups = kinds(p.store, rids)
    if len(groups) < 2:
        return True
    p.say("*%s*" % p.S["diff_kinds"].format(a=p.store.get(groups[0][0]).name, b=p.store.get(groups[1][0]).name))
    return False


def differences(p: Part, rids: List[str], arg: str, o: Dict):
    st, S_ = p.store, p.S
    if len(rids) < 2:
        p.say("*%s*" % S_["none_diff"])
        return
    if not _comparable(p, rids):
        return
    base = pick_base(st, rids, o.get("base") or arg.strip(), p.lang)
    others = [r for r in rids if r != base]
    key = lambda n: rp.bare(n).strip().lower()           # the same signal whatever its unit's spelling (Compare's C13)
    bnames = {key(n): n for n in st.get(base).run.signals}
    onames = {r: {key(n): n for n in st.get(r).run.signals} for r in others}
    common = [k for k in bnames if all(k in onames[r] for r in others)]
    only = sorted({st.get(base).name + ": " + bnames[k] for k in bnames if k not in common}
                  | {st.get(r).name + ": " + n for r in others for k, n in onames[r].items() if k not in bnames})
    small = o.get("small", 0.02)
    large = max(o.get("large", 0.10), small)            # TR18: a tolerance above 10 % - nothing under it is "large"
    limited = o.get("small") is not None or o.get("large") is not None     # a person's own limits: said beside, and they decide what is listed
    parted = {r: _parted(st, base, r) for r in others}
    rows, skipped, apart = [], 0, []
    for k in common:
        name = bnames[k]
        bid = f"{base}/{name}"
        if _COUNTER.search(name):
            skipped += 1
            continue
        tb, yb = _sig(st, bid)
        state = st.is_state(bid)
        blab = st.labels(bid)
        worst, said, every = None, {}, {base: (tb, yb)}
        for r in others:
            oid = f"{r}/{onames[r][k]}"
            to, yo = _sig(st, oid)
            olab = st.labels(oid)
            if blab or olab:                             # text states: each file numbers its texts its own way
                yb, yo, common_lab = _same_codes(yb, blab or {}, yo, olab or {})
            if len(tb) and len(to) and max(tb[0], to[0]) >= min(tb[-1], to[-1]):
                apart.append((r, (float(tb[0]), float(tb[-1])), (float(to[0]), float(to[-1]))))
                continue                                 # FI 8: no common time - nothing compared, never "the same"
            d: Optional[Dict] = {"overall": 0.0, "peak": 0.0, "same": True}
            if not (len(tb) == len(to) and np.array_equal(tb, to) and np.allclose(yb, yo, equal_nan=True, rtol=0, atol=0)):
                d = rp.difference((tb, yb), (to, yo), name, state)
            every[r] = (to, yo)
            said[r] = an.verdict((tb, yb), (to, yo), name, item=parted[r][1].get(name))
            if d is None:
                continue
            d.update({"name": name, "rid": r, "oid": oid, "bid": bid, "state": state})
            if blab or olab:
                d["labels"] = common_lab
            if worst is None or max(d["peak"], d["overall"]) > max(worst["peak"], worst["overall"]):
                worst = d
        if worst is not None:
            an.against_others(said, every, base)
            r, worst["noise"] = min(said.items(), key=lambda x: x[1] is not an.worst(list(said.values())))
            rows.append(worst)
    if not rows and apart:
        r, (b0, b1), (o0, o1) = apart[0]
        p.say(S_["diff_apart"].format(base=st.get(base).name, other=st.get(r).name, b0=secs(b0), b1=secs(b1), o0=secs(o0), o1=secs(o1)))
        return
    if not rows:
        p.say("*%s*" % S_["diff_same"])
        return
    told = an.counts([d["noise"] for d in rows])
    lv = {"same": 0, "small": 0, "large": 0}
    for d in rows:
        if limited:
            d["level"] = "same" if d.get("same") else rp.level(d, small, large)
        else:                                             # no limit given: its own noise says whether it differs
            d["level"] = "large" if d["noise"]["verdict"] in ("different", "usual") and not d.get("same") else "same"
        lv[d["level"]] += 1
    rows.sort(key=lambda d: -max(d["peak"], d["overall"]))
    base_name = st.get(base).name
    others_name = ", ".join(st.get(r).name for r in others)
    p.say(S_["diff_intro"].format(others=others_name, base=base_name, n=len(rows), different=told["different"], same=told["same"],
                                  unknown=S_["diff_unknown"].format(n=told["unknown"]) if told["unknown"] else "",
                                  usual=S_["diff_usual"].format(n=told["usual"]) if told["usual"] else ""))
    if limited:
        p.say(S_["diff_limit"].format(tol="%g %%" % round(small * 100, 3), tol2="%g %%" % round(large * 100, 3), **lv))
    notes = []
    if only:
        notes.append(S_["diff_only"].format(list=", ".join(only[:12]) + (" …" if len(only) > 12 else "")))
    if skipped:
        notes.append(S_["diff_skip"].format(n=skipped))
    if notes:
        p.say(" ".join(notes))
    unsure = [d for d in rows if d["noise"]["verdict"] == "unknown"]
    if unsure:
        p.say(S_["diff_cannot"].format(list="; ".join("%s (%s)" % (d["name"], noise_said(d["noise"], p.lang)) for d in unsure[:12])
                                       + (" …" if len(unsure) > 12 else "")))
    differ = [d for d in rows if d["level"] != "same"]
    if not differ:
        p.say("*%s*" % S_["diff_same"])
        return
    # which came first: the one answer the app's *Where they parted* and `signalviewer-cli parted` give, per file
    firsts = [(r, answer_sentence(res, p.lang)) for r in others[:3] for res in [parted[r][0]] if res is not None and res["answer"]["kind"] == "first"]
    for r, line in firsts:
        p.say("**%s**" % line if len(others) == 1 else "**%s:** %s" % (st.get(r).name, line))
    _shift_note(p, base, others, [d["name"] for d in differ], lambda r, n: f"{r}/{onames[r][key(n)]}")
    # the top: one per family (IMU.AccX / AccY / AccZ is one row on top; all are in the table at the end)
    top, fams = [], set()
    for d in differ:
        fam = d["name"].rsplit(".", 1)[0] if "." in d["name"] else d["name"]
        if fam in fams:
            continue
        fams.add(fam)
        top.append(d)
        if len(top) >= o.get("top", 6):
            break
    reg = rp.region([d for d in top if d["level"] == "large"] or top)
    if reg:
        line = S_["diff_region"].format(a=secs(reg["a"]), b=secs(reg["b"]))
        p.hl("warn", 5.0, S_["diff_hl_region"].format(a=secs(reg["a"]), b=secs(reg["b"]), first="; " + firsts[0][1].rstrip(".") if firsts else ""))
        p.highlights[-1]["diff"] = {"n": len(rows), **lv, "limited": limited}     # RP-1: a pair's first page says what changed ([[bottomline]])
        p.say(line)
    p.say(S_["diff_how"])

    def _left(d):                                         # when it left its noise - the answer's own time, never a second one
        return secs(d["noise"]["t"]) if d["noise"].get("t") is not None else "—"

    def row(d):
        return [d["name"], st.get(d["rid"]).name, noise_said(d["noise"], p.lang), pct(d["overall"]), pct(d["peak"]),
                "%s – %s" % (secs(d["region"][0]), secs(d["region"][1])) if d.get("region") else "—",
                _left(d), "—" if d.get("shape") is None else "%.2f" % d["shape"]]
    p.say(table(S_["diff_head"], [row(d) for d in top]))
    for d in top:
        if d["level"] == "large":
            p.hl("warn", d["peak"], S_["diff_hl"].format(name=d["name"], base=base_name, a=secs(d["region"][0]), b=secs(d["region"][1]), p=pct(d["peak"])))
    if not o.get("table"):
        # where the files differ, over the whole time: each top signal's difference as % of how much it moves
        lines = []
        for j, d in enumerate(top):
            tb, yb = _sig(st, d["bid"])
            to, yo = _sig(st, d["oid"])
            if d.get("labels") is not None:              # text states on one numbering, as compared
                yb, yo, _ = _same_codes(yb, st.labels(d["bid"]) or {}, yo, st.labels(d["oid"]) or {})
            a, b = max(tb[0], to[0]), min(tb[-1], to[-1])
            m = (tb >= a) & (tb <= b)
            t = tb[m]
            y1 = rp.on_grid(to, yo, t, d["state"])
            per = rp.angle_period(d["name"], [yb, yo])
            dd = y1 - yb[m]
            if per:
                dd = (dd + per / 2) % per - per / 2
            lines.append(sig_line(p.series(d["name"], t, np.abs(dd) / d["span"] * 100.0), d["name"], j))
        p.plot(S_["diff_where"], lines, rng=None, caption=S_["diff_where_cap"], ylabel=S_["diff_where_y"])
        # each top signal zoomed on its own region (with a margin), every file's line
        for d in top:
            a, b = d["region"]
            w = max(b - a, 1.0)
            rng = [max(d["t0"], a - 0.5 * w), min(d["t1"], b + 0.5 * w)]
            ids = [d["bid"]] + [f"{r}/{onames[r][key(d['name'])]}" for r in others]
            p.plot(S_["diff_plot"].format(name=d["name"], a=secs(a), b=secs(b)),
                   [sig_line(i, run_label(st, i, rids), k, state=d["state"]) for k, i in enumerate(ids)], rng=rng,
                   caption=S_["diff_cap"].format(others=others_name, base=base_name, o=pct(d["overall"]), p=pct(d["peak"])))
    # states whose sequence differs
    seqs = []
    for d in differ:
        if d.get("state") and d.get("sequences") and d["sequences"][0] != d["sequences"][1]:
            lab = d.get("labels") or st.labels(d["bid"]) or {}
            nm = lambda v: lab.get(int(v), fmt(v)) if float(v).is_integer() else fmt(v)
            seqs.append("- %s - %s: %s; %s: %s" % (d["name"], base_name, " → ".join(nm(v) for v in d["sequences"][0][:12]),
                                                   st.get(d["rid"]).name, " → ".join(nm(v) for v in d["sequences"][1][:12])))
    if seqs:
        p.say(S_["diff_states"] + "\n\n" + "\n".join(seqs[:8]))
    # parameters that differ (a log's parameters, the file's settings, numbers in its name) - often the cause
    try:
        from svcore.investigate import run_params
        pb = run_params(st.get(base).run)
        po = {r: run_params(st.get(r).run) for r in others}
        diffp = [k for k in sorted(pb) if any(k in po[r] and not _same(pb[k], po[r][k]) for r in others)]
        if diffp:
            p.say(S_["diff_params"].format(n=len(diffp)))
            p.say(table([S_["param"], base_name] + [st.get(r).name for r in others],
                        [[k, fmt(pb[k])] + [fmt(po[r].get(k)) for r in others] for k in diffp[:25]]))
    except Exception:                                    # parameters are a help, never a reason to fail the part
        pass
    rest = [d for d in differ if d not in top]
    if rest:
        p.say(S_["diff_rest"].format(n=len(rest)))
        p.say(table(S_["diff_head"], [row(d) for d in rest[:300]]))


def _same_codes(yb, lb: Dict[int, str], yo, lo: Dict[int, str]):
    """Two text-valued signals on one numbering: the base file's codes kept, the other's texts mapped onto them
    (a text only the other file has gets a new code)."""
    by_text = {v: k for k, v in lb.items()}
    common = dict(lb)
    nxt = max(list(lb) + [-1]) + 1
    remap = {}
    for code, text in lo.items():
        if text not in by_text:
            by_text[text] = nxt
            common[nxt] = text
            nxt += 1
        remap[code] = by_text[text]
    yo = np.asarray(yo, dtype=np.float64).copy()
    src = yo.copy()
    for code, new in remap.items():
        yo[src == code] = new
    return yb, yo, common


def _same(a, b) -> bool:
    try:
        return abs(float(a) - float(b)) <= 1e-9 * max(1.0, abs(float(a)))
    except (TypeError, ValueError):
        return a == b


# ------------------------------------------------------------------------------------------------ summary

def ranked_highlights(highlights: List[Dict], words: Optional[Dict] = None) -> List[Dict]:
    """What the parts found, each once, the worst first (What to look at and [[answer]] read the same list)."""
    order = {"fail": 0, "warn": 1, "info": 2}
    once = list({h["text"]: h for h in reversed(highlights)}.values())[::-1]      # two parts saying the same thing: once
    said = {h["key"] for h in once if h.get("key") and not h.get("weak")}       # ... or one of them saying it better
    once = [h for h in once if not (h.get("weak") and h.get("key") in said)]
    # a finding said twice (the verdict table, then its stage): its link goes to the later, more specific section
    at = {h["text"]: h["at"] for h in highlights if h.get("at")}
    once = _siblings([{**h, "at": at.get(h["text"], h.get("at"))} for h in once])
    once = _events(once, words)
    return sorted(once, key=lambda h: (order.get(h["level"], 3), -h["score"]))


EVENT_GAP = 2.0                   # s: findings of one run this close are one event (TM2, spec ★ A7)
EVENT_SPAN = 20.0                 # s: a finding longer than this is said on its own


def _events(once: List[Dict], words: Optional[Dict] = None) -> List[Dict]:
    """TM2: what happened together is one event - findings of one run whose times overlap or lie within EVENT_GAP s
    (the vibration, the clipping, the rate error and the spikes of 137 - 143 s) become one line: the worst finding,
    the span, and how many were merged (so the grouping can be checked). A finding with no time stays as it is."""
    order = {"fail": 0, "warn": 1, "info": 2}
    # a finding spread over a long stretch (a signal's repeats from 60 s to 139 s) belongs to no one event
    can = lambda h: "t0" in h and h["level"] in ("fail", "warn") and h["t1"] - h["t0"] <= EVENT_SPAN    # noqa: E731
    timed = sorted((h for h in once if can(h)), key=lambda h: (h.get("run", ""), h["t0"]))
    rest = [h for h in once if not can(h)]
    groups: List[List[Dict]] = []
    for h in timed:
        g = groups[-1] if groups else None
        if g and g[0].get("run", "") == h.get("run", "") and h["t0"] - max(x["t1"] for x in g) <= EVENT_GAP:
            g.append(h)
        else:
            groups.append([h])
    out = list(rest)
    for g in groups:
        if len(g) == 1 or words is None:
            out.extend(g)
            continue
        g.sort(key=lambda h: (order.get(h["level"], 3), -h["score"]))
        top, others = g[0], g[1:]
        a, b = min(x["t0"] for x in g), max(x["t1"] for x in g)
        b = max(b, a)
        named = re.compile(r"^([^:\s]+\.[A-Za-z0-9]{1,5}): ")      # (all of one recording: its name once, in front)
        fname = named.match(top["text"])
        lead = (fname.group(1) + ": ") if fname else ""
        gist = lambda x: _gist(named.sub("", x["text"]), 90).rstrip(".")   # noqa: E731
        text = (words["ev_hl1"] if len(others) == 1 else words["ev_hl"]).format(
            f=lead, span=secs(a) if b - a < 0.05 else "%s – %s" % (secs(a), secs(b)), top=gist(top), n=len(others), rest="; ".join(gist(x) for x in others[:3]) + (" …" if len(others) > 3 else ""))
        out.append({**top, "text": text, "score": max(x["score"] for x in g) + 0.5 * len(others), "t0": a, "t1": b,
                    "merged": len(g), "key": "", "weak": False})
    return out


# a name that ends in a number - RCOU.C1, MOT[2], servo3 (not 137.4, not 1×)
_NUMBERED = re.compile(r"(?<![\w.\[])([A-Za-z_][\w.]*?[A-Za-z_\[])(\d+)(\]?)(?![\w.\[])")


def _siblings(once: List[Dict]) -> List[Dict]:
    """OR-S4: the same finding of numbered siblings said once - "RCOU.C1: at its minimum (1000) 9.9 % of the time"
    four times (C1 … C4) is one line, "RCOU.C1–4: …". Only where the sentences are the same to the letter but for
    that number (the same level, the same values): nothing is rounded together, and the details keep every row."""
    groups: Dict[Tuple[str, str], List[Tuple[int, Dict, "re.Match[str]"]]] = {}
    for h in once:
        m = _NUMBERED.search(h["text"])
        if m:
            groups.setdefault((h["level"], h["text"][:m.start(2)] + "\0" + h["text"][m.end(2):]), []).append((int(m.group(2)), h, m))
    merged: Dict[int, Optional[Dict]] = {}
    for g in groups.values():
        if len(g) < 2 or len({n for n, _, _ in g}) != len(g):
            continue
        g.sort(key=lambda x: x[0])
        nums = [n for n, _, _ in g]
        said = "%d–%d" % (nums[0], nums[-1]) if nums == list(range(nums[0], nums[-1] + 1)) and len(nums) > 2 else ", ".join(map(str, nums))
        first, m = max(g, key=lambda x: x[1]["score"])[1], g[0][2]
        text = g[0][1]["text"]
        keep = min(g, key=lambda x: next(i for i, h in enumerate(once) if h is x[1]))[1]     # in the first one's place
        for _, h, _ in g:
            merged[id(h)] = None
        merged[id(keep)] = {**first, "text": text[:m.start(2)] + said + text[m.end(2):], "score": max(h["score"] for _, h, _ in g)}
    out: List[Dict] = []
    for h in once:
        m2 = merged.get(id(h), h)
        if m2 is not None:
            out.append(m2)
    return out


def _gist(text: str, most: int = 170) -> str:
    """A finding's first clause - the answer quotes it, the full one is in What to look at."""
    t = re.split(r";\s", text, maxsplit=1)[0].strip()
    if len(t) <= most:
        return t
    cut = t[:most].rsplit(" ", 1)[0]
    if cut.count("(") > cut.count(")") and cut.rfind(" (") > most // 2:       # not inside brackets: "for 9.8 s (160.1 – …"
        cut = cut[:cut.rfind(" (")]
    return cut + " …"


def standing_out(p: Part, rids: Sequence[str]) -> List[Dict]:
    """What stands out in the recordings of this document (app/departures.py: the one list - the line over the map, the strip and
    Checks read it too), as findings: every report's answer opens with it, whatever parts it has. Nothing of a document of
    Sweeps' tables alone: it is not about a recording."""
    about = p.doc_parts - {"answer", "summary", "toc", "sweep"}
    rids = [r for r in rids if not p.only or p.store.get(r).name in p.only]
    if not rids or ("sweep" in p.doc_parts and not about):
        return []
    from app.departures import across, alike, text_of
    from app.reportparts_verdicts import doc_departures
    lists = [(p.store.get(r).name, doc_departures(p, r)["items"]) for r in rids]
    items = across(lists, alike(p.store, rids)) if len(lists) > 1 else lists[0][1]
    return [{"level": "warn", "score": 1000.0 - i, "text": text_of(q, p.lang, bold=False), "short": q["what"], "signals": q["signals"], "at": p.anchors.get(q["stage"]), "key": "gap:" + q["id"], "weak": False}
            for i, q in enumerate(items)]


def answer(p: Part, highlights: List[Dict], facts: List[Dict], o: Dict, rids: Sequence[str] = ()):
    """AR 1: the report's answer, computed - one sentence from what the parts found (the problems, else the warnings,
    with the largest quoted and linked to where it was found) and *At a glance*: the key numbers the parts gave."""
    S_ = p.S
    ranked = ranked_highlights(highlights, S_)
    fails = [h for h in ranked if h["level"] == "fail"]
    warns = [h for h in ranked if h["level"] == "warn"]

    def top(h: Dict) -> str:
        go = " ([%s](#%s))" % (S_["sum_go"], h["at"]) if h.get("at") else ""
        return _gist(h["text"]).rstrip(".") + go

    iso = (lambda v: v) if p.lang == "en" else (lambda v: "\u2068%s\u2069" % v)      # a number with its unit stays whole in RTL

    mine = standing_out(p, rids)
    lead = next((h for h in highlights if h.get("lead")), None)     # AR 4: a part that has the answer itself (Sweeps' best set)
    if lead is not None and not fails:
        rest = (S_["ans_lead_rest1"].format(top=top(warns[0])) if len(warns) == 1 else
                S_["ans_lead_rest"].format(n=len(warns), top=top(warns[0]))) if warns else ""
        p.say(S_["ans_lead"].format(lead=_gist(lead["text"]).rstrip("."), rest=rest))
    elif fails:
        tail = (S_["ans_warn_tail1"] if len(warns) == 1 else S_["ans_warn_tail"].format(n=len(warns))) if warns else ""
        p.say((S_["ans_fail1"] if len(fails) == 1 else S_["ans_fail"]).format(n=len(fails), top=top(fails[0]), warn=tail))
    elif mine:
        pass
    elif warns:
        p.say((S_["ans_warn1"] if len(warns) == 1 else S_["ans_warn"]).format(n=len(warns), top=top(warns[0])))
    else:
        p.say(S_["ans_ok"])
    if mine:
        go = " ([%s](#%s))" % (S_["sum_go"], mine[0]["at"]) if mine[0]["at"] else ""
        first = mine[0]["text"].rstrip(".")
        rest = [h["short"] for h in mine[1:4]]
        p.say((S_["ans_found_too"] if lead is not None or fails else S_["ans_found"]).format(top=first + go) +
              (" " + S_["ans_found_rest"].format(list="; ".join(rest) + (" …" if len(mine) > 4 else "")) if rest else ""))
    seen: Dict[str, Dict] = {}
    for f in facts:
        seen.setdefault(f["key"], f)
    if seen:
        p.say("%s %s" % (S_["ans_glance"], " · ".join("%s **%s**" % (f["label"], iso(f["value"]))
                                                    for f in sorted(seen.values(), key=lambda f: f["order"]))))


def summary(p: Part, highlights: List[Dict], o: Dict, rids: Sequence[str] = ()):
    S_ = p.S
    if not p.doc_parts & {"gaps", "moments"}:             # (those parts say them themselves)
        mine = standing_out(p, rids)
        named = {s for h in mine for s in h["signals"]} | {rp.bare(s) for h in mine for s in h["signals"]}
        # a stage's own sentence about the same signal: said already
        highlights = [h for h in highlights if h.get("stage") is None or not any(re.search(r"(?<![\w.])%s(?![\w.])" % re.escape(n), h["text"]) for n in named)] + mine
    if not highlights:
        p.say("*%s*" % S_["sum_none"])
        return
    ranked = ranked_highlights(highlights, S_)
    hs = ranked[:o.get("top", 7)]
    mark = {"fail": "✖ ", "warn": "⚠ "}                # a note has the list's own dot

    def line(h):        # RP3: each with a link to the section that found it (the page opens it there)
        go = " · [%s](#%s)" % (S_["sum_go"], h["at"]) if h.get("at") else ""
        return "- %s%s%s" % (mark.get(h["level"], ""), h["text"], go)
    p.say(S_["sum_intro"])
    p.say("\n".join(line(h) for h in hs))
    more = [h for h in ranked[len(hs):] if h["level"] in ("fail", "warn")]
    if more and p.final and not p.foldable:   # PDF / Word / slides cannot unfold: every one listed (3.3)
        p.say("\n".join(line(h) for h in more))
    elif more:          # unfolds in place in the page
        p.say("> [!MORE] %s\n%s" % (S_["sum_more"].format(n=len(more)), "\n".join("> " + line(h) for h in more)))


# ------------------------------------------------------------------------------------------------ requirements

def _verdicts(store, rids: Sequence[str], lang: Optional[str] = None) -> Tuple[Optional[str], List[Tuple[str, List[dict]]], List[str]]:
    """Each run's checks file (`<name>.checks.json` beside it, else `checks.json` in its folder - what Checks and
    `signalviewer-cli check` read) run on the open file: (the first checks file, [(run id, results)], errors)."""
    from app.checks import ChecksError, checks_file_for, in_language, load_checks, run_checks
    first: Optional[str] = None
    out: List[Tuple[str, List[dict]]] = []
    errors: List[str] = []
    for rid in rids:
        lr = store.get(rid)
        path = lr.run.beside or lr.run.file_path
        cf = checks_file_for(path) if path else None
        if not cf:
            continue
        try:
            checks = in_language(load_checks(cf), lang)          # FI 13: the requirement's name in the report's language
        except ChecksError as e:
            errors.append(str(e))
            continue
        res = run_checks(path, checks, store, rid)["results"]
        if any(r["status"] in ("pass", "fail") for r in res):     # a folder's checks file made for other recordings
            for page in on_the_line.answers(res, checks, lang):    # LEAP C: what was not met as it is drawn on its signal (the page's own pictures)
                for k in page["checks"] if not page["met"] else []:
                    res[k]["_picture"] = page
            first = first or cf
            out.append((rid, res))
    return first, out, errors


def _on_the_line(p: Part, rid: str, page: Dict[str, Any], of: List[Tuple[str, dict]], several: bool) -> None:
    """LEAP C: what was not met, drawn on its signal as the app draws it: the picture and its headline are app/on_the_line.py's."""
    lines = [sig_line("%s/%s" % (rid, page["signal"]), _label(p.store, "%s/%s" % (rid, page["signal"]), [rid]), 0, scale=page["scale"], offset=page["offset"], width=1.8)]
    if page["unit"]:                                        # judged, and drawn, in another unit than the one in its name
        lines[0]["label"] = "%s [%s]" % (without_unit(lines[0]["label"]), page["unit"])
    ylabel = lines[0]["label"] if page["unit"] else ""
    if page["ref"] and page["ref"] != page["signal"]:       # the command it is judged against, quiet beside it
        lines.insert(0, sig_line("%s/%s" % (rid, page["ref"]), _label(p.store, "%s/%s" % (rid, page["ref"]), [rid]), 0, color=_GREY, width=1.2))
    head = page["head"]
    p.plot("%s · %s" % (_name(p.store, rid), head) if several else head, lines, rng=page["view"], ylabel=ylabel, caption="; ".join(str(r["name"]) for _, r in of))
    plot = p.items[-1]["plots"][0]
    plot["answer"] = {"marks": page["marks"], "signal": len(lines) - 1, "ref": 0 if len(lines) > 1 else None}
    plot["lang"] = p.lang
    plot["picture"] = [rid, *page["keys"]]                   # which one it is: a report shows it once (_once)


def _once(text: str, items: Sequence[dict], lang: str) -> str:
    """A picture of a requirement that stands twice in a document (its first page and the requirements' part) is drawn where it comes first;
    the other place says so."""
    seen: Dict[tuple, bool] = {}
    of = {k: q for k, it in enumerate(items) for q in it.get("plots") or [] if q.get("picture")}

    def one(m: "re.Match[str]") -> str:
        q = of.get(int(m[1]))
        if q is None:
            return m[0]
        key = tuple(q["picture"])
        first, seen[key] = key not in seen, True
        return m[0] if first else S["he" if lang == "he" else "en"]["ol_above"].format(head=q["title"])
    return re.sub("\u27e6(\\d+)\u27e7", one, text) if len(of) > 1 else text


REQ_RUN_COLUMNS = 4               # above it the table turns: a row per run (B1)
REQ_UNITS = {"overshoot": "%", "settle": "s", "rise": "s"}     # the measured value's unit when the file names none


def requirements(p: Part, rids: List[str], arg: str, o: Dict):
    """CC15: the verification - every run against its checks file: a verdict line, the requirements table, and a plot
    of each failure where it failed. The table: one run - a row per requirement; up to REQ_RUN_COLUMNS runs - a column
    per run; more (a class's 30 submissions, B1 of the lecturer's review) - a row per run, a column per requirement
    with the measured value and its mark, and how many it meets. `| failures`: only the runs (one run: the
    requirements) that fail."""
    st, S_ = p.store, p.S
    cf, runs, errors = _verdicts(st, rids, p.lang)
    flt = arg.strip().lower()
    if flt:
        runs = [(rid, [r for r in res if flt in str(r.get("name", "")).lower()]) for rid, res in runs]
    all_runs = len(runs)
    for e in errors:
        p.say("*⚠ %s*" % e)
    if not runs or not any(res for _, res in runs):
        p.say("*%s*" % S_["none_req"])
        return
    status = {"pass": S_["pass"], "fail": S_["fail"], "skipped": S_["req_skipped"], "error": S_["req_error"], "waived": S_["req_skipped"]}
    n_pass = sum(1 for _, res in runs for r in res if r["status"] == "pass")
    n_fail = sum(1 for _, res in runs for r in res if r["status"] == "fail")
    bad_runs = [rid for rid, res in runs if any(r["status"] == "fail" for r in res)]
    # A1: one run - its requirements met; several - the runs that met every one (never a criterion x run count unlabelled)
    p.fact("req", "%d / %d" % (n_pass, n_pass + n_fail) if len(runs) == 1 else
           S_["req_runs_met"].format(k=len(runs) - len(bad_runs), n=len(runs)), 5)
    # TM (sign-off): `| plots` - only the failures' plots, under the Results table that already holds every verdict
    say = (lambda *_: None) if o.get("plots") else p.say
    say(S_["req_intro"].format(n=len({r["name"] for _, res in runs for r in res}), runs=_count(S_, "n_runs", len(runs)), file=os.path.basename(cf or ""),
                                 ok=n_pass, bad=n_fail))
    if len(runs) == 1:
        say(S_["req_verdict_pass"] if not bad_runs else
              S_["req_verdict_fail1"] if n_fail == 1 and "req_verdict_fail1" in S_ else S_["req_verdict_fail"].format(n=_count(S_, "n_reqs", n_fail)))
    else:
        say(S_["req_runs"].format(ok=len(runs) - len(bad_runs), n=len(runs))
              + (" " + S_["req_runs_bad"].format(list=", ".join(_name(st, r) for r in bad_runs)) if bad_runs else ""))

    def measured(r: dict) -> str:
        if r.get("value") is not None:
            return "%s (%s %s)" % (fmt(r["value"]), S_["req_limit"], fmt(r.get("limit")))
        if r["status"] == "fail" and r.get("violations"):
            if r["violations"] == 1 and "req_outside1" in S_:
                return S_["req_outside1"].format(t=secs(r.get("first")))
            return S_["req_outside"].format(n=r["violations"], t=secs(r.get("first")))
        return "—"

    shown = runs
    if o.get("failures"):
        shown = [(rid, [r for r in res if r["status"] == "fail"] if all_runs == 1 else res) for rid, res in runs if rid in bad_runs]
        if not shown:
            say("*%s*" % S_["req_no_fail"])
    if not shown:
        pass                                             # said above: nothing fails
    elif all_runs == 1:
        rid, res = shown[0]
        say(table(S_["req_head"], [[r["name"], status.get(r["status"], r["status"]), measured(r), secs(r.get("first")) if r["status"] == "fail" else "—"]
                                     for r in res]))
    elif all_runs <= REQ_RUN_COLUMNS:
        names = list(dict.fromkeys(r["name"] for _, res in shown for r in res))
        by = {(rid, r["name"]): r for rid, res in shown for r in res}
        rows = []
        for n in names:
            cells = [status.get(by[(rid, n)]["status"], "") if (rid, n) in by else "—" for rid, _ in shown]
            rows.append([n] + cells)
        say(table([S_["req_req"]] + [_name(st, rid) for rid, _ in shown], rows))
    else:
        names = list(dict.fromkeys(r["name"] for _, res in runs for r in res))
        mark = {"pass": "✔", "fail": "✖"}

        def cell(r: Optional[dict]) -> str:
            if r is None:
                return "—"
            if r["status"] in mark:
                u = r.get("unit") or REQ_UNITS.get(str(r.get("kind")), "")
                v = ("%s %s" % (fmt(r["value"]), u)).strip() if r.get("value") is not None else \
                    (S_["req_times"].format(n=r["violations"]) if r["status"] == "fail" and r.get("violations") else "")
                return ("%s %s" % (v, mark[r["status"]])).strip()
            return status.get(r["status"], r["status"])
        rows = []
        for rid, res in shown:
            by_n = {r["name"]: r for r in res}
            judged = [r for r in res if r["status"] in ("pass", "fail")]
            rows.append([_name(st, rid)] + [cell(by_n.get(n)) for n in names]
                        + ["%d / %d" % (sum(1 for r in judged if r["status"] == "pass"), len(judged))])
        say(table([S_["file"]] + names + [S_["req_met"]], rows))
    fails = [(rid, r) for rid, res in runs for r in res if r["status"] == "fail"]
    for rid, r in fails:
        who = r["name"] if len(runs) == 1 else "%s: %s" % (_name(st, rid), r["name"])
        p.hl("fail", 20, S_["req_hl"].format(r=who, m=_req_msg(S_, r).split(": ", 1)[-1]))
    if o.get("table"):
        return
    drawn: List[int] = []
    for rid, r in fails[:o.get("top", 4)]:
        sig, page = r.get("signal"), r.get("_picture")
        if page:
            if id(page) not in drawn:                    # (two requirements may be one picture)
                drawn.append(id(page))
                _on_the_line(p, rid, page, [x for x in fails if x[0] == rid and x[1].get("_picture") is page], len(runs) > 1)
            continue
        if not sig:
            continue
        sid = "%s/%s" % (rid, sig)
        try:
            t, _y = _sig(st, sid)
        except KeyError:
            continue
        rng = None
        at = r.get("first")
        if at is not None and len(t):
            w = max((float(t[-1]) - float(t[0])) * 0.15, 1e-9)
            rng = [max(float(t[0]), at - w), min(float(t[-1]), at + w)]
        lines = [sig_line(sid, _label(st, sid, [x for x, _ in runs]), 0)]
        u = _req_unit(r)
        for lim, k in (("lo", 2), ("hi", 2)):
            if r.get(lim) is not None:                   # named as the limit it is, in its unit (not the file's field)
                name = ("%s %s %s" % (S_["req_lim_line"], fmt(r[lim]), u)).strip()
                lines.append(sig_line(p.series(name, [t[0], t[-1]], [r[lim], r[lim]]), name, k, style="dash", width=1))
        p.plot(S_["req_plot"].format(r=r["name"] if len(runs) == 1 else "%s · %s" % (_name(st, rid), r["name"])), lines, rng=rng,
               caption=_req_msg(S_, r))


def chain(p: Part, rids: List[str], arg: str, o: Dict):
    from app.reportparts_chain import chain as _chain
    _chain(p, rids, arg, o)


def health(p: Part, rids: List[str], arg: str, o: Dict):
    from app.reportparts_health import health as _health
    _health(p, rids, arg, o)


def runs(p: Part, rids: List[str], arg: str, o: Dict):
    from app.reportparts_runs import runs as _runs_part
    _runs_part(p, rids, arg, o)


_GREY = "#9AA5B1"                                       # each stretch: one quiet line; their mean stands out


def stretches(p: Part, rids: List[str], arg: str, o: Dict):
    """REV-S1: `[[stretches CONDITION; SIGNAL, SIGNAL]]` - every stretch where a condition held, lined up at its start as
    the app's occurrences view draws them: one line per stretch on all its samples (0 = its start), their mean and the
    band of one standard deviation around it; the count, the total time and the longest. Without signals named: the
    condition's own."""
    from svcore.conditions import names_in
    from svcore.naming import SignalNameError, resolve_signal_name
    st, S_ = p.store, p.S
    cond, _, rest = arg.partition(";")
    cond = cond.strip()
    if not cond:
        p.say("*%s*" % S_["str_usage"])
        return
    wanted = [x.strip() for x in rest.split(",") if x.strip()] or names_in(cond)
    top = o.get("top", 20)
    for rid in rids:
        fname = _name(st, rid)
        try:
            res = st.evaluate_condition(cond, run_ids=[rid]).get(rid) or {}
        except Exception as e:                           # a condition the formula rules refuse: said in place
            p.say("*%s*" % S_["str_bad"].format(c=cond, e=str(e)))
            return
        if res.get("missing"):
            p.say("*%s*" % S_["str_missing"].format(f=fname, list=", ".join(res["missing"])))
            continue
        iv = [(float(a), float(b)) for a, b in res.get("intervals") or []]
        if not iv:
            p.say("*%s*" % S_["str_none"].format(f=fname, c=cond))
            continue
        lon = max(iv, key=lambda x: x[1] - x[0])
        p.say(S_["str_intro"].format(f=fname, c=cond, n=_count(S_, "n_str", int(res.get("count") or len(iv))),
                                     total=secs(res.get("total")), l=secs(lon[1] - lon[0]), t=secs(lon[0])))
        if len(rids) == 1 or len(iv) > 1:
            p.hl("info", 0.5, S_["str_hl"].format(f=fname, c=cond, n=len(iv), l=secs(lon[1] - lon[0]), t=secs(lon[0])))
        names: List[str] = []
        for w in wanted:
            try:
                names.append(resolve_signal_name(st.get(rid).run.signals, w, fname))
            except SignalNameError as e:
                p.say("*%s*" % str(e))
        means: List[List[str]] = []
        for k, (a, b) in enumerate(iv[:top]):
            row = [str(k + 1), secs(a), secs(b - a)]
            for n in names[:3]:
                t, y = _sig(st, f"{rid}/{n}")
                i0, i1 = np.searchsorted(t, a, "left"), np.searchsorted(t, b, "right")
                seg = y[i0:i1][np.isfinite(y[i0:i1])]
                row.append(fmt(float(seg.mean())) if len(seg) else "—")
            means.append(row)
        p.say(table(["#", S_["str_start"], S_["str_len"]] + [S_["str_mean"].format(s=rp.bare(n)) for n in names[:3]], means))
        if len(iv) > top:
            p.say("*%s*" % S_["str_more"].format(n=len(iv) - top))
        if o.get("table"):
            continue
        for n in names:
            t, y = _sig(st, f"{rid}/{n}")
            lines = []
            for k, (a, b) in enumerate(iv[:top]):
                i0, i1 = np.searchsorted(t, a, "left"), np.searchsorted(t, b, "right")
                if i1 - i0 < 1:
                    continue                             # every sample of the stretch, its start at 0
                lines.append(sig_line(p.series("#%d" % (k + 1), t[i0:i1] - a, y[i0:i1]), "#%d" % (k + 1), k, width=1, color=_GREY))
            grid = np.linspace(0.0, lon[1] - lon[0], 400)
            stack = np.vstack([np.where((grid <= b - a), np.interp(grid + a, t, y, left=np.nan, right=np.nan), np.nan) for a, b in iv])
            with np.errstate(all="ignore"):
                mu, sd = np.nanmean(stack, axis=0), np.nanstd(stack, axis=0)
            lines += [sig_line(p.series(S_["str_mean_line"], grid, mu), S_["str_mean_line"], 0, width=2.5),
                      sig_line(p.series(S_["str_band"], grid, mu + sd), S_["str_band"], 0, width=1, style="dash"),
                      sig_line(p.series(S_["str_band"] + " ", grid, mu - sd), S_["str_band"], 0, width=1, style="dash")]
            p.plot(S_["str_plot"].format(s=_label(st, f"{rid}/{n}", rids), c=cond), lines,
                   caption=S_["str_cap"].format(n=len(iv), l=secs(lon[1] - lon[0])))


RUN = {"requirements": requirements, "overview": overview, "moments": moments, "messages": messages, "tracking": tracking, "navigation": navigation, "states": states, "trajectory": trajectory, "differences": differences,
       "chain": chain, "health": health, "runs": runs, "stretches": stretches,
       "verdicts": _rv.verdicts, "coverage": _rv.coverage, "quality": _rv.quality, "method": _rv.method,
       "profile": _rv.profile, "regression": _rv.regression, "fidelity": _fidelity,
       "campaign": _campaign.campaign, "comparison": _campaign.comparison, "parted": _investigate.parted, "changed": _investigate.changed,
       "gaps": _gaps.gaps_part}


# What two parts of ONE document both need is found once: a pair's tracking is read by Special moments and by Commanded
# vs actual (on a million samples: a second each time). Kept for the length of one expand_all only - nothing outlives
# the document, so a file read again or a time axis changed can never meet an old answer.
_SHARED: Dict[int, Dict[Any, Dict]] = {}
_SHARED_BYTES = 256 << 20                                # the error series kept for the second reader, at most


def _tracking(p: Part, q: Dict, tol: Optional[float]) -> Dict:
    st = p.store
    memo = _SHARED.get(id(p.extra))
    key = (q["setpoint"], q["measured"], tol)
    if memo is not None and key in memo:
        return dict(memo[key])
    from app.loops import tracked
    r = tracked(st, q["setpoint"], q["measured"], tol)
    if memo is not None and "e" in r:
        size = sum(int(getattr(a, "nbytes", 0)) for a in r["e"])
        used = sum(int(getattr(a, "nbytes", 0)) for v in memo.values() for a in v.get("e", ()))
        if used + size <= _SHARED_BYTES:                 # past the budget the second reader computes it again
            memo[key] = dict(r)
    return r


def expand_all(store, text: str, items: List[dict], lang: str, final: bool = False,
               foldable: bool = False) -> Tuple[str, Dict[str, Tuple[np.ndarray, np.ndarray]]]:
    """Every part item of the document -> its Markdown in place of its marker (the summary last, from the others'
    highlights). Returns the new text and the inline series the parts' plots draw."""
    extra: Dict[str, Tuple[np.ndarray, np.ndarray]] = {}
    _SHARED[id(extra)] = {}
    clocked = any(is_clock(float(store.get(r).run.start_time) + float(store.get(r).run.time_offset or 0.0))
                  for it in items if it.get("kind") == "part" for r in _runs(store, it.get("runs")))
    n0 = len(items)
    try:
        out, extra = _expand_all(store, text, items, lang, final, extra, foldable)
        out = _once(out, items, lang)
        if lang == "he":
            files = [os.path.basename(str(store.get(r).run.file_path or "")) or store.get(r).name for r in store.runs] if hasattr(store, "runs") else []
            files += [store.get(r).name for r in store.runs] if hasattr(store, "runs") else []
            out = hold_names(out, files)
            for it in items[n0:]:
                for q in it.get("plots") or []:
                    q["title"], q["caption"] = hold_names(str(q.get("title") or ""), files), hold_names(str(q.get("caption") or ""), files)
        if clocked:                                      # a clock's time is read as one, wherever a part wrote it
            out = say_clocks(out)
            for it in items[n0:]:
                for q in it.get("plots") or []:
                    q["title"], q["caption"] = say_clocks(str(q.get("title") or "")), say_clocks(str(q.get("caption") or ""))
        return out, extra
    finally:
        _SHARED.pop(id(extra), None)


QUIET_UNDER = ("verdicts", "coverage", "comparison", "campaign")     # under [[bottomline]] an empty one writes nothing


def _expand_all(store, text: str, items: List[dict], lang: str, final: bool, extra: Dict[str, Tuple[np.ndarray, np.ndarray]],
                foldable: bool = False) -> Tuple[str, Dict[str, Tuple[np.ndarray, np.ndarray]]]:
    highlights: List[Dict] = []
    facts: List[Dict] = []                               # AR 1: the key numbers for [[answer]]
    later: List[int] = []
    out = text
    quiet_gap = False
    # RP4: where each stage's own [[chain STAGE]] sits - [[chain strip]] links there
    stage_at = {(_of(it), str(it.get("arg") or "").strip().lower()): _section_of(text, "\u27e6%d\u27e7" % k) for k, it in enumerate(items)
                if it.get("kind") == "part" and it.get("part") == "chain"}       # RG8: per flight (`| of NAME`)
    doc_parts = sorted({str(it.get("part")) for it in items if it.get("kind") == "part"})   # a list: items stay JSON
    memo = _SHARED.get(id(extra))
    if memo is not None:                                 # TM4: the document's profile judges every part, wherever it is written
        memo["profile"] = {"want": next((str(it.get("arg") or "").strip() for it in items
                                         if it.get("kind") == "part" and it.get("part") == "profile"), "")}   # a dict, as the memo's others
        memo["against"] = {"file": next((str(it.get("arg") or "").strip() for it in items
                                         if it.get("kind") == "part" and it.get("part") == "regression"), "")}      # TM5
    for k, it in enumerate(list(items)):
        if it.get("kind") != "part":
            continue
        it["_parts"] = doc_parts
        it["_level"] = _level_of(out, "\u27e6%d\u27e7" % k)    # AR 4: a part's own headings go one level under it
        if it.get("part") == "chain":
            it["_anchors"] = {a: h for (f, a), h in stage_at.items() if a and h and f == _of(it)}
        if it.get("part") in ("summary", "answer"):
            it["_only"] = sorted({n for q in items if q.get("kind") == "part" and q.get("part") == "chain" for n in _of(q).split("|") if n})
            it["_anchors"] = {a: h for (f, a), h in reversed(list(stage_at.items())) if a and h}
        if it.get("part") in ("summary", "toc", "answer", "bottomline"):
            later.append(k)
            continue
        n0 = len(highlights)
        md = _one(store, k, it, items, extra, lang, highlights, final, facts, foldable)
        at = _section_of(out, "\u27e6%d\u27e7" % k)          # RP3: where it was found - What to look at links there
        for h in highlights[n0:]:
            h.setdefault("at", at)
        quiet_gap = quiet_gap or (not md.strip() and (any(str(x).strip().lower() == "quiet" for x in it.get("opts") or [])
                                                      or (it.get("part") in QUIET_UNDER and "bottomline" in doc_parts)))
        out = out.replace("\u27e6%d\u27e7" % k, md)
    if quiet_gap:
        out = drop_empty_headings(out)
    for it in items:                                    # 1.50: what the page's own items found ([[health]])
        if it.get("kind") != "part":
            for h in it.get("highlights") or []:
                if isinstance(h, dict) and h.get("level") in ("fail", "warn", "info") and isinstance(h.get("text"), str):
                    highlights.append({"level": h["level"], "score": float(h.get("score") or 1.0), "text": h["text"][:400]})
    for k in later:
        if items[k].get("part") == "toc":
            continue
        out = out.replace("\u27e6%d\u27e7" % k, _one(store, k, items[k], items, extra, lang, highlights, final, facts, foldable))
    for k in later:                                      # the table of contents last: the parts' headings are in
        if items[k].get("part") == "toc":
            out = out.replace("\u27e6%d\u27e7" % k, toc_markdown(out, S.get(lang, S["en"])))
            items[k] = {"kind": "done"}
    return out, extra


def _of(it: dict) -> str:
    """RG8: the recordings a part's `| of NAME` names (the key of its flight's sections)"""
    return "|".join(sorted(m.group(1).strip().strip('"') for o in it.get("opts") or [] if (m := re.fullmatch(r"\s*of\s*[= ]\s*(.+?)\s*", str(o), re.I))))


def _level_of(text: str, marker: str) -> int:
    """The level of the heading a part's marker sits under (1: under the title or none)."""
    i = text.find(marker)
    heads = list(re.finditer(r"(?m)^(#{2,6}) +\S", text[:max(i, 0)])) if i >= 0 else []
    return len(heads[-1].group(1)) if heads else 1


def _section_of(text: str, marker: str) -> Optional[str]:
    """The anchor of the ## / ### heading a part's marker sits under (None before the first)."""
    from app.reportdoc import MARK
    i = text.find(marker)
    heads = [m for m in re.finditer(r"(?m)^#{2,3} +(.+?)\s*$", text[:max(i, 0)])] if i >= 0 else []
    return heading_id(MARK.sub("", heads[-1].group(1))) if heads else None


def drop_empty_headings(text: str) -> str:
    """A `| quiet` part that had nothing to say leaves its heading over nothing: the headings with no text before the
    next heading of the same or a higher level (or the end) go, again until none is left (Scenario over Moments)."""
    lines = text.split("\n")
    while True:
        heads = [(i, len(m.group(1))) for i, ln in enumerate(lines) if (m := re.match(r"(#{2,4}) \S", ln))]
        drop = None
        for n, (i, lv) in enumerate(heads):
            end = heads[n + 1][0] if n + 1 < len(heads) else len(lines)
            nxt = heads[n + 1][1] if n + 1 < len(heads) else 0
            if not "".join(lines[i + 1:end]).strip() and nxt <= lv:
                drop = (i, end)
                break
        if drop is None:
            return "\n".join(lines)
        del lines[drop[0]:drop[1]]


def heading_id(text: str) -> str:
    """The anchor of a heading in the page (app/reportdoc.py gives each h2 / h3 this id; [[toc]] links to it)."""
    return "h-" + (re.sub(r"[^\w\u0590-\u05FF]+", "-", text.strip().lower()).strip("-") or "x")


def toc_markdown(text: str, S_: Dict[str, Any]) -> str:
    """[[toc]]: the document's headings (## and ###, after the title) as a list of links - the page's links jump."""
    from app.reportdoc import parse, MARK
    lines = []
    for b in parse(text):
        if b["t"] == "heading" and b["level"] in (2, 3):
            t = MARK.sub("", b["text"]).strip()
            if t:
                lines.append("%s- [%s](#%s)" % ("  " * (b["level"] - 2), t.replace("[", "(").replace("]", ")"), heading_id(t)))
    if not lines:
        return "\n\n*%s*\n\n" % S_["toc_none"]
    return "\n\n**%s**\n\n%s\n\n" % (S_["toc"], "\n".join(lines))


def _count(S_: Dict, key: str, n: int) -> str:
    """"1 run" / "3 runs": the report's own singular and plural (S_[key] = [one, many with {n}])."""
    one, many = S_[key]
    return one if n == 1 else many.format(n=n)


def _req_say(S_: Dict, msg: str) -> str:
    """A requirement's sentence ("Pos: overshoot 4.9 % of the step 0 → 1 (at most 10 %)") in the report's language when
    it has the words (S_["req_say"]: the English pattern, the sentence with its groups) - lecturer review 3.6; an
    unknown sentence stays as written."""
    say = S_.get("req_say")
    if not say:
        return msg
    head, _, body = msg.rpartition(": ")
    words = S_.get("req_say_words") or {}
    for pat, out in say:
        m = re.fullmatch(pat, body)
        if m:
            g = [x or "" for x in m.groups()]
            g = [words.get(x, x) if x in ("at most", "more than") else x for x in g]   # "(at most 3 s)"
            if "overshoot" in pat:                       # its optional " at t s"
                g[3] = words[" at "].format(g[3]) if g[3] else ""
                g[3] = " " + g[3] if g[3] else ""
            return (head + ": " if head else "") + out.format(*g)
    return msg


def _req_msg(S_: Dict, r: dict) -> str:
    """A failed requirement's sentence in the report's language: the checks write it in English (the CLI, the logs);
    a limit that was left is said again from its numbers where the language has the words."""
    msg = str(r.get("message") or "")
    msg = _req_say(S_, msg)
    w = S_.get("req_msg")
    if not w or r.get("status") != "fail" or not re.search(r"\d+ (time\(s\)|times?) outside", msg) or r.get("worst") is None or r.get("first") is None:
        return msg
    from app.checks import _sec
    n = r.get("violations", 0)
    worst = ("%.4g %s" % (abs(r["worst"]), _unit_words(S_, _req_unit(r)))).strip()      # how far outside, in the signal's unit
    out = msg.split(": ", 1)[0] + ": " + w.format(n=n, times=S_["req_time"][n != 1] if "req_time" in S_ else "", first=_sec(r["first"]), w=worst,
                                                  side=S_["req_hi" if r["worst"] > 0 else "req_lo"], t=_sec(r.get("worstT", r["first"])))
    m = re.search(r" \(([^()]*(?:names no unit|converted from)[^()]*)\)$", msg)     # the check's note on the units stays
    return out + (S_["req_note"].format(note=m.group(1)) if m and "req_note" in S_ else "")


def _req_unit(r: dict) -> str:
    """A requirement's unit: the one its file names, else the one in the signal's name ("Roll [deg]")."""
    sig = str(r.get("signal") or "")
    return str(r.get("unit") or (sig[sig.rindex("[") + 1:-1] if sig.endswith("]") and "[" in sig else "")).replace("m/s/s", "m/s²")


def _unit_words(S_: Dict, u: str) -> str:
    """A unit as the report's language writes it (Hebrew: מעלות, מ/ש²); one the language has no word for stays."""
    return (S_.get("unit_words") or {}).get(u, u)

def _one(store, k: int, it: dict, items: List[dict], extra, lang: str, highlights: List[Dict], final: bool = False,
         facts: Optional[List[Dict]] = None, foldable: bool = True) -> str:
    part = str(it.get("part") or "")
    p = Part(store, items, extra, lang, final)
    p.foldable = foldable            # an HTML page unfolds "and N more" in place; a PDF / Word / slides cannot
    p.base = str(it.get("mapBase") or "")
    maps = it.get("appMaps")
    p.app_maps = maps if isinstance(maps, dict) else {}
    p.only = set(it.get("_only") or [])                  # [[answer]] of a report about some of the open recordings
    p.anchors = it.get("_anchors") or {}                 # [[chain strip]]: the stages' sections
    p.doc_parts = set(it.get("_parts") or [])
    p.level = int(it.get("_level") or 1)
    try:
        o = options(part, it.get("opts") or [])
        rids = _runs(store, it.get("runs"))
        everyone = rids
        if o.get("of"):                                  # RG8: `| of NAME` - one flight (recording) of the open ones
            from app.autoreport import part_name
            called = lambda r: next((n for n in (store.get(r).name, part_name(store.get(r).name)) if n in o["of"]), None)          # noqa: E731
            rids = [r for r in rids if called(r)] or [r for r in _runs(store, None) if called(r)]
            if not rids:
                raise PartError(p.S["no_of"].format(name=", ".join(o["of"])))
            rids.sort(key=lambda r: o["of"].index(called(r)))       # in the order written: the baseline first
        p.among = len(everyone) > len(rids)                 # it is about some of the recordings the document is about
        if part == "summary":
            summary(p, highlights, o, rids)
        elif part == "answer":
            answer(p, highlights, facts if facts is not None else [], o, rids)
        elif part == "bottomline":                       # TM3: the opening, from the verdicts and the others' events
            from app.reportparts_verdicts import bottomline
            bottomline(p, rids, highlights, facts if facts is not None else [], o)
        elif part == "messages":
            messages(p, rids, str(it.get("arg") or ""), o, it.get("streams"))
        elif part == "sweep":                            # COH-5: the Sweeps area's answer, sent by the page
            from app.reportparts_sweep import sweep
            sweep(p, it.get("sweep"), o, str(it.get("arg") or ""))
        else:
            RUN[part](p, rids, str(it.get("arg") or ""), o)
    except PartError as e:
        msg = str(e)
        if isinstance(e, WordsError):                    # the part's own explanation, in the report's language
            msg = p.S.get(e.words, msg)
        elif isinstance(e, NumberError):                 # a number option with no number: say so
            msg = p.S["bad_num"].format(part=part, o=msg, key=e.key)
        elif " " not in msg.strip():                     # an option word
            msg = p.S["bad_opt"].format(part=part, o=msg, known=KNOWN.get(part, ""))
        items[k] = {"kind": "error", "error": msg}
        return "\u27e6%d\u27e7" % k
    except KeyError as e:                                 # a file closed meanwhile
        items[k] = {"kind": "error", "error": p.S["part_failed"].format(part=part, e=e) if part == "sweep" else "%s: %s" % (part, e)}
        return "\u27e6%d\u27e7" % k
    for h in p.highlights:
        h.setdefault("rids", list(rids))
        h.setdefault("part", part)                       # TM3: the opening lists a requirement as ✖ once, not again as ⚠
    highlights += p.highlights
    if facts is not None:
        facts += [{**f, "rids": list(rids)} for f in p.facts]          # whose number it is
    items[k] = {"kind": "done"}
    return "\n\n" + "\n\n".join(p.md) + "\n\n"


class WithExtra:
    """The Store, plus the parts' inline series ("auto/<n>/<label>") for plot_data - nothing added to the Store."""

    def __init__(self, store, extra: Dict[str, Tuple[np.ndarray, np.ndarray]]):
        self._s, self._x = store, extra

    def signal(self, sid: str):
        if sid in self._x:
            return self._x[sid]
        return self._s.signal(sid)

    def labels(self, sid: str):
        return None if sid in self._x else self._s.labels(sid)

    def __getattr__(self, name):
        return getattr(self._s, name)


# ------------------------------------------------------------------------------------------------ the library

def _site_file(path: Optional[str]) -> Optional[str]:
    from svcore.site import find_site_file
    return find_site_file(path)


def _chain_files(store, rids: Sequence[str]) -> List[str]:
    """N16: the files with two stages of the guidance-navigation-control chain or more (the library's End to end)"""
    from app.reportparts_chain import chain_files
    try:
        return chain_files(store, rids)
    except Exception:                                   # the library never fails for it
        return []


def _checks_files(store, rids: Sequence[str]) -> int:
    """How many of the runs have a checks file that judges them (the library offers [[requirements]] then). A
    `checks.json` kept in a folder for other recordings (none of its signals here) does not count: the report
    would have a Requirements heading over "No checks file"."""
    from app.checks import checks_file_for
    if not any((store.get(rid).run.beside or store.get(rid).run.file_path) and checks_file_for(store.get(rid).run.beside or store.get(rid).run.file_path) for rid in rids):
        return 0
    try:
        _first, judged, errors = _verdicts(store, rids)
    except Exception:                                   # the library never fails for it
        return 0
    return len(judged) + (1 if errors else 0)


def _tolerances_file(store, rids):
    from app.reportparts_fidelity import tolerances_file
    return tolerances_file(store, rids)


def _guess_profile(store, rids: Sequence[str]) -> Optional[str]:
    """TM4: the vehicle kind the names suggest (the library's Profile category names it)."""
    from svcore.profiles import guess
    return guess([n for r in rids for n in store.get(r).run.signals]) if rids else None


def _file_facts(store, rid: str) -> Dict:
    """RG5: a recording as the ready report's title says it - its name, its span and, joined, its files"""
    lr = store.get(rid)
    out: Dict[str, Any] = {"id": rid, "name": lr.name}
    t0, t1 = float(lr.run.start_time or 0.0), float(lr.run.end_time or 0.0)
    if t1 > t0:
        out["span"] = [t0, t1]
    g = store.groups.get(rid)
    if g:
        out["members"] = [store.get(m).name for m in g["members"] if m in store.runs]
    return out


def scan(store, rids: Optional[Sequence[str]] = None, defs: Optional[Sequence[Dict]] = None) -> Dict:
    """What the parts would find - for the Report screen's library: the files, the pairs, the objects with the
    guessed reference, the state signals, the tracks."""
    from app.report_kinds import kinds
    from app.sites import has_site
    rids = _runs(store, rids)
    groups = kinds(store, rids)
    ids = [f"{rid}/{n}" for rid in rids for n in store.get(rid).run.signals]
    pairs = rp.setpoint_pairs(ids)
    objs = detect_objects(store, rids) if rids else []
    ref = (reference_among(store, rids[0], objs)["obj"] if len(rids) == 1 else None) or flown_object(objs)
    return {"files": [_file_facts(store, r) for r in rids],
            "pairs": [{"setpoint": q["setpoint"].split("/", 1)[1], "measured": q["measured"].split("/", 1)[1],
                       "file": store.get(q["measured"].split("/")[0]).name} for q in pairs],
            "objects": [{"name": c["name"], "cls": c["cls"], "pos": c["pos"], "file": store.get(c["runId"]).name} for c in objs],
            "reference": ref["name"] if ref else None,
            "base": store.get(guess_base(store, rids)).name if rids else None,
            "alike": len(groups) < 2,       # runs of one thing, or files that are only open together
            "states": [{"name": s.split("/", 1)[1], "file": store.get(s.split("/")[0]).name} for s in state_signals(store, rids)],
            "kinds": [[store.get(r).name for r in g] for g in groups],         # recordings of one kind, to be compared; several: each by itself
            **({"each": {store.get(r).name: {"checks": _checks_files(store, [r]), "site": bool(has_site(store, r)), "profile": _guess_profile(store, [r])} for r in rids}} if len(groups) > 1 else {}),
            "tracks": len(objs),                          # each has a place on the Earth (addable), local metres too
            "checks": _checks_files(store, rids),
            "profile": _guess_profile(store, rids),
            "tolerances": bool(len(rids) == 2 and _tolerances_file(store, rids)),
            "chain": [store.get(r).name for r in _chain_files(store, rids)],
            "site": any(has_site(store, r) for r in rids),
            "streams": [{"name": s_["name"], "file": store.get(s_["rid"]).name, "count": s_["r"]["count"]} for s_ in find_streams(store, rids, defs) if not s_.get("error")]}
