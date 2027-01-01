"""TM6 (spec ★ section 7): [[fidelity]] - a simulation (or any reference run) against a test: the two aligned in time,
each common signal's NRMSE, largest difference, lag and correlation; overlays of the worst; Theil's U and its split in
the appendix. A verdict only against declared tolerances (a tolerances file beside the recordings - the one `compare
--tolerances` reads); without one the numbers are information, never a Fail (A2).

The reference is the run named as one (| ref NAME), else the one whose name says sim / model / golden / reference, else
the first. The time shift: `alignOn` in the tolerances file (a command both runs follow - not a response, which carries
the delay to measure), | align SIGNAL, else the best-correlated signals."""
from __future__ import annotations

import json
import os
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

from app.reportparts_base import Part, PartError, sig_line, table
from svcore import fidelity as fd
from svcore import verdicts as vd

W: Dict[str, Dict[str, Any]] = {
    "en": {
        "need2": "[[fidelity]] compares two recordings - a reference (a simulation) and a test; open both.",
        "same": "[[fidelity]] was given {name} twice - it compares a reference with a DIFFERENT test recording: open the other one, or name both ([[fidelity | ref NAME]]).",
        "no_ref": "No open recording is named like \"{ref}\" (open: {list}) - write `ref` with a part of the reference's file name.",
        "intro": "**{test}** against the reference **{ref}**{shift}. {tol}",
        "shift": " - aligned by {s} s on {on} (correlation {r})", "noshift": " - on the times as recorded",
        "tol": "Judged against `{f}` (declared tolerances).", "notol": "No tolerances file beside the recordings: the numbers "
               "below are information, nothing fails. Put `tolerances.json` beside them ({{\"default\": {{\"abs\": 3}}}}) to judge.",
        "head": ["", "Signal", "NRMSE", "Largest |Δ|", "Lag (s)", "r", "Tolerance", "Outside"],
        "lag_note": "NRMSE: the RMS of the difference over the reference's range. Lag: how much later the test follows the reference "
                    "(positive: later), after the alignment. Outside: the share of samples beyond the tolerance.",
        "overlay": "{s}: reference and test", "ref": "reference", "test": "test",
        "theil": "Theil's inequality coefficient U (0: the same, 1: no relation) and its split - bias UM (an offset), variance US "
                 "(a wrong gain or damping), covariance UC (what the model cannot have: noise) - over each signal:",
        "theil_head": ["Signal", "U", "UM", "US", "UC"],
        "err": "Could not compare: {e}",
        "hl_fail": "{s} outside its tolerance against {ref} ({o} % of samples)",
    },
    "he": {
        "need2": "[[fidelity]] משווה שתי הקלטות - ייחוס (סימולציה) וניסוי; פתחו את שתיהן.",
        "same": "[[fidelity]] קיבל את {name} פעמיים - הוא משווה ייחוס להקלטת ניסוי אחרת: פתחו את השנייה, או ציינו את שתיהן ([[fidelity | ref NAME]]).",
        "no_ref": "אין הקלטה פתוחה בשם כמו \"{ref}\" (פתוחות: {list}) - כתבו ב-`ref` חלק משם הקובץ של הייחוס.",
        "intro": "**{test}** מול הייחוס **{ref}**{shift}. {tol}",
        "shift": " - מיושר ב-\u2066{s}\u2069 ש' לפי \u2068{on}\u2069 (מתאם \u2066{r}\u2069)", "noshift": " - בזמנים כפי שהוקלטו",
        "tol": "נשפט מול `{f}` (טולרנסים מוצהרים).", "notol": "אין קובץ טולרנסים ליד ההקלטות: המספרים למטה הם מידע, שום דבר לא "
               "נכשל. שימו `tolerances.json` לידן ({{\"default\": {{\"abs\": 3}}}}) כדי לשפוט.",
        "head": ["", "סיגנל", "NRMSE", "|Δ| הגדול", "השהיה (ש')", "r", "טולרנס", "מחוץ"],
        "lag_note": "NRMSE: ה-RMS של ההפרש חלקי הטווח של הייחוס. השהיה: בכמה מאוחר הניסוי עוקב אחרי הייחוס (חיובי: מאוחר), "
                    "אחרי היישור. מחוץ: חלק הדגימות שמעבר לטולרנס.",
        "overlay": "{s}: ייחוס וניסוי", "ref": "ייחוס", "test": "ניסוי",
        "theil": "מקדם אי-השוויון של Theil ‏U (0: זהים, 1: אין קשר) והפירוק שלו - הטיה UM (היסט), שונות US (הגבר או ריסון שגויים), "
                 "שונות משותפת UC (מה שהמודל לא יכול שיהיה בו: רעש) - לכל סיגנל:",
        "theil_head": ["סיגנל", "U", "UM", "US", "UC"],
        "err": "אי אפשר היה להשוות: {e}",
        "hl_fail": "{s} מחוץ לטולרנס מול {ref} ({o} % מהדגימות)",
    },
}

REF_WORDS = re.compile(r"(sim|simulation|model|golden|reference|ref|truth|baseline)", re.I)
_CACHE: Dict[Tuple, Dict[str, Any]] = {}
OVERLAYS = 2


def pair(store, rids: Sequence[str], ref: str = "") -> Optional[Tuple[str, str]]:
    """(the reference run, the test run) of two open runs; None when there are not two."""
    if len(rids) != 2:
        return None
    names = {r: store.get(r).name for r in rids}
    if ref:
        hit = [r for r in rids if ref.lower() in names[r].lower()]
        if not hit:
            raise PartError("no open file named like \"%s\" (files: %s)" % (ref, ", ".join(names.values())))
        g = hit[0]
    else:
        g = next((r for r in rids if REF_WORDS.search(os.path.splitext(names[r])[0])), rids[0])
    return g, next(r for r in rids if r != g)


def tolerances_file(store, rids: Sequence[str]) -> Optional[str]:
    """The declared tolerances: `<name>.tolerances.json` beside a recording, else `tolerances.json` in its folder."""
    for r in rids:
        path = store.get(r).run.file_path
        if not path:
            continue
        for c in (os.path.splitext(path)[0] + ".tolerances.json", os.path.join(os.path.dirname(path), "tolerances.json")):
            if os.path.isfile(c):
                return c
    return None


def compared(store, rids: Sequence[str], ref: str = "", align: str = "") -> Optional[Dict[str, Any]]:
    """The comparison of the pair - run_compare's rows with each one's lag and Theil split; cached per pair and file."""
    from app.checks import ChecksError, load_tolerances, run_compare
    pr = pair(store, rids, ref)
    if pr is None:
        return None
    tf = tolerances_file(store, rids)
    # (what the recordings hold now and where they stand in time: a signal scaled after a first look was still said to pass)
    key = (pr, tf, os.path.getmtime(tf) if tf else 0, align, id(store), tuple((store.data_key(r), float(store.get(r).run.time_offset or 0.0)) for r in pr))
    if key in _CACHE:
        return _CACHE[key]
    raw: Dict[str, Any] = {}
    if tf:
        try:
            with open(tf, encoding="utf-8") as fh:
                raw = json.load(fh)
            tol = load_tolerances(tf, None, None)
        except (ChecksError, ValueError) as e:
            raise PartError(str(e))
    else:
        tol = {"default": {}, "signals": {}}
    g, n = store.get(pr[0]), store.get(pr[1])
    on = align or (raw.get("alignOn") if isinstance(raw, dict) else None) or None
    out = run_compare(g.run.file_path or g.name, n.run.file_path or n.name, tol, None, "auto", on, store, pr)
    shift = float((out.get("shift") or {}).get("seconds") or 0.0)
    for r in out["results"]:
        if r.get("status") in ("pass", "fail", "info") and r.get("rmsPct") is not None:
            ta, ya = store.signal(f"{g.id}/{r['name']}")
            tb, yb = store.signal(f"{n.id}/{r.get('as') or r['name']}")
            import numpy as np
            tb = np.asarray(tb, dtype=np.float64) + shift
            r["lag"] = fd.lag(ta, ya, tb, yb)
            r["theil"] = fd.theil(ta, ya, tb, yb)
    res = {"ref": pr[0], "test": pr[1], "out": out, "file": tf, "shift": out.get("shift")}
    _CACHE.clear()                                       # one pair at a time: big series are not kept
    _CACHE[key] = res
    return res


def rows(store, rids: Sequence[str]) -> List[Dict[str, Any]]:
    """The verdict rows (svcore/verdicts.py) of the pair - only against a declared tolerances file."""
    try:
        c = compared(store, rids) if len(rids) == 2 and tolerances_file(store, rids) else None
    except PartError:
        return []
    if not c:
        return []
    src = "%s %s" % (os.path.basename(c["file"]), vd.file_hash(c["file"], 8) or "")
    test = store.get(c["test"]).name
    out = []
    sh = float((c.get("shift") or {}).get("seconds") or 0.0)   # the test moved by sh onto the reference's clock
    for r in c["out"]["results"]:
        cannot = r.get("within") == "unknown"                  # CMP-1: data missing - not evaluated, never left out
        if r.get("status") not in ("pass", "fail") and not cannot:
            continue
        lim = r.get("tol", {}).get("abs")
        out.append(vd.row("%s ≈ %s" % (r["name"], store.get(c["ref"]).name), vd.NOT_EVALUATED if cannot else r["status"], run=test, signal=r.get("as") or r["name"],
                          kind="fidelity", criterion="|%s - reference| ≤ %s" % (r["name"], vd.fmt(lim)) if lim is not None else r["name"],
                          measured=r.get("maxAbsDiff"), limit=lim, margin=(lim - r["maxAbsDiff"]) if lim is not None and r.get("maxAbsDiff") is not None else None,
                          # A3: where the largest difference is, on the TEST's own clock (the row names the test's run)
                          at=None if r.get("maxAt") is None else float(r["maxAt"]) - sh,
                          rule="every sample of the overlap, aligned by %s s (allowed outside: %s %%; outside: %s %%)" % (
                              vd.fmt(round(sh, 3)), vd.fmt((r.get("tol") or {}).get("outside_pct") or 0),
                              vd.fmt(round(100.0 - float(r.get("withinPct") or 100.0), 3))),
                          basis="requirement", source=src))
    return out


def fidelity(p: Part, rids: List[str], arg: str, o: Dict):
    w = W.get(p.lang, W["en"])
    if len(rids) != 2:
        p.say("*%s*" % w["need2"])
        return
    if rids[0] == rids[1]:                               # one recording twice: there is no test to compare it with
        raise PartError(w["same"].format(name=p.store.get(rids[0]).name))
    want = str(o.get("ref") or arg.strip())
    if want and not any(want.lower() in p.store.get(r).name.lower() for r in rids):
        raise PartError(w["no_ref"].format(ref=want, list=", ".join(p.store.get(r).name for r in rids)))
    c = compared(p.store, rids, o.get("ref") or arg.strip(), str(o.get("align") or ""))
    assert c is not None
    st = p.store
    ref, test = st.get(c["ref"]).name, st.get(c["test"]).name
    sh = c["shift"]
    errs = [r for r in c["out"]["results"] if r.get("status") == "error"]
    shift = (w["shift"].format(s=vd.fmt(round(sh["seconds"], 3)), on=(sh.get("pair") or ["?"])[0], r=vd.fmt(round(sh.get("corr", 0), 3)))
             if sh and sh.get("method") == "auto" else w["noshift"])
    p.say(w["intro"].format(test=test, ref=ref, shift=shift, tol=w["tol"].format(f=os.path.basename(c["file"])) if c["file"] else w["notol"]))
    if errs and not any(r.get("rmsPct") is not None for r in c["out"]["results"]):
        p.say("*%s*" % w["err"].format(e=errs[0].get("message")))
        return
    got = [r for r in c["out"]["results"] if r.get("rmsPct") is not None]
    mark = {"pass": "✔", "fail": "✖", "info": "", "error": "?"}
    lines = []
    for r in got[:o.get("top", 30)]:
        tol = r.get("tol") or {}
        lines.append([mark.get(r["status"], ""), r["name"], "%s %%" % vd.fmt(r["rmsPct"], 3), vd.fmt(r["maxAbsDiff"]),
                      vd.fmt(round(r["lag"]["seconds"], 3)) if r.get("lag") else "—", vd.fmt(round(r["correlation"], 3)) if r.get("correlation") is not None else "—",
                      ("± " + vd.fmt(tol["abs"])) if "abs" in tol else "—", ("%s %%" % vd.fmt(r["outsidePct"], 3)) if r.get("outsidePct") is not None else "—"])
    p.say(table(w["head"], lines))
    p.say("*%s*" % w["lag_note"])
    # the worst first: the failing ones, else the largest NRMSE - the reference and the test on one plot
    worst = sorted(got, key=lambda r: (r["status"] != "fail", -float(r["rmsPct"])))[:OVERLAYS]
    import numpy as np
    for k, r in enumerate(worst):
        tb, yb = st.signal(f"{c['test']}/{r.get('as') or r['name']}")
        sid = p.series("%s · %s" % (r["name"], w["test"]), np.asarray(tb, dtype=np.float64) + (sh or {}).get("seconds", 0.0), yb)
        p.plot(w["overlay"].format(s=r["name"]), [sig_line(f"{c['ref']}/{r['name']}", "%s · %s" % (r["name"], w["ref"]), 0),
                                                  sig_line(sid, "%s · %s" % (r["name"], w["test"]), 1, style="dash")])
        if r["status"] == "fail":
            p.hl("fail" if c["file"] else "warn", 10.0, w["hl_fail"].format(s=r["name"], ref=ref, o=vd.fmt(r.get("outsidePct") or 0, 3)))
    lags = [r["lag"]["seconds"] for r in got if r.get("lag") and r["lag"]["corr"] > 0.8]
    if lags and abs(float(np.median(lags))) >= 0.005:
        p.fact("lag", "%s s" % vd.fmt(round(float(np.median(lags)), 3)), 20)
    th = [r for r in got if r.get("theil")]
    if th:                                                # A12: the statistics folded, for who wants them
        p.say("> [!MORE] Theil U\n> %s\n%s" % (w["theil"], "\n".join("> " + ln for ln in table(w["theil_head"], [
            [r["name"]] + vd.fmt_row([r["theil"][k] for k in ("U", "UM", "US", "UC")], 3) for r in th]).split("\n"))))
