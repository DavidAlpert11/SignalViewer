"""The report's `[[sweep]]` part (COH-5, owner 2026-12-01: one way to make a report): the Sweeps area's answer in the
one report document - the active table's (its question, how the answer was reached, the journal, the best parameter
sets, the figures, where it comes from) or, with a study file open, the study's (its set-up, each table's goal, the
shared answer, the rounds). The numbers and figures are those the Sweeps reports made (app/sweep_report.py,
svcore/sweeps_common.py); the page sends what only it knows, already in the report's language, in the part item's
`sweep` (frontend/src/sweeps/reportPart.ts). Figures go in as pictures, so the page, PDF and Word all draw them.
"""
import base64
import math
import os
import re
from typing import Any, Dict, List, Optional

from app.reportparts_base import Part, fmt_column, table
from svcore import study as studies
from svcore import which_input
from svcore.formula import readable
from svcore.objective import describe as goal_parts
from svcore.sweep import SOURCE
from svcore.sweep.numbers import number


def _picture(title: str, png: bytes) -> str:
    alt = (title or "figure").replace("[", "(").replace("]", ")")
    return "![%s](data:image/png;base64,%s)" % (alt, base64.b64encode(png).decode("ascii"))


_ALONE = re.compile(r"(?<![\w.\u200e\u2066)\]/-])-(?=\d)")


def sweep(p: Part, data: Optional[Dict[str, Any]], o: Dict, arg: str = "") -> None:
    n = len(p.md)
    _sweep(p, data, o, arg)
    if p.lang == "he":                                   # a minus alone before a number is drawn after it in a right-to-left line ("20-")
        p.md[n:] = [_ALONE.sub("\u200e-", x) for x in p.md[n:]]


def _sweep(p: Part, data: Optional[Dict[str, Any]], o: Dict, arg: str = "") -> None:
    S_ = p.S
    if not data or not (data.get("table") or data.get("study") or data.get("file")):
        p.say("*%s*" % S_["sweep_none"])
        return
    words = arg.split()
    tbl = data.get("table") or {}
    q = tbl.get("question") or {}
    asked = bool((q.get("goal") or {}).get("column") or q.get("conditions") or q.get("objectives") or q.get("goals"))
    if (words and words[0].lower() == "auto") or (not words and tbl and not asked and not data.get("study")):
        _auto(p, data, o)                                 # AR 4: the table read with no question asked
        return
    if words and words[0].lower() == "across":           # TR5: [[sweep across]] / [[sweep across KEY]] - one part of it
        _across_part(p, data.get("table") or {}, words[1].lower() if len(words) > 1 else "")
        return
    if words and words[0].lower() == "why":             # 1.50: [[sweep why COLUMN > 3]] - what sets those rows apart
        from app.reportparts_base import PartError
        from app.reportparts_runs import sweep_why
        if len(words) < 2 or not data.get("table"):
            raise PartError(p.S["sweep_why_usage"])
        sweep_why(p, data["table"], arg.strip()[3:].strip(), o)
        return
    # the decision first (owner, 2026-12-24), all the rest under one heading - folded in the page, as every heading is
    under, study = "#" * min(6, p.level + 1), "###"
    c: Optional[Dict[str, Any]] = None
    if tbl:
        from app.report_words import WORDS
        from app.reportparts_sweep_lead import conclusion_of, lead, picture_of
        c = conclusion_of(tbl)
        if c:
            lead(p, c, None if o.get("table") else tbl.get("picture") or picture_of(tbl, c, p.lang), short=bool(o.get("table")),
                 mine=str(tbl.get("mine") or ""), on=c["computed_on"])
            if not o.get("table"):
                p.say("%s %s" % (under, (WORDS.get(p.lang) or WORDS["en"])["bpHow"]))
                study = under = under + "#"
    if not o.get("table"):
        _why(p, data, under[:6])
    if data.get("study"):
        _study(p, data["study"], o, study[:6], bool(c))
    if data.get("table"):
        _table(p, data["table"], o, under[:6], c)


def _auto(p: Part, data: Dict[str, Any], o: Dict) -> None:
    """AR 4: [[sweep auto]] - the open table (the page sends its id and the study's roles), or a file given to the
    command line (`file`)."""
    from app.reportparts_sweep_auto import auto
    from svcore.sweep.auto import roles_of
    tbl = data.get("table") or {}
    try:
        if data.get("file"):
            from svcore.sweep.io import read_any
            df = read_any(str(data["file"]))
        else:
            df = _table_df(str(tbl.get("id") or ""))
    except Exception as e:                               # the table closed in Sweeps, or a file that cannot be read
        p.say("*%s*" % p.S["sweep_gone"].format(e=getattr(e, "detail", None) or e))
        return
    q = tbl.get("question") or {}
    if data.get("file") and not q.get("roles"):          # SF-1: a table a study keeps takes the study's roles, as in the page
        from svcore.sweep import describe
        from svcore.sweep.from_study import roles_from_study
        found = roles_from_study(str(data["file"]), df, describe(df))
        if found:
            q = {**q, "roles": found["roles"]}
    if tbl and ((q.get("goal") or {}).get("column") or q.get("conditions")):     # a question was asked: its head first, and what the table says by itself under it
        from app.reportparts_sweep_lead import conclusion_of, lead
        c = conclusion_of(tbl)
        if c:
            lead(p, c, None, short=True, on=c["computed_on"])
            o = {**o, "headed": True}
    src = os.path.basename(str(data["file"])) if data.get("file") else str(tbl.get("subtitle") or tbl.get("title") or "")
    auto(p, df, roles_of(df, q), not q.get("roles"), o, src)


def _why(p: Part, data: Dict[str, Any], h: str) -> None:
    """*Why are they different?* - the answers the study keeps (svcore/which_input.py), the newest last, in its words."""
    kept = (data.get("table") or {}).get("why")
    req = data.get("study") or {}
    try:
        s = studies.load(req["study_path"]) if req.get("study_path") else None
    except (OSError, ValueError):                        # _study says that the study is gone
        s = None
    kept = kept or (req.get("study") or {}).get(which_input.KEY) or (which_input.answers(s) if s else [])
    for x in [x for x in kept or [] if isinstance(x, dict) and x.get("a") and x.get("b")]:
        w = which_input.said({**x, "stale": s is not None and which_input.stale(s, x)}, p.lang)
        rows = [[r["label"], r["text"] or "–"] for r in w["shares"]]
        p.say("%s %s\n\n**%s**\n\n%s" % (h, which_input.WORDS["he" if p.lang == "he" else "en"]["title"], w["head"], w["whose"]))
        if w["stale"]:
            p.say("**%s**" % w["stale"])
        if w["lines"]:
            p.say("\n".join("- " + t for t in w["lines"]))
        if rows:
            p.say(table(["", "%"], rows))
        p.say("*%s*" % "; ".join(w["facts"]))


def _summary(p: Part, L: Dict[str, str], head: Dict[str, Any]) -> None:
    """The part's line in [[summary]]: the head, never a count that says otherwise."""
    from app.reportparts_sweep_lead import head_line
    if L.get("#hl"):
        state = head["state"]
        kind, w = ("fail", 1.0) if state == "none_holds" else ("warn", 1.0) if head["tone"] == "warn" else ("info", .2)
        p.hl(kind, w, L["#hl"].split("{h}")[0] + head_line(head, p.lang))


def _table(p: Part, req: Dict[str, Any], o: Dict, h: str, c: Optional[Dict[str, Any]] = None) -> None:
    """The active table's answer under its head (`c`, the conclusion; None: it could not be made): numbers and figures, each by
    the name of what it is. No sentence here judges: that is the head's."""
    from app import sweep_report
    from app.report import ReportNeedsExtra
    from app.routes.sweep import _answer
    from app.routes.sweeps_report import provenance
    S_ = p.S
    try:
        prepared, a = _answer(str(req.get("id") or ""), req.get("question") or {})
    except Exception as e:                               # the table closed in Sweeps, or a question it cannot answer
        p.say("*%s*" % S_["sweep_gone"].format(e=getattr(e, "detail", None) or e))
        return
    L: Dict[str, str] = req.get("labels") or {}
    inc = req.get("include") or {}
    only_table = bool(o.get("table"))
    top = int(o.get("top") or req.get("top") or 25)
    q = req.get("question") or {}
    if req.get("notes"):
        p.say(str(req["notes"]))
    from app.routes.sweep import coverage
    cover = coverage(str(req.get("id") or ""), q)
    m = cover.get("missed") if req.get("ready", True) else None
    part = m if m and not m["whole"] else None           # C4: no set ran in every scenario - each scenario's best instead
    state = c["head"]["state"] if c else ""
    L = {SOURCE: S_["sv_by_table"], **L, **{m["name"]: goal_name(m, a, p.lang) for m in a["columns"] if m["group"] == "goal"}}          # (J5: "miss at worst", not "miss · mean")
    first = (counts_said(a, state, S_) + left_out_text(cover.get("leftOut") or [], L, S_)).strip()
    if first:
        p.say(first)
    if c:
        _summary(p, L, c["head"])
        from app.report_words import WORDS
        from svcore.sweep.conclude import worded
        if c.get("readAs"):                              # what the file was taken for, always
            p.say(worded("n_line", {"items": c["readAs"]}, WORDS.get(p.lang) or WORDS["en"], "cc_") + ".")
        for x in c["noticed"]:                          # what the reading found: a word among numbers, a row that is there twice
            p.say(worded(x["code"], x["args"], WORDS.get(p.lang) or WORDS["en"], "cc_") + ".")
    # RG10 (owner, 2026-12-16: "much simpler"): by the question's shape - plainly the best N (the user sets N) with each
    # one's distance from every limit; several objectives: their Pareto front; design choices: the best of each;
    # working assumptions: what another one would give. The long details after them, folded under one heading.
    if part:
        missed_tables(p, part, L, h, bool(a.get("conditions")))
    else:
        plain(p, a, q, L, int(o.get("top") or 5), h, state, (c or {}).get("partly") or {}, ((c or {}).get("closest") or {}).get("order"))
    if len(q.get("objectives") or []) >= 2 and "#pareto" in a["data"]:
        pareto(p, a, q, L, h)
    goal = bool((q.get("goal") or {}).get("column"))      # (without one nothing is compared by its best)
    if q.get("options") and goal and not only_table and not part:
        options_best(p, req, q, L, h)
    if not only_table and goal and _has_across(req):
        p.say("%s %s" % (h, S_["sv_assume_h"]))
        _across(p, {**req, "across": req.get("across") or {}})
    hh = (h + "#")[:6]
    if not only_table:
        p.say("%s %s" % (h, S_["sv_details_h"]))
    if req.get("summary"):                               # the counts (with `| table` too)
        p.say(table([L.get("#what", ""), L.get("#value", "")], [[str(a_), str(b)] for a_, b in req["summary"]]))
    for sec in [] if only_table else req.get("sections") or []:
        items = [str(x) for x in sec.get("items") or []]
        if items:
            p.say("%s %s\n\n%s" % (hh, sec.get("title") or "", "\n".join("- " + x.replace("\n", " ") for x in items)))
    try:
        figs = [] if only_table else sweep_report.figures(prepared, q, a, {**req, "format": "docx"})
    except ReportNeedsExtra as e:                        # no matplotlib: the part without its figures, said so
        figs = []
        p.say("*%s*" % e)
    for _key, title, png in figs:
        if not png:
            p.say("*%s*" % title); continue
        p.say("%s %s\n\n%s" % (hh, title, _picture(title, png)) if title else _picture("", png))
    if inc.get("table", True):
        ours = [x for x in req.get("columns") or [] if x != "#holds" or a.get("conditions")]
        if "#goal" in ours:                              # (ranked by several goals: each one's column, whatever was chosen on screen)
            k = ours.index("#goal") + 1
            ours[k:k] = [m["name"] for m in a["columns"] if m["name"].startswith("#obj") and m["name"] not in ours]
        order = sweep_report.rows_of(a, req)
        head, rows = sweep_report.table(a, ours, L, top, order, merge=S_["sv_margin_f" if flat(a) or a["counts"]["rows"] <= a["counts"]["sets"] else "sv_worst_margin"])
        p.say("%s %s\n\n%s" % (hh, L.get("#best", ""), table(head, rows)) if rows else "%s %s\n\n*%s*" % (hh, L.get("#best", ""), S_["sweep_no_sets"]))
        if len(rows) < len(order):
            p.say("*%s*" % S_["sv_first_of" + "1" * (len(rows) == 1)].format(n=len(rows), of=len(order)))
    if inc.get("provenance", True) and not only_table:
        p.say("%s %s\n\n%s" % (hh, L.get("#provenance", ""), "\n".join("- " + x for x in provenance(str(req.get("id"))))))


def flat(a: Dict[str, Any]) -> bool:
    """No scenario in the question (or only one): nothing holds "in every scenario" and no case is "the worst" of them."""
    return int(a["counts"]["combos"]) <= 1


def left_out_text(left: List[Dict[str, Any]], L: Dict[str, str], S_: Dict[str, Any]) -> str:
    """C4: the inputs that vary and were not used - said beside the answer, with where the best was measured."""
    from app.reportparts_base import fmt
    out = ""
    for x in left:
        c = L.get(x["column"], x["column"])
        at = ", ".join(fmt(v) if isinstance(v, (int, float)) else str(v) for v in x["at"])
        out += " " + (S_["sv_left_at"].format(c=c, v=at) if at else S_["sv_left"].format(c=c, n=x["values"]))
    return out


def missed_tables(p: Part, m: Dict[str, Any], L: Dict[str, str], h: str, limits: bool = True) -> None:
    """C4: a row per scenario (how many hold there, its best), and per table when several were put together."""
    from app.reportparts_base import fmt
    S_ = p.S
    txt = lambda v: fmt(v) if isinstance(v, (int, float)) else str(v if v is not None else "")      # noqa: E731
    from svcore.sweep.naming import stem
    goals = [o["column"] for o in next((x["best"]["goals"] for x in m["each"] if x["best"] and x["best"].get("goals")), [])] or ([m["goal"]] if m.get("goal") else [])
    val = lambda c, v: stem(txt(v)) if c == SOURCE else txt(v)                                          # noqa: E731

    def best(b: Any, params: List[str], star: bool) -> List[str]:
        if not b:
            return ["—"] + [""] * (len(goals) - 1 + len(params))
        nums = [txt(o["value"]) for o in b["goals"]] if b.get("goals") else [txt(b["goal"])]
        return [("★ " if star else "") + nums[0], *nums[1:]] + [val(c, b["params"].get(c)) for c in params]
    params = list(next((x["best"]["params"] for x in m["each"] if x["best"]), {})) if goals else []
    hold, of, _b = S_["sv_missed_head"]
    head = [hold, of] if limits else [S_["sv_missed_all"]]                                              # (no limit: nothing "meets the limits")
    count = lambda x: [str(x["holding"]), str(x["sets"])] if limits else [str(x["sets"])]               # noqa: E731
    lead = S_["sv_missed_together"].format(list=" + ".join(L.get(c, c) for c in goals)) if len(goals) > 1 else ""
    p.say("%s %s" % (h, S_["sv_missed_h"].format(h=" + ".join(L.get(c, c) for c in m["holds"]))))
    if lead:
        p.say(lead)
    p.say(table([L.get(c, c) for c in m["holds"]] + head + [L.get(c, c) for c in goals + params],
                [[txt(x["at"][c]) for c in m["holds"]] + count(x) + (best(x["best"], params, True) if goals else []) for x in m["each"]]))
    if m.get("by_table"):                                 # each in each scenario, as beside the picture: no one best of a table over them
        mine = [c for c in params if c in m["params"]]
        p.say("%s %s" % (h, S_["sv_by_table_h"]))
        p.say(table([S_["sv_by_table"], *head, *([S_["sv_measured_at"], *(L.get(c, c) for c in goals + mine)] if goals else [])],
                    [[stem(t["table"]) if not k else "", *(count(t) if not k else [""] * len(head)),
                      *([", ".join("%s %s" % (L.get(c, c), txt(v)) for c, v in x["at"].items()), *best(x["best"], mine, x["star"])] if goals else [])]
                     for t in m["by_table"] for k, x in enumerate(t["each"] if goals else t["each"][:1])]))


def _pct(m: float, lim: Any) -> str:
    if not isinstance(lim, (int, float)) or not lim or not math.isfinite(m):
        return ""
    return " (%+.0f %%)" % (100.0 * m / abs(float(lim)))


def _sets_text(a: Dict[str, Any], i: int, params: List[str], L: Dict[str, str], among: List[int]) -> List[str]:
    from app.sweep_report import cell
    return [cell(a, k, i, among) for k in params]


def plain(p: Part, a: Dict[str, Any], q: Dict[str, Any], L: Dict[str, str], n: int, h: str, state: str = "", partly: Optional[Dict[str, Any]] = None, closest: Optional[List[int]] = None) -> None:
    """The first N plainly: their parameters, the goal, and each limit's distance - in the column's own numbers and as a
    share of the limit (a set that misses one: its −). `state`: the head's - "the best" only where it says there is one, "the
    closest" (`closest`: the conclusion's own order) only where none meets the limits; else what came back, each with where it was measured (`partly`)."""
    import numpy as np
    from app.sweep_report import cell
    S_ = p.S
    d = a["data"]
    conds = a.get("conditions") or []
    q_conds = q.get("conditions") or []
    params = [m["name"] for m in a["columns"] if m["group"] == "param" and not m.get("constant")]
    rank = np.asarray(d.get("#rank", np.full(len(d["#holds"]), np.nan)), dtype=float)
    holds = np.asarray(d["#holds"], dtype=float) > 0
    said = S_["sv_plain_lead_f" if flat(a) else "sv_plain_lead"] if conds else S_["sv_plain_lead_n"]
    title, where = "sv_plain_h" if state in ("ok", "luck", "") else "sv_so_far_h", False
    if np.isfinite(rank).any():
        order = [int(i) for i in np.argsort(np.where(np.isfinite(rank), rank, np.inf))[:n] if np.isfinite(rank[i])]
        lead = said
    elif holds.any():
        order = [int(i) for i in np.where(holds)[0][:n]]
        lead = said
    elif state != "none_holds" and "#goal" in d:          # nobody can be judged yet: what each gave, and where
        y = np.asarray(d["#goal"], dtype=float)
        up = next((m.get("direction") == "max" for m in a["columns"] if m["name"] == "#goal"), False)
        order = [int(i) for i in np.argsort(-y if up else y, kind="stable") if np.isfinite(y[i])][:n]
        title, where, lead = "sv_so_far_h", bool(partly), S_["sv_so_far_lead"]
    else:                                                 # none holds: the nearest misses, in the headline's own order
        title = "sv_closest_h"

        order = (closest or [])[:n]
        lead = S_["sv_plain_none"]
    if not order:
        return
    # several goals: each one's number - by the first alone, the first of the list reads as worse than the second
    goals = [m for m in a["columns"] if m["name"] == "#goal" or m["name"].startswith("#obj")]
    head = [S_["sv_plain_rank"]] + [L.get(k, k) for k in params] + [goal_head(m, a, p) for m in goals]
    shown = [k for k, cd in enumerate(conds) if "∈" not in cd["label"]]
    if where:
        from app.report_words import WORDS
        from svcore.sweep.conclude import worded
        head.append(S_["sv_measured"])
    head += [_limit(conds[k]["label"]) for k in shown]
    rows = []
    for r_, i in enumerate(order, 1):
        row = [str(r_)] + _sets_text(a, i, params, L, order)
        row += [cell(a, m["name"], i, order) for m in goals]
        if where:
            x = (partly or {}).get(str(i))
            row.append(worded(x["code"], x["args"], WORDS.get(p.lang) or WORDS["en"], "cc_") if x else "")
        for k in shown:
            m = float(d["#c%d.margin" % k][i])
            lim = q_conds[k].get("value") if k < len(q_conds) else None
            row.append("—" if not math.isfinite(m) else ("+" if m > 0 else "") + number(m) + _pct(m, lim))
        rows.append(row)
    p.say("%s %s" % (h, S_[title + "1" * (len(order) == 1)].format(n=len(order))))
    p.say(lead + (" " + S_["sv_plain_goals"].format(list=" + ".join(str(m["column"]) for m in goals)) if len(goals) > 1 else ""))
    p.say(table(head, rows))


FRONT = 40                                   # rows of the Pareto front(s) in the report


def pareto(p: Part, a: Dict[str, Any], q: Dict[str, Any], L: Dict[str, str], h: str) -> None:
    """several objectives: the sets on the front (that hold), each objective's value, the balanced one marked"""
    import numpy as np
    from app.sweep_report import cell
    S_ = p.S
    d = a["data"]
    front = (np.asarray(d["#pareto"], dtype=float) > 0) & (np.asarray(d["#holds"], dtype=float) > 0)
    idx = [int(i) for i in np.where(front)[0]]
    if not idx:
        return
    knee = np.asarray(d.get("#knee", np.zeros(len(front))), dtype=float) > 0
    first = np.asarray(d.get("#first", np.zeros(len(front))), dtype=float) > 0
    rank = np.asarray(d.get("#rank", np.full(len(front), np.nan)), dtype=float)
    # measured in different scenarios (evaluate.weighed): a front for each of them, said where - never one over all
    apart = next((m for m in a["columns"] if m["name"] == "#apart"), None)
    group = np.asarray(d["#apart"], dtype=float) if apart else np.zeros(len(front))
    idx.sort(key=lambda i: (group[i], rank[i] if np.isfinite(rank[i]) else np.inf))
    every = idx                                          # all of them while a page holds them; else the first of each front, and how many of how many
    if len(every) > FRONT:
        most = max(4, FRONT // len(set(group[every])))
        idx = [i for i in every if sum(group[j] == group[i] for j in every[:every.index(i)]) < most]
    at = lambda i: "; ".join(f"{k} {', '.join(f'{x:g}' if isinstance(x, float) else str(x) for x in v)}" for k, v in apart["at"][int(group[i])].items()) if apart else ""               # noqa: E731
    params = [m["name"] for m in a["columns"] if m["group"] == "param" and not m.get("constant")]
    objs = [m for m in a["columns"] if m["name"] == "#goal" or m["name"].startswith("#obj")]
    head = [""] + ([S_["sv_measured_at"]] if apart else []) + [L.get(k, k) for k in params] + [goal_head(m, a, p) for m in objs]
    rows = [["★" if first[i] else "◆" if knee[i] else ""] + ([at(i)] if apart else []) + _sets_text(a, i, params, L, idx) + [cell(a, m["name"], i, idx) for m in objs] for i in idx]
    p.say("%s %s" % (h, S_["sv_pareto_h"]))
    p.say(S_["sv_pareto_apart" if apart else "sv_pareto_lead" if int(front.sum()) != 1 else "sv_pareto_lead1"].format(n=int(front.sum()), h=" + ".join(apart["at"][0]) if apart else "")
          + (" " + S_["sv_pareto_star"] if any(first[i] for i in idx) else "") + (" " + S_["sv_pareto_knee"] if any(knee[i] and not first[i] for i in idx) else ""))
    p.say(table(head, rows))
    if len(idx) < len(every):
        said = [(sum(group[i] == k for i in idx), sum(group[i] == k for i in every), at(next(i for i in every if group[i] == k)) if apart else "") for k in sorted(set(group[every]))]
        p.say("*%s*" % " · ".join(S_["sv_first_at" + "1" * (n == 1)].format(at=w, n=n, of=of) if apart else S_["sv_first_of" + "1" * (n == 1)].format(n=n, of=of) for n, of, w in said))


def options_best(p: Part, req: Dict[str, Any], q: Dict[str, Any], L: Dict[str, str], h: str) -> None:
    """design choices: each branch at its own best tuning (svcore/sweep/options.answer_tree)"""
    from app.reportparts_base import fmt_column
    from svcore.sweep.naming import stem
    from svcore.sweep.evaluate import source_of
    from svcore.sweep.options import answer_tree
    S_ = p.S
    try:
        df = _table_df(str(req.get("id") or ""))
        r = answer_tree(df, q, top=1)
    except Exception as e:                               # a question it cannot answer per branch: said in place
        p.say("*%s*" % S_["sweep_gone"].format(e=getattr(e, "detail", None) or e))
        return
    src = source_of(df)

    def name(x: Dict[str, Any]) -> str:                    # (a table by its own name, not by the column that says which)
        return " / ".join(stem(v["value"]) if v["column"] == src else f"{v['column']}={v['value']}" for v in x["path"])
    leaves: List[Dict[str, Any]] = []
    none = lambda x: S_["sv_opts_no_value"].format(g=r["goal"]["column"]) if x["holding"] else S_["sv_opts_none"]         # noqa: E731

    def flat(ns: List[Dict[str, Any]]) -> None:
        for x in ns:
            if "children" in x:
                flat(x["children"])
            else:
                leaves.append(x)
    flat(r.get("children") or [])
    if r.get("where"):                                    # (each measured in some scenarios only: the best in each, none over all)
        say = lambda v: fmt_column([v])[0] if isinstance(v, (int, float)) else str(v)
        by = [[name(x), " · ".join(f"{k} {say(v)}" for k, v in e["at"].items()), " · ".join(f"{L.get(k, k)} {say(v)}" for k, v in (e["params"] or {}).items()) or none(e),
               ("★ " if e["star"] else "") + (" · ".join(f"{o['column']} {say(o['value'])}" for o in e["goals"]) if e.get("goals") else say(e["goal"])) if e["goal"] is not None else "—", *([f"{e['holding']} / {e['sets']}"] if r["conditions"] else [])] for x in leaves for e in x.get("each") or []]
        p.say("%s %s" % (h, S_["sv_opts_h"]))
        p.say(S_["sv_opts_lead_at"])
        p.say(table(S_["sv_opts_head_at"][:None if r["conditions"] else -1], by))
        return
    rows = []
    for x in leaves:
        b = x.get("best")
        if not b:
            rows.append([name(x), none(x), "—", "—", "—"])
            continue
        sets = " · ".join("%s %s" % (L.get(k, k), fmt_column([v])[0] if isinstance(v, (int, float)) else v) for k, v in b["params"].items() if v is not None and v == v)
        at = " · ".join("%s %s" % (L.get(y["column"], y["column"]), ", ".join(fmt_column([v])[0] if isinstance(v, (int, float)) else v for v in y["at"])) for y in b["left"] if y["at"])
        sets += f" ({at})" if at else ""
        worst = min((c["norm"] for c in b["conditions"] if c.get("norm") is not None), default=None)
        price = x.get("price")
        rows.append([("★ " if x["label"] == r.get("bestLeaf") else "") + name(x), sets,
                     " · ".join("%s %s" % (L.get(o["column"], o["column"]), fmt_column([o["value"]])[0]) for o in b["goals"]) if b.get("goals") else fmt_column([b["goal"]])[0] if b.get("goal") is not None else "—",
                     "%+.0f %%" % (100 * worst) if worst is not None else "—",
                     S_["sv_opts_elsewhere"] if x.get("apart") else fmt_column([price])[0] if isinstance(price, (int, float)) else "—"][:4 if r["goals"] else 5])
    p.say("%s %s" % (h, S_["sv_opts_h"]))
    p.say(" ".join([S_["sv_opts_lead"], *(S_["sv_opts_left"].format(c=L.get(c, c)) for c in r["unused"])]))
    p.say(table(S_["sv_opts_head"][:4 if r["goals"] else 5], [x[:4 if r["goals"] else 5] for x in rows]))


def _limit(label: str) -> str:
    return label.replace("<=", "≤").replace(">=", "≥")


def counts_said(a: Dict[str, Any], state: str, S_: Dict[str, Any]) -> str:
    """How many of how many, under the head and never against it: a number, no verdict of its own. Nothing meets the limits: the
    head says it, or that it is not known."""
    c = a["counts"]
    n, h, combos = int(c["sets"]), int(c["holding"]), int(c["combos"])
    if state in ("no_goal", "by_scenario", "nothing"):    # (its own line)
        return ""
    if not a.get("conditions"):
        h = int((a["data"]["#complete"] == 1).sum())      # ("ran in all 3 scenarios": those that did)
        return "" if not h else S_["sv_nolimits_f" if flat(a) else "sv_nolimits"].format(h=h, n=n, c=combos)
    if not h:
        return ""
    if c.get("unknown"):
        return counts_said({**a, "counts": {**c, "unknown": 0}}, state, S_) + " " + S_["sv_unknown1" if c["unknown"] == 1 else "sv_unknown"].format(k=c["unknown"])
    if c.get("where"):
        return S_["sv_hold_w"].format(h=h, n=n, c=combos, k=min(h, int(((a["data"]["#holds"] == 1) & (a["data"]["#complete"] == 1)).sum())))
    return S_[("sv_hold1" if h == 1 else "sv_hold") + ("_f" if flat(a) else "")].format(h=h, n=n, c=combos)


def goal_name(m: Dict[str, Any], a: Dict[str, Any], lang: str) -> str:
    """A goal's column by the name of what it holds (J5): the worst, the mean, the median of its runs - "miss" where it is one run."""
    from app.report_words import WORDS
    W = WORDS.get(lang) or WORDS["en"]
    name = str(m.get("column", ""))
    return name if a["counts"]["rows"] <= a["counts"]["sets"] else "%s %s" % (name, W["cc_judge_" + str(m.get("judge") or "worst")])


def goal_head(m: Dict[str, Any], a: Dict[str, Any], p: Part) -> str:
    return p.S["sv_plain_goal"].format(g=goal_name(m, a, p.lang), dir=p.S["sv_dir"][m.get("direction", "max")])


def _refused(p: Part, e: Exception) -> str:
    """Why there is no study across this column, in the report's language."""
    from app import sweep_transfer
    many = getattr(e, "too_many", None)
    return sweep_transfer.texts_of(p.lang)["tooMany"].format(**many) if many else p.S["sweep_gone"].format(e=getattr(e, "detail", None) or e)


def _across(p: Part, req: Dict[str, Any]) -> None:
    """TR1: the study across a column's values (app/sweep_transfer.py), as the Sweeps tab *Across a column* set it."""
    from app import sweep_transfer
    from app.report import ReportNeedsExtra
    from app.routes.sweeps_report import across_answer             # (its rows counted as Results counts them)
    spec = req["across"]
    if not ((req.get("question") or {}).get("goal") or {}).get("column"):
        p.say("*%s*" % p.S["sweep_no_goal"])
        return
    try:
        r = across_answer(str(req.get("id") or ""), {**(req.get("question") or {}), **(req.get("decision") or {})}, spec)
    except Exception as e:                               # a question it cannot answer: said in place
        p.say("*%s*" % _refused(p, e))
        return
    try:
        p.say(sweep_transfer.markdown(r, p.lang, spec.get("include"), figures=True, level=4, title=True, opts=spec))
    except ReportNeedsExtra as e:                        # no matplotlib: the tables without the figures
        p.say("*%s*" % e)
        p.say(sweep_transfer.markdown(r, p.lang, spec.get("include"), figures=False, level=4, title=True, opts=spec))


def _across_part(p: Part, req: Dict[str, Any], key: str) -> None:
    """TR5: the across report, or one of its parts (no heading, no note: the writer's words are around it)."""
    from app import sweep_transfer
    from app.report import ReportNeedsExtra
    from app.routes.sweeps_report import across_answer             # (its rows counted as Results counts them)
    spec = req.get("across") or {}
    if _has_across(req) and not ((req.get("question") or {}).get("goal") or {}).get("column"):
        p.say("*%s*" % p.S["sweep_no_goal"])
        return
    if not _has_across(req):
        p.say("*%s*" % p.S["sweep_no_across"])
        return
    if key and key not in sweep_transfer.PARTS:
        p.say("*%s*" % p.S["sweep_across_key"].format(k=key, known=", ".join(sweep_transfer.PARTS)))
        return
    if not key:
        _across(p, req)
        return
    try:
        r = across_answer(str(req.get("id") or ""), {**(req.get("question") or {}), **(req.get("decision") or {})}, spec)
    except Exception as e:
        p.say("*%s*" % _refused(p, e))
        return
    T = sweep_transfer.texts_of(p.lang, spec, r)
    try:
        body = sweep_transfer.piece(r, key, T, spec.get("colour") or None, figures=True)
    except ReportNeedsExtra as e:                        # no matplotlib: a table still, a figure said
        body = sweep_transfer.piece(r, key, T, spec.get("colour") or None, figures=False) or "*%s*" % e
    if body:
        p.say(body)


def _has_across(req: Dict[str, Any]) -> bool:
    """TR9: Across is set up - a column, or working assumptions (the question's `assume`)."""
    from svcore.sweep.transfer import spec_columns
    q = req.get("question") or {}
    roles, out = q.get("roles") or {}, set(q.get("removed") or [])
    # (of the study as it is now: a column that is not used any more is decided by no longer)
    return bool([c for c in spec_columns(q, req.get("across") or {}) if roles.get(c, "hold") in ("param", "hold") and c not in out])


def _table_df(tid: str):
    from app.routes.sweep import _get
    return _get(tid)["df"]


def _study(p: Part, req: Dict[str, Any], o: Dict, h: str, headed: bool = False) -> None:
    """The study file's answer, as its report told it (sweeps_common.report_html's sections, in Markdown)."""
    from app.routes.sweeps_common import StudyReq, study_of
    from svcore import sweeps_common
    S_ = p.S
    L: Dict[str, str] = req.get("labels") or {}

    def lab(k: str, **kw: Any) -> str:
        text = L.get(k, k)
        for a_, b in kw.items():
            text = text.replace("{" + a_ + "}", str(b))
        return text

    def e(x: Any) -> str:
        return "" if x is None else (f"{x:.6g}" if isinstance(x, float) else str(x))

    try:
        s = study_of(StudyReq(study=req.get("study"), study_path=req.get("study_path") or None))
    except Exception as ex:
        p.say("*%s*" % S_["sweep_gone"].format(e=getattr(ex, "detail", None) or ex))
        return
    try:
        result: Optional[Dict[str, Any]] = sweeps_common.rank(s) if len(s.tables) else None
    except sweeps_common.StudyError:
        result = None
    top = int(o.get("top") or 20)
    one = s.tables[0] if len(s.tables) == 1 else None

    from app.report_words import WORDS
    W = WORDS.get(p.lang) or WORDS["en"]

    def goal_said(o_: Any) -> str:                        # "smallest energy", in the report's language - never the file's "min energy"
        from svcore.objective import terms
        ts = terms(o_) or ([{"column": readable(o_.expr), "direction": o_.sense, "weight": 1}] if o_.expr else [])
        return " + ".join(S_["sv_goal_max" if t.get("direction") == "max" else "sv_goal_min"].format(c=t["column"]) + (f" ×{t.get('weight', 1):g}" if len(ts) > 1 else "") for t in ts)

    def setup() -> None:
        # the space as it was typed (`1:1:15, 18`), else its range; the scenarios beside the parameters (SM-E18)
        names = [x.name for x in s.shared] or list(s.search.params)
        rows: List[List[str]] = []
        for n in names:
            sp = s.search.params.get(n)
            typed = str((sp.extra.get("text") if sp else "") or "")
            if not typed and sp:
                typed = (", ".join(e(v) for v in sp.values) if sp.values else
                         " – ".join(x for x in (e(sp.min), e(sp.max)) if x) + (" · %s %s" % (lab("step"), e(sp.step)) if sp.step else ""))
            rows.append([n, lab("param"), typed])
        plan, given = s.start_plan(), studies.by_column(s, "assumed")
        for tid, sc in ((plan.scenarios if plan else {}) or {}).items():
            for n, vals in (sc or {}).items():
                if not any(r[0] == n for r in rows):
                    tb = next((x for x in s.tables if x.id == tid), None)          # (a working assumption is not a scenario it must hold in)
                    name = tb.rename.get(n, n) if tb else n
                    said, at = ", ".join(e(v) for v in vals), given.get(name, given.get(n))
                    rows.append([str(n), S_["sv_study_assumed" if at is not None or tb and n in (tb.extra.get("assume") or []) else "sv_study_scenario"],
                                 said if at is None else S_["sv_study_judged"].format(v=said, at=e(at))])
        p.say("%s %s\n\n%s" % (h, lab("setup"), table(["", "", S_["sv_study_values"]], rows) if rows else ""))
        if s.search.constraints:
            p.say("%s: `%s`" % (lab("constraints"), "; ".join(map(readable, s.search.constraints))))
        goals = [["" if t.name in ("", t.id) else t.id, t.name or t.id, goal_said(t.objective),
                  "; ".join(map(readable, t.constraints)), W.get(f"cc_judge_{t.aggregate or 'worst'}", e(t.aggregate))] for t in s.tables]
        if goals:
            p.say("%s %s\n\n%s" % (h, lab("tables") if one is None else lab("goal"), table(["", lab("table"), lab("goal"), lab("limits"), lab("over")], goals)))
        for t in s.tables:                                    # SM-E18: the weighted goal for a reader - shares and scales
            parts = goal_parts(t.objective)
            if parts:
                p.say(S_["sv_study_score"].format(t=t.name or t.id, list=" · ".join(
                    "%s %s %.0f %%%s" % ("↑" if x["direction"] == "max" else "↓", x["column"], 100 * x["share"],
                                         " (%s – %s)" % tuple(fmt_column(list(x["scale"]))) if x["scale"] else "") for x in parts)))
        lch = s.launcher
        if lch and lch.submit:                                # how it was run: the command as written, the strategy
            nx = s.next
            cmd = " ".join(str(x) for x in lch.submit)         # as a person reads it: the program, not how the app calls it
            for a_, b_ in (("{{study_cli}} wrap ", ""), ("{{study_dir}}/", ""), ("{{study_dir}}\\", ""), ("{{params_file}}", "<%s>" % S_["sv_params_file"]), ("{{results_file}}", "<%s>" % S_["sv_results_file"])):
                cmd = cmd.replace(a_, b_)
            words_of = {"results_dir": S_["sv_results_dir"], "param_pairs": S_["sv_param_pairs"], "run_index": S_["sv_run_number"], "param_count": S_["sv_param_count"]}
            cmd = re.sub(r"\{\{\s*([^{}]+?)\s*\}\}", lambda m: "<%s>" % words_of.get(m[1], m[1]), cmd)      # (in words: never the app's own names; an input by its own)
            how = S_["sv_strategy"].get(str(getattr(nx, "extra", {}).get("strategy") or ""), "")
            p.say(S_["sv_study_run"].format(cmd=cmd, how=how).rstrip(" ·("))
    p.say("%s %s" % (h, S_["sv_study_answer1"] if one is not None else lab("answer")))
    if not result or not result.get("rows"):
        p.say("*%s*" % lab("noAnswer"))
        if L.get("#hl"):
            p.hl("fail", 1.0, lab("noAnswer"))
    else:
        from app.reportparts_sweep_lead import lead
        from svcore.sweep.boss_page import my_conclusion
        from svcore.sweep.from_study import breaking, conclusion_of_study
        c = result["counts"]
        try:
            top_ = conclusion_of_study(s, result)
        except (sweeps_common.StudyError, OSError, ValueError):
            top_ = None
        if top_ and not headed:                               # the same head as every screen's; under it only numbers
            lead(p, top_, None, short=True, mine=my_conclusion(s), on=result.get("computed_on"))
        said = "" if not c["feasible"] else S_["sv_study_holds1"].format(n=c["feasible"], of=c["values"]) if one is not None else lab("holds", n=c["feasible"], of=c["values"])
        cmp = (result.get("monteCarlo") or {}).get("compare")
        if cmp:                                               # MC: the best against the runner-up, paired on the seeds
            key = {"better": "sv_study_mc_better", "cannot_tell": "sv_study_mc_cannot"}.get(cmp["verdict"], "sv_study_mc_few")
            said += " " + S_[key].format(n=cmp["n"], stat=result["monteCarlo"]["statistic"], lo=e(cmp["ci_low"]), hi=e(cmp["ci_high"]))
        if said:
            p.say(said.strip())
        if top_:
            _summary(p, L, top_["head"])
        def unknown(r: Dict[str, Any], tb: Dict[str, Any]) -> bool:       # a run gave no result, or was not sent: it fails nothing yet
            return bool(r["incomplete"]) or tb["status"] == "fail" and ((tb.get("failed") or {}).get("constraint") in ("failed", "not_run", "not run") or (tb.get("failed") or {}).get("code") == "no_value")
        # a table's column says what its number is: the goal, or the weighted score (1 = best)
        def what(tb: Dict[str, Any]) -> str:
            spec = next((x for x in s.tables if x.id == tb["id"]), None)
            g = S_["sv_study_score_col"] if tb.get("goal") else (goal_said(spec.objective) if spec else "")
            return g if one is not None and g else " · ".join(x for x in (str((spec.name if spec else "") or tb["id"]), g) if x)
        head = ["#", *[str(k) for k in result["shared"]], *[what(tb) for tb in result["tables"]]]
        ranked = [r for r in result["rows"] if r.get("rank")]
        shown = (ranked or result["rows"])[:top]                 # the ones that hold, best first; none holds: the first ones
        # R48-C5: a column the same way down (its decimals); a table's score only where it holds
        cols = [[r["rank"] or "" for r in shown]] + [fmt_column([r["values"].get(k) for r in shown]) for k in result["shared"]]
        for j in range(len(result["tables"])):
            flip = bool(result["tables"][j].get("goal"))      # a weighted score: as Results says it, 1 = the best on every output
            sc = fmt_column([(1 - r["tables"][j]["score"] if flip else r["tables"][j]["score"]) if r["tables"][j]["status"] == "pass" else None for r in shown])
            cols.append([sc[i] if r["tables"][j]["status"] == "pass" else lab("notRun") if r["tables"][j]["status"] == "not_run" else S_["sv_not_known"] if unknown(r, r["tables"][j]) else lab("fails")
                         for i, r in enumerate(shown)])
        body = [[str(col[i]) for col in cols] for i in range(len(shown))]
        p.say(table(head, body))
        why: Dict[str, int] = {}                             # SM-E18: what the failing ones fail on
        for r in result["rows"]:
            for tb in r["tables"]:
                f = tb.get("failed") or {}
                if tb["status"] == "fail" and f.get("constraint") and not unknown(r, tb):
                    why[str(f["constraint"])] = why.get(str(f["constraint"]), 0) + 1
        failing = breaking(s) or {"n": sum(why.values()), "limits": list(why.items())}      # (one table: every limit it breaks, not the first of them)
        if failing["n"] and failing["limits"]:
            p.say(S_["sv_study_fails"].format(n=failing["n"], list=" · ".join("`%s` %d" % (x, k) for x, k in sorted(failing["limits"], key=lambda kv: -kv[1])[:3])))
        if len(result["rows"]) > len(shown):
            p.say("*%s*" % lab("more", n=len(result["rows"]) - len(shown)))
    if not o.get("table"):
        setup()
        if not s.history:
            p.say("%s %s\n\n*%s*" % (h, lab("rounds"), lab("noRounds")))
        else:
            off = studies.round_choice(s, "not_counted")
            notes = studies.round_notes(s)
            rr = [["%d (%s)" % (rd.round, S_["sv_not_counted"]) if rd.round in off else str(rd.round), e(str(rd.date or "").replace("T", " ")[:16]), str(len(rd.proposals)), str(sum(1 for x in rd.proposals if x.state == "done")),
                   str(sum(1 for x in rd.proposals if x.state == "failed") or ""), *([e(notes.get(rd.round, ""))] if notes else [])] for rd in s.history]
            p.say("%s %s\n\n%s" % (h, lab("rounds"), table([lab("round"), lab("date"), lab("runs"), lab("done"), S_["sv_study_failed"], *([S_["sv_note"]] if notes else [])], rr)))
