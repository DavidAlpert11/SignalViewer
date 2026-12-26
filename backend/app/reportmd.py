"""AG13: the report as Markdown - for an agent to read and to quote, for a wiki or a merge request. The same text,
parts, values and plots as the HTML / PDF / Word report (reportdoc.resolve, reportparts.expand_all); each plot is a
picture in a folder beside the file (<name>_files/plot-N.png), drawn as the Word report draws it."""
import base64
import os
import re
from typing import Dict, List

from app import report as R
from app.reportdoc import MARK, resolve


def _cell(v) -> str:
    return str(v).replace("|", "\\|").replace("\n", " ")


def _table(head: List[str], rows: List[List[str]]) -> str:
    if not rows:
        return ""
    out = ["| " + " | ".join(_cell(h) for h in head) + " |", "|" + "---|" * len(head)]
    out += ["| " + " | ".join(_cell(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def build_doc_md(store, req: Dict, path: str, progress=None) -> str:
    """The Markdown text (the caller writes it); the plots' pictures are written here."""
    lang = req.get("lang", "en")
    S = R.STRINGS.get(lang, R.STRINGS["en"])
    items = [dict(x) for x in (req.get("items") or [])]
    text = str(req.get("text") or "")
    if any(it.get("kind") == "part" for it in items):
        from app.reportparts import WithExtra, expand_all
        text, extra = expand_all(store, text, items, lang, final=True, foldable=False)
        store = WithExtra(store, extra)
    # the parts are written in the text now: resolve computes the rest (values, plots)
    _, items = resolve(store, {**req, "text": text, "items": [{"kind": "spent"} if it.get("kind") == "part" else it for it in items]},
                       progress, for_html=False)
    stem = os.path.splitext(os.path.basename(path))[0]
    folder = os.path.join(os.path.dirname(os.path.abspath(path)), stem + "_files")
    n = [0]

    def picture(p: Dict) -> str:
        png = base64.b64decode(p["geo_png"]) if p.get("geo_png") else R.figure_bytes(
            R.render_figure(p, "light", size=(7, 5) if p["mode"] in ("xyz", "contour") else (9, 3.6), dpi=150), "png")
        n[0] += 1
        os.makedirs(folder, exist_ok=True)
        name = f"plot-{n[0]}.png"
        with open(os.path.join(folder, name), "wb") as f:
            f.write(png)
        return f"{stem}_files/{name}"

    def block(it: Dict) -> str:
        kind = it.get("kind")
        if it.get("error"):
            return f"> ⚠ {it['error']}"
        if kind == "plots":
            out = []
            for p in it.get("data") or []:
                if not (p["signals"] or p.get("env") is not None or p.get("geo_png")):
                    continue
                title = p["title"] or S["plot"]
                part = [f"**{title}**"]
                if it.get("table") != "only":
                    part.append(f"![{title.replace('[', '(').replace(']', ')')}]({picture(p)})")
                rows = [s for s in p["signals"] if s.get("stats")]
                if rows and p["mode"] != "xy" and it.get("table") != "none":
                    part.append(_table([S["signal"], S["min"], S["max"], S["mean"], S["rms"], S["std"]],
                                       [[s["label"]] + ["" if s["stats"].get(c) is None else f"{s['stats'][c]:.6g}"
                                                        for c in ("min", "max", "mean", "rms", "std")] for s in rows]))
                out.append("\n\n".join(part))
            return "\n\n".join(out)
        if kind == "sections":
            out = []
            for sec in R._process_first(it.get("sections") or []):
                part = [f"## {sec.get('title') or ''}"]
                if sec.get("text"):
                    part.append(str(sec["text"]))
                if sec.get("items"):
                    part.append("\n".join(f"- {x}" for x in sec["items"]))
                tb = sec.get("table")
                if tb and tb.get("rows"):
                    part.append(_table([str(h) for h in tb.get("head") or []], [[str(c) for c in r] for r in tb["rows"]]))
                out.append("\n\n".join(part))
            return "\n\n".join(out)
        if kind == "notes":
            lines = [f"- {R._note_when(nt)}  {nt.get('text', '')}" for nt in sorted(it.get("notes") or [], key=lambda x: x.get("t") or 0)]
            return ("" if it.get("bare") else f"## {S['notes']}\n\n") + "\n".join(lines)
        return ""

    def inline(it: Dict) -> str:
        if it.get("kind") != "value":
            return f"*[{it.get('error') or '-'}]*"
        return f"*[{it.get('src') or ''}: {it['error']}]*" if it.get("error") else str(it.get("text") or "")

    out = []
    for line in text.split("\n"):
        m = MARK.fullmatch(line.strip())
        if m and int(m.group(1)) < len(items) and items[int(m.group(1))].get("kind") != "value":
            out.append(block(items[int(m.group(1))]))      # a plot, a part's table, notes: a block of their own
        else:
            out.append(MARK.sub(lambda mm: inline(items[int(mm.group(1))]) if int(mm.group(1)) < len(items) else "", line))
    md = re.sub(r"\]\(#h-", "](#", "\n".join(out))          # the page's anchors (h-<heading>) as Markdown viewers make them

    md = re.sub(r"(?m)^\| \{#[\w-]+\}", "| ", md)         # a row's anchor is the page's

    def embedded(mm) -> str:
        # a part's own picture (IV7a: [[parted]]'s heat map is written into its Markdown as a data URL): a file in the
        # folder as every plot is - tens of kB of base64 in the text are unreadable for an agent, a wiki or a diff
        try:
            png = base64.b64decode(mm.group(1), validate=True)
        except ValueError:
            return mm.group(0)
        n[0] += 1
        os.makedirs(folder, exist_ok=True)
        name = f"plot-{n[0]}.png"
        with open(os.path.join(folder, name), "wb") as f:
            f.write(png)
        return f"]({stem}_files/{name}{mm.group(2)})"
    md = re.sub(r"\]\(data:image/png;base64,([A-Za-z0-9+/=]+)((?:\s+\"[^\"]*\")?)\)", embedded, md)
    # the direction marks are for a page, a PDF and Word: Markdown is text a person copies and an agent searches
    md = re.sub("[\u2066-\u2069]", "", md)
    return re.sub(r"\n{3,}", "\n\n", md).strip() + "\n"
