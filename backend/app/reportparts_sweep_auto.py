"""AR 4: `[[sweep auto]]` - a Sweeps results table's automatic report, with no question asked (svcore/sweep/auto.py has
the numbers): the answer first (the best set by its worst case over the scenarios, the failures), then the table, what
moves each result, the failures, the sets that hold up and what to try next. Also `[[sweep]]` on a table whose study
has no goal and no limit yet. The figures go in as pictures, so the page, PDF and Word all draw them."""
from typing import Any, Dict, List, Optional

import numpy as np

from app.reportparts_base import PALETTE, Part, fmt, table

NOT_YET = ("few", "few_1", "chance")
W: Dict[str, Dict[str, Any]] = {
    "en": {
        "src": "*From {src}.*", "lead": "**{rows} runs: {sets} × {scen}.**", "lead_flat": "**{rows} runs, {sets}.**",
        "n_sets": ["1 combination", "{n} combinations"], "n_scen": ["1 scenario", "{n} scenarios"],
        "best": "The best combination by its worst case over the scenarios: **{set}** - {worst}{fail}.",
        "best_flat": "The best combination: **{set}** - {worst}{fail}.",
        "at_most": "{c} at most {v}", "at_least": "{c} at least {v}",
        "never": "; none of its runs failed ({f})", "fails": "; {p} of its runs failed ({f})",
        "fail_lead": "{c}: {k} of {n} runs ({p}){where}.", "fail_where": ", most where {i} = {v} ({p})",
        "h_table": "The table", "h_moves": "What moves each result", "h_fail": "Failures", "h_sets": "The best combinations",
        "h_next": "What to try next",
        "params": "Parameters (what is chosen): {list}.", "holds": "Scenarios (what must be held across): {list}.",
        "outs": "Results: {list}.", "fail_out": "{c} (a failure: {how})", "how_fail": "1 = failed", "how_ok": "0 = failed",
        "n_vals": "{n} values", "guessed": "The roles are Sweeps' guess from the table - correct them in Sweeps (the column's role) and make the report again.",
        "grid_full": "Every combination of the inputs was run{times} ({c} of {f}).", "grid_part": "{c} of the {f} combinations of the inputs were run{times}.",
        "times1": " once", "timesN": ", each about {n} times",
        "missing": "{n} runs have no result at all (left out of the numbers below).", "constant": "The same value in every run (nothing to compare): {list}.",
        "moves_intro": "The share of each result's spread one input explains alone (the spread of its means per value over the whole spread); *together* is what the inputs do in combination, and noise.",
        "moves_head": ["Result", "Moved most by", "Then", "Then", "Chosen / conditions", "Together"],
        "chosen_cond": "{a} / {b}",
        "hl_cond": "{c}: moved most by {i} ({p}) - a scenario: no combination removes it, only withstands it",
        "hl_param": "{c}: moved most by {i} ({p})",
        "fig_effects": "Each result against what moves it most: the mean per value (line) and the least to the most (band).",
        "fig_fail": "{c}: the share of runs that failed per value of {i}.",
        "fail_head": ["Value of {i}", "Runs", "Failed"],
        "dir_note": "Smaller is better for {lo}{hi} - guessed from the names; set a goal and limits in Sweeps for a decision of your own.",
        "dir_hi": "; larger for {list}",
        "sets_intro": "Each combination's worst case over the scenarios it was run in, ranked by {c}{f}:",
        "rank_fail": " (those that failed last)",
        "sets_fail": "Failed",
        "pareto": "{p} of the {n} combinations are on the front: none of the others beats one of them on every result - the choice between them is a trade-off.",
        "never_n": "{k} of the {n} combinations never failed in any scenario.",
        "gaps": "{m} of the {f} combinations of the inputs were never run - Sweeps ▸ Run proposes where to fill in.",
        "next_none": "Nothing stands out: the best combination is inside the ranges tried and the grid is complete.",
        "no_dir": "No result's direction is known from its name (an error, a time, an energy - smaller is better): set a goal in Sweeps to rank the combinations.",
        "none": "*The table has no parameter column and no result column to read.*",
        "answer": "the best combination by its worst case: {set} ({worst})",
        # SF-1: with no scenario there is no worst case over anything
        "answer_flat": "the best combination: {set} ({worst})", "h_sets_flat": "The best combinations", "sets_intro_flat": "The combinations ranked by {c}{f}:",
        "never_flat": "{k} of the {n} combinations never failed.",
        "is_v": "{c} {v}",
        # SF-1: what could not be judged, and what to do about it - never "all is well"
        "cannot_params": "**Nothing here was judged: no column was recognised as a parameter** (a value someone chooses). So this report does not say which "
                         "set is best, or whether the ranges tried are enough. What to do: in Sweeps ▸ Columns and goal, mark each column that is chosen as a "
                         "parameter and make the report again; on the command line, `signalviewer-cli sweep TABLE --role COLUMN=param --goal COLUMN` ranks the combinations.",
        "cannot_params_hl": "nothing was judged: no column of the table was recognised as a parameter",
        "cannot_outputs": "**Nothing here was judged: no column of numbers was recognised as a result.** What to do: in Sweeps ▸ Columns and goal, mark what "
                          "was measured as an output and make the report again; on the command line, `--role COLUMN=output`.",
        "cannot_outputs_hl": "nothing was judged: no column of the table was recognised as a result",
        "cannot_dir": "**The combinations were not ranked:** no result's name says whether smaller or larger is better. What to do: choose what to optimise in "
                      "Sweeps ▸ Columns and goal and make the report again; on the command line, `--goal COLUMN:min` (or `:max`).",
        "cannot_dir_hl": "the combinations were not ranked: no result's name says whether smaller or larger is better",
        "sampled": "The inputs were sampled over their ranges, not run as a grid of values.",
        "next_none_end": "Nothing stands out in these runs.",
        "next_none_s": "Nothing stands out: the best combination is inside the ranges tried.",
        "next_ask": "First say what the columns are (above): what to try next follows from it.",
        "part_none": "None of the {n} combinations ({p}) ran at every value of {h}, so there is no one best combination over all of them. The best at each, by {c}:",
        "part_some": "{k} of the {n} combinations ({p}) did not run at every value of {h}: they are not ranked here.",
        "part_hl": "no one best combination: none of the {n} combinations ({p}) ran at every value of {h}; the best at each is listed",
        "part_runs": "Runs", "part_ge": "none finished",
        "part_lead": "**{rows} runs: {sets} at {scen}, not every combination at each.**",
        "part_next": "The best at each value of {h} were not all run at the others: run them there, and one best combination can be named.",
    },
    "he": {
        "src": "*מתוך {src}.*", "lead": "**{rows} ריצות: {sets} × {scen}.**", "lead_flat": "**{rows} ריצות, {sets}.**",
        "n_sets": ["צירוף אחד", "{n} צירופים"], "n_scen": ["תרחיש אחד", "{n} תרחישים"],
        "best": "הצירוף הטוב ביותר לפי המקרה הגרוע שלו בכל התרחישים: **{set}** - {worst}{fail}.",
        "best_flat": "הצירוף הטוב ביותר: **{set}** - {worst}{fail}.",
        "at_most": "{c} לכל היותר {v}", "at_least": "{c} לפחות {v}",
        "never": "; אף ריצה שלו לא נכשלה ({f})", "fails": "; {p} מהריצות שלו נכשלו ({f})",
        "fail_lead": "{c}: {k} מתוך {n} ריצות ({p}){where}.", "fail_where": ", בעיקר כש-{i} = {v} ({p})",
        "h_table": "הטבלה", "h_moves": "מה מזיז כל תוצאה", "h_fail": "כשלים", "h_sets": "הצירופים הטובים ביותר", "h_next": "מה לנסות עכשיו",
        "params": "פרמטרים (מה שבוחרים): {list}.", "holds": "תרחישים (מה שצריך לעמוד בו): {list}.",
        "outs": "תוצאות: {list}.", "fail_out": "{c} (כשל: {how})", "how_fail": "1 = נכשל", "how_ok": "0 = נכשל",
        "n_vals": "{n} ערכים", "guessed": "התפקידים הם הניחוש של Sweeps מתוך הטבלה - אפשר לתקן אותם ב-Sweeps (התפקיד של העמודה) ולהפיק את הדוח מחדש.",
        "grid_full": "כל צירוף של הקלטים הורץ{times} ({c} מתוך {f}).", "grid_part": "{c} מתוך {f} הצירופים של הקלטים הורצו{times}.",
        "times1": " פעם אחת", "timesN": ", כל אחד בערך {n} פעמים",
        "missing": "ל-{n} ריצות אין תוצאה בכלל (לא נכללו במספרים שלהלן).", "constant": "אותו ערך בכל הריצות (אין מה להשוות): {list}.",
        "moves_intro": "החלק מהפיזור של כל תוצאה שקלט אחד מסביר לבדו (הפיזור של הממוצעים לפי ערך מתוך כל הפיזור); *יחד* הוא מה שהקלטים עושים בצירוף, ורעש.",
        "moves_head": ["תוצאה", "מוזזת בעיקר על ידי", "אחריו", "אחריו", "נבחר / תנאים", "יחד"],
        "chosen_cond": "{a} / {b}",
        "hl_cond": "{c}: מוזזת בעיקר על ידי {i} ({p}) - תרחיש: אף צירוף לא מבטל אותו, רק מתמודד איתו",
        "hl_param": "{c}: מוזזת בעיקר על ידי {i} ({p})",
        "fig_effects": "כל תוצאה מול מה שמזיז אותה הכי הרבה: הממוצע לפי ערך (קו) והטווח מהקטן לגדול (רצועה).",
        "fig_fail": "{c}: החלק מהריצות שנכשלו לפי ערך של {i}.",
        "fail_head": ["ערך של {i}", "ריצות", "נכשלו"],
        "dir_note": "קטן יותר עדיף ב-{lo}{hi} - ניחוש לפי השמות; הגדירו מטרה וגבולות ב-Sweeps להחלטה משלכם.",
        "dir_hi": "; גדול יותר ב-{list}",
        "sets_intro": "המקרה הגרוע של כל צירוף בכל התרחישים שבהם הורץ, מדורג לפי {c}{f}:",
        "rank_fail": " (אלה שנכשלו אחרונים)",
        "sets_fail": "נכשל",
        "pareto": "{p} מתוך {n} הצירופים על החזית: אף אחד מהאחרים לא עדיף על אחד מהם בכל התוצאות - הבחירה ביניהם היא פשרה.",
        "never_n": "{k} מתוך {n} הצירופים לא נכשלו באף תרחיש.",
        "gaps": "{m} מתוך {f} הצירופים של הקלטים לא הורצו מעולם - מעטפות ריצה ▸ הרצה מציע איפה להשלים.",
        "next_none": "שום דבר לא בולט: הצירוף הטוב ביותר בתוך הטווחים שנוסו והרשת שלמה.",
        "no_dir": "לאף תוצאה אין כיוון שידוע מהשם שלה (שגיאה, זמן, אנרגיה - קטן יותר עדיף): הגדירו מטרה ב-Sweeps כדי לדרג את הצירופים.",
        "none": "*בטבלה אין עמודת פרמטר ואין עמודת תוצאה לקרוא.*",
        "answer": "הצירוף הטוב ביותר לפי המקרה הגרוע שלו: {set} ({worst})",
        "answer_flat": "הצירוף הטוב ביותר: {set} ({worst})", "h_sets_flat": "הצירופים הטובים ביותר", "sets_intro_flat": "הצירופים מדורגים לפי {c}{f}:",
        "never_flat": "{k} מתוך {n} הצירופים לא נכשלו אף פעם.",
        "is_v": "{c} {v}",
        "cannot_params": "**שום דבר כאן לא נשפט: אף עמודה לא זוהתה כפרמטר** (ערך שבוחרים). לכן הדוח לא אומר איזה צירוף הכי טוב, ולא אם הטווחים שנוסו "
                         "מספיקים. מה עושים: במעטפות ריצה ▸ עמודות ומטרה מסמנים כל עמודה שבוחרים כפרמטר ומפיקים את הדוח מחדש; "
                         "בשורת הפקודה, `signalviewer-cli sweep TABLE --role COLUMN=param --goal COLUMN` מדרג את הצירופים.",
        "cannot_params_hl": "שום דבר לא נשפט: אף עמודה בטבלה לא זוהתה כפרמטר",
        "cannot_outputs": "**שום דבר כאן לא נשפט: אף עמודת מספרים לא זוהתה כתוצאה.** מה עושים: במעטפות ריצה ▸ עמודות ומטרה מסמנים את מה שנמדד "
                          "כפלט ומפיקים את הדוח מחדש; בשורת הפקודה, `--role COLUMN=output`.",
        "cannot_outputs_hl": "שום דבר לא נשפט: אף עמודה בטבלה לא זוהתה כתוצאה",
        "cannot_dir": "**הצירופים לא דורגו:** השם של אף תוצאה לא אומר אם קטן או גדול עדיף. מה עושים: בוחרים מה לשפר במעטפות ריצה ▸ עמודות ומטרה "
                      "ומפיקים את הדוח מחדש; בשורת הפקודה, `--goal COLUMN:min` (או `:max`).",
        "cannot_dir_hl": "הצירופים לא דורגו: השם של אף תוצאה לא אומר אם קטן או גדול עדיף",
        "sampled": "הקלטים נדגמו על פני הטווחים שלהם, ולא הורצו כרשת של ערכים.",
        "next_none_end": "שום דבר לא בולט בריצות האלה.",
        "next_none_s": "שום דבר לא בולט: הצירוף הטוב ביותר בתוך הטווחים שנוסו.",
        "next_ask": "קודם אומרים מה העמודות (למעלה): מה לנסות עכשיו נגזר מזה.",
        "part_none": "אף אחד מ-{n} הצירופים של {p} לא נבדק בכל הערכים של {h}, ולכן אין צירוף אחד שהוא הטוב ביותר בכולם. הטוב ביותר בכל ערך, לפי {c}:",
        "part_some": "{k} מתוך {n} הצירופים של {p} לא נבדקו בכל הערכים של {h}, ולכן אינם מדורגים כאן.",
        "part_hl": "אין צירוף אחד שהוא הטוב ביותר: אף אחד מ-{n} הצירופים של {p} לא נבדק בכל הערכים של {h}; הטוב ביותר בכל ערך מופיע ברשימה",
        "part_runs": "ריצות", "part_ge": "אף ריצה לא הסתיימה",
        "part_lead": "**{rows} ריצות: {sets} ב-{scen}, לא כל צירוף בכולם.**",
        "part_next": "הטובים ביותר בכל ערך של {h} לא נבדקו כולם בערכים האחרים: אחרי שיורצו גם שם, אפשר יהיה לומר איזה צירוף אחד הוא הטוב ביותר.",
    },
}


def _n(w: Dict, key: str, n: int) -> str:
    one, many = w[key]
    return one if n == 1 else many.format(n=n)


def _pct(v: float) -> str:
    return "%.0f %%" % (v * 100) if v >= 0.095 or v == 0 else "%.1f %%" % (v * 100)


def _v(v: Any) -> str:
    return fmt(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else str(v)


def auto(p: Part, df, roles: Dict[str, str], guessed: bool, o: Dict, src: str = "") -> None:
    from app.report_words import WORDS
    from svcore.sweep.auto import analyse
    from svcore.sweep.conclude import worded
    lang = p.lang if p.lang in W else "en"
    w = W[lang]
    a = analyse(df, roles)
    if not a["params"] and not a["outputs"]:
        p.say(w["none"])
        return
    sets = a["sets"]
    fails = a["failures"]
    told = [(x, worded(x["code"], x["args"], WORDS[lang], "cc_")) for x in a["said"]]
    h = "#" * min(6, max(2, p.level + 1)) + " "        # its sections one level under where it sits (a report of tables: ##)
    # ---- the answer first
    if src:                                             # which table: a report may hold several
        p.say(w["src"].format(src=src))
    if o.get("headed") and sets:                        # the question's own head stands above: nothing here is judged again
        sets = {**sets, "best": [], "each": [], "whole": sets["count"]}
    if sets:
        scen = sets["scenarios"]
        p.say((w["part_lead"] if sets["whole"] < sets["count"] else w["lead"] if scen > 1 else w["lead_flat"]).format(rows=a["rows"], sets=_n(w, "n_sets", sets["count"]), scen=_n(w, "n_scen", scen)))
    # SF-1: a table whose parameters (or results) were not found was reported as "nothing out of the ordinary"
    first_cannot = next((c for c in ("params", "outputs", "direction") if c in a["cannot"]), "")
    if first_cannot and not o.get("headed"):
        key = {"params": "cannot_params", "outputs": "cannot_outputs", "direction": "cannot_dir"}[first_cannot]
        p.say(w[key])
        p.hl("warn", 20.0, w[key + "_hl"], key="sweep:cannot")
    names_p = " + ".join(d["name"] for d in a["params"])
    names_h = " + ".join(d["name"] for d in a["holds"])
    flat = not (sets and sets["scenarios"] > 1)          # (one scenario: no worst case over anything)
    if sets and sets["whole"] < sets["count"]:          # C4: not every set ran in every scenario
        if sets["whole"]:
            p.say(w["part_some"].format(k=sets["count"] - sets["whole"], n=sets["count"], p=names_p, h=names_h))
        elif sets["each"]:
            p.say(w["part_none"].format(n=sets["count"], p=names_p, h=names_h, c=sets["primary"]))
            ps = [d["name"] for d in a["params"]]
            hs = [d["name"] for d in a["holds"]]
            star = ("★ " if len(sets["each"]) > 1 else "")
            p.say(table(hs + [w["part_runs"]] + ps + [sets["primary"]],
                        [[_v(x["at"][k]) for k in hs] + [str(x["runs"])] + ([_v(x["values"][k]) for k in ps] + [star + fmt(x["best"])] if x["values"]
                                                                            else [""] * len(ps) + [w["part_ge"]]) for x in sets["each"]]))
            p.hl("info", 0.6, w["part_hl"].format(n=sets["count"], p=names_p, h=names_h), key="sweep:best")
            p.highlights[-1]["lead"] = True
    if sets and sets["best"]:
        b = sets["best"][0]
        dirs = {d["name"]: d.get("direction") for d in a["outputs"]}
        one_run = flat and b["runs"] == 1               # one run: its values, not a bound over several
        bound = lambda c: w["is_v" if one_run else "at_most" if dirs.get(c) == "min" else "at_least"]      # noqa: E731
        worst = ", ".join(bound(c).format(c=c, v=fmt(v)) for c, v in b["worst"].items())
        fail = ""
        if fails:
            f0 = fails[0]["name"]
            fail = w["never"].format(f=f0) if b["failRate"] == 0 else w["fails"].format(f=f0, p=_pct(b["failRate"]))
        name = " · ".join("%s %s" % (k, _v(v)) for k, v in b["values"].items() if v is not None and v == v)
        p.say(w["best_flat" if flat else "best"].format(set=name, worst=worst or "—", fail=fail))
        for x, t in told:                               # not yet the answer: said with it, not among the tips
            if x["code"] in NOT_YET:
                p.say(t)
        first = next(iter(b["worst"].items()), None)
        p.hl("info", 0.6, w["answer_flat" if flat else "answer"].format(set=name, worst=bound(first[0]).format(
            c=first[0], v=fmt(first[1])) if first else "—"), key="sweep:best")
        p.highlights[-1]["lead"] = True
        p.fact("best", name, 70)
    for f in fails:
        top = f["where"][0] if f["where"] else None
        hi = max(top["per"], key=lambda x: x["rate"]) if top and top["per"] else None
        where = w["fail_where"].format(i=top["input"], v=_v(hi["value"]), p=_pct(hi["rate"])) if top and hi and top["spread"] > 0 else ""
        line = w["fail_lead"].format(c=f["name"], k=f["count"], n=a["rows"], p=_pct(f["rate"]), where=where)
        if f["count"]:
            if "answer" not in p.doc_parts:              # [[answer]] says it already above
                p.say(line)
            p.hl("warn", 3.0 + f["rate"] * 10, line.rstrip("."))
    p.fact("runs", str(a["rows"]), 1)
    if sets:
        p.fact("sets", str(sets["count"]), 2)
        if sets["scenarios"]:
            p.fact("scen", str(sets["scenarios"]), 3)
    # ---- the table
    p.say(h + w["h_table"])

    def col(d: Dict) -> str:
        if "values" in d and len(d["values"]) <= 5:
            return "%s (%s)" % (d["name"], ", ".join(_v(v) for v in d["values"]))
        rng = " %s – %s" % (fmt(d["lo"]), fmt(d["hi"])) if "lo" in d else ""
        return "%s (%s%s)" % (d["name"], w["n_vals"].format(n=d["distinct"]), ":" + rng if rng else "")
    if a["params"]:
        p.say(w["params"].format(list=", ".join(col(d) for d in a["params"])))
    if a["holds"]:
        p.say(w["holds"].format(list=", ".join(col(d) for d in a["holds"])))
    if a["outputs"]:
        p.say(w["outs"].format(list=", ".join(w["fail_out"].format(c=d["name"], how=w["how_ok" if d.get("failOn") == 0 else "how_fail"]) if d.get("failure") else d["name"]
                                              for d in a["outputs"])))
    g = a["grid"]
    if g:
        times = w["times1"] if g["repeats"] < 1.05 else w["timesN"].format(n=fmt(g["repeats"]))
        p.say(w["grid_full" if g["combos"] >= g["full"] else "grid_part"].format(c=g["combos"], f=g["full"], times=times))
    elif a["params"] and a["sampled"]:
        p.say(w["sampled"])
    if a["missing"]:
        p.say(w["missing"].format(n=a["missing"]))
        p.hl("warn", 1.5, w["missing"].format(n=a["missing"]).rstrip("."))
    if a["constant"]:
        p.say(w["constant"].format(list=", ".join(a["constant"])))
    if guessed:
        p.say("*%s*" % w["guessed"])
    # ---- what moves each result
    drv = a["drivers"]
    if drv:
        p.say(h + w["h_moves"])
        p.say(w["moves_intro"])
        rows = []
        for c, d in drv.items():
            sh = d["shares"]
            cells = ["%s %s" % (s["input"], _pct(s["share"])) for s in sh[:3]] + [""] * (3 - min(3, len(sh)))
            chosen = sum(s["share"] for s in sh if s["kind"] == "param")
            cond = sum(s["share"] for s in sh if s["kind"] == "hold")
            rows.append([c] + cells + [w["chosen_cond"].format(a=_pct(chosen), b=_pct(cond)), _pct(d["together"])])
            if sh:
                top = sh[0]
                p.hl("info", 0.4 + top["share"], w["hl_cond" if top["kind"] == "hold" else "hl_param"].format(c=c, i=top["input"], p=_pct(top["share"])))
        p.say(table(w["moves_head"], rows))
        png = _fig_effects(drv, lang)
        if png:
            from app.reportparts_sweep import _picture
            p.say(_picture(w["h_moves"], png))
            p.say("*%s*" % w["fig_effects"])
    # ---- failures
    if any(f["count"] for f in fails):
        p.say(h + w["h_fail"])
        for f in fails:
            if not f["count"] or not f["where"]:
                continue
            top = f["where"][0]
            p.say(table([h.format(i=top["input"]) for h in w["fail_head"]],
                        [[_v(x["value"]), str(x["n"]), _pct(x["rate"])] for x in top["per"]]))
            png = _fig_fail(f, top, lang)
            if png:
                from app.reportparts_sweep import _picture
                p.say(_picture(w["h_fail"], png))
                p.say("*%s*" % w["fig_fail"].format(c=f["name"], i=top["input"]))
    # ---- the sets that hold up
    if sets and sets["best"]:
        p.say(h + w["h_sets_flat" if flat else "h_sets"])
        dirs = {d["name"]: d.get("direction") for d in a["outputs"]}
        lo = [c for c in sets["directed"] if dirs.get(c) == "min"]
        hi = [c for c in sets["directed"] if dirs.get(c) == "max"]
        if sets["directed"]:
            p.say(w["dir_note"].format(lo=", ".join(lo) or "—", hi=w["dir_hi"].format(list=", ".join(hi)) if hi else ""))
            p.say(w["sets_intro_flat" if flat else "sets_intro"].format(c=sets["primary"], f=w["rank_fail"] if fails else ""))
        else:
            p.say(w["no_dir"])
        names = list(sets["best"][0]["values"])
        head = ["#"] + names + list(sets["directed"]) + ([w["sets_fail"]] if fails else [])
        rows = [[str(k + 1)] + [_v(b["values"][n]) for n in names] + [fmt(b["worst"][c]) for c in sets["directed"]]
                + ([_pct(b["failRate"])] if fails else []) for k, b in enumerate(sets["best"][:int(o.get("top") or 5)])]
        p.say(table(head, rows))
        if sets["pareto"]:
            p.say(w["pareto"].format(p=sets["pareto"], n=sets["count"]))
        if sets["neverFail"] is not None:
            p.say(w["never_flat" if flat else "never_n"].format(k=sets["neverFail"], n=sets["count"]))
    # ---- what to try next
    p.say(h + w["h_next"])
    tips: List[str] = []
    for n_ in a["next"]:
        if n_["kind"] == "gaps":
            tips.append(w["gaps"].format(m=n_["missing"], f=n_["full"]))
    tips = [t for x, t in told if x["code"] not in NOT_YET] + tips
    if o.get("headed"):
        tips = [w["gaps"].format(m=n_["missing"], f=n_["full"]) for n_ in a["next"] if n_["kind"] == "gaps"]
    elif first_cannot:                                   # nothing was judged: nothing "stands out" or not
        tips = [w["next_ask"]]
    elif sets and not sets["whole"]:
        tips.insert(0, w["part_next"].format(h=names_h))
    p.say("\n".join("- " + t for t in tips) if tips else w["next_none_end" if a["at_end"] or told else "next_none_s" if a["sampled"] else "next_none"])


def _style_axes(ax) -> None:
    from app.sweep_report import _style
    _style(ax)


def _fig_effects(drv: Dict[str, Dict], lang: str) -> Optional[bytes]:
    """Up to six small panels: each result against its strongest input - the mean per value and the band of least to most."""
    try:
        from app.report import _bidi, _pyplot
    except Exception:
        return None
    from app.sweep_report import _png
    from app.sweep_transfer import INK, INK2
    items = [(c, d["effect"]) for c, d in drv.items() if d["effect"]["values"]][:6]
    if not items:
        return None
    plt = _pyplot()
    cols = min(3, len(items))
    nrow = (len(items) + cols - 1) // cols
    fig, axes = plt.subplots(nrow, cols, figsize=(8.6, 2.5 * nrow), dpi=150, squeeze=False)
    for k, (c, e) in enumerate(items):
        ax = axes[k // cols][k % cols]
        vals = e["values"]
        xs = np.arange(len(vals))
        mean = [v["mean"] for v in vals]
        ax.fill_between(xs, [v["min"] for v in vals], [v["max"] for v in vals], color=PALETTE[k % len(PALETTE)], alpha=0.18, lw=0)
        ax.plot(xs, mean, "-o", color=PALETTE[k % len(PALETTE)], lw=1.8, ms=3.5)
        labels = [_bidi(_v(v["value"])) for v in vals]
        step = max(1, len(labels) // 6)
        ax.set_xticks(xs[::step])
        ax.set_xticklabels(labels[::step], fontsize=7, rotation=0 if max(len(x) for x in labels) < 7 else 30)
        ax.set_title(_bidi(c), fontsize=9, color=INK, loc="left")
        ax.set_xlabel(_bidi(e["input"]), fontsize=8, color=INK2)
        ax.grid(axis="y", alpha=0.4)
        _style_axes(ax)
    for k in range(len(items), nrow * cols):
        axes[k // cols][k % cols].axis("off")
    fig.tight_layout()
    return _png(fig)


def _fig_fail(f: Dict, top: Dict, lang: str) -> Optional[bytes]:
    try:
        from app.report import _bidi, _pyplot
    except Exception:
        return None
    from app.sweep_report import _png
    from app.sweep_transfer import INK2
    plt = _pyplot()
    per = top["per"]
    fig, ax = plt.subplots(figsize=(8.6, 2.6), dpi=150)
    xs = np.arange(len(per))
    ax.bar(xs, [x["rate"] * 100 for x in per], color="#c4553a", width=0.6)
    ax.set_xticks(xs)
    ax.set_xticklabels([_bidi(_v(x["value"])) for x in per], fontsize=7)
    ax.set_ylabel("%", fontsize=8, color=INK2)
    ax.set_xlabel(_bidi(top["input"]), fontsize=8, color=INK2)
    ax.grid(axis="y", alpha=0.4)
    _style_axes(ax)
    fig.tight_layout()
    return _png(fig)
