"""TM7 (spec docs/dev/SPEC_TEST_METHOD.md ★ C): the two report kinds of several runs, on the one verdict model
(svcore/verdicts.py - each run's rows counted by `summary`, so these tables and the opening cannot disagree).

  [[campaign]]       N runs judged by the same checks: the pass rate of each check across the runs, the worst run,
                     the intermittent checks (passed in some runs, failed in others), each run's own verdict; the counts
                     are criterion x run and say so (A1)
  [[campaign cpk]]   the appendix: a one-sided capability index per check from its margins - only with >= 30 judged runs
  [[comparison]]     A against B, the change first: failing only in B, only in A, in both, what moved most, then the
                     unchanged count (`base NAME`: A; every other run is a B)

Without declared criteria (no checks file, no chosen profile) both read a suggested profile's checks and say they are
observations: "outside", never ✖ (A2).
"""
from __future__ import annotations

from typing import Any, Dict, List

from app.reportparts_base import Part, PartError, table
from app.reportparts_verdicts import said_above
from svcore import verdicts as vd

W: Dict[str, Dict[str, Any]] = {
    "en": {
        "need": "[[campaign]] reads several runs judged by the same checks - open two or more recordings.",
        "need2": "[[comparison]] compares two runs or more - open at least two recordings.",
        "none": "No check was judged in these runs: no checks file beside them and no profile with signals they hold.",
        "line": "**{runs} runs, {checks} checks.** {clean} of {runs} met every check; {bad}. Counted per check × run: "
                "✔ {p} · ✖ {f} · – {ne}.",
        "line_obs": "**{runs} runs, {checks} checks of the suggested profile - observations, not verdicts.** {clean} of "
                    "{runs} stayed inside every limit; {bad}. Counted per check × run: inside {p} · outside {f} · not judged {ne}.",
        "bad_none": "none failed",
        "bad": "the worst run: **{run}** ({n} failed)",
        "bad_obs": "the run most outside: **{run}** ({n} outside)",
        "inter": "Intermittent - passed in some runs, failed in others: {list}.",
        "inter_obs": "Intermittent - inside in some runs, outside in others: {list}.",
        "open": "**Across {runs} runs:** {clean} met every check; {bad}{inter}.",
        "open_obs": "**Across {runs} runs** (the suggested profile's limits - observations): {clean} stayed inside every limit; {bad}{inter}.",
        "open_inter": "; intermittent: {n}",
        "open_cmp": "**{b} against {a}:** {counts}.",
        "inter_none": "No check is intermittent: each passed in every run or failed in every run it was judged in.",
        "head": ["", "Check", "Pass rate", "✔", "✖", "–", "Worst run", "Worst measured", "Margin", "Failed in"],
        "head_obs": ["", "Check (observation)", "Share inside", "inside", "outside", "–", "Run most outside", "Measured", "Margin", "Outside in"],
        "inter_mark": "intermittent",
        "runs_head": ["Run", "Verdict", "✔", "✖", "?", "–"],
        "runs_head_obs": ["Run", "Outside the suggested limits"],
        "foot": "*Pass rate: passed / judged runs. Margin: positive inside the limit, negative outside; the worst run is "
                "the one with the smallest margin.*",
        "cpk_few": "*A capability index (Cpk) needs at least {k} runs judged by a check; the most here is {n} - not computed.*",
        "cpk_head": ["Check", "Runs", "Mean margin", "Std of margin", "Cpk (one-sided)"],
        "cpk_note": "*Cpk = mean margin / (3 × its standard deviation) over the judged runs - the margin to the nearest limit "
                    "(one-sided). Above 1.33: the runs stay well inside; below 1: some runs are expected outside.*",
        "cmp_line": "**{b}** (B) against **{a}** (A): {counts}.",
        "cmp_counts": {"only_b": "✖ {n} failing only in {b}", "only_a": "✔ {n} failing only in {a}", "both": "✖ {n} failing in both",
                       "moved": "~ {n} moved more than 10 % of the limit", "same": "{n} unchanged", "one_side": "{n} judged in one run only"},
        "cmp_counts_obs": {"only_b": "⚠ {n} outside only in {b}", "only_a": "{n} outside only in {a}", "both": "⚠ {n} outside in both",
                           "moved": "~ {n} moved more than 10 % of the limit", "same": "{n} unchanged", "one_side": "{n} judged in one run only"},
        "cmp_obs": "*Judged against the suggested profile's limits - observations, not verdicts.*",
        "cmp_head": ["", "Check", "Limit", "{a}", "{b}", "Δ ({b} − {a})", "Margin {a}", "Margin {b}"],
        "cmp_mark": {"only_b": "✖ only B", "only_a": "✔ only A", "both": "✖ both", "moved": "~ moved", "one_side": "one run", "same": ""},
        "cmp_same": "*The other {n} checks gave the same verdict in both, and moved less than 10 % of their limit.*",
    },
    "he": {
        "need": "[[campaign]] קורא כמה ריצות שנבדקו באותן בדיקות - פתחו שתי הקלטות או יותר.",
        "need2": "[[comparison]] משווה שתי ריצות או יותר - פתחו לפחות שתי הקלטות.",
        "none": "אף בדיקה לא הוערכה בריצות האלה: אין קובץ בדיקות לידן ואין פרופיל עם סיגנלים שיש בהן.",
        "line": "**{runs} ריצות, {checks} בדיקות.** {clean} מתוך {runs} עמדו בכל בדיקה; {bad}. נספר לפי בדיקה × ריצה: "
                "✔ {p} · ✖ {f} · – {ne}.",
        "line_obs": "**{runs} ריצות, {checks} בדיקות של הפרופיל המוצע - תצפיות, לא הכרעות.** {clean} מתוך {runs} נשארו "
                    "בתוך כל גבול; {bad}. נספר לפי בדיקה × ריצה: בתוך {p} · מחוץ {f} · לא נבדק {ne}.",
        "bad_none": "אף אחת לא נכשלה",
        "bad": "הריצה הגרועה ביותר: **{run}** ({n} נכשלו)",
        "bad_obs": "הריצה הרחוקה ביותר מהגבולות: **{run}** ({n} מחוץ)",
        "inter": "לסירוגין - עברו בחלק מהריצות ונכשלו באחרות: {list}.",
        "inter_obs": "לסירוגין - בתוך הגבול בחלק מהריצות ומחוצה לו באחרות: {list}.",
        "open": "**לאורך {runs} ריצות:** {clean} עמדו בכל בדיקה; {bad}{inter}.",
        "open_obs": "**לאורך {runs} ריצות** (גבולות הפרופיל המוצע - תצפיות): {clean} נשארו בתוך כל גבול; {bad}{inter}.",
        "open_inter": "; לסירוגין: {n}",
        "open_cmp": "**{b} מול {a}:** {counts}.",
        "inter_none": "אין בדיקה לסירוגין: כל אחת עברה בכל ריצה או נכשלה בכל ריצה שבה נבדקה.",
        "head": ["", "בדיקה", "שיעור מעבר", "✔", "✖", "–", "הריצה הגרועה", "הנמדד הגרוע", "מרווח", "נכשלה ב-"],
        "head_obs": ["", "בדיקה (תצפית)", "שיעור בתוך", "בתוך", "מחוץ", "–", "הריצה הרחוקה", "נמדד", "מרווח", "מחוץ ב-"],
        "inter_mark": "לסירוגין",
        "runs_head": ["ריצה", "הכרעה", "✔", "✖", "?", "–"],
        "runs_head_obs": ["ריצה", "מחוץ לגבולות המוצעים"],
        "foot": "*שיעור מעבר: עברו / ריצות שנבדקו. מרווח: חיובי בתוך הגבול, שלילי מחוצה לו; הריצה הגרועה היא זו עם המרווח "
                "הקטן ביותר.*",
        "cpk_few": "*מדד יכולת (Cpk) דורש לפחות {k} ריצות שנבדקו בבדיקה; כאן לכל היותר {n} - לא חושב.*",
        "cpk_head": ["בדיקה", "ריצות", "מרווח ממוצע", "סטיית תקן של המרווח", "Cpk (חד-צדדי)"],
        "cpk_note": "*Cpk = המרווח הממוצע / (3 × סטיית התקן שלו) על הריצות שנבדקו - המרווח לגבול הקרוב (חד-צדדי). מעל "
                    "1.33: הריצות נשארות הרבה בפנים; מתחת ל-1: צפויות ריצות מחוץ לגבול.*",
        "cmp_line": "**{b}** (B) מול **{a}** (A): {counts}.",
        "cmp_counts": {"only_b": "✖ {n} נכשלות רק ב-{b}", "only_a": "✔ {n} נכשלות רק ב-{a}", "both": "✖ {n} נכשלות בשתיהן",
                       "moved": "~ {n} זזו יותר מ-10 % מהגבול", "same": "{n} ללא שינוי", "one_side": "{n} נבדקו בריצה אחת בלבד"},
        "cmp_counts_obs": {"only_b": "⚠ {n} מחוץ רק ב-{b}", "only_a": "{n} מחוץ רק ב-{a}", "both": "⚠ {n} מחוץ בשתיהן",
                           "moved": "~ {n} זזו יותר מ-10 % מהגבול", "same": "{n} ללא שינוי", "one_side": "{n} נבדקו בריצה אחת בלבד"},
        "cmp_obs": "*נבדק מול גבולות הפרופיל המוצע - תצפיות, לא הכרעות.*",
        "cmp_head": ["", "בדיקה", "גבול", "{a}", "{b}", "Δ ({b} − {a})", "מרווח {a}", "מרווח {b}"],
        "cmp_mark": {"only_b": "✖ רק B", "only_a": "✔ רק A", "both": "✖ בשתיהן", "moved": "~ זז", "one_side": "ריצה אחת", "same": ""},
        "cmp_same": "*שאר {n} הבדיקות נתנו אותה הכרעה בשתיהן וזזו פחות מ-10 % מהגבול שלהן.*",
    },
}


def _w(p: Part) -> Dict[str, Any]:
    return W.get(p.lang, W["en"])


def _rows(p: Part, rids: List[str]):
    from app.reportparts_verdicts import judged
    return judged(p, rids)["rows"]


def _crit(c: Dict[str, Any]) -> str:
    from app.reportparts_verdicts import _crit as crit
    return crit(c)


def _m(v: Any, unit: str = "") -> str:
    return ("%s %s" % (vd.fmt(v), unit)).strip() if v is not None else "—"


def summary_of(p: Part, rids: List[str]) -> Dict[str, Any]:
    return vd.campaign(_rows(p, rids), [p.store.get(r).name for r in rids])


def _worst(c: Dict[str, Any], w: Dict[str, Any]) -> str:
    if not c["worst_run"]:
        return w["bad_none"]
    n = sum(1 for ch in c["checks"] if c["worst_run"] in ch["failed_in"])
    return w["bad" if c["normative"] else "bad_obs"].format(run=c["worst_run"], n=n)


def opening(p: Part, rids: List[str]) -> str:
    """The opening's line of several runs (skeleton B): across three or more - how many met every check, the worst
    run, the intermittent count; two - B against A, the change first. '' when no check was judged."""
    w = _w(p)
    names = [p.store.get(r).name for r in rids]
    if len(rids) >= 3:
        c = summary_of(p, rids)
        if not c["checks"]:
            return ""
        inter = w["open_inter"].format(n=len(c["intermittent"])) if c["intermittent"] else ""
        return w["open" if c["normative"] else "open_obs"].format(runs=len(names), clean=len(c["runs_clean"]),
                                                                  bad=_worst(c, w), inter=inter)
    d = vd.comparison(_rows(p, rids), names[0], names[1])
    if not d["rows"]:
        return ""
    words = w["cmp_counts" if d["normative"] else "cmp_counts_obs"]
    return w["open_cmp"].format(a=names[0], b=names[1], counts=" · ".join(
        words[k].format(n=n, a=names[0], b=names[1]) for k, n in d["counts"].items() if n))


def campaign(p: Part, rids: List[str], arg: str, o: Dict):
    w = _w(p)
    if len(rids) < 2:
        raise PartError(w["need"])
    c = summary_of(p, rids)
    if arg.strip().lower() == "cpk":
        return _cpk(p, w, c)
    if not c["checks"]:
        if not said_above(p):                            # under the opening: nothing, and its heading goes
            p.say("*%s*" % w["none"])
        return
    norm = c["normative"]
    bad = _worst(c, w)
    p.say(w["line" if norm else "line_obs"].format(runs=len(c["runs"]), checks=len(c["checks"]), clean=len(c["runs_clean"]),
                                                  bad=bad, p=c["cells"]["pass"], f=c["cells"]["fail"], ne=c["cells"]["not_evaluated"]))
    p.say(w["inter" if norm else "inter_obs"].format(list=", ".join(c["intermittent"])) if c["intermittent"] else "*%s*" % w["inter_none"])
    lines = []
    for ch in c["checks"]:
        wr = ch["worst"] or {}
        rate = "—" if ch["rate"] is None else "%s %%" % vd.fmt(round(100 * ch["rate"], 1))
        mark = "~" if ch["intermittent"] else ("✖" if ch["fail"] else "✔") if norm else ("⚠" if ch["fail"] else "")
        failed = ", ".join(ch["failed_in"][:3]) + (" …" if len(ch["failed_in"]) > 3 else "")
        lines.append([mark, _crit(ch) + (" (%s)" % w["inter_mark"] if ch["intermittent"] else ""), rate, str(ch["pass"]),
                      str(ch["fail"]), str(ch["not_evaluated"]), wr.get("run") or "—", _m(wr.get("measured"), ch["unit"]),
                      _m(wr.get("margin"), ch["unit"]), failed or "—"])
    p.say(table(w["head" if norm else "head_obs"], lines))
    p.say(w["foot"])
    if norm:
        p.say(table(w["runs_head"], [[x["run"], vd.MARK.get(x["state"], "") or "—", str(x["counts"][vd.PASS]), str(x["counts"][vd.FAIL]),
                                      str(x["counts"][vd.INCONCLUSIVE]), str(x["counts"][vd.NOT_EVALUATED])] for x in c["per_run"]]))
    elif c["runs_failed"]:
        p.say(table(w["runs_head_obs"], [[x["run"], str(x["outside"])] for x in c["per_run"] if x["outside"]]))


def _cpk(p: Part, w: Dict[str, Any], c: Dict[str, Any]):
    have = [ch for ch in c["checks"] if ch["cpk"] is not None]
    if not have:
        p.say(w["cpk_few"].format(k=vd.CPK_RUNS, n=max((ch["n_cpk"] for ch in c["checks"]), default=0)))
        return
    import statistics
    rows = []
    for ch in have:
        ms = ch["margins"]
        rows.append([_crit(ch), str(ch["n_cpk"]), vd.fmt(statistics.mean(ms)), vd.fmt(statistics.stdev(ms)), vd.fmt(round(ch["cpk"], 2))])
    p.say(table(w["cpk_head"], rows))
    p.say(w["cpk_note"])


def comparison(p: Part, rids: List[str], arg: str, o: Dict):
    w = _w(p)
    if len(rids) < 2:
        if not p.final and not said_above(p):            # a recording was closed since it was written: nothing to compare, no error
            p.say("*%s*" % p.S["none_diff"])
        return
    from app.report_kinds import kinds
    if len(kinds(p.store, rids)) > 1:                    # (not runs of one system: [[differences]] says so)
        return
    rows = _rows(p, rids)
    names = [p.store.get(r).name for r in rids]
    base = o.get("base")
    a = next((n for n in names if base and base.lower() in n.lower()), names[0])
    said_obs = False
    for b in (n for n in names if n != a):
        d = vd.comparison(rows, a, b)
        if not d["rows"]:
            if not said_above(p):                        # under the opening: no heading over "no check was judged"
                p.say("*%s*" % w["none"])
            return
        words = w["cmp_counts" if d["normative"] else "cmp_counts_obs"]
        counts = " · ".join(words[k].format(n=n, a=a, b=b) for k, n in d["counts"].items() if n)
        p.say(w["cmp_line"].format(a=a, b=b, counts=counts))
        if not d["normative"] and not said_obs:
            p.say(w["cmp_obs"])
            said_obs = True
        shown = [x for x in d["rows"] if x["what"] != "same" or (x["moved"] or 0.0) > vd.CHANGED]
        lines = []
        for x in shown[:o.get("top", 20)]:
            k = "moved" if x["what"] == "same" else x["what"]
            mark = w["cmp_mark"][k] if d["normative"] else w["cmp_mark"][k].replace("✖", "⚠").replace("✔ ", "")
            va = (vd.MARK.get(x["a"]["verdict"], "") + " " + _m(x["a"]["measured"], x["unit"])).strip() if x["a"] else "—"
            vb = (vd.MARK.get(x["b"]["verdict"], "") + " " + _m(x["b"]["measured"], x["unit"])).strip() if x["b"] else "—"
            lines.append([mark, _crit(x), _m(x["limit"], x["unit"]), va, vb, _m(x["delta"], x["unit"]),
                          _m((x["a"] or {}).get("margin"), x["unit"]), _m((x["b"] or {}).get("margin"), x["unit"])])
        if lines:
            p.say(table([h.format(a="A", b="B") for h in w["cmp_head"]], lines))
        rest = len(d["rows"]) - len(shown)
        if rest:
            p.say(w["cmp_same"].format(n=rest))
