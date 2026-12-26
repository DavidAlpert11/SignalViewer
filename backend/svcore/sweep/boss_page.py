"""THE page for the boss (rule T; J16) - one maker for the screen, the saved page, its PDF and Word, the command line and an
agent: the decision and its why - or "no recommendation yet" -, the value against the limit, why it can be trusted, what would
change it, what next, who gives what at each value of what is assumed, the picture; how it was done only when asked. Everything
it says is the conclusion's (conclusion.py: head, chosen, places, table, by_table, next): no decision of its own.

    page(...) -> Page: `.html()` one self-contained file, no script; `.markdown(png)` the same for the report's PDF and Word

`words`: the page's own strings in the language asked (app/report_words.py). Every text of the user's is escaped."""
from __future__ import annotations

import datetime
import html as _html
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from svcore.sweep.conclude import known
from svcore.sweep.naming import called as combination, name_value, own_order, set_in_order, stem
from svcore.sweep.numbers import in_order
from svcore.sweep.boss_picture import HE, Shown, number, open_star, picture, plain

W, H = 788, 300                               # the picture, in the page's px
FIRST = 10
WIDE = 4                                      # columns of numbers that fit beside the names
LINES = 3                                     # what a card says at most; the rest is under how it was done
MONTHS = {"en": "January February March April May June July August September October November December".split(),
          "he": "ינואר פברואר מרץ אפריל מאי יוני יולי אוגוסט ספטמבר אוקטובר נובמבר דצמבר".split()}
_ONE = {"en": {"runs": "run", "combinations": "combination", "rows": "row"}, "he": {"ריצות": "ריצה אחת", "צירופים": "צירוף אחד", "שורות": "שורה אחת"}}
_BIDI = re.compile("[\u2066-\u2069]")


def iso(v: Any) -> str:
    """A name, a value or a list inside a sentence: it keeps its own order in a Hebrew line."""
    return f"\u2068{'' if v is None else v}\u2069"


def ltr(v: str) -> str:
    return f"\u2066{v}\u2069"


def own(v: Any) -> str:
    """An input's value, whole: it is typed again somewhere."""
    return plain(float(v)) if isinstance(v, (int, float, np.integer, np.floating)) and not isinstance(v, bool) else "–" if v is None else str(v)


def set_said(v: Dict[str, Any], table: Any = None) -> str:
    """azimuth 60, distance 1750 - a name and its value never on two lines"""
    return set_in_order(combination(v, table, "\u00a0"), "\u00a0")


COUNTS = ("k", "n", "of", "of2", "all", "run", "hold", "yes", "yes2", "more", "others", "count")          # (as the page: conclusion.ts COUNT_ARGS)


class Words:
    def __init__(self, words: Dict[str, str], lang: str) -> None:
        self.w, self.lang = words, lang

    def __call__(self, key: str, **v: Any) -> str:
        s = self.w[key]
        for k, x in v.items():
            if str(x) == "1":                          # "1 run", never "1 runs"
                if self.lang == "he":
                    s = re.sub(r"\{%s\} ([\u05d0-\u05ea]+)" % k, lambda m: _ONE["he"].get(m[1], m[0]), s)
                else:
                    s = re.sub(r"(\{%s\} (?:[a-z]+ )?)(runs|combinations|rows)\b" % k, lambda m: m[1] + _ONE["en"][m[2]], s)
        if self.lang == "he":                              # a name and its value: one island, never "13 miss"
            s = re.sub(r"\{(goal|column|input|c|col)\} \{(then|value|v|at)\}", lambda m: f"{chr(0x2067) if HE.search(str(v.get(m[1], ''))) else chr(0x2066)}{{{m[1]}}}\u00a0{{{m[2]}}}\u2069", s)
        return re.sub(r"\{(\w+)\}", lambda m: str(v[m[1]]) if m[1] in v else m[0], s)

    def num(self, v: str) -> str:
        """4.22e-6 and -10 in a Hebrew line: a piece of its own, or the next name and number go with it."""
        return ltr(v) if self.lang == "he" and ("e" in v or v.startswith("-")) else v

    def n(self, v: int) -> str:
        return f"{int(v):,}"

    def among(self, v: Sequence[Any]) -> str:
        w = [iso(self.num(own(x))) for x in v]
        return self("cc_and", a=", ".join(w[:-1]), b=w[-1]) if len(w) > 1 else "".join(w)

    def said(self, c: Optional[Dict[str, Any]]) -> str:
        """A sentence of the server's (conclude.said) in this language; a code with no words here: its English, never nothing."""
        if not c:
            return ""
        if f"cc_{c['code']}" not in self.w:
            return str(c.get("text") or "")
        from svcore.sweep.conclude import GOALS, INPUT, show
        digits = c["args"].get("digits")                  # (J14: enough to tell the two numbers apart)

        def word(k: str, v: Any) -> str:
            if k == "goal" and v == "#score":
                return self("cc_score")
            if k in ("judge", "lim") or k == "how" and f"cc_how_{v}" in self.w:
                return self(f"cc_{k}_{v}")
            if k == "n" and v in ("*", "chosen", "open", "it"):
                return {"*": "★", "open": "○", "chosen": "✓"}.get(v) or self("cc_it")
            if k in ("reasons", "items") and isinstance(v, list):
                return ("; " if k == "reasons" else ", ").join(self.said(x) for x in v)
            if k == "among" and isinstance(v, list):
                return self.among(v)
            if isinstance(v, list):
                return iso(", ".join(x if isinstance(x, str) else self.said(x) if "code" in x else f"{x['input']} = {own(x['value'])}" if "input" in x else f"{stem(x['table'])} {x['n']}" for x in v))
            if k == "set" and isinstance(v, str):
                return set_in_order(v, "\u00a0") if HE.search(v) else ltr(re.sub(r" (?:= )?(?=[^\s,=(]+(?:,| \(|$))", "\u00a0", v))
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                if k in COUNTS and float(v).is_integer():       # a count is whole: 12,832, never 12830
                    return self.n(int(v))
                return self.num(own(v) if k in INPUT else show(float(v), digits) if digits and k in GOALS else number(v))
            return iso(stem(v) if k == "table" else re.sub(r"\.(csv|tsv|txt|xlsx?|parquet|mat|json|h5)(?= |,|$)", "", str(v), flags=re.I) if k == "list" else v)
        text = self(f"cc_{c['code']}", **{k: word(k, v) for k, v in {"lim": "many", **c["args"]}.items()})
        return text[:1].upper() + text[1:] if c["args"].get("n") == "it" else text

    def parts(self, xs: Sequence[Dict[str, Any]]) -> str:
        """The parts of one line of the head, joined, with no full stops."""
        text = " · ".join(x for x in (re.sub(r"[.\s]+$", "", self.said(y)) for y in xs) if x)
        return text[:1].upper() + text[1:] if xs and xs[0]["code"] not in ("h_set", "h_val") else text


@dataclass
class Grid:
    head: List[str]
    rows: List[List[str]]
    title: str = ""


@dataclass
class Small:
    title: str
    corner: str
    head: List[Tuple[str, str]]                              # (value, its note)
    rows: List[Tuple[str, List[Tuple[str, str, Optional[bool]]]]]     # (who, [(text, note, within the limits)])

    def __post_init__(self) -> None:
        # more columns than a page is wide: turned, a row for each value - a column that runs off the paper is lost
        if len(self.head) > WIDE and len(self.rows) <= WIDE:
            self.head, self.rows = [(who, "") for who, _ in self.rows], [(f"{x} ({y})" if y else x, [cells[k] for _, cells in self.rows]) for k, (x, y) in enumerate(self.head)]


@dataclass
class Page:
    lang: str
    by: str
    title: str
    decided: bool
    own: bool = False                         # nothing was chosen, and the person wrote a conclusion: it is the page's, told first
    lead: str = ""
    mine: str = ""
    number: Optional[Tuple[str, str, str, Optional[bool]]] = None       # the value, what it is, what is allowed, whether it holds
    limits: List[Tuple[str, bool]] = field(default_factory=list)        # (a sentence, near)
    why: str = ""                                                       # why not the best, a paragraph of its own
    sections: List[Tuple[str, List[str], bool]] = field(default_factory=list)  # (title, at most LINES short lines, warn)
    each: Optional[Grid] = None
    small: Optional[Small] = None
    over: str = ""
    shown: Optional[Shown] = None
    caption: str = ""
    how: Optional[Tuple[str, str, List[str], Optional[Grid]]] = None     # (heading, the question, sentences - what the cards left out first -, the first ones)

    @property
    def name(self) -> str:
        """The title as a file's name begins."""
        return re.sub(r"[\\/:*?\"<>|]+", " ", _BIDI.sub("", self.title)).replace("\u00a0", " ").strip()

    def svg(self) -> str:
        return self.shown.draw(W, H) if self.shown else ""

    def html(self) -> str:
        d = "rtl" if self.lang == "he" else "ltr"
        e = _escaped
        out = [f'<!doctype html><html lang="{self.lang}" dir="{d}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
               f"<title>{_html.escape(_BIDI.sub('', self.title)).replace(chr(160), ' ')}</title><style>{CSS}</style></head><body><main>",
               f'<p class="by">{e(self.by)}</p><h1{"" if self.decided or self.own else " class=" + chr(34) + "not" + chr(34)}>{e(self.title)}</h1>']
        lead = f'<p class="lead">{"<br>".join(map(e, self.lead.splitlines()))}</p>' if self.lead else ""
        mine = f'<p class="{"lead " if self.own else ""}mine">{e(self.mine)}</p>' if self.mine else ""
        out += [x for x in ((mine, lead) if self.own else (lead, mine)) if x]
        if self.number:
            v, what, allowed, ok = self.number
            out.append(f'<div class="num"><b class="{"ok" if ok is True else "bad" if ok is False else ""}"><bdi>{e(v)}</bdi></b><span>{e(what)}{"<br>" + e(allowed) if allowed else ""}</span></div>')
        if self.limits:
            out.append('<ul class="lim">' + "".join(f'<li{" class=" + chr(34) + "near" + chr(34) if near else ""}>{e(x)}</li>' for x, near in self.limits) + "</ul>")
        if self.why:
            out.append(f'<p class="why">{e(self.why)}</p>')
        if self.each:
            out.append(_grid(self.each))
        if self.sections:
            out.append(f'<div class="three" style="grid-template-columns:repeat({len(self.sections)},1fr)">'
                       + "".join(f'<section{" class=" + chr(34) + "warn" + chr(34) if warn else ""}><h2>{e(t)}</h2>{"".join(f"<p>{e(y)}</p>" for y in x)}</section>' for t, x, warn in self.sections) + "</div>")
        if self.small:
            s = self.small
            note = lambda x: f"<small>{e(x)}</small>" if x else ""                                       # noqa: E731
            out.append(f'<div class="small"><h2>{e(s.title)}</h2><table><thead><tr><th><bdi>{e(s.corner)}</bdi></th>' + "".join(f"<th><bdi>{e(x)}</bdi>{note(y)}</th>" for x, y in s.head)
                       + "</tr></thead><tbody>" + "".join(f"<tr><th>{e(who)}</th>" + "".join(f'<td{" class=" + chr(34) + "bad" + chr(34) if ok is False else ""}><bdi{_whole(x)}>{e(x)}</bdi>{note(y)}</td>' for x, y, ok in cells) + "</tr>"
                                                          for who, cells in s.rows) + "</tbody></table></div>")
        if self.shown:
            out.append(f'<figure>{self.svg()}<figcaption dir="{d}">{e(self.caption)}</figcaption></figure>')
        if self.how:
            head, question, text, first = self.how
            out.append(f"<details open><summary>{e(head)}</summary><p>{e(question)}</p>" + "".join(f"<p>{e(x)}</p>" for x in text)
                       + (f"<h2>{e(first.title)}</h2>{_grid(first)}" if first else "") + "</details>")
        return "\n".join([*out, "</main></body></html>"])

    def markdown(self, png: str = "") -> str:
        """The same as the report's text, for PDF and Word; png: the picture (a data address)."""
        cell = lambda v: v.replace("|", "\\|").replace("\n", " ")                                        # noqa: E731

        def md(g: Grid) -> str:
            return "\n".join("| " + " | ".join(map(cell, r)) + " |" for r in [g.head, ["---"] * len(g.head), *g.rows])
        out = [f"# {self.title}", self.by.replace(" · ", "\u200f · \u200f") if HE.search(self.title) else self.by, *((self.mine, self.lead.replace("\n", "\n\n")) if self.own else (self.lead.replace("\n", "\n\n"), self.mine))]
        if self.number:
            out.append(" ".join(x for x in (f"**{self.number[0]}**", self.number[1], self.number[2]) if x))
        out += [" ".join(f"**{x}**" if near else x for x, near in self.limits), self.why, md(self.each) if self.each else ""]
        out += [f"**{t}.** {' '.join(x)}" for t, x, _ in self.sections]            # (a paragraph each: side by side in a table they came out tiny)
        if self.small:
            s = self.small
            out += [f"**{s.title}**", md(Grid([s.corner, *(f"{x} ({y})" if y else x for x, y in s.head)],
                                              [[who, *(" · ".join(z for z in (f"**{x} ({self.over})**" if ok is False else x, y) if z) for x, y, ok in cells)] for who, cells in s.rows]))]
        if png:
            out += [f"![{self.caption}]({png})", self.caption]
        if self.how:
            head, question, text, first = self.how
            out += [f"## {head}", question, *text, *([f"### {first.title}", md(first)] if first else [])]
        return "\n\n".join(x for x in out if x)


def _escaped(v: str) -> str:
    """4.22e-6 is one number: never "4.22e-" at the end of a line and 6 on the next."""
    return re.sub(r"(?<![\w.])(\d(?:\.\d+)?e-\d+)", r'<bdi class="n">\1</bdi>', _html.escape(v))


def _whole(v: str) -> str:
    """A cell that is a number is never broken: 3.4 on one line and 9 on the next."""
    return ' class="n"' if re.fullmatch(r"[-+\u2212]?[\d.,]+(?:e[-+]?\d+)?%?", _BIDI.sub("", v)) else ""


def _grid(g: Grid) -> str:
    e = _escaped
    return ("<table><thead><tr>" + "".join(f"<th>{e(x)}</th>" for x in g.head) + "</tr></thead><tbody>"
            + "".join("<tr>" + "".join(f"<td><bdi{_whole(x)}>{e(x)}</bdi></td>" for x in r) + "</tr>" for r in g.rows) + "</tbody></table>")


CSS = """*{box-sizing:border-box}bdi.n{white-space:nowrap}html{background:#eef1f6}body{margin:0;font:400 13px/1.5 "IBM Plex Sans","IBM Plex Sans Hebrew",system-ui,"Segoe UI",Arial,sans-serif;color:#1d2a37}
main{width:min(900px,100%);min-height:100vh;margin:0 auto;background:#fff;padding:36px 56px;border-inline:1px solid #dde3ea}
h1{font-size:24px;line-height:1.25;font-weight:600;color:#0f1822;margin:10px 0 0}h1.not{color:#5a6979}h2{font-size:13px;font-weight:600;color:#0f1822;margin:0}
.by,.cap{color:#5a6979;margin:0}.lead{font-size:15px;margin:6px 0 0}.mine{margin:6px 0 0;white-space:pre-line}
.num{display:flex;align-items:center;gap:16px;margin:20px 0}.num b{font-size:52px;line-height:1;font-weight:600;color:#0f1822}.num b.ok{color:#1a7a43}.num b.bad{color:#855d00}.num span{font-size:15px}
.three{display:grid;grid-template-columns:repeat(3,1fr);gap:28px;margin-top:20px}.three section{border-top:2px solid #c3ccd6;padding-top:10px}.three .warn{border-color:#855d00}.three p{margin:4px 0}
figure{margin:22px 0 0;direction:ltr}figure svg{display:block;width:100%;height:auto}figcaption{color:#5a6979;margin-top:4px}
details{margin-top:14px}summary{cursor:pointer;color:#0f1822}details p{margin:6px 0}
.why{margin:0 0 6px}.lim{margin:0 0 6px;padding:0;list-style:none}.lim .near{color:#855d00;font-weight:600}
.small{margin-top:18px}.small table{width:auto;max-width:100%;margin:4px 0 0}.small td,.small th{padding-inline-end:24px;vertical-align:top}.small tbody th{color:#0f1822;font-weight:400}.small small{color:#5a6979;display:block}th,td{overflow-wrap:break-word}.small .bad{color:#a3271f;font-weight:600}
table{border-collapse:collapse;margin:10px 0;width:100%}th,td{text-align:start;padding:5px 10px 5px 0;border-bottom:1px solid #dde3ea}th{color:#5a6979;font-weight:500}td{font-variant-numeric:tabular-nums}
@media(max-width:700px){main{padding:20px}.three{grid-template-columns:1fr}}@page{size:A4;margin:12mm 14mm}@media print{html{background:#fff}body{font-size:12px;-webkit-print-color-adjust:exact;print-color-adjust:exact}main{border:0;padding:0;width:auto;min-height:0}h1{font-size:21px}.num{margin:12px 0}.num b{font-size:40px}.three{margin-top:12px;gap:20px}figure{margin-top:14px;break-inside:avoid}figure svg{max-height:80mm}.small{margin-top:12px}tr{break-inside:avoid}}"""


# ------------------------------------------------------------------ what it says

def _judge(t: Words, c: Dict[str, Any]) -> str:
    on = c.get("judged_on") or {}
    return t(f"cc_judge_{on['judge']}") if any(x["n"] > 1 for x in on.get("scenarios") or []) else ""


def _judged_on(t: Words, c: Dict[str, Any], goal: str) -> str:
    """miss, at the worst wind of 0 and 5, with payload 100. (T3.1)"""
    on = c.get("judged_on") or {"scenarios": [], "assumed": [], "judge": "worst"}
    many = [x for x in on["scenarios"] if x["n"] > 1]
    one = many[0] if len(many) == 1 and on["judge"] == "worst" and many[0]["values"] and many[0]["n"] <= 5 else None
    fixed = ", ".join([*(own_order(name_value(x['column'], own(x['values'][0]))) for x in on["scenarios"] if x["n"] == 1 and x["values"]), *(own_order(name_value(x['column'], own(x['value']))) for x in on["assumed"] if x["value"] is not None)])
    over = ", ".join(f"{x['column']} ({x['n']})" for x in many)
    how = t("bpWorstOf", col=iso(one["column"]), among=t.among(one["values"])) if one else \
        f"{_judge(t, c)} {t('bpOver', list=iso(over))}" if many else ""
    return ", ".join(x for x in (iso(goal), how, t("bpWith", list=iso(fixed)) if fixed else "") if x) + "." + (" " + t.said(on["repeats"]["said"]) if on.get("repeats") else "")


def _allowed(t: Words, conds: Sequence[Dict[str, Any]], any_of: bool, goal: str) -> str:
    """(the goal's own limit is said without its name only where it comes first: after another's it would read as that one's)"""
    return t("bpAllowed", list=", ".join(_limit(t, x, goal if not i else "") for i, x in enumerate(tightest(conds, any_of))))


def _limit(t: Words, c: Dict[str, Any], goal: str) -> str:
    """at most 30; overshoot at least 2"""
    if c.get("in") is None and c.get("op") in ("<=", ">="):
        text = t("rvAtMost" if c["op"] == "<=" else "rvAtLeast", v=t.num(number(c["value"])))
        return text if c["column"] == goal else f"{iso(c['column'])} {text}"
    return ltr(_label(c))


def tightest(conds: Sequence[Dict[str, Any]], any_of: bool = False) -> List[Dict[str, Any]]:
    """The limits as they are said: of two on one column and one way ("at most 25", "at most 30"), asked of every run, the tighter - the
    other adds nothing. `any_of`: one of them is enough, so each says something."""
    out: List[Tuple[Optional[int], Dict[str, Any]]] = []
    for c in conds:
        way = {"<": -1, "<=": -1, ">": 1, ">=": 1}.get(str(c.get("op"))) if c.get("in") is None and (c.get("mode") or "all") == "all" and isinstance(c.get("value"), (int, float)) else None
        k = None if way is None or any_of else next((k for k, (w, x) in enumerate(out) if w == way and x["column"] == c.get("column")), None)
        if k is None or way is None:
            out.append((way, c))
        elif (c["value"] - out[k][1]["value"]) * way > 0 or c["value"] == out[k][1]["value"] and c["op"] in ("<", ">"):
            out[k] = (way, c)
    return [c for _, c in out]


def _label(c: Dict[str, Any]) -> str:
    return f"{c['column']} ∈ {{{', '.join(map(str, c['in']))}}}" if c.get("in") is not None else f"{c['column']} {c['op']} {c['value']}"


def my_conclusion(study: Any) -> str:
    """K6: what the user wrote under the decision: one text of the study, for the page, the report and the command line."""
    v = (getattr(study, "extra", None) or {}).get("my_conclusion")
    return v if isinstance(v, str) else ""


def _stands(t: Words, x: Optional[Dict[str, Any]], c: Dict[str, Any]) -> str:
    """How it stands in one short line: "Solid: 6 of 6 beside it meet the limit." The whole sentence is under how it was done."""
    s = (x or {}).get("said")
    if not s or s["code"] != "solid":
        return t.said(s)
    b = x["beside"] if x else {}
    return f"{t.said(s).split(':')[0]}: {t.said({'code': 'h_beside', 'args': {'hold': b['hold'], 'run': b['run'], 'lim': s['args'].get('lim', 'many')}})}."


def _tried(t: Words, c: Dict[str, Any], more: bool = True) -> str:
    x = c.get("tried") or {}
    if not x.get("of"):
        return ""
    if x.get("more") and x.get("said"):              # beside the values typed too: both counts, named - never "all 6 tried" of 11
        return t.said(x["said"]) + (f" {t.said(x['short'])}" if x.get("short") else "")
    text = t("rvAllTried", n=t.n(x["n"])) if x["of"] == x["n"] else t("rvTried", n=t.n(x["n"]), of=t.n(x["of"]))
    text += t("rvTriedMore", n=t.n(x["more"])) if x.get("more") and more else ""
    return text[:1].upper() + text[1:] + "." + (f" {t.said(x['short'])}" if x.get("short") else "")


def _change(t: Words, c: Dict[str, Any], k: int, goal: str) -> Tuple[List[str], bool]:
    """What would change it, and whether something does. Of the chosen one the conclusion says it whole; of the best so far,
    each assumption's values where it breaks a limit and who holds there."""
    d = c.get("chosen")
    out: List[str] = []
    ch = (d or {}).get("changes") or {}
    if ch.get("state"):
        out = [t("bpNoSteps") if x["code"] == "change_no_steps" else t.said(x) for x in ch["said"]]
    elif k >= 0:
        for x in c["assumptions"]:
            for v in x["values"]:
                here = v["places"][k]
                if not here["run"] or here["holds"] is not False:
                    continue
                other = next((i for i, y in enumerate(v["places"]) if i != k and y["run"] and y["holds"]), None)
                then = "" if other is None else f" {t('bpThen', set=set_said(c['places'][other]['values'], c['places'][other].get('table')), v=number(v['places'][other]['goal']))}" \
                    f"{t('rvNothingBeside') if c['places'][other]['stands'] == 'single' else ''}."
                out.append((t("bpIfBy", c=x["column"], v=own(v["value"]), items=", ".join(map(t.said, here["by"]))) if here.get("by") else t("bpIf", c=x["column"], v=own(v["value"]), goal=goal, then=number(here["goal"]))) + then)
    if d and d["said"]["code"] == "chosen_fails":           # (said once, beside the number)
        out = [x for x in out if x != t.said(d["said"])]
    elif d and d["said"]["code"] != "chosen_stands":
        out.insert(0, t.said(d["said"]))
    breaks = ch["state"] not in ("none", "unknown") if ch.get("state") else bool(out)
    return out or ([t("bpNothingChanges")] if c.get("assumptions") and not (d and d["said"]["code"] == "chosen_fails") else []), breaks


def _who(t: Words, c: Dict[str, Any], goal: str) -> Optional[Small]:
    """The chosen, the best, the second and the solid one by what is assumed."""
    x = c.get("table")
    if not x:
        return None
    best, mine = (c.get("best") or {}).get("set"), ((c.get("chosen") or {}).get("now") or {}).get("set")
    star = "○" if open_star(c) else "★"                           # (the mark of the head: what is missing may still change it)
    return Small(t("rvTitleAssume", goal=goal, c=x["column"]), x["column"], [(own(v), t("rvAssumedAt") if v == x["assumed"] else "") for v in x["values"]],
                 [(f"{(star + '✓' if mine == best else '✓') if r['who'] == 'chosen' else star if r['star'] else r['n']} {t('rvWhoSoFar' if r['star'] and star == '○' and r['who'] == 'best' else 'rvWho_' + r['who'])}: {set_said(r['values'], r.get('table'))}",
                   [(number(q["goal"]), "", q["holds"]) if q["run"] and q["goal"] is not None else ("–", "", None) for q in r["cells"]]) for r in x["rows"]])


def left_said(t: Words, left: Optional[Dict[str, Any]]) -> List[str]:
    """K1: an input that varies and is "not used": it was not taken into account, and at what the one this is about was measured
    (conclusion.py: `left`) - as Results say it (coverage.ts leftOutText)."""
    code = "bpLeftOutAt" if (left or {}).get("chosen") else "swLeftOutAt"
    return [t(code, c=iso(x["column"]), v=ltr(", ".join(own(v) for v in x["at"]))) if x["at"] else t("swLeftOut", c=iso(x["column"])) for x in (left or {}).get("items") or []]


def _goals(b: Dict[str, Any]) -> str:
    """What a best gives: the goal; several - each by its name (as the page: coverage.ts goalsText)."""
    return own_order(", ".join(name_value(o['column'], number(o['value'])) for o in b["goals"])) if b.get("goals") else number(b["goal"])


def _tables(t: Words, c: Dict[str, Any]) -> Optional[Small]:
    """Each table at each scenario: how many hold of those measured there, and its best."""
    x = c.get("by_table")
    if not x or len(x["rows"]) < 2:
        return None
    h = " + ".join(x["columns"])
    goals = next((q["best"]["goals"] for r in x["rows"] for q in r["cells"] if q["best"] and q["best"].get("goals")), None)       # (several: the best is of them all together)
    best = lambda q: ("★ " if q.get("star") else "") + t("rvByTableBest", v=_goals(q["best"]))                                          # noqa: E731
    return Small(t("rvByTableTogether", h=iso(h), list=iso(" + ".join(g["column"] for g in goals))) if goals else t("rvByTable", h=iso(h)), h, [(", ".join(own(y) for y in v.values()), "") for v in x["values"]],
                 [(stem(r["table"] or "–"), [("–", "", None) if not q["n"] else (
                     t("rvByTableAll", n=q["n"]) if q["holding"] is None else t("rvByTableOf", k=q["holding"], n=q["n"], p=round(q["pct"] or 0)),
                     best(q) if q["best"] else "", None) for q in r["cells"]]) for r in x["rows"]])


def out_said(t: Words, on: Dict[str, Any]) -> List[str]:
    """The rounds and the tables that are not counted: "Round 2 is not counted." """
    from svcore.rounds_reader import said as rounds
    no, off = on["not_counted"], on.get("tables_not_counted")
    return [*([t("tpOut" if len(no) == 1 else "tpOuts", list=", ".join(ltr(x) for x in rounds(no).split(", ")))] if no else []),
            *([t("tpTablesOut", list=", ".join(iso(stem(x["name"])) for x in off))] if off else [])]


def computed_said(t: Words, on: Dict[str, Any], many: bool) -> str:
    """How the calculation came to its rows, whole: the sentence of the strip (counted.computed_on)."""
    from svcore.rounds_reader import said as rounds
    rs, no = on["rounds"], on["not_counted"]
    listed = lambda v: ", ".join(ltr(x) for x in rounds(v).split(", "))                                   # noqa: E731
    what = [t("tpOnMany", n=len(rs), of=len(rs) + len(no), list=listed(rs)) if many and no else t("tpOnRound" if len(rs) == 1 else "tpOnRounds", list=listed(rs))] if rs else []
    what += [iso(stem(x["name"])) for x in on.get("tables") or []]
    out = [t("tpOn", what=what[0] if len(what) == 1 else t("tpAnd", a=", ".join(what[:-1]), b=what[-1]) if what else "")]
    if "sent" in on:
        if rs:
            lost = [t(f"{key}1") if on[k] == 1 else t(key, n=t.n(on[k])) for k, key in (("failed", "tpFailed"), ("not_run", "tpNotRun"), ("unmatched", "tpUnmatched"), ("waiting", "tpWaiting")) if on.get(k)]
            out.append(", ".join([t("tpBack", back=t.n(on["back"]), sent=t.n(on["sent"])), *lost]) + ".")
    else:
        out.append(t("tpRead" if on.get("no_result") else "tpReadAll", n=t.n(on.get("rows") or 0), e=t.n(on.get("no_result") or 0)))
    if on.get("written"):
        out.append(t("tpWritten", list=listed(on["written"]["rounds"]), n=t.n(on["written"]["runs"])))
    out += out_said(t, on)
    if on.get("cut"):
        out.append(t("tpInCalc", n=t.n(on["runs"])) + " " + "; ".join(t(f"tpCut_{x['code']}", n=t.n(x["n"]), expr=ltr(x.get("expr") or ""), names=iso(", ".join(x.get("columns") or x.get("left") or {}))) for x in on["cut"]) + ".")
    if on.get("fixed"):
        out.append(t("tpFixed", n=on["fixed"]) + ".")
    return " ".join(out)


def _how(t: Words, p: Any, a: Dict[str, Any], q: Dict[str, Any], c: Dict[str, Any], on: Dict[str, Any], part: bool, src: Optional[str], limits: str, found: Any,
         rest: Sequence[str]) -> Tuple[str, str, List[str], Optional[Grid]]:
    from svcore import counted
    from svcore.sweep import best_sets
    objs, goal = q.get("objectives") or [], q.get("goal") or {}
    names = iso(" + ".join(x for x in p.params if x != src))
    ask = t("tpBossAskHold", names=names) if not goal.get("column") else t("tpBossAskBest", names=names, goal=iso(", ".join(o["column"] for o in objs))) if len(objs) > 1 else \
        t("tpBossAsk" if goal.get("direction") == "min" else "tpBossAskMax", names=names, goal=iso(goal["column"]))
    text = [*([" ".join(rest)] if rest else []), computed_said(t, on, len(on["rounds"]) + len(on["not_counted"]) > counted.MANY)]
    for n in p.params:
        if n != src:
            u = [own(v) for v in sorted({x for x in np.asarray(a["data"][n], dtype=object).tolist() if x is not None and x == x}, key=in_order)]
            text.append(ltr(f"{n}: " + (f"{u[0]} … {u[-1]} ({len(u)})" if len(u) > 8 else ", ".join(u))))
    assumed = [x for x in (c.get("judged_on") or {}).get("assumed") or [] if x["value"] is not None]
    every = [h for h in p.holds if h not in {x["column"] for x in assumed}]
    if every and not part:
        text.append(t("tpBossIn", names=iso(", ".join(every))))
    if assumed:
        text.append(t("tpBossAssumed", list=", ".join(own_order(name_value(x['column'], own(x['value']))) for x in assumed)))
    if limits:
        text.append(t("tpBossLimits", list=limits))
    first = None
    if c.get("best") and not part:
        got = best_sets.table(p, a, q, "top", FIRST, False, found)
        cols = [(i, x) for i, x in enumerate(got["columns"]) if x["group"] != "command"]
        cmd = next((i for i, x in enumerate(got["columns"]) if x["group"] == "command"), None)
        if cmd is not None and got["rows"] and got["rows"][0][cmd]:
            text.append(ltr(got["rows"][0][cmd]))
        name = {"rank": "#", "rounds": t("tpDtRound"), "scenarios": t("tpBossRan"), "score": t("swScoreOne"), "_source": t("tpDtTable")}
        if got["rows"]:
            say = lambda x, v: own(v) if x["group"] == "input" else number(v) if isinstance(v, (int, float)) else str(v or "").replace(" of ", " / ") if x["name"] == "scenarios" else stem(v)      # noqa: E731
            first = Grid([x["name"] if x["group"] in ("input", "output") else name.get(x["name"], x["name"]) for _, x in cols], [[say(x, r[i]) for i, x in cols] for r in got["rows"]], t("tpBossTen" if len(got["rows"]) != 1 else "tpBossTen1", n=len(got["rows"])))
    return t("bpHow"), ask, text, first


def _date(lang: str, when: Optional[datetime.datetime]) -> str:
    d = when or datetime.datetime.now()
    m = MONTHS[lang][d.month - 1]
    return f"{d.day} {'ב' if lang == 'he' else ''}{m} {d.year}"


def called(study: Any, file: str, p: Any, q: Dict[str, Any]) -> str:
    """What this is called when nobody said: the study's name; of ready tables the file's, with the tables counted when some are
    left out: "three_b · design_B"."""
    if study is not None:
        return str(study.name or "") or re.sub(r"\.svstudy(\.json)?$", "", str(study.path or "").replace("\\", "/").rsplit("/", 1)[-1]) or file
    from svcore.sweep.evaluate import source_of
    src = source_of(p.df)
    on = list(dict.fromkeys(stem(x) for x in p.df[src].dropna())) if src and q.get("sources_not_counted") else []
    return " · ".join(x for x in (file, " + ".join(on)) if x)


def page(p: Any, a: Dict[str, Any], q: Dict[str, Any], c: Dict[str, Any], words: Dict[str, str], lang: str = "en", study: Any = None, table: Any = None,
         title: str = "", name: str = "", mine: Optional[str] = None, how: bool = False, when: Optional[datetime.datetime] = None) -> Page:
    """The page of an answer (prepare + answer) and its conclusion. title: what this is called (the study's name, the table's);
    name: who sends it; mine: *my conclusion*, as it was written (None: the study's own, K6); how: with how it was done."""
    from svcore.sweep.evaluate import said_of_tables, source_of
    from svcore.sweep.missed import missed
    t = Words(words, lang)
    src = source_of(p.df)
    m = None if study is not None else missed(p, q, np.asarray(a["data"]["#holds"]) == 1, src or "")
    part = m if m and not m["whole"] else None                    # a ready table where nothing ran in every scenario (C4)
    goal = (q.get("goal") or {}).get("column") or ""
    label = t("cc_score") if goal == "#score" else goal
    conds = q.get("conditions") or []
    limits = ", ".join(ltr(a["conditions"][next(i for i, y in enumerate(conds) if y is x)]["label"]) for x in tightest(conds, q.get("combine") == "or"))
    on = a.get("computed_on") or said_of_tables(p, q, [x["label"] for x in a["conditions"]], title)["computed_on"]
    d, best, places, head = c.get("chosen"), c.get("best"), c.get("places") or [], c.get("head")
    now = (d or {}).get("now")
    of = (lambda i: f" ({iso(stem(p.df[src].iloc[p.first_row[i]]))})" if src and src in p.params and i is not None else "")
    own_set = d["set"] if d else (best or {}).get("values")
    value = (now or {}).get("goal", d["goal"]) if d else (best or {}).get("goal")
    value = d["goal"] if d and value is None else value
    its = now if d else places[0] if places else None
    k = next((i for i, x in enumerate(places) if own_set and all(x["values"].get(n) == v for n, v in own_set.items())), -1)
    change, breaks = _change(t, c, k, label)
    heads = [("○ " if x["mark"] == "none" else "★ " if x["mark"] in ("star", "luck") and x["parts"][0]["code"] == "h_set" else f"{x['mark']} " if isinstance(x["mark"], int) and not isinstance(x["mark"], bool) else "") + t.parts(x["parts"])
             for x in (head or {}).get("lines") or []]
    if d:
        lead = d.get("why") or ""
    elif head:
        mark = {"none": "○ ", "star": "★ ", "luck": "★ "}.get(str(head["mark"]), "") if head["title"]["code"] == "h_set" else ""
        lead = "\n".join([mark + t.parts([head["title"]]) + (of((best or {}).get("set")) if head.get("title_set") is not None and best else ""), *heads])
    else:
        lead = ""
    number_ = None
    # several goals: the others beside the first, each with its number - it is ranked by all of them
    more = "".join(f" · {own_order(name_value(n, number(v)))}" for n, v in list((its or {}).get("goals", {}).items())[1:] if v is not None)
    if value is not None and goal and (d or not part):
        what = f"{iso(label)}{more}. {t.said(its['measured']['said'])}" if its and its["measured"]["said"] else _judged_on(t, c, label)[:-1] + more + "."
        allowed = _allowed(t, conds, q.get("combine") == "or", goal) if conds else ""
        fails = t.said(d["said"]) if d and now and d["said"]["code"] == "chosen_fails" else ""
        number_ = (number(value), what, " ".join(x for x in (allowed, fails) if x), its["holds"] if its else None)
    lim = [] if number_ or not conds else [(_allowed(t, conds, q.get("combine") == "or", goal), False)]       # (no one number to tell them beside)
    lim += [(x, True) for x in out_said(t, on)]                          # "all 60 came back" is of those counted: what is left out may be better
    lim += [(t.parts([x]), True) for x in (head or {}).get("notes") or []]
    lim += [(t.said(x), x["code"].startswith("n_text")) for x in c.get("noticed") or [] if x["code"].startswith(("n_bound", "n_text"))]          # (a cell that is no number: read as empty, or judged by its bound)
    if d and now is None and heads:                                      # J13: it is not among those counted now - said first, with what it was
        lim.insert(0, (heads[0], True))
    if d and len(heads) > 1:
        lim.append((heads[1], now is not None and d["said"]["code"] != "chosen_stands"))
    # (nothing chosen: the head's lines, printed above, told the limits of the one they are of)
    told = {y["args"].get("goal", y["args"].get("column")) for x in [{"parts": [head["title"]], "set": head.get("title_set")}, *head["lines"]] for y in x["parts"]
            if x.get("set") in (None, (its or {}).get("set")) and "then" in y["args"]} if head and not d else set()
    lim += [(t.said(x["said"]), x["near"]) for x in (its or {}).get("limits") or [] if x["said"] and x["column"] not in told and (x["near"] or x["column"] != goal)]
    lim += [(x, True) for x in left_said(t, c.get("left"))]
    back = "" if "sent" not in on else t("bpBack", n=t.n(on["sent"])) if on["back"] == on["sent"] else t("bpBackSome", n=t.n(on["back"]), of=t.n(on["sent"]))
    apart = bool(d) and (now or {}).get("is") != 1
    gone = d is not None and now is None
    trust = [] if gone else [_stands(t, its, c), back, _tried(t, c, False), *([] if apart else [t.said(x) for x in c.get("said") or []])]
    longer = [] if gone else [x for x in (t.said((its or {}).get("said")), _tried(t, c)) if x and x not in trust]
    why_not = (d or {}).get("why_not")
    why = t.said({**why_not["said"], "args": {**why_not["said"]["args"], "set": ", ".join(f"{n} {own(v)}" for n, v in why_not["set"].items() if n != src and known(v))}}) if why_not else ""
    if gone:
        change, breaks = [], False
    said_ = (my_conclusion(study) if mine is None else mine).strip()
    own_ = bool(said_) and d is None                      # (his words are the conclusion: never beside them that there is none, or that one is to be chosen)
    main = (head or {}).get("main")                       # the action Results put first
    nxt = [t("bpNextGoal")] if main == "goal" else [t("bpNextChoose")] if main in ("choose", "again") and not own_ else []
    if d:
        filmed = any(isinstance(r, dict) and r.get("state") == "done" and r.get("files") and all((r.get("values") or {}).get(n) == v for n, v in d["set"].items())
                     for r in (getattr(study, "extra", None) or {}).get("recordings") or [])
        nxt = [t("bpNextRecorded")] if filmed else [t("bpNextRecord")] if study is not None and study.launcher.submit else []
    near = d.get("next") if d is not None and apart else next((x for x in c.get("next") or [] if x["how"] == "around"), None)
    if near and not near.get("error") and near["runs"]:
        nxt.append(t("bpNextCloser", n=t.n(near["runs"]), mark="✓" if apart else "○" if open_star(c) else "★"))
    # a promise only of what is solid and meets the limits; else the same lines are what is known
    sure = its is not None and its.get("stands") == "solid" and its.get("holds") is not False
    sections = [(t("bpTrust" if sure else "bpKnown"), trust, False), (t("bpMind"), [t.said(x) for x in c.get("facts") or [] if x["code"].startswith("unequal")], False), (t("bpChange"), change, breaks), (t("bpNext"), nxt, False)]
    if study is not None and table is not None and len(study.tables) > 1:       # a page of one table of several says so, and what the others gave
        from svcore import whole
        from svcore.sweep.conclude import said as one
        sections.insert(0, (t("bpTables"), [t.said(x) + "." for x in [one("h_table_of", name=str(table.name or table.id), n=len(study.tables)), *whole.other_tables(study, table)]], False))
    cards = [(x, [z for z in y if z], w) for x, y, w in sections]
    left = [*longer, *(z for _, y, _ in cards for z in y[LINES:])]
    shown = None if part else picture(a, q, c, t, _judge(t, c), label)
    caption = "" if shown is None or shown.kind != "xy" else t("bpCaptionPlain" if conds else "rvEach") + (" " + t("bpCaption", c=shown.input) if shown.input and len(q.get("objectives") or []) < 2 else "")
    each = None
    objs_ = q.get("objectives") or []                     # (several goals: the best of them together, each with its value - as the card beside the picture)
    if part:
        each = Grid([" + ".join(part["holds"]), *([t("tpDtHold")] if conds else []), *([" + ".join(o["column"] for o in objs_) if len(objs_) > 1 else part["goal"], ""] if part["goal"] else [])],
                    [[", ".join(f"{n} {own(v)}" for n, v in x["at"].items()), *([f"{x['holding']} / {x['sets']}"] if conds else []),
                      *(["★ " + _goals(x["best"]) if x["best"] else "–", combination(x["best"]["params"]) if x["best"] else ""] if part["goal"] else [])] for x in part["each"]])
    return Page(lang, " · ".join(iso(x) for x in (title, _date(lang, when), name.strip()) if x),
                t("bpChose", set=set_said(d["set"], d.get("table") or (now or {}).get("table"))) if d else t("tpBossMine" if own_ else "bpNotYet"), d is not None, own_, lead, said_, number_, lim,
                why, [(x, y[:LINES], w) for x, y, w in cards if y], each, _tables(t, c) if part else _who(t, c, label),
                t("rhWordOver1" if len(conds) == 1 else "rhWordOver"), shown, caption,
                _how(t, p, a, q, c, on, bool(part), src, limits, (study, table) if study is not None and table is not None else None, left) if how else None)
