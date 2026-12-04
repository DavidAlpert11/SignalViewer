"""The report's `[[sweep]]` part (COH-5, owner 2026-12-01: one way to make a report): the Sweeps area's answer in the
one report document - the active table's (its question, how the answer was reached, the journal, the best parameter
sets, the figures, where it comes from) or, with a study file open, the study's (its set-up, each table's goal, the
shared answer, the rounds). The numbers and figures are those the Sweeps reports made (app/sweep_report.py,
svcore/sweeps_common.py); the page sends what only it knows, already in the report's language, in the part item's
`sweep` (frontend/src/sweeps/reportPart.ts). Figures go in as pictures, so the page, PDF and Word all draw them.
"""
import base64
from typing import Any, Dict, List, Optional

from app.reportparts_base import Part, table


def _picture(title: str, png: bytes) -> str:
    alt = (title or "figure").replace("[", "(").replace("]", ")")
    return "![%s](data:image/png;base64,%s)" % (alt, base64.b64encode(png).decode("ascii"))


def sweep(p: Part, data: Optional[Dict[str, Any]], o: Dict, arg: str = "") -> None:
    S_ = p.S
    if not data or not (data.get("table") or data.get("study")):
        p.say("*%s*" % S_["sweep_none"])
        return
    words = arg.split()
    if words and words[0].lower() == "across":           # TR5: [[sweep across]] / [[sweep across KEY]] - one part of it
        _across_part(p, data.get("table") or {}, words[1].lower() if len(words) > 1 else "")
        return
    if data.get("study"):
        _study(p, data["study"], o)
    if data.get("table"):
        _table(p, data["table"], o)


def _table(p: Part, req: Dict[str, Any], o: Dict) -> None:
    """The active table's answer, as the Sweeps report told it (sweep_report.build's sections, in Markdown)."""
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
    if req.get("notes"):
        p.say(str(req["notes"]))
    if req.get("summary"):
        p.say(table([L.get("#what", ""), L.get("#value", "")], [[str(a_), str(b)] for a_, b in req["summary"]]))
    holding, sets = int(a["counts"]["holding"]), int(a["counts"]["sets"])
    if L.get("#hl"):
        p.hl("info" if holding else "fail", 1.0 if not holding else 0.2, L["#hl"].replace("{h}", str(holding)).replace("{n}", str(sets)))
    if not only_table:
        for sec in req.get("sections") or []:
            items = [str(x) for x in sec.get("items") or []]
            if items:
                p.say("### %s\n\n%s" % (sec.get("title") or "", "\n".join("- " + x.replace("\n", " ") for x in items)))
        try:
            figs = sweep_report.figures(prepared, req.get("question") or {}, a, {**req, "format": "docx"})
        except ReportNeedsExtra as e:                    # no matplotlib: the part without its figures, said so
            figs = []
            p.say("*%s*" % e)
        for _key, title, png in figs:
            p.say("### %s\n\n%s" % (title, _picture(title, png)) if title else _picture("", png))
    if not only_table and req.get("across") and (req["across"] or {}).get("column"):
        _across(p, req)
    if inc.get("table", True):
        head, rows = sweep_report.table(a, req.get("columns") or [], L, top, sweep_report.rows_of(a, req))
        p.say("### %s\n\n%s" % (L.get("#best", ""), table(head, rows)) if rows else "### %s\n\n*%s*" % (L.get("#best", ""), S_["sweep_no_sets"]))
    if not only_table and inc.get("provenance", True):
        p.say("### %s\n\n%s" % (L.get("#provenance", ""), "\n".join("- " + x for x in provenance(str(req.get("id"))))))


def _across(p: Part, req: Dict[str, Any]) -> None:
    """TR1: the study across a column's values (app/sweep_transfer.py), as the Sweeps tab *Across a column* set it."""
    from app import sweep_transfer
    from app.report import ReportNeedsExtra
    from svcore.sweep.transfer import transfer
    spec = req["across"]
    try:
        r = transfer(_table_df(str(req.get("id") or "")), req.get("question") or {}, str(spec["column"]),
                     anchors=spec.get("anchors") or None, top=int(spec.get("top") or 1), robust=spec.get("robust", True) is not False)
    except Exception as e:                               # a question it cannot answer: said in place
        p.say("*%s*" % p.S["sweep_gone"].format(e=e))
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
    from svcore.sweep.transfer import transfer
    spec = req.get("across") or {}
    if not spec.get("column"):
        p.say("*%s*" % p.S["sweep_no_across"])
        return
    if key and key not in sweep_transfer.PARTS:
        p.say("*%s*" % p.S["sweep_across_key"].format(k=key, known=", ".join(sweep_transfer.PARTS)))
        return
    if not key:
        _across(p, req)
        return
    try:
        r = transfer(_table_df(str(req.get("id") or "")), req.get("question") or {}, str(spec["column"]),
                     anchors=spec.get("anchors") or None, top=int(spec.get("top") or 1), robust=spec.get("robust", True) is not False)
    except Exception as e:
        p.say("*%s*" % p.S["sweep_gone"].format(e=getattr(e, "detail", None) or e))
        return
    T = sweep_transfer.texts_of(p.lang, spec)
    try:
        body = sweep_transfer.piece(r, key, T, spec.get("colour") or None, figures=True)
    except ReportNeedsExtra as e:                        # no matplotlib: a table still, a figure said
        body = sweep_transfer.piece(r, key, T, spec.get("colour") or None, figures=False) or "*%s*" % e
    if body:
        p.say(body)


def _table_df(tid: str):
    from app.routes.sweep import _get
    return _get(tid)["df"]


def _study(p: Part, req: Dict[str, Any], o: Dict) -> None:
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
    if not o.get("table"):
        names = [x.name for x in s.shared] or list(s.search.params)
        rows: List[List[str]] = []
        for n in names:
            sp = s.search.params.get(n)
            rows.append([n, e(sp.min if sp else None), e(sp.max if sp else None), e(sp.step if sp else None)])
        p.say("### %s\n\n%s" % (lab("setup"), table([lab("param"), "min", "max", lab("step")], rows) if rows else ""))
        if s.search.constraints:
            p.say("%s: `%s`" % (lab("constraints"), "; ".join(s.search.constraints)))
        goals = [[t.id, t.name or t.id, (f"{'min' if t.objective.sense == 'min' else 'max'} {t.objective.expr}" if t.objective.expr else ""),
                  "; ".join(t.constraints), e(t.aggregate)] for t in s.tables]
        if goals:
            p.say("### %s\n\n%s" % (lab("tables"), table(["", lab("table"), lab("goal"), lab("limits"), lab("over")], goals)))
    p.say("### %s" % lab("answer"))
    if not result or not result.get("rows"):
        p.say("*%s*" % lab("noAnswer"))
        if L.get("#hl"):
            p.hl("fail", 1.0, lab("noAnswer"))
    else:
        c = result["counts"]
        p.say(lab("holds", n=c["feasible"], of=c["values"]))
        if L.get("#hl"):
            p.hl("info" if c["feasible"] else "fail", 0.2 if c["feasible"] else 1.0, L["#hl"].replace("{h}", str(c["feasible"])).replace("{n}", str(c["values"])))
        head = ["#", *[str(k) for k in result["shared"]], *[str(t["id"]) for t in result["tables"]]]
        body = []
        for r in result["rows"][:top]:
            cells = [e(r["rank"] or ""), *[e(r["values"].get(k)) for k in result["shared"]]]
            for x in r["tables"]:
                cells.append(e(x["score"]) if x["status"] == "pass" else lab("notRun") if x["status"] == "not_run" else lab("fails"))
            body.append(cells)
        p.say(table(head, body))
        if len(result["rows"]) > top:
            p.say("*%s*" % lab("more", n=len(result["rows"]) - top))
    if not o.get("table"):
        if not s.history:
            p.say("### %s\n\n*%s*" % (lab("rounds"), lab("noRounds")))
        else:
            rr = [[str(rd.round), e(rd.date), str(len(rd.proposals)), str(sum(1 for x in rd.proposals if x.state == "done"))] for rd in s.history]
            p.say("### %s\n\n%s" % (lab("rounds"), table([lab("round"), lab("date"), lab("runs"), lab("done")], rr)))
