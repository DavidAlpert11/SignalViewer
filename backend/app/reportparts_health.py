"""The report's `[[health]]` part (1.50): the automatic check of each open file - a flight log's health
(svcore/health.py), any file's own check (svcore/autocheck.py) and the user's profiles - the Checks panel's findings,
in the Checks panel's words (app/report_words.py, written from the page's strings). `findings` is also what
`/api/runs/{id}/health` answers: one check, wherever it is read."""
from typing import Any, Dict, List

from app.report_words import WORDS
from app.reportparts_base import Part, _name, table
from svcore.closed import FileClosed

# a pair's tracking and steps are said by [[tracking]] with its numbers: not repeated in What to look at
STEPS = ("stepResponse", "stepNoSettle")
_BY_TRACKING = ("tracking", "noRelation", *STEPS)
_MARK = {"error": "✖", "warning": "⚠", "ok": "✓"}


def findings(store, run_id: str) -> Dict[str, Any]:
    """{findings, errors, warnings, profiles, thresholds} of one open run, problems first; judged by the thresholds in force
    (the user's Settings, the recording's thresholds file over them - app/thresholds.py). KeyError when it is not open."""
    from app import thresholds
    from app.names import names_of
    from app.checks import run_checks
    from app.loops import numbers
    from svcore import autocheck
    from svcore.health import health as log_health
    lr = store.runs.get(run_id)
    if lr is None:
        raise KeyError(run_id)
    found: List[dict] = []
    profiles: List[dict] = []
    lim = thresholds.for_run(store, run_id)
    try:
        res = log_health(lr.run, lim["values"])
    except FileClosed:
        raise
    except Exception as e:                                    # a log the health check was not written for: said, and
        res = {"findings": [autocheck.not_judged([], e)]}     # the rest of the automatic check still runs
    if res is not None:
        found += res["findings"]
        profiles.append({"id": "flightlog"})
    found += autocheck.scan(lr.run, pairs=res is None, limits=lim["values"], names=names_of(store, run_id),
                            tracked=lambda c, m: numbers(store, f"{run_id}/{c}", f"{run_id}/{m}"))
    profiles.append({"id": "any"})
    names = list(lr.run.signals.keys())
    for p in autocheck.user_profiles():
        if p.get("error"):
            profiles.append({"id": "user", "name": p["name"], "error": p["error"]})
            continue
        if not autocheck.matches(p, names):
            continue
        profiles.append({"id": "user", "name": p["name"]})
        out = run_checks(lr.run.file_path or lr.name, p["checks"], store=store, run_id=run_id)
        for r in out["results"]:
            lvl = {"pass": "ok", "fail": "error"}.get(r["status"], "warning")
            found.append({"code": "rule", "level": lvl, "vals": {"profile": p["name"], "name": r["name"],
                          "msg": r.get("message") or ""}, "t": r.get("first"), "spans": [],
                          # RC4: what the sentence is made from, to say it again in the report's language
                          "req": {k: r.get(k) for k in ("status", "message", "violations", "first", "last", "timeOutside", "worst", "worstT")},
                          "signals": [r["signal"]] if r.get("signal") else []})
    from app import history as ah
    row = ah.row_of(store, run_id)
    found += ah.baseline_findings(row)                       # OR-N3: outside what the good runs of this kind did
    rank = {"error": 0, "warning": 1, "ok": 2}
    found.sort(key=lambda r: rank[r["level"]])
    # OR-N2: what the user said is not a problem (here, or never for that signal) is kept apart - counted, not judged
    from app.thresholds import recording_of
    from svcore.names import aside_matches
    rec, keep = recording_of(store, run_id), names_of(store, run_id).get("setAside") or []
    aside: List[dict] = []
    if keep:
        for f in list(found):
            hit = next((x for x in keep if f["level"] != "ok" and aside_matches(x, f, rec)), None)
            if hit:
                found.remove(f)
                aside.append({**f, "aside": "here" if hit.get("file") else "always"})
    return {"findings": found, "setAside": aside, "errors": sum(r["level"] == "error" for r in found),
            "warnings": sum(r["level"] == "warning" for r in found), "profiles": profiles,
            "thresholds": thresholds.public(lim), "thresholdsWords": {L: thresholds.words(lim, L) for L in ("en", "he")}}
    # (times already include the file's time offset, as on the plots)


def checked(store, run_id: str) -> Dict[str, Any]:
    """`findings` beside the one list of what stands out (app/departures.py), as Checks, the report and the command line say them: never "fine" of a
    stretch the list accuses - a loop follows its command, except there - and a warning about a signal the list does not name is worth knowing, no
    more (`calm`); one of a signal the list names is a detail of what stands out (`said`), not one more. `found`: how many things stand out. Kept in the rig's history (OR-N5)."""
    from app import history as ah
    from app.departures import _bare, kept
    got = findings(store, run_id)
    run = store.get(run_id).run
    whole = 0.999 * float(run.end_time - run.start_time)
    items = kept(store, run_id)["items"]
    every = [x for q in items for x in [q, *q["with"]]]
    out: List[Dict[str, Any]] = []
    for f in got["findings"]:
        sigs = set(f.get("signals") or []) if f["code"] not in _BY_TRACKING else set((f.get("signals") or [])[:1])     # (of a pair: the response)
        mine = [q for q in every if sigs & (set(q["signals"][-1:]) if f["code"] in _BY_TRACKING else set(q["signals"]))]
        if f["level"] == "ok" and mine and f["code"] in _BY_TRACKING:
            at = next((q for q in mine if q["t0"] is not None and q["t1"] - q["t0"] < whole), None)
            if at is None:
                continue                                 # all along: the list says what is wrong with it
            f = {**f, "level": "warning", "t": at["t0"], "spans": [[at["t0"], at["t1"]]]}
            if f["code"] == "tracking":
                f.update(vals={**f["vals"], "from": "%.1f" % at["t0"], "to": "%.1f" % at["t1"]})
        elif not sigs and any(q["t0"] is not None and any(q["t0"] - 1.0 <= x[1] and x[0] <= q["t1"] + 1.0 for x in f.get("spans") or []) for q in every):
            pass                                         # (a message of the log names no signal: it is of an item when it came with it)
        elif f["level"] == "warning" and f["code"] != "rule" and not mine and not any(_bare(s) in {_bare(x) for q in every for x in q["signals"]} for s in sigs):
            f = {**f, "calm": True}
        if f["level"] == "warning" and f["code"] != "rule" and not f.get("calm") and sigs:
            f = {**f, "said": True}                      # a detail of what stands out, which is counted there: one count, no second alarm
        out.append(f)
    rank = {"error": 0, "warning": 1, "ok": 3}
    out.sort(key=lambda f: 2 if f.get("calm") else rank[f["level"]])
    ah.keep(ah.row_of(store, run_id), got["findings"], len(items))
    return {**got, "findings": out, "found": len(items), "warnings": sum(f["level"] == "warning" and not f.get("calm") for f in out)}


def _val(v: Any) -> str:
    """A value as the page writes it (JavaScript's String): 3.0 is "3", a list its items with commas."""
    if isinstance(v, (list, tuple)):
        return ", ".join(_val(x) for x in v)
    if isinstance(v, float) and v.is_integer() and abs(v) < 1e15:
        return str(int(v))
    return str(v)


def sentence(f: Dict[str, Any], lang: str) -> str:
    """A finding's sentence, as the Checks panel says it ("Vibration above 30 m/s² - highest 49.3 (VibeZ)")."""
    W = WORDS.get(lang, WORDS["en"])
    vals = f.get("vals") or {}
    # the code is what a names file sets aside and other programs read: it stays, the sentence says the case (HealthRow.tsx has the same)
    word = "trackingExcept" if f.get("code") == "tracking" and "from" in vals else "stepSlow" if f.get("code") == "stepResponse" and vals.get("slow") else f.get("code")
    key = "h_%s_%s" % (word, f.get("level"))
    if f.get("code") == "rule" and lang != "en" and isinstance(f.get("req"), dict) and vals.get("msg"):
        from app.reportparts import _req_msg                 # RC4 (lecturer 3.6): a profile's limit in Hebrew too
        from app.reportparts_base import S
        vals = {**vals, "msg": _req_msg(S.get(lang, S["en"]), f["req"])}
    if f.get("code") in STEPS and "band" not in vals:   # a finding kept from before 3.1
        vals = {**vals, "band": 5}
    if f.get("code") in ("tracking", "oscillation") and "u" not in vals:                         # a finding kept from before its unit
        vals = {**vals, "u": ""}
    if _val(vals.get("n", vals.get("count"))) == "1" and key + "_one" in WORDS["en"]:      # "1 step", "lost once"
        key += "_one"
    text = W.get(key) or WORDS["en"].get(key)
    if text is None:
        return "%s (%s)" % (f.get("code"), f.get("level"))
    for k, v in vals.items():
        text = text.replace("{%s}" % k, _val(v))
    return text


def _when(f: Dict[str, Any]) -> str:
    spans = f.get("spans") or []
    if f.get("t") is not None:
        return "%.1f" % f["t"]
    if spans and spans[0][1] > spans[0][0]:
        return "%.1f – %.1f%s" % (spans[0][0], spans[0][1], " (+%d)" % (len(spans) - 1) if len(spans) > 1 else "")
    return "%.1f" % spans[0][0] if spans else "—"


def _beside(p: Part, rid: str, found: List[dict]) -> Any:
    """(what of these findings the one list of departures does not say already, has the list anything): a loop off its command is the
    list's, with its size, and so is a check it took in; a limit crossed beside a departure is another thing and stays."""
    from app.reportparts_verdicts import doc_departures
    dep = [x for q in doc_departures(p, rid)["items"] for x in [q, *q["with"]]]
    sigs, ids = {s for x in dep for s in x["signals"]}, {x["id"] for x in dep}
    from svcore import reportparts as rp
    loops = {q[k].split("/", 1)[1] for q in rp.setpoint_pairs([f"{rid}/{n}" for n in p.store.get(rid).run.signals], {}) for k in ("setpoint", "measured")}
    # (a swing that was commanded is no finding: as the list has it)
    said = lambda f: f["level"] != "ok" and (f.get("code") == "oscillation" and bool(f.get("signals")) and set(f["signals"]) <= loops or f.get("code") in _BY_TRACKING and bool(set(f.get("signals") or []) & sigs)          # noqa: E731
                                             or "check:%s:%s" % (f.get("code"), ",".join(s for s in f.get("signals") or [] if s)) in ids)
    return [f for f in found if not said(f)], bool(dep)


def health(p: Part, rids: List[str], arg: str, o: Dict):
    S_, W = p.S, WORDS.get(p.lang, WORDS["en"])
    if not rids:
        p.say("*%s*" % S_["hp_none"])
        return
    got_all = {rid: checked(p.store, rid) for rid in rids}
    if o.get("quiet") and not any(g["findings"] for g in got_all.values()):
        return                                           # nothing to check in these files: no section (ready reports)
    one_table = bool(o.get("table")) and len(rids) > 1
    if one_table:
        # RP-1: several runs - ONE table of what is outside (run, finding, when), not a block per run with what was fine
        out = [(rid, f) for rid in rids for f in got_all[rid]["findings"] if f["level"] != "ok" and not f.get("calm")]
        looked = sum(len(g["findings"]) for g in got_all.values())
        if not out:
            p.say("*%s*" % S_["hp_runs_none"].format(n=len(rids), c=looked))
        else:
            p.say(S_["hp_runs"].format(k=len({rid for rid, _f in out}), n=len(rids), c=len(out)))
            p.say(table(["", S_["hp_run"], S_["hp_finding"], S_["hp_when"]],
                        [[_MARK[f["level"]], _name(p.store, rid), sentence(f, p.lang), _when(f)] for rid, f in out]))
    for rid in rids:
        name = _name(p.store, rid)
        got = got_all[rid]
        found = got["findings"]
        by_table = [f for f in found if f["level"] == "ok" and f.get("code") in _BY_TRACKING] if "tracking" in p.doc_parts else []
        found = [f for f in found if not any(f is x for x in by_table)]      # its error and its steps are Commanded vs actual's: said once
        # a departure is said by the one list, with its size: here only what the list does not say; and one number, of that list
        found, known = _beside(p, rid, found) if "gaps" in p.doc_parts and not one_table else (found, False)
        n = got["found"]
        if known:
            p.say(S_["hp_more" if any(f["level"] != "ok" for f in found) else "hp_known"].format(f=name))
        verdict = W["healthNone"] if not found and not n else W["healthAllOk"] if not n else W["findingsOne"] if n == 1 else W["findingsN"].replace("{n}", str(n))
        if not one_table and not known:
            p.say(S_["hp_said"].format(f=name, v=verdict))
        for line in got["thresholdsWords"].get(p.lang, got["thresholdsWords"]["en"]) if found and not (one_table and rid != rids[0]) else ():
            p.say("*%s*" % line)
        if found and not one_table:
            p.say(table(["", S_["hp_finding"], S_["hp_when"]], [["·" if f.get("calm") or f.get("said") else _MARK[f["level"]], sentence(f, p.lang), _when(f)] for f in found]))
        if got.get("setAside"):                          # OR-N2: what was set aside is counted, never hidden
            p.say(("*%s: %%s*" % name if one_table else "*%s*") % S_["hp_aside1" if len(got["setAside"]) == 1 else "hp_aside"].format(
                n=len(got["setAside"]), list="; ".join(sentence(f, p.lang) for f in got["setAside"][:6])
                + (" …" if len(got["setAside"]) > 6 else "")))
        for f in found:
            if f["level"] == "ok" or f.get("calm") or f.get("code") in _BY_TRACKING:
                continue
            # TM2: the event it belongs to is where it peaked (a warning that lasts the whole flight would swallow the rest)
            sp = [s for s in (f.get("spans") or []) if len(s) == 2]
            when = (f["t"], f["t"]) if f.get("t") is not None else (sp[0][0], sp[0][1]) if sp and sp[0][1] - sp[0][0] <= 20 else None
            # TM3: what the log says of itself ranks under what was measured (an event leads with the vibration)
            low = 0.5 if f.get("code") in ("logWarnings", "logErrors") else 1.0
            p.hl("fail" if f["level"] == "error" else "warn", (8.0 if f["level"] == "error" else 2.2) * low,
                 ("%s: " % name if len(rids) > 1 else "") + sentence(f, p.lang), t=when, run=rid)
