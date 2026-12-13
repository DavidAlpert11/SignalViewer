"""A report without the app (1.50, owner 2026-12-09: "the command line makes a report"): the automatic report of
the files given - the app's *Automatic report - everything found*, the same parts under the same headings - or a
report the user wrote (Markdown with [[parts]], [[plot A, B]] and {{ values }}), made of ONE set of open files.

    signalviewer-cli report --auto run_*.csv --out report.html
    signalviewer-cli report --doc my_report.md flight.bin --out flight.pdf

`auto_text` is the twin of the page's readyText (frontend/src/reportReady.ts: "auto" and "runs") - a fixture both
sides' tests read (tests/data/auto_text.json) keeps them one text. `prepare` does for a written text what the page's
prepareDoc does (frontend/src/reportDoc.ts) for what needs no session: the ready-made parts, plots from signal names
and values; a tab, the notes or the verdict of a session is said in place as only the app's. The drawing is
app/reportdoc.py's, as for a report made in the app.
"""
import os
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

from app.report_words import WORDS
from app.reportparts_base import PALETTE, PARTS

FORMATS = {"html": ".html", "pdf": ".pdf", "docx": ".docx", "pptx": ".pptx", "md": ".md"}   # RP 8: + the HTML deck ("deck", .html) by --format only
# the parts' own words in what `prepare` says of a reference only the app can fill
ONLY_APP = {"en": "[[{ref}]] is filled from a session in the app (a tab, notes, a verdict, Sweeps): the command line has the ready-made parts ({parts}), [[plot A, B]] and {{{{ values }}}}.",
            "he": "[[{ref}]] מתמלא מתוך סשן באפליקציה (לשונית, הערות, הכרעה, מעטפות ריצה): בשורת הפקודה יש את החלקים המוכנים ({parts}), ‎[[plot A, B]] ו-{{{{ ערכים }}}}."}
NO_TABLE = {"en": "No results table given with --sweep is named \"{name}\".", "he": "אף טבלת תוצאות שניתנה ב-‎--sweep אינה בשם \"{name}\"."}
NO_SIGNAL = {"en": "No open file has a signal named \"{name}\".", "he": "באף קובץ פתוח אין סיגנל בשם \"{name}\"."}
_MARK = "\u27e6%d\u27e7"


def sweep_lines(names: Sequence[str]) -> List[str]:
    """AR 4: the Sweeps tables given to the command line - `[[sweep auto]]` for one, a section per table for several."""
    if len(names) <= 1:
        return ["[[sweep auto]]"]
    return [x for n in names for x in ("### " + n, "[[sweep %s auto]]" % n)]


def auto_text(scan: Dict[str, Any], lang: str = "en", kind: str = "auto", for_file: bool = False,
              sweeps: Sequence[str] = ()) -> str:
    """The automatic report's text for what `scan` (app.reportparts.scan) found. `kind` "runs": the several-runs
    report. `for_file`: nobody will write in it - no prompts ("Write here what was tested"), no empty Conclusion.
    AR 4: `sweeps` - the names of results tables read too: their section first, after the answer (a report of
    tables only when no recording is open)."""
    W = WORDS.get(lang, WORDS["en"])
    if sweeps and not scan["files"]:
        out = ["# " + W["rpTitleSweeps"], "[[answer]]"] + sweep_lines(sweeps)
        return "\n\n".join(out) + "\n"
    names = [f["name"] for f in scan["files"]]
    files = W["rpFilesMany"].format(n=len(names), first=names[0], last=names[-1]) if len(names) > 3 else ", ".join(names)
    n = len(scan["files"])
    has = {"pairs": bool(scan["pairs"]), "nav": len(scan["objects"]) >= 2, "states": bool(scan["states"]),
           "tracks": scan["tracks"] > 0, "many": n >= 2, "streams": bool(scan.get("streams"))}
    auto = kind == "auto"
    out = ["# %s%s" % (W["rpTitleAuto" if auto else "rpTitleRuns"], " - " + files if files else "")]
    if not for_file:
        out.append(W["rpIntro"])
    out += ["[[answer]]", "[[summary]]"]          # AR 1: the answer and its key numbers first (the folded sections are the contents)
    if sweeps:
        out += ["## " + W["rpHTuning"]] + sweep_lines(sweeps)
    if auto and scan.get("checks"):
        out += ["## " + W["rpHReq"], "[[requirements]]"]
    if auto:
        out += ["## " + W["rpHRecording"], "[[overview]]", "## " + W["rpHHealth"], "[[health | quiet]]", "## " + W["rpHScenario"]]
        if has["states"]:
            out.append("[[states]]")
        if has["tracks"]:
            out.append("[[trajectory]]")
        out += ["### " + W["rpHMoments"], "[[moments | quiet]]"]
        if has["streams"]:
            out += ["## " + W["rpHMessages"], "[[messages]]"]
        if has["pairs"]:
            out += ["## " + W["rpHTracking"], "[[tracking]]"]
        if has["nav"]:
            out += ["## " + W["rpHNav"], "[[navigation]]"]
        if scan.get("chain"):
            out += ["## " + W["rpHChainTable"], W["rpChainGlance"], "[[chain table]]"]
    if n >= 3:
        out += ["## " + W["rpHRuns"], "[[runs]]"] + (["## " + W["rpHRunsWhy"], "[[runs why]]"] if n >= 5 else [])
    if has["many"] and (not auto or not has["streams"]):
        out += ["## " + W["rpHCompare"], "[[differences]]"]
    if not for_file:
        out += ["## " + W["rpHConclusion"], W["rdSummaryHint"]]
    return "\n\n".join(out) + "\n"


def _code_ranges(text: str) -> List[Tuple[int, int]]:
    return [(m.start(), m.end()) for m in re.finditer(r"^(```|~~~)[^\n]*\n[\s\S]*?(^\1[^\n]*$|\Z)|`[^`\n]+`", text, re.M)]


def _signal_ids(store, rids: Sequence[str], name: str) -> List[str]:
    """A signal by its name as people write it: exact, else without its unit, else in any case - from every file that
    has it; `{file:name}` one file's."""
    from svcore.naming import without_unit
    pool = list(rids)
    m = re.fullmatch(r"\{([^:}]+):([^}]+)\}", name)
    if m:
        pool = [r for r in rids if store.get(r).name == m.group(1).strip() or r == m.group(1).strip()]
        name = m.group(2).strip()
    name = name.strip("{}").strip()
    for key in (lambda s: s, without_unit, lambda s: without_unit(s).casefold()):
        hits = [f"{r}/{n}" for r in pool for n in store.get(r).run.signals if key(n) == key(name)]
        if hits:
            return hits
    return []


def _plot_item(store, rids: Sequence[str], body: str, opts: Sequence[str], lang: str, raw: str) -> Dict[str, Any]:
    xy = bool(re.match(r"xy\s", body, re.I))                # `plot xy X, Y`: an X-Y, as the app's (reportDoc.ts plotRefItem)
    if xy:
        body = body[3:].strip()
    ids: List[str] = []
    for name in [x.strip() for x in body.split(",") if x.strip()]:
        hits = _signal_ids(store, rids, name)
        if not hits:
            return {"kind": "error", "error": NO_SIGNAL.get(lang, NO_SIGNAL["en"]).format(name=name), "src": raw}
        ids += [h for h in hits if h not in ids]
    rng = None
    tbl = "none"
    for o in opts:
        w = re.fullmatch(r"(-?[\d.]+)\s*(?:\.\.|–|-|to)\s*(-?[\d.]+)\s*s?", o)
        a = re.fullmatch(r"around\s+(-?[\d.]+)\s*s?", o)
        if w and float(w.group(2)) > float(w.group(1)):
            rng = [float(w.group(1)), float(w.group(2))]
        elif a:
            rng = [float(a.group(1)) - 10, float(a.group(1)) + 10]
        elif o in ("table", "table only"):
            tbl = "only"
        elif o not in ("all", "no table", "notable"):
            return {"kind": "error", "error": "%s?" % o, "src": raw}
    if xy and len(ids) < 2:
        return {"kind": "error", "error": "plot xy X, Y: %s?" % body, "src": raw}
    xs, ids = (ids[0], ids[1:]) if xy else (None, ids)
    many = len({i.split("/", 1)[0] for i in ids}) > 1
    lines = [{"id": i, "label": ("%s: %s" % (store.get(i.split("/", 1)[0]).name, i.split("/", 1)[1])) if many else i.split("/", 1)[1],
              "color": PALETTE[k % len(PALETTE)], "width": 1.5, "scale": 1, "offset": 0, "state": bool(store.labels(i)), "tOffset": 0}
             for k, i in enumerate(ids)]
    title = ", ".join(dict.fromkeys(i.split("/", 1)[1] for i in ids))
    plot: Dict[str, Any] = {"title": title, "caption": "", "mode": "xy" if xs else "time", "range": rng, "signals": lines}
    if xs:
        plot.update(xSignal=xs, xLabel=xs.split("/", 1)[1])
    return {"kind": "plots", "plots": [plot], "table": tbl, "tab": "", "src": raw}


_FMT = re.compile(r"\s:\s*([<>^=]?[+\- ]?#?0?\d*[,_]?(?:\.\d+)?[bcdeEfFgGnosxX%]?)\s*$")


def _value_item(store, rids: Sequence[str], raw: str, vars_: List[str]) -> Dict[str, Any]:
    """{{ max(Roll) }} -> the server's value item: signal names (the longest first; a name in braces as written)
    become v0, v1... with their ids. A name in several files is read from the first that has it."""
    from svcore.naming import without_unit
    body, fmt_, assign = raw.strip(), "", None
    f = _FMT.search(body)
    if f and f.group(1) and not re.search(r"[{}]", f.group(1)):
        fmt_, body = f.group(1), body[:f.start()].strip()
    a = re.fullmatch(r"([A-Za-z_\u0590-\u05FF][\w\u0590-\u05FF]*)\s*=(?!=)\s*([\s\S]+)", body)
    if a:
        assign, body = a.group(1), a.group(2)
    names: Dict[str, str] = {}                              # how it may be written -> its id (the first file wins)
    for r in rids:
        for n in store.get(r).run.signals:
            for w in (n, without_unit(n)):
                names.setdefault(w, f"{r}/{n}")
    sources: List[str] = []
    shown: Dict[str, str] = {}

    def var(sid: str) -> str:
        if sid not in sources:
            sources.append(sid)
            shown["v%d" % sources.index(sid)] = sid.split("/", 1)[1]
        return "v%d" % sources.index(sid)

    strings: List[str] = []

    def keep(m: "re.Match[str]") -> str:                   # a quoted name (a condition's) is not a signal
        strings.append(m.group(0))
        return "\ue000%d\ue000" % (len(strings) - 1)

    def braced(m: "re.Match[str]") -> str:
        w = m.group(1).strip()
        if w in names:
            return var(names[w])
        # {file.csv:Roll} - one file's signal, as the app writes it when several files have the name (and [[plot]] reads it)
        hits = _signal_ids(store, rids, m.group(0)) if ":" in w else []
        return var(hits[0]) if hits else m.group(0)

    expr = re.sub(r'"[^"]*"|\'[^\']*\'', keep, body)
    expr = re.sub(r"\{([^{}]+)\}", braced, expr)
    for w in sorted(names, key=len, reverse=True):
        if w in expr:
            sid = names[w]
            expr = re.sub(r"(?<![\w.\]\ue001])%s(?![\w.\[(])" % re.escape(w), lambda _m: "\ue001" + var(sid), expr)
    expr = expr.replace("\ue001", "")
    expr = re.sub("\ue000(\\d+)\ue000", lambda m: strings[int(m.group(1))], expr)
    item: Dict[str, Any] = {"kind": "value", "expr": expr, "sources": sources, "conds": {}, "names": shown, "fmt": fmt_, "src": raw}
    if assign:
        item["assign"] = assign
        vars_.append(assign)
    return item


def prepare(store, text: str, rids: Sequence[str], lang: str = "en", sweeps: Sequence[str] = ()) -> Tuple[str, List[Dict[str, Any]], List[str]]:
    """The text with every [[...]] / {{...}} replaced by a marker, what each stands for, and what could not be
    filled (said in place in the report too)."""
    text = re.sub(r"^[ \t]*<!--[\s\S]*?-->[ \t]*(\n|$)|<!--[\s\S]*?-->", "", text, flags=re.M)
    prompts = {WORDS[l][k] for l in WORDS for k in ("rpIntro", "rdSummaryHint")}
    text = "\n".join(ln for ln in text.split("\n") if ln.strip() not in prompts)
    code = _code_ranges(text)
    items: List[Dict[str, Any]] = []
    problems: List[str] = []
    vars_: List[str] = []
    server = [p for p in PARTS if p != "sweep"]

    def one(m: "re.Match[str]") -> str:
        if any(a <= m.start() < b for a, b in code):
            return m.group(0)
        k = len(items)
        if m.group(1) is not None:
            raw = m.group(1)
            target, _, rest = raw.partition("|")
            name = target.strip()
            head = name.split()[0].lower() if name.split() else ""
            opts = [x.strip() for x in rest.split(",") if x.strip()]
            if head == "sweep" and sweeps:               # AR 4: a results table given on the command line - read with no question
                arg = name[len(head):].strip()
                bits = arg.split()
                if bits and bits[-1].lower() == "auto":
                    want = " ".join(bits[:-1]).strip().lower()
                    pick = [s for s in sweeps if want in (os.path.basename(s).lower(), os.path.splitext(os.path.basename(s))[0].lower())] if want else list(sweeps[:1])
                    if pick:
                        items.append({"kind": "part", "part": "sweep", "arg": "auto", "opts": opts, "runs": [], "sweep": {"file": pick[0]}, "src": raw})
                    else:
                        items.append({"kind": "error", "error": NO_TABLE.get(lang, NO_TABLE["en"]).format(name=want), "src": raw})
                else:
                    items.append({"kind": "error", "error": ONLY_APP.get(lang, ONLY_APP["en"]).format(ref=raw.strip(), parts=", ".join(server)), "src": raw})
            elif head in server:
                items.append({"kind": "part", "part": head, "arg": name[len(head):].strip(), "opts": opts, "runs": list(rids), "src": raw})
            elif head == "plot" and len(name) > 5:
                items.append(_plot_item(store, rids, name[5:].strip(), [o.lower() for o in opts], lang, raw))
            else:
                items.append({"kind": "error", "error": ONLY_APP.get(lang, ONLY_APP["en"]).format(ref=raw.strip(), parts=", ".join(server)), "src": raw})
        else:
            items.append(_value_item(store, rids, m.group(2), vars_))
        if items[k].get("error"):
            problems.append("%s: %s" % (m.group(0)[:60], items[k]["error"]))
        return _MARK % k

    out = re.sub(r"\[\[((?:[^\]\n]|\](?!\](?!\])))+)\]\]|\{\{(?!\{)([\s\S]+?)\}\}", one, text)
    return out, items, problems


def make(store, rids: Sequence[str], out: str, fmt: Optional[str] = None, lang: str = "en", theme: str = "light",
         title: Optional[str] = None, doc: Optional[str] = None, kind: str = "auto", deck: str = "short",
         sweeps: Sequence[str] = ()) -> Dict[str, Any]:
    """One report of the open runs `rids` written to `out`: the automatic report (`kind` "auto" / "runs"), or the
    text `doc` (Markdown); as a presentation (`fmt` deck / pptx, RP 8) its `deck` reading - short or lecture.
    Returns {report, format, parts, plots, problems}."""
    from app import reportdoc
    from app.reportparts import scan
    fmt = fmt or {v: k for k, v in FORMATS.items()}.get(os.path.splitext(out)[1].lower(), "html")
    if fmt not in FORMATS and fmt != "deck":
        raise ValueError("The report is .html, .pdf, .docx, .pptx (a presentation; --format deck: one HTML page of slides) or .md (Markdown).")
    names = [os.path.splitext(os.path.basename(s))[0] for s in sweeps]
    text = doc if doc is not None else auto_text(scan(store, rids), lang, kind, for_file=True, sweeps=names)
    body, items, problems = prepare(store, text, rids, lang, sweeps)
    m = re.search(r"^#\s+(.+)$", text, re.M)
    req: Dict[str, Any] = {"path": out, "format": fmt, "title": title or (m.group(1).strip() if m else ""), "lang": lang, "theme": theme,
           "text": body if not title or not m else body.replace(m.group(0), "# " + title, 1), "items": items, "notes": [], "assets": {}, "deck": deck}
    os.makedirs(os.path.dirname(os.path.abspath(out)) or ".", exist_ok=True)
    page = reportdoc.build_doc(store, req, fmt, out)
    if page is not None:
        with open(out, "w", encoding="utf-8") as fh:
            fh.write(page)
    return {"report": out, "format": fmt, "parts": sum(1 for it in items if it.get("kind") == "part"),
            "plots": sum(len(it.get("plots") or []) for it in items if it.get("kind") == "plots"), "problems": problems}
