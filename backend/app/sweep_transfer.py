"""TR1: the report of a Sweeps study across a column's values (svcore/sweep/transfer.py) - the set chosen for one
value, run on the others: a summary per anchor, the goal across the values, the loss against each value's own best,
which condition limits where, the sets chosen and each value alone.

One Markdown text (with its figures as pictures) is the report: it goes into the one report document as part of
`[[sweep]]` (app/reportparts_sweep.py) and, from the command line or Sweeps' *Save the report…*, through the report
document's own writers (app/reportdoc.build_doc: the page, PDF, Word), so every format reads the same.

The report is a template (TR3): `opts` - the study's *Across a column* settings - carries `texts` (the report's words
by language, {"he": {"summary": "..."}}: any key of S below, empty = the default; {c}, {goal}... are filled in) and
`colour` (what colours the parallel plot: "#rank" - the set's rank at that value - or a column; default the goal).
Saved with the study and its template, the same report is made for the next table (the app, `[[sweep]]`, the CLI).

What the report shows is set by `include` (every part on by default):
    summary  the verdict per anchor          violins  the goal run by run at each value (figure, TR2)
    constraints  each condition run by run against its limit (figure, TR2)
    parallel each chosen set's runs at every value as a parallel plot, coloured as asked (figure, TR3)
    goal     the loss across the values (figure)
    matrix   the loss table (figure + table) margins  each condition's margin per value (figure)
    sets     the sets chosen (table)         values   each value alone (table)
"""
import base64
import csv
import io
import json
import os
from typing import Any, Dict, List, Optional, Sequence, Tuple

from app.report import _bidi, _pyplot

PARTS = ("summary", "violins", "constraints", "parallel", "goal", "matrix", "margins", "sets", "values")

# fixed order (the data-viz palette, categorical): a value's colour follows the value, never its place
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
INK, INK2, GRID, FAILC, ROBUSTC = "#191919", "#666666", "#e3e6ea", "#c62828", "#191919"

S: Dict[str, Dict[str, str]] = {
    "en": {
        "title": "Across {c}: the set chosen for one value, on the others",
        "intro": "Each value of **{c}** was studied on its own runs ({vals}). For each value the best parameter set that "
                 "holds was chosen by its goal (**{dir} {goal}**, worst case over the scenarios); then that set was looked "
                 "up in every other value's answer. *Robust* is the set that holds in every value with the best worst case.",
        "conds": "Conditions: {c}.",
        "noConds": "No conditions: every set that ran every scenario holds.",
        "summary": "Summary",
        "goalFig": "The goal across the values",
        "goalNote": "How much worse each chosen set's {goal} is than the best set of each value (0: it is the best there; "
                    "below 0 only where it fails - a set that breaks a condition can look better).",
        "lossAxis": "{goal}: % worse than the best",
        "matrix": "The loss against each value's own best",
        "matrixNote": "Each cell: the goal of the set chosen for the row's value, run at the column's value, and how much "
                      "worse it is than that value's own best (0 on the diagonal). ✗ - the set fails there (the condition "
                      "that fails is named).",
        "margins": "Which condition limits",
        "marginsNote": "Margin: how far the worst case is inside the limit, as a share of the limit (below 0: the "
                       "condition fails). The limiting condition, outlined, is the one with the smallest margin.",
        "sets": "The sets chosen",
        "values": "Each value alone",
        "chosenFor": "Chosen for",
        "robust": "Robust (every value)", "robustShort": "robust",
        "sameAs": "the set chosen for {c} = {v} - it is also the best choice that holds in every value.",
        "noRobust": "No set holds in every value of {c}: no single choice fits them all.",
        "holdsIn": "holds in {h} of {n} values",
        "failsAt": "fails at {c} = {v} (limited by {cond})",
        "notRun": "not run at {c} = {v}",
        "lossLine": "the largest loss of {goal}: {loss} ({pct})",
        "noLoss": "the best at every value it holds in",
        "limits": "limiting: {list}",
        "noneHold": "{c} = {v}: no set holds - nothing to choose for this value.",
        "value": "Value", "sets_": "Sets", "holding": "Hold every condition", "best": "Best {goal}", "bestSet": "The best set",
        "anchor": "Chosen for", "place": "#", "holdsInH": "Holds in", "worst": "Worst {goal}", "maxLoss": "Largest loss",
        "at": "at {c} = {v}", "bestEach": "best of each value", "fails": "fails", "notRunS": "not run",
        "margin": "margin (% of the limit)", "lossPct": "loss %",
        "violins": "The goal at each value, scenario by scenario",
        "violinsNote": "At each value of {c} (across), one violin per chosen set (colour: the value it was chosen for): "
                       "its {goal} in each scenario, every run a dot. The dash is the worst case of that value's own best "
                       "set - the gap to it is the price of using a set chosen for another value. A red outline and ✗: "
                       "the set fails a condition there.",
        "constraints": "The conditions at each value, scenario by scenario",
        "constraintsNote": "One chart per condition: its value in each run of each chosen set (colour: the value it was "
                           "chosen for) at each value of {c}; the dashed line is the limit. Red dots are runs past the "
                           "limit (their count above the violin); ▲ marks the condition that limits the set there.",
        "worstBest": "worst case of each value's best", "limit": "limit", "beyond": "past the limit",
        "parallel": "Each chosen set, run by run",
        "parallelNote": "One parallel plot per chosen set: each line is one run - at a value of {c} (the first axis), in "
                        "a scenario - through its conditions (the red mark: the limit, the shaded end: past it) to "
                        "{goal}. Colour: {colour}. Every plot has the same axes and the same colours, so they compare.",
        "rank": "the set's rank at that value (1: the best there)", "notRanked": "fails there (no rank)",
    },
    "he": {
        "title": "לאורך {c}: הסט שנבחר לערך אחד, בערכים האחרים",
        "intro": "כל ערך של **{c}** נבחן על הריצות שלו ({vals}). לכל ערך נבחר סט הפרמטרים הטוב ביותר שעומד בתנאים, לפי "
                 "המטרה (**{dir} {goal}**, המקרה הגרוע על פני התרחישים); ואז אותו סט נבדק בתשובה של כל ערך אחר. "
                 "*רובסטי* הוא הסט שעומד בכל הערכים עם המקרה הגרוע הטוב ביותר.",
        "conds": "תנאים: {c}.",
        "noConds": "אין תנאים: כל סט שרץ בכל התרחישים עומד.",
        "summary": "סיכום",
        "goalFig": "המטרה לאורך הערכים",
        "goalNote": "בכמה {goal} של כל סט שנבחר גרוע מהסט הטוב ביותר של כל ערך (0: הוא הטוב ביותר שם; מתחת ל-0 רק "
                    "כשהוא נכשל - סט ששובר תנאי יכול להיראות טוב יותר).",
        "lossAxis": "{goal}: % גרוע מהטוב ביותר",
        "matrix": "ההפסד מול הטוב ביותר של כל ערך",
        "matrixNote": "כל תא: המטרה של הסט שנבחר לערך של השורה, כשהוא רץ בערך של העמודה, וכמה הוא גרוע מהטוב ביותר של "
                      "אותו ערך (0 באלכסון). ✗ - הסט נכשל שם (עם שם התנאי שנכשל).",
        "margins": "איזה תנאי מגביל",
        "marginsNote": "מרווח: כמה המקרה הגרוע נמצא בתוך הגבול, כחלק מהגבול (מתחת ל-0: התנאי נכשל). התנאי המגביל, "
                       "במסגרת, הוא זה עם המרווח הקטן ביותר.",
        "sets": "הסטים שנבחרו",
        "values": "כל ערך לבד",
        "chosenFor": "נבחר עבור",
        "robust": "רובסטי (כל הערכים)", "robustShort": "רובסטי",
        "sameAs": "הסט שנבחר ל-{c} = {v} - הוא גם הבחירה הטובה ביותר שעומדת בכל הערכים.",
        "noRobust": "אין סט שעומד בכל הערכים של {c}: אין בחירה אחת שמתאימה לכולם.",
        "holdsIn": "עומד ב-{h} מתוך {n} ערכים",
        "failsAt": "נכשל ב-{c} = {v} (מוגבל על ידי {cond})",
        "notRun": "לא רץ ב-{c} = {v}",
        "lossLine": "ההפסד הגדול ביותר ב-{goal}: {loss} ({pct})",
        "noLoss": "הטוב ביותר בכל ערך שהוא עומד בו",
        "limits": "מגביל: {list}",
        "noneHold": "{c} = {v}: אף סט לא עומד - אין מה לבחור לערך הזה.",
        "value": "ערך", "sets_": "סטים", "holding": "עומדים בכל התנאים", "best": "{goal} הטוב ביותר", "bestSet": "הסט הטוב ביותר",
        "anchor": "נבחר עבור", "place": "#", "holdsInH": "עומד ב-", "worst": "{goal} הגרוע", "maxLoss": "ההפסד הגדול",
        "at": "ב-{c} = {v}", "bestEach": "הטוב ביותר של כל ערך", "fails": "נכשל", "notRunS": "לא רץ",
        "margin": "מרווח (% מהגבול)", "lossPct": "הפסד %",
        "violins": "המטרה בכל ערך, תרחיש אחר תרחיש",
        "violinsNote": "בכל ערך של {c} (לרוחב), כינור אחד לכל סט שנבחר (הצבע: הערך שעבורו נבחר): {goal} שלו בכל תרחיש, "
                       "כל ריצה נקודה. הקו הקצר הוא המקרה הגרוע של הסט הטוב ביותר של אותו ערך - המרחק ממנו הוא המחיר של "
                       "שימוש בסט שנבחר לערך אחר. מסגרת אדומה ו-✗: הסט נכשל שם בתנאי.",
        "constraints": "התנאים בכל ערך, תרחיש אחר תרחיש",
        "constraintsNote": "גרף לכל תנאי: הערך שלו בכל ריצה של כל סט שנבחר (הצבע: הערך שעבורו נבחר) בכל ערך של {c}; הקו "
                           "המקווקו הוא הגבול. נקודות אדומות הן ריצות שעברו את הגבול (מספרן מעל הכינור); ▲ מסמן את "
                           "התנאי שמגביל את הסט שם.",
        "worstBest": "המקרה הגרוע של הטוב ביותר בכל ערך", "limit": "גבול", "beyond": "מעבר לגבול",
        "parallel": "כל סט שנבחר, ריצה אחר ריצה",
        "parallelNote": "גרף מקבילי לכל סט שנבחר: כל קו הוא ריצה אחת - בערך של {c} (הציר הראשון), בתרחיש - דרך "
                        "התנאים שלה (הסימן האדום: הגבול, הקצה המוצלל: מעבר לו) אל {goal}. הצבע: {colour}. לכל הגרפים "
                        "אותם צירים ואותם צבעים, כך שאפשר להשוות ביניהם.",
        "rank": "הדירוג של הסט באותו ערך (1: הטוב ביותר שם)", "notRanked": "נכשל שם (ללא דירוג)",
    },
}


def texts_of(lang: str, opts: Optional[Dict] = None) -> Dict[str, str]:
    """The report's words in `lang` with the study's own over them (opts.texts[lang], or a flat {key: text})."""
    T = dict(S.get(lang, S["en"]))
    own = (opts or {}).get("texts") or {}
    own = own.get(lang, {}) if isinstance(own.get(lang), dict) else {k: v for k, v in own.items() if not isinstance(v, dict)}
    T.update({k: str(v) for k, v in own.items() if k in T and isinstance(v, str) and v.strip()})
    return T


def _fmt(v: Any) -> str:
    if v is None:
        return "–"
    if isinstance(v, float):
        a = abs(v)
        return f"{v:.3g}" if a and (a >= 1e6 or a < 1e-3) else f"{v:.4g}"
    return str(v)


def _pct(v: Optional[float]) -> str:
    return "–" if v is None else f"{v:+.1f} %"


def _anchor_name(T: Dict[str, str], r: Dict, an: Any) -> str:
    return T["robust"] if an == "*" else f"{r['column']} = {_fmt(an)}"


def _params(p: Dict[str, Any]) -> str:
    return ", ".join(f"{k} = {_fmt(v)}" for k, v in p.items())


def _esc(s: str) -> str:
    return str(s).replace("|", "\\|")


# ----------------------------------------------------------------------------- figures
def _drawn(r: Dict, T: Dict[str, str]) -> List[Tuple[Dict, str]]:
    """The first-place sets to draw, with their names: the robust set only when no value chose it (else that value's
    name says it is the robust one too)."""
    first = [c for c in r["chosen"] if c["place"] == 1]
    rob = next((c for c in first if c["anchor"] == "*"), None)
    out = []
    for c in first:
        if c["anchor"] == "*":
            if not any(x is not c and x["params"] == c["params"] for x in first):
                out.append((c, T["robust"]))
            continue
        name = _anchor_name(T, r, c["anchor"])
        if rob is not None and rob["params"] == c["params"]:
            name += " = " + T["robustShort"]
        out.append((c, name))
    return out


def _colour(r: Dict, an: Any) -> str:
    if an == "*":
        return ROBUSTC
    try:
        return SERIES[[str(v) for v in r["values"]].index(str(an)) % len(SERIES)]
    except ValueError:
        return INK2


def _style(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(GRID)
    ax.tick_params(colors=INK2, labelsize=8)
    ax.grid(axis="y", color=GRID, lw=0.6)
    ax.set_axisbelow(True)


def _png(fig) -> bytes:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150, facecolor="white")
    _pyplot().close(fig)
    return buf.getvalue()


def fig_goal(r: Dict, T: Dict[str, str]) -> bytes:
    """Each chosen set (first place) across the values: how much worse its goal is than the best of each value (%) -
    the goal itself moves with the value for every set alike, the difference is what tells them apart."""
    plt = _pyplot()
    vals = r["values"]
    xs = list(range(len(vals)))
    fig, ax = plt.subplots(figsize=(8.6, 3.8), dpi=150)
    ax.axhline(0, ls="--", color=INK2, lw=1.2, label=_bidi(T["bestEach"]), zorder=2)
    for c, name in _drawn(r, T):
        col = _colour(r, c["anchor"])
        pts = [(x, a) for x, a in zip(xs, c["at"]) if a.get("ran") and a.get("lossPct") is not None]
        if not pts:
            continue
        ax.plot([x for x, _ in pts], [a["lossPct"] for _, a in pts], color=col, lw=2.4 if c["anchor"] == "*" else 2,
                label=_bidi(name), zorder=3)
        for x, a in pts:
            if a["holds"]:
                ax.plot(x, a["lossPct"], "o", ms=8, color=col, mec="white", mew=2, zorder=4)
            else:
                ax.plot(x, a["lossPct"], "X", ms=10, color=FAILC, mec="white", mew=1.5, zorder=5)
    ax.set_xticks(xs)
    ax.set_xticklabels([_fmt(v) for v in vals])
    ax.set_xlabel(_bidi(r["column"]), color=INK2, fontsize=9)
    ax.set_ylabel(_bidi(T["lossAxis"].format(goal=r["goal"]["column"])), color=INK2, fontsize=9)
    _style(ax)
    ax.legend(frameon=False, fontsize=8, loc="best")
    ax.text(1.0, -0.16, _bidi("✗ = " + T["fails"]), transform=ax.transAxes, ha="right", fontsize=7.5, color=FAILC)
    fig.tight_layout()
    return _png(fig)


def fig_matrix(r: Dict, T: Dict[str, str]) -> bytes:
    """Rows: the chosen sets; columns: the values; colour: the loss % (one hue, light = no loss); failing cells hatched."""
    plt = _pyplot()
    import numpy as np
    rows = r["chosen"]
    vals = r["values"]
    m = np.full((len(rows), len(vals)), np.nan)
    for i, c in enumerate(rows):
        for j, a in enumerate(c["at"]):
            if a.get("ran") and a.get("lossPct") is not None:
                m[i, j] = max(0.0, a["lossPct"])
    fig, ax = plt.subplots(figsize=(min(11, 2.2 + 1.5 * len(vals)), 0.9 + 0.62 * len(rows)), dpi=150)
    top = np.nanmax(m) if np.isfinite(m).any() else 1.0
    ax.imshow(np.nan_to_num(m, nan=0.0), cmap="Blues", vmin=0, vmax=max(top, 1e-9) * 1.4, aspect="auto")
    for i, c in enumerate(rows):
        for j, a in enumerate(c["at"]):
            if not a.get("ran"):
                txt, colr = T["notRunS"], INK2
            else:
                txt = _fmt(a.get("goal")) + ("\n" + _pct(a.get("lossPct")) if a.get("lossPct") is not None else "")
                colr = INK
                if not a["holds"]:
                    cond = r["conditions"][a["binding"]]["label"] if a.get("binding") is not None and r["conditions"] else ""
                    txt = "✗ " + _fmt(a.get("goal")) + ("\n" + cond if cond else "")
                    colr = FAILC
                    ax.add_patch(plt.Rectangle((j - 0.5, i - 0.5), 1, 1, fc="#fdecea", ec="white", lw=2, zorder=2))
            ax.text(j, i, _bidi(txt), ha="center", va="center", fontsize=7.5, color=colr, zorder=3)
    ax.set_xticks(range(len(vals)))
    ax.set_xticklabels([_bidi(T["at"].format(c=r["column"], v=_fmt(v))) for v in vals], fontsize=8)
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([_bidi(_anchor_name(T, r, c["anchor"]) + (f" #{c['place']}" if r["top"] > 1 else "")) for c in rows], fontsize=8)
    ax.tick_params(length=0, colors=INK2)
    for s in ax.spines.values():
        s.set_visible(False)
    fig.tight_layout()
    return _png(fig)


def fig_margins(r: Dict, T: Dict[str, str]) -> Optional[bytes]:
    """One small chart per chosen set (first place): each condition's margin (% of its limit) at each value."""
    conds = r["conditions"]
    if not conds:
        return None
    plt = _pyplot()
    drawn = _drawn(r, T)
    rows = [c for c, _ in drawn]
    vals = r["values"]
    n = len(rows)
    fig, axes = plt.subplots(n, 1, figsize=(8.6, 1.0 + 1.9 * n), dpi=150, sharex=True, squeeze=False)
    k = len(conds)
    w = 0.8 / k
    lo = hi = 0.0
    for c in rows:
        for a in c["at"]:
            for x in a.get("conditions") or []:
                if x.get("norm") is not None:
                    lo, hi = min(lo, x["norm"] * 100), max(hi, x["norm"] * 100)
    span = (hi - lo) or 1.0
    for ax, (c, name) in zip(axes[:, 0], drawn):
        for j, a in enumerate(c["at"]):
            for q, x in enumerate(a.get("conditions") or []):
                if x.get("norm") is None:
                    continue
                v = x["norm"] * 100
                bind = a.get("binding") == q
                ax.bar(j - 0.4 + w * (q + 0.5), v, w * 0.92, color=SERIES[q % len(SERIES)], ec=INK if bind else "white",
                       lw=1.6 if bind else 0.6, hatch="///" if not x["ok"] else None, zorder=3)
        ax.axhline(0, color=INK, lw=0.9, zorder=4)
        ax.set_ylim(lo - 0.08 * span, hi + 0.12 * span)
        ax.set_title(_bidi(name + "  -  " + _params(c["params"])), fontsize=8.5, color=INK, loc="left")
        _style(ax)
    ax = axes[-1, 0]
    ax.set_xticks(range(len(vals)))
    ax.set_xticklabels([_fmt(v) for v in vals])
    ax.set_xlabel(_bidi(r["column"]), color=INK2, fontsize=9)
    fig.supylabel(_bidi(T["margin"]), fontsize=8.5, color=INK2)
    handles = [plt.Rectangle((0, 0), 1, 1, color=SERIES[q % len(SERIES)]) for q in range(k)]
    fig.legend(handles, [_bidi(x["label"]) for x in conds], loc="upper center", ncol=min(k, 4), frameon=False, fontsize=8)
    fig.tight_layout(rect=(0, 0, 1, 1 - 0.35 / (1.0 + 1.9 * n)))
    return _png(fig)



def _violin(ax, x: float, ys: List[float], width: float, colour: str, fails: bool, bad=None):
    """One violin with every run on it as a dot (no run is left out of the picture); with fewer than 3 distinct
    values a violin would be a guess - the dots and a bar from the least to the most stand alone."""
    import numpy as np
    ys = [y for y in ys if y is not None]
    if not ys:
        return
    if len(set(ys)) >= 3:
        part = ax.violinplot([ys], positions=[x], widths=width, showextrema=False)
        for b in part["bodies"]:
            b.set_facecolor(colour)
            b.set_alpha(0.28)
            b.set_edgecolor(FAILC if fails else colour)
            b.set_linewidth(1.6 if fails else 0.8)
    else:
        ax.plot([x, x], [min(ys), max(ys)], color=colour, lw=1.2, alpha=0.6)
    n = len(ys)
    order = np.argsort(np.argsort(ys))
    off = (order / max(n - 1, 1) - 0.5) * width * 0.35 if n > 1 else np.zeros(1)   # spread by rank: no two dots hide
    for k, y in enumerate(ys):
        b = bad(y) if bad else False
        ax.plot(x + off[k], y, "o", ms=3.6, color=FAILC if b else colour, mec="white", mew=0.5, zorder=4)


def _groups(r: Dict, T: Dict[str, str]):
    drawn = _drawn(r, T)
    k = max(len(drawn), 1)
    w = min(0.8 / k, 0.32)
    return drawn, w, [(-0.4 + 0.8 * (q + 0.5) / k) for q in range(k)]


def _legend(fig_or_ax, r: Dict, drawn, extra=()):
    plt = _pyplot()
    hs = [plt.Rectangle((0, 0), 1, 1, fc=_colour(r, c["anchor"]), alpha=0.5) for c, _ in drawn] + [h for h, _ in extra]
    labs = [_bidi(n) for _, n in drawn] + [_bidi(t) for _, t in extra]
    return hs, labs


def fig_violins(r: Dict, T: Dict[str, str]) -> Optional[bytes]:
    """TR2: x - the column's values; at each, one violin per chosen set (colour: the value it was chosen for) of its
    goal in each scenario; the dash - the worst case of that value's own best."""
    plt = _pyplot()
    drawn, w, offs = _groups(r, T)
    if not drawn:
        return None
    vals = r["values"]
    fig, ax = plt.subplots(figsize=(8.6, 4.0), dpi=150)
    for (c, _), dx in zip(drawn, offs):
        col = _colour(r, c["anchor"])
        for j, a in enumerate(c["at"]):
            if not a.get("ran"):
                continue
            ys = a["runs"]["goal"]
            _violin(ax, j + dx, ys, w, col, not a["holds"])
            if not a["holds"]:
                top = max((y for y in ys if y is not None), default=None)
                if top is not None:
                    ax.text(j + dx, top, "✗", ha="center", va="bottom", color=FAILC, fontsize=9, zorder=5)
    for j, pv in enumerate(r["perValue"]):
        if pv["best"] is not None:
            ax.plot([j - 0.45, j + 0.45], [pv["best"], pv["best"]], ls="--", color=INK2, lw=1.3, zorder=3)
    ax.set_xticks(range(len(vals)))
    ax.set_xticklabels([_fmt(v) for v in vals])
    ax.set_xlim(-0.6, len(vals) - 0.4)
    ax.set_xlabel(_bidi(r["column"]), color=INK2, fontsize=9)
    ax.set_ylabel(_bidi(r["goal"]["column"]), color=INK2, fontsize=9)
    _style(ax)
    hs, labs = _legend(ax, r, drawn, [(plt.Line2D([], [], ls="--", color=INK2, lw=1.3), T["worstBest"])])
    ax.legend(hs, labs, frameon=False, fontsize=8, loc="best", title=_bidi(T["chosenFor"]), title_fontsize=8)
    fig.tight_layout()
    return _png(fig)


def fig_constraints(r: Dict, T: Dict[str, str]) -> Optional[bytes]:
    """TR2: one chart per condition - its value in each run of each chosen set at each value, against the limit."""
    conds = r["conditions"]
    drawn, w, offs = _groups(r, T)
    if not conds or not drawn:
        return None
    import operator
    plt = _pyplot()
    vals = r["values"]
    n = len(conds)
    fig, axes = plt.subplots(n, 1, figsize=(8.6, 1.0 + 2.3 * n), dpi=150, sharex=True, squeeze=False)
    ops = {"<=": operator.gt, "<": operator.ge, ">=": operator.lt, ">": operator.le}
    for q, (ax, cd) in enumerate(zip(axes[:, 0], conds)):
        lim = cd.get("limit")
        past = (lambda y, o=ops.get(cd.get("op") or ""), L=lim: o is not None and L is not None and o(y, L))
        for (c, _), dx in zip(drawn, offs):
            col = _colour(r, c["anchor"])
            for j, a in enumerate(c["at"]):
                if not a.get("ran"):
                    continue
                ys = [y for y in a["runs"]["conditions"][q] if y is not None]
                _violin(ax, j + dx, ys, w, col, not a["conditions"][q]["ok"], past)
                if not ys:
                    continue
                k = sum(1 for y in ys if past(y))
                top = max(ys)
                label = (f"{k}/{len(ys)}" if k else "") + (" ▲" if a.get("binding") == q else "")
                if label:
                    ax.text(j + dx, top, _bidi(label.strip()), ha="center", va="bottom", fontsize=6.5,
                            color=FAILC if k else INK, zorder=5)
        if lim is not None:
            ax.axhline(lim, ls="--", color=FAILC, lw=1.2, zorder=2)
        ax.set_title(_bidi(cd["label"]), fontsize=8.5, color=INK, loc="left")
        ax.margins(y=0.15)
        _style(ax)
    ax = axes[-1, 0]
    ax.set_xticks(range(len(vals)))
    ax.set_xticklabels([_fmt(v) for v in vals])
    ax.set_xlim(-0.6, len(vals) - 0.4)
    ax.set_xlabel(_bidi(r["column"]), color=INK2, fontsize=9)
    hs, labs = _legend(fig, r, drawn, [(plt.Line2D([], [], ls="--", color=FAILC, lw=1.2), T["limit"]),
                                        (plt.Line2D([], [], ls="", marker="o", color=FAILC, ms=4), T["beyond"])])
    fig.legend(hs, labs, loc="upper center", ncol=min(len(labs), 4), frameon=False, fontsize=8)
    top_in = 0.55 if len(labs) > 4 else 0.35
    fig.tight_layout(rect=(0, 0, 1, 1 - top_in / (1.0 + 2.3 * n)))
    return _png(fig)



def _axes(r: Dict) -> List[str]:
    """The parallel plot's axes: the column studied, the scenarios, the conditions' columns, the goal."""
    out: List[str] = []
    for c in [r["column"], *r.get("scenarios", []), *[x["column"] for x in r["conditions"]], r["goal"]["column"]]:
        if c and c not in out:
            out.append(c)
    return out


def colour_label(r: Dict, T: Dict[str, str], colour: Optional[str]) -> str:
    key = colour or r["goal"]["column"]
    return T["rank"] if key == "#rank" else key


def parallel_runs(r: Dict, colour: Optional[str] = None) -> Tuple[List[str], List[Tuple[Dict, List[Dict[str, Any]]]]]:
    """Each drawn set's runs at every value as rows {axis: value, "#colour": number or None} (the report and tests)."""
    axes = _axes(r)
    key = colour or r["goal"]["column"]
    conds = {x["column"]: q for q, x in enumerate(r["conditions"])}
    out = []
    for c in [c for c in r["chosen"] if c["place"] == 1]:
        rows = []
        for a in c["at"]:
            if not a.get("ran"):
                continue
            ru = a["runs"]
            for k in range(len(ru["scenario"])):
                row: Dict[str, Any] = {}
                for ax in axes:
                    if ax == r["column"]:
                        row[ax] = a["value"]
                    elif ax == r["goal"]["column"]:
                        row[ax] = ru["goal"][k]
                    elif ax in conds:
                        row[ax] = ru["conditions"][conds[ax]][k]
                    else:
                        row[ax] = (ru.get("values") or {}).get(ax, [None] * (k + 1))[k]
                if key == "#rank":
                    row["#colour"] = a.get("rank")
                elif key == r["column"]:
                    row["#colour"] = a["value"]
                else:
                    v = row.get(key, (ru.get("values") or {}).get(key, [None] * (k + 1))[k])
                    row["#colour"] = v if isinstance(v, (int, float)) and not isinstance(v, bool) else None
                rows.append(row)
        out.append((c, rows))
    return axes, out


def fig_parallel(r: Dict, T: Dict[str, str], colour: Optional[str] = None) -> Optional[bytes]:
    """TR3: one parallel plot per chosen set (first place) - its runs at every value, one line each, through the same
    axes on the same scales; colour: the rank of the set at that value, or a column (viridis, one scale for all)."""
    import numpy as np
    axes, sets = parallel_runs(r, colour)
    names = {id(c): n for c, n in _drawn(r, T)}
    sets = [(c, rows) for c, rows in sets if id(c) in names and rows]
    if not sets or len(axes) < 2:
        return None
    plt = _pyplot()
    from matplotlib import cm, colors as mcolors
    every = [row for _, rows in sets for row in rows]
    scale: Dict[str, Any] = {}
    for ax in axes:                       # one scale per axis for every set: numbers min..max, text in order
        vs = [row[ax] for row in every if row.get(ax) is not None]
        if vs and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in vs):
            lo, hi = float(min(vs)), float(max(vs))
            lim = next((x["limit"] for x in r["conditions"] if x["column"] == ax and x.get("limit") is not None), None)
            if lim is not None:
                lo, hi = min(lo, lim), max(hi, lim)
            scale[ax] = ("num", lo, hi if hi > lo else lo + 1)
        else:
            cats = list(dict.fromkeys(str(v) for v in vs)) or [""]
            if ax == r["column"]:
                cats = [str(v) for v in r["values"]]
            scale[ax] = ("cat", cats)

    def pos(ax: str, v: Any) -> Optional[float]:
        if v is None:
            return None
        sc = scale[ax]
        if sc[0] == "num":
            return (float(v) - sc[1]) / (sc[2] - sc[1])
        cats = sc[1]
        return (cats.index(str(v)) / max(len(cats) - 1, 1)) if str(v) in cats else None

    cv = [row["#colour"] for row in every if row.get("#colour") is not None]
    rank = (colour == "#rank")
    norm = mcolors.Normalize(vmin=min(cv) if cv else 0, vmax=max(cv) if cv else 1)
    import matplotlib
    cmap = matplotlib.colormaps["viridis_r" if rank else "viridis"]
    n = len(sets)
    H = 0.9 + 2.0 * n
    fig, grid = plt.subplots(n, 1, figsize=(8.6, H), dpi=150, squeeze=False)
    fig.subplots_adjust(left=0.03, right=0.86, top=1 - 0.75 / H, bottom=0.15 / H, hspace=0.42)
    xs = list(range(len(axes)))
    for k, ((c, rows), axp) in enumerate(zip(sets, grid[:, 0])):
        for x, ax in zip(xs, axes):
            axp.axvline(x, color=GRID, lw=1, zorder=1)
            q = next((q for q, cd in enumerate(r["conditions"]) if cd["column"] == ax), None)
            y = pos(ax, r["conditions"][q].get("limit")) if q is not None else None
            if q is not None and y is not None:
                cd = r["conditions"][q]
                bad_up = cd.get("op") in ("<=", "<")
                axp.add_patch(plt.Rectangle((x - 0.06, y if bad_up else 0), 0.12, (1 - y) if bad_up else y,
                                            fc=FAILC, alpha=0.10, lw=0, zorder=1))
                axp.plot([x - 0.1, x + 0.1], [y, y], color=FAILC, lw=2, zorder=5)
        order = sorted(rows, key=lambda row: (row["#colour"] is None, -(row["#colour"] or 0) if not rank else (row["#colour"] or 0)))
        for row in reversed(order):       # the best drawn last, on top
            pts = [(x, pos(ax, row.get(ax))) for x, ax in zip(xs, axes)]
            pts = [(x, y) for x, y in pts if y is not None]
            col = cmap(norm(row["#colour"])) if row["#colour"] is not None else "#b0b0b0"
            axp.plot([p[0] for p in pts], [p[1] for p in pts], color=col, lw=1.3, alpha=0.85,
                     ls="-" if row["#colour"] is not None else (0, (3, 2)), zorder=3)
        axp.set_xlim(-0.35, len(axes) - 0.65)
        axp.set_ylim(-0.08, 1.08)
        axp.set_yticks([])
        for s_ in axp.spines.values():
            s_.set_visible(False)
        axp.set_title(_bidi(names[id(c)] + "  -  " + _params(c["params"])), fontsize=8.5, color=INK, loc="left")
        axp.set_xticks(xs)
        if k == 0:                        # the axes' names once, above: every plot has the same axes
            axp.xaxis.tick_top()
            axp.set_xticklabels([_bidi(a) for a in axes], fontsize=7.5, color=INK2)
            axp.set_title(_bidi(names[id(c)] + "  -  " + _params(c["params"])), fontsize=8.5, color=INK, loc="left", pad=20)
        else:
            axp.set_xticklabels([])
        axp.tick_params(length=0)
        for x, ax in zip(xs, axes):       # each axis's ends (the same on every plot)
            sc = scale[ax]
            if sc[0] == "num":
                axp.text(x + 0.04, 0, _fmt(sc[1]), fontsize=6.5, color=INK2, va="center")
                axp.text(x + 0.04, 1, _fmt(sc[2]), fontsize=6.5, color=INK2, va="center")
            else:
                for i_, cat in enumerate(sc[1]):
                    axp.text(x + 0.04, i_ / max(len(sc[1]) - 1, 1), _bidi(cat), fontsize=6.5, color=INK2, va="center")
    sm = cm.ScalarMappable(norm=norm, cmap=cmap)
    cax = fig.add_axes((0.89, 0.15 / H + 0.1, 0.018, 1 - 0.9 / H - 0.2))
    bar = fig.colorbar(sm, cax=cax)
    bar.set_label(_bidi(colour_label(r, T, colour)), fontsize=8, color=INK2)
    bar.ax.tick_params(labelsize=7, colors=INK2)
    if rank:
        bar.ax.invert_yaxis()
    return _png(fig)


# ----------------------------------------------------------------------------- the text
def _pic(alt: str, png: bytes) -> str:
    return "![%s](data:image/png;base64,%s)" % (alt.replace("[", "(").replace("]", ")"), base64.b64encode(png).decode("ascii"))


def _verdict(r: Dict, c: Dict, T: Dict[str, str]) -> str:
    col, n = r["column"], len(r["values"])
    bits = [T["holdsIn"].format(h=c["holdsIn"], n=n)]
    for a in c["at"]:
        if not a.get("ran"):
            bits.append(T["notRun"].format(c=col, v=_fmt(a["value"])))
        elif not a["holds"]:
            cond = r["conditions"][a["binding"]]["label"] if a.get("binding") is not None and r["conditions"] else "–"
            bits.append(T["failsAt"].format(c=col, v=_fmt(a["value"]), cond=f"`{cond}`"))
    held = [a for a in c["at"] if a.get("ran") and a["holds"] and a.get("loss") is not None]
    worst = max(held, key=lambda a: a["loss"], default=None)
    if worst is not None and worst["loss"] > 0:
        bits.append(T["lossLine"].format(goal=r["goal"]["column"], loss=_fmt(worst["loss"]), pct=_pct(worst.get("lossPct"))) +
                    " " + T["at"].format(c=col, v=_fmt(worst["value"])))
    else:
        bits.append(T["noLoss"])
    lim = []
    for a in c["at"]:
        if a.get("ran") and a["holds"] and a.get("binding") is not None and r["conditions"]:
            lim.append(f"{_fmt(a['value'])}: `{r['conditions'][a['binding']]['label']}`")
    if lim:
        bits.append(T["limits"].format(list=", ".join(lim)))
    return "; ".join(bits)


def markdown(r: Dict, lang: str = "en", include: Optional[Dict[str, bool]] = None, figures: bool = True,
             level: int = 2, title: bool = True, opts: Optional[Dict] = None) -> str:
    """The report as Markdown (figures as pictures in it). `level`: the headings' level (3 inside [[sweep]])."""
    T = texts_of(lang, opts)
    colour = (opts or {}).get("colour") or None
    inc = {k: True for k in PARTS}
    inc.update({k: bool(v) for k, v in (include or {}).items() if k in PARTS})
    h = "#" * level
    col, goal = r["column"], r["goal"]["column"]
    out: List[str] = []
    if title:
        out.append(f"{'#' * max(1, level - 1)} {T['title'].format(c=col)}")
    out.append(T["intro"].format(c=col, vals=", ".join(_fmt(v) for v in r["values"]), dir=r["goal"]["direction"], goal=goal))
    out.append(T["conds"].format(c=", ".join(f"`{x['label']}`" for x in r["conditions"])) if r["conditions"] else T["noConds"])
    first = [c for c in r["chosen"] if c["place"] == 1]
    if inc["summary"]:
        lines = []
        for pv in r["perValue"]:
            if pv["best"] is None:
                lines.append("- " + T["noneHold"].format(c=col, v=_fmt(pv["value"])))
        for c in first:
            who = T["robust"] if c["anchor"] == "*" else f"{T['chosenFor']} {col} = {_fmt(c['anchor'])}"
            same = next((x for x in first if x is not c and x["anchor"] != "*" and x["params"] == c["params"]), None) if c["anchor"] == "*" else None
            if same is not None:                       # the robust set is one already chosen: said, not repeated
                lines.append(f"- **{who}**: {T['sameAs'].format(c=col, v=_fmt(same['anchor']))}")
                continue
            lines.append(f"- **{who}** ({_params(c['params'])}): {_verdict(r, c, T)}")
        if not any(c["anchor"] == "*" for c in r["chosen"]) and any(a == "*" for a in r.get("anchorsAsked", ["*"])):
            lines.append("- " + T["noRobust"].format(c=col))
        out.append(f"{h} {T['summary']}\n\n" + "\n".join(lines))
    if figures and inc["violins"]:
        png = fig_violins(r, T)
        if png:
            out.append(f"{h} {T['violins']}\n\n{T['violinsNote'].format(c=col, goal=goal)}\n\n" + _pic(T["violins"], png))
    if figures and inc["constraints"]:
        png = fig_constraints(r, T)
        if png:
            out.append(f"{h} {T['constraints']}\n\n{T['constraintsNote'].format(c=col)}\n\n" + _pic(T["constraints"], png))
    if figures and inc["parallel"]:
        png = fig_parallel(r, T, colour)
        if png:
            note = T["parallelNote"].format(c=col, goal=goal, colour=colour_label(r, T, colour))
            out.append(f"{h} {T['parallel']}\n\n{note}\n\n" + _pic(T["parallel"], png))
    if figures and inc["goal"]:
        out.append(f"{h} {T['goalFig']}\n\n{T['goalNote'].format(goal=goal)}\n\n" + _pic(T["goalFig"], fig_goal(r, T)))
    if inc["matrix"]:
        part = [f"{h} {T['matrix']}", T["matrixNote"]]
        if figures:
            part.append(_pic(T["matrix"], fig_matrix(r, T)))
        head = [T["anchor"], *[T["at"].format(c=col, v=_fmt(v)) for v in r["values"]]]
        body = []
        for c in r["chosen"]:
            cells = [_anchor_name(T, r, c["anchor"]) + (f" #{c['place']}" if r["top"] > 1 else "")]
            for a in c["at"]:
                if not a.get("ran"):
                    cells.append(T["notRunS"])
                elif not a["holds"]:
                    cond = r["conditions"][a["binding"]]["label"] if a.get("binding") is not None and r["conditions"] else ""
                    cells.append(f"✗ {_fmt(a.get('goal'))} ({cond})" if cond else f"✗ {_fmt(a.get('goal'))}")
                else:
                    cells.append(f"{_fmt(a.get('goal'))} ({_pct(a.get('lossPct'))})")
            body.append(cells)
        part.append(_table(head, body))
        out.append("\n\n".join(part))
    if figures and inc["margins"]:
        png = fig_margins(r, T)
        if png:
            out.append(f"{h} {T['margins']}\n\n{T['marginsNote']}\n\n" + _pic(T["margins"], png))
    if inc["sets"]:
        head = [T["anchor"], *([T["place"]] if r["top"] > 1 else []), *r["params"], T["holdsInH"],
                T["worst"].format(goal=goal), T["maxLoss"]]
        body = [[_anchor_name(T, r, c["anchor"]), *([str(c["place"])] if r["top"] > 1 else []),
                 *[_fmt(c["params"].get(p)) for p in r["params"]], f"{c['holdsIn']} / {len(r['values'])}",
                 _fmt(c["worstGoal"]), _fmt(c["maxLoss"])] for c in r["chosen"]]
        out.append(f"{h} {T['sets']}\n\n" + _table(head, body))
    if inc["values"]:
        head = [T["value"], T["sets_"], T["holding"], T["best"].format(goal=goal), T["bestSet"]]
        body = [[_fmt(pv["value"]), str(pv["sets"]), str(pv["holding"]), _fmt(pv["best"]),
                 _params(pv["bestParams"]) if pv["bestParams"] else "–"] for pv in r["perValue"]]
        out.append(f"{h} {T['values']}\n\n" + _table(head, body))
    return "\n\n".join(out) + "\n"


def _table(head: Sequence[str], rows: Sequence[Sequence[str]]) -> str:
    return "\n".join(["| " + " | ".join(_esc(x) for x in head) + " |", "|" + "---|" * len(head)]
                     + ["| " + " | ".join(_esc(x) for x in r) + " |" for r in rows])


# ----------------------------------------------------------------------------- files
def rows(r: Dict) -> Tuple[List[str], List[List[Any]]]:
    """One row per chosen set and value - the numbers behind the report (CSV)."""
    head = ["anchor", "place", *r["params"], "value", "ran", "holds", "goal", "best_at_value", "loss", "loss_pct", "rank", "limiting"]
    for x in r["conditions"]:
        head += [f"{x['label']} worst", f"{x['label']} margin"]
    out = []
    for c in r["chosen"]:
        for a in c["at"]:
            row = [c["anchor"], c["place"], *[c["params"].get(p) for p in r["params"]], a["value"], a.get("ran", False)]
            if a.get("ran"):
                b = a.get("binding")
                row += [a["holds"], a.get("goal"), a.get("best"), a.get("loss"), a.get("lossPct"), a.get("rank"),
                        r["conditions"][b]["label"] if b is not None and r["conditions"] else None]
                for x in a["conditions"]:
                    row += [x.get("worst"), x.get("norm")]
            out.append(row)
    return head, out


def write(r: Dict, fmt: str, path: str, lang: str = "en", include: Optional[Dict[str, bool]] = None,
          title: str = "", notes: str = "", opts: Optional[Dict] = None) -> str:
    """The report into a file: html | pdf | docx (the report document's writers), md, csv, json. Returns the path."""
    fmt = fmt.lower().lstrip(".")
    ext = {"html": ".html", "pdf": ".pdf", "docx": ".docx", "md": ".md", "csv": ".csv", "json": ".json"}.get(fmt)
    if not ext:
        raise ValueError(f"Unknown report format {fmt!r} - html, pdf, docx, md, csv or json")
    path = os.path.abspath(os.path.expanduser(path))
    if not path.lower().endswith(ext):
        path += ext
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    if fmt == "json":
        with open(path, "w", encoding="utf-8") as f:
            json.dump(r, f, ensure_ascii=False, indent=1, default=str)
        return path
    if fmt == "csv":
        head, body = rows(r)
        with open(path, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(head)
            w.writerows(body)
        return path
    T = texts_of(lang, opts)
    text = (f"# {title or T['title'].format(c=r['column'])}\n\n" + (notes.strip() + "\n\n" if notes.strip() else "")
            + markdown(r, lang, include, figures=True, level=2, title=False, opts=opts))
    if fmt == "md":
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return path
    from app.reportdoc import build_doc
    req = {"text": text, "items": [], "lang": lang, "title": title or T["title"].format(c=r["column"])}
    if fmt == "html":
        page = build_doc(None, req, "html", path)
        with open(path, "w", encoding="utf-8") as f:
            f.write(page or "")
    else:
        build_doc(None, req, fmt, path)
    return path
