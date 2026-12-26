"""RE1: the report as a document the user writes - Markdown with plots, tabs and values in it.

    # Flight 12
    Roll peaked at **{{ max(Roll) :.1f }} deg** at {{ tmax(Roll) }} s.
    [[Attitude.Roll and pitch]]
    $$\\omega_n = \\sqrt{k/m}$$

The app sends the text with every `[[...]]` / `{{...}}` replaced by a marker ⟦n⟧ and `items[n]` - what it
resolved it to (plot specs from plotSpec.ts, a value's formula with its signal ids, the notes, the
investigation's sections). Here: parse (a CommonMark subset, below), compute every value on all the data
(svcore/docfields.py), and emit the SAME blocks as the live page (preview and .html), PDF or Word.

The Markdown understood: headings (#), paragraphs, **bold**, *italic*, `code`, [links](url), ![pictures](file),
lists (-, *, 1.) with nesting by indent, tables (| a | b | + |---|), > quotes and > [!NOTE] / [!WARNING] /
[!FINDING] callouts, ``` code blocks, --- rules, \\newpage, $inline$ and $$display$$ math (matplotlib mathtext).
Raw HTML is shown as text (the page stays safe; PDF and Word can draw everything).
"""
import base64
import html
import io
import logging
import os
import re
import threading
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from app import report as R
from app.live_figure import live_html

log = logging.getLogger("signalviewer").getChild(__name__)

MARK = re.compile("\u27e6(\\d+)\u27e7")
CALLOUTS = ("NOTE", "TIP", "WARNING", "FINDING", "IMPORTANT", "MORE")   # MORE (RP3): folded in the page under its title
HEB = re.compile("[\u0590-\u05FF]")


def para_rtl(text: str, lang: str) -> bool:
    """A paragraph's direction: its first letter's - but in a Hebrew report a Hebrew sentence that opens with a file
    or signal name (most of the automatic report's sentences do) is still a Hebrew sentence, laid out right to left."""
    if lang == "he" and HEB.search(text):
        return True
    m = re.search(r"[A-Za-z\u0590-\u05FF]", text)
    # ... and an English sentence that opens with a Hebrew signal's name is still an English one
    return bool(m and HEB.match(m.group(0))) and len(re.findall(r"[\u0590-\u05FF]", text)) > len(re.findall(r"[A-Za-z]", text))


_AUTO_DIR = re.compile(r'<(p|h[1-6]|li|td|th) dir="auto"([^>]*)>(.*?)</\1>', re.S)


names_ltr = R.names_ltr


def _latin_dirs(body: str) -> str:
    """The page of an English report: a sentence that opens with a Hebrew name is still read from the left (`para_rtl`)."""
    def one(m):
        text = re.sub(r"<[^>]+>", "", m.group(3))
        return m.group(0) if not HEB.search(text) or para_rtl(text, "en") else '<%s dir="ltr"%s>%s</%s>' % (m.group(1), m.group(2), m.group(3), m.group(1))
    return _AUTO_DIR.sub(one, body)


def _hebrew_dirs(body: str) -> str:
    """The page of a Hebrew report: `dir="auto"` goes by the first letter - a paragraph with Hebrew in it is set
    right to left (`para_rtl`); its names, numbers and units keep their own direction inside."""
    def one(m):
        if not HEB.search(re.sub(r"<[^>]+>", "", m.group(3))):
            if m.group(1) not in ("h1", "h2", "h3", "h4", "h5", "h6", "li"):
                return m.group(0)
            # a heading or a list's line stands where the page's do, also when it is only a name ("logger.h5")
            return '<%s dir="rtl"%s><bdi>%s</bdi></%s>' % (m.group(1), m.group(2), m.group(3), m.group(1))
        return '<%s dir="rtl"%s>%s</%s>' % (m.group(1), m.group(2), m.group(3), m.group(1))
    return _AUTO_DIR.sub(one, body)

# ------------------------------------------------------------------------------------------------ parse

Inline = List[tuple]       # ("text", s) ("b", [..]) ("i", [..]) ("code", s) ("math", tex) ("link", [..], url)
                           # ("img", alt, src) ("field", n) ("br",)


def parse_inline(s: str) -> Inline:
    out: Inline = []
    buf: List[str] = []

    def flush():
        if buf:
            out.append(("text", "".join(buf)))
            buf.clear()

    i, n = 0, len(s)
    while i < n:
        c = s[i]
        if c == "\\" and i + 1 < n and s[i + 1] in "\\`*_{}[]()#+-.!$|>~":
            buf.append(s[i + 1]); i += 2; continue
        if c == "`":
            j = s.find("`", i + 1)
            if j > i:
                flush(); out.append(("code", s[i + 1:j])); i = j + 1; continue
        if c == "\u27e6":
            m = MARK.match(s, i)
            if m:
                flush(); out.append(("field", int(m.group(1)))); i = m.end(); continue
        if c == "$" and i + 1 < n and s[i + 1] not in " $" and (i == 0 or s[i - 1] != "\\"):
            j = s.find("$", i + 1)
            if j > i + 1 and s[j - 1] != " " and not (j + 1 < n and s[j + 1].isdigit()):
                flush(); out.append(("math", s[i + 1:j])); i = j + 1; continue
        if c == "!" and s.startswith("![", i):
            m = re.match(r"!\[([^\]]*)\]\(([^)\s]+)\)", s[i:])
            if m:
                flush(); out.append(("img", m.group(1), m.group(2))); i += m.end(); continue
        if c == "[":
            m = re.match(r"\[([^\]]+)\]\(([^)\s]+)\)", s[i:])
            if m:
                flush(); out.append(("link", parse_inline(m.group(1)), m.group(2))); i += m.end(); continue
        if c in "*_" and s.startswith(c * 2, i):
            j = s.find(c * 2, i + 2)
            if j > i + 2:
                flush(); out.append(("b", parse_inline(s[i + 2:j]))); i = j + 2; continue
        if c in "*_" and i + 1 < n and s[i + 1] != " " and (c == "*" or i == 0 or not s[i - 1].isalnum()):
            j = i + 1
            while True:
                j = s.find(c, j)
                if j < 0 or (s[j - 1] != " " and not s.startswith(c * 2, j) and (c == "*" or j + 1 >= n or not s[j + 1].isalnum())):
                    break
                j += 1 if not s.startswith(c * 2, j) else 2
            if j > i + 1:
                flush(); out.append(("i", parse_inline(s[i + 1:j]))); i = j + 1; continue
        if c == "\n":
            flush(); out.append(("br",)); i += 1; continue
        buf.append(c); i += 1
    flush()
    return out


_TABLE_SEP = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$")
_LIST = re.compile(r"^(\s*)([-*+]|\d{1,3}[.)])\s+(.*)$")


def _cells(line: str) -> List[str]:
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|") and not line.endswith("\\|"):
        line = line[:-1]
    parts = re.split(r"(?<!\\)\|", line)
    return [p.strip().replace("\\|", "|") for p in parts]


def parse(text: str) -> List[dict]:
    """Blocks: heading, para, list, table, quote, code, math, hr, pagebreak."""
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    blocks: List[dict] = []
    para: List[str] = []
    i = 0

    def end_para():
        if para:
            joined = ""
            for k, ln in enumerate(para):
                hard = ln.endswith("  ") or ln.endswith("\\")
                piece = ln.rstrip().rstrip("\\") if hard else ln.strip()
                joined += piece + ("\n" if hard and k < len(para) - 1 else (" " if k < len(para) - 1 else ""))
            blocks.append({"t": "para", "text": joined.strip()})
            para.clear()

    while i < len(lines):
        ln = lines[i]
        s = ln.strip()
        if s.startswith("```") or s.startswith("~~~"):
            end_para()
            fence, body, lang = s[:3], [], s[3:].strip().lower()
            i += 1
            while i < len(lines) and not lines[i].strip().startswith(fence):
                body.append(lines[i]); i += 1
            # RE3: ```latex - LaTeX written as it is (drawn by the computer's TeX, kept as is in the LaTeX export)
            blocks.append({"t": "code", "text": "\n".join(body), "lang": lang})
            i += 1
            continue
        if s.startswith("$$"):
            end_para()
            rest = s[2:]
            if rest.endswith("$$") and len(rest) >= 2:
                blocks.append({"t": "math", "tex": rest[:-2].strip()}); i += 1; continue
            body = [rest] if rest else []
            i += 1
            while i < len(lines) and not lines[i].strip().endswith("$$"):
                body.append(lines[i].strip()); i += 1
            if i < len(lines):
                body.append(lines[i].strip()[:-2])
            blocks.append({"t": "math", "tex": " ".join(x for x in body if x).strip()})
            i += 1
            continue
        if not s:
            end_para(); i += 1; continue
        m = re.match(r"^(#{1,6})\s+(.*?)\s*#*\s*$", s)
        if m:
            end_para(); blocks.append({"t": "heading", "level": len(m.group(1)), "text": m.group(2)}); i += 1; continue
        if s in ("\\newpage", "\\pagebreak"):
            end_para(); blocks.append({"t": "pagebreak"}); i += 1; continue
        if re.match(r"^(\*\s*){3,}$|^(-\s*){3,}$|^(_\s*){3,}$", s) and not para:
            blocks.append({"t": "hr"}); i += 1; continue
        if "|" in s and i + 1 < len(lines) and _TABLE_SEP.match(lines[i + 1]) and not para:
            head = _cells(s)
            aligns = []
            for c in _cells(lines[i + 1]):
                aligns.append("center" if c.startswith(":") and c.endswith(":") else "right" if c.endswith(":") else "left" if c.startswith(":") else "")
            rows = []
            i += 2
            while i < len(lines) and "|" in lines[i] and lines[i].strip():
                rows.append(_cells(lines[i])); i += 1
            blocks.append({"t": "table", "head": head, "rows": rows, "align": aligns})
            continue
        if s.startswith(">"):
            end_para()
            body = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                body.append(re.sub(r"^\s*>\s?", "", lines[i])); i += 1
            kind = None
            if body:
                mm = re.match(r"^\[!(\w+)\]\s*(.*)$", body[0].strip())
                if mm and mm.group(1).upper() == "MORE":          # its first line is its title, not its text
                    blocks.append({"t": "quote", "kind": "MORE", "title": mm.group(2), "blocks": parse("\n".join(body[1:]))})
                    continue
                if mm and mm.group(1).upper() in CALLOUTS:
                    kind = mm.group(1).upper()
                    body = ([mm.group(2)] if mm.group(2) else []) + body[1:]
            blocks.append({"t": "quote", "kind": kind, "blocks": parse("\n".join(body))})
            continue
        m = _LIST.match(ln)
        if m and not para:
            items: List[dict] = []
            while i < len(lines):
                m = _LIST.match(lines[i])
                if m and items and not m.group(1) and m.group(2)[0].isdigit() != items[0]["ordered"]:
                    break                              # a numbered list right after a bulleted one: a list of its own
                if m:
                    items.append({"depth": len(m.group(1).replace("\t", "    ")) // 2, "ordered": m.group(2)[0].isdigit(),
                                  "text": m.group(3)})
                    i += 1
                    continue
                if lines[i].strip() and lines[i][:1] in " \t" and items:     # a continuation line of the item
                    items[-1]["text"] += " " + lines[i].strip(); i += 1; continue
                break
            blocks.append({"t": "list", "items": items})
            continue
        para.append(ln)
        i += 1
    end_para()
    return blocks


# ------------------------------------------------------------------------------------------------ resolve

def _block_item(b: dict, items: List[dict]) -> Optional[int]:
    """A paragraph that is one marker of a plot / tab / notes / sections item: drawn as a block."""
    if b["t"] != "para":
        return None
    m = MARK.fullmatch(b["text"].strip())
    if m and int(m.group(1)) < len(items) and items[int(m.group(1))].get("kind") != "value":
        return int(m.group(1))
    return None


def resolve(store, req: Dict, progress=None, for_html: bool = True) -> Tuple[List[dict], List[dict]]:
    """Parse the text and compute what it shows: (blocks, items) - each value item gets "text" / "error",
    each plots item its plot data (for the page, or for pictures)."""
    from svcore.docfields import evaluate_fields
    items: List[dict] = [dict(x) for x in (req.get("items") or [])]
    text = str(req.get("text") or "")
    assets: Dict[str, dict] = req.get("assets") or {}
    if assets:                                   # RE2: pictures kept in the session, written as asset:<id>
        text = re.sub(r"\(asset:([\w-]+)\)", lambda m: "(%s)" % _asset_url(assets[m.group(1)]) if m.group(1) in assets else m.group(0), text)
    if any(it.get("kind") == "part" for it in items):
        # RE2: the ready-made parts write their Markdown in place of their marker, then it is parsed with the rest
        from app.reportparts import WithExtra, expand_all
        # the preview is the page that will be sent: an author's hint (`| ref NAME`) is not in it either (the ? help lists the options)
        text, extra = expand_all(store, text, items, req.get("lang", "en"), final=True, foldable=for_html)
        store = WithExtra(store, extra)
    blocks = parse(text)
    if not for_html:                             # a row's name is the page's anchor: a printed table has no use for it
        for b in blocks:
            for r in b["rows"] if b["t"] == "table" else ():
                r[0] = _ROW_ID.sub("", r[0]) if r else ""
    values = [(k, it) for k, it in enumerate(items) if it.get("kind") == "value"]
    if values:
        for (k, it), res in zip(values, evaluate_fields([it for _, it in values], field_context(store))):
            items[k].update(res)
    plots = [it for it in items if it.get("kind") == "plots"]
    total, done = max(1, sum(len(it.get("plots") or []) for it in plots)), 0
    for it in plots:
        data = []
        for spec in it.get("plots") or []:
            pd = R.plot_data(store, {**spec, "notes": req.get("notes") or [], "lang": req.get("lang", "en")}, for_html=for_html)
            data.append(pd)
            done += 1
            if progress:
                progress(0.05 + 0.6 * done / total, "plots")
        it["data"] = data
    return blocks, items


def field_context(store):
    from svcore.analysis import compute
    from svcore.docfields import Context

    def condition(c: dict, rid: str) -> dict:
        res = store.evaluate_condition(str(c.get("text") or ""), str(c.get("exit") or ""), float(c.get("minDur") or 0),
                                       float(c.get("mergeGap") or 0), [rid])
        return res.get(rid) or {"error": "The condition could not be evaluated in this file."}

    def derive(expr: str, sigs, states):
        return compute("expr", sigs, {"expr": expr, "alignment": "linear"}, states)

    def is_state(sid: str) -> bool:
        try:
            return bool(store.is_state(sid))
        except Exception:                      # a closed signal is said by the read itself
            return False
    return Context(store.signal, is_state, condition, derive, list(store.runs) if hasattr(store, "runs") else [], store.turn_of if hasattr(store, "turn_of") else lambda sid: None)


# ------------------------------------------------------------------------------------------------ math

_math_cache: Dict[Tuple[str, str, int], Any] = {}


# matplotlib's mathtext is not thread-safe: two previews drawing at once (typing, then the next pause) could fail a
# formula it reads well, and the failure was kept - one at a time
_MATH_LOCK = threading.Lock()


def math_svg(tex: str, size: int = 14) -> str:
    """mathtext as inline SVG coloured by the text around it (light and dark)."""
    key = ("svg", tex, size)
    if key not in _math_cache:
        from matplotlib import mathtext
        from matplotlib.font_manager import FontProperties
        buf = io.BytesIO()
        try:
            with _MATH_LOCK:
                mathtext.math_to_image("$%s$" % tex, buf, prop=FontProperties(size=size), format="svg")
            svg = buf.getvalue().decode("utf-8")
            svg = svg[svg.find("<svg"):]
            svg = re.sub(r"<metadata>.*?</metadata>", "", svg, flags=re.S)
            svg = re.sub(r'style="fill: ?#ffffff"', 'style="fill:none"', svg)      # the figure's white ground: the page's own shows
            svg = svg.replace("<svg ", '<svg class="math" fill="currentColor" role="img" aria-label="%s" ' % html.escape(tex, quote=True), 1)
            _math_cache[key] = svg
        except Exception as e:                 # a formula mathtext cannot read: the computer's LaTeX (RE3), else said
            _math_cache[key] = tex_svg(tex, "math" if size >= 16 else "inline", tex) or mathml(tex, size >= 16) or \
                '<span class="field-err" title="%s">$%s$</span>' % (html.escape(str(e).split("\n")[0], quote=True), html.escape(tex))
    return _math_cache[key]


def tex_svg(tex: str, kind: str, label: str = "") -> Optional[str]:
    """RE3: a formula or a ```latex block drawn by this computer's TeX as inline SVG (None: no TeX here). Vector SVG
    (dvisvgm) takes the text's colour; a picture of the ink (pdftoppm / Ghostscript) is inverted in a dark page."""
    from svcore import latex as TX
    try:
        svg = TX.snippet(tex, kind, "svg")
    except TX.LatexError as e:
        return '<span class="field-err" title="%s">LaTeX: %s</span>' % (html.escape(tex, quote=True), html.escape(str(e)))
    if not svg:
        return None
    svg = svg[svg.find("<svg"):]
    cls = "math tex tex-ink" if "<image" in svg else "math tex"
    return svg.replace("<svg ", '<svg class="%s" fill="currentColor" role="img" aria-label="%s" ' % (cls, html.escape(label or tex, quote=True)), 1)


_ALIGNED = re.compile(r"\\begin\{(align|aligned|split|gather|gathered|equation|multline|alignat)\*?\}(?:\{\d+\})?(.*?)\\end\{\1\*?\}", re.S)


def _aligned_as_array(tex: str) -> str:
    """latex2mathml reads align / aligned poorly (its & stays a letter): the same rows as an array, right / left
    columns in turn (gather, equation, multline: one centred column)."""
    def one(m):
        env, body = m.group(1), m.group(2).strip()
        rows = [r for r in re.split(r"\\\\", body)]
        if env in ("gather", "gathered", "equation", "multline"):
            return "\\begin{array}{c}%s\\end{array}" % "\\\\".join(rows)
        n = max(r.count("&") for r in rows) + 1
        return "\\begin{array}{%s}%s\\end{array}" % (("rl" * n)[:n], "\\\\".join(rows))
    return _ALIGNED.sub(one, tex)


def mathml(tex: str, block: bool) -> Optional[str]:
    """RE4: a formula neither mathtext nor a TeX on this computer can draw (matrices, aligned, cases with no TeX
    installed): MathML, which the page's browser draws itself - no script, no font, offline (latex2mathml, MIT)."""
    try:
        from latex2mathml.converter import convert
        out = convert(_aligned_as_array(tex.strip()), display="block" if block else "inline")
    except Exception:                          # a formula it cannot read either: said as before
        return None
    return out.replace("<math ", '<math class="math mathml" ', 1).replace("<mi>&</mi>", "<mi>&amp;</mi>")


def tex_png(tex: str, kind: str) -> Optional[Tuple[bytes, float]]:
    """RE3: the same as a PNG (black ink on transparent, 300 dpi) and its height in points - for PDF and Word."""
    from svcore import latex as TX
    try:
        png = TX.snippet(tex, kind, "png")
    except TX.LatexError:
        return None
    if not png:
        return None
    import struct
    return png, struct.unpack(">I", png[20:24])[0] * 72.0 / 300.0


def math_png(tex: str, size: int = 13, dpi: int = 200) -> Optional[bytes]:
    key = ("png", tex, size)
    if key not in _math_cache:
        from matplotlib import mathtext
        from matplotlib.font_manager import FontProperties
        buf = io.BytesIO()
        try:
            with _MATH_LOCK:
                mathtext.math_to_image("$%s$" % tex, buf, prop=FontProperties(size=size), dpi=dpi, format="png")
            _math_cache[key] = buf.getvalue()
        except Exception:
            _math_cache[key] = None
    return _math_cache[key]


# ------------------------------------------------------------------------------------------------ HTML

DOC_CSS = """
.doc{max-width:960px}
.stw{white-space:nowrap}
.pgrid{display:grid;gap:14px 18px;align-items:start;margin-inline:calc(50% - min(740px, 50vw - 24px))}
.pgrid>section.plot,.pgrid>.pcell{min-width:0}.pgrid table{font-size:12px;display:block;overflow-x:auto}
.pgrid>.pcell{grid-row:var(--gr,auto);grid-column:var(--gc,auto)}
@media (max-width:900px){.pgrid{grid-template-columns:minmax(0,1fr)!important;margin-inline:0}.pgrid>.pcell{grid-row:auto;grid-column:auto}}
@media print{.pgrid{margin-inline:0}}
.sec-ctl{display:flex;gap:8px;justify-content:flex-end;margin:4px 0 -4px}
.sec-ctl button{font:inherit;font-size:12.5px;padding:3px 10px;border:1px solid var(--line);border-radius:6px;background:var(--panel);color:var(--ink);cursor:pointer}
details.sec{border-top:1px solid var(--line);margin:0}details.sec:last-of-type{border-bottom:1px solid var(--line)}
details.sec>summary{list-style:none;cursor:pointer;display:flex;flex-wrap:wrap;align-items:baseline;column-gap:12px;padding:10px 2px}
details.sec>summary::-webkit-details-marker{display:none}
details.sec>summary::before{content:"";width:7px;height:7px;border-right:2px solid var(--muted);border-bottom:2px solid var(--muted);transform:rotate(-45deg);margin-inline-end:4px;align-self:center;transition:transform .15s}
[dir=rtl] details.sec>summary::before{transform:rotate(135deg)}
details.sec[open]>summary::before,[dir=rtl] details.sec[open]>summary::before{transform:rotate(45deg)}
details.sec>summary h2{margin:0;font-size:19px}details.sec>summary h3{margin:0;font-size:16px}
details.sec3{border-top:1px dashed var(--line);margin-inline-start:6px}details.sec3:last-of-type{border-bottom:0}details.sec3>summary{padding:7px 2px}
.sec-st{font-size:13px;white-space:nowrap;color:var(--muted)}
.sec-gist{flex-basis:100%;font-size:13.5px;color:var(--muted);padding-inline-start:19px}.sec-gist::after{content:attr(data-gist)}
details.sec[open]>summary .sec-gist{display:none}
details.sec>summary:hover h2{text-decoration:underline;text-underline-offset:3px}
.sec-body{padding:0 0 14px}
@media print{.sec-ctl,.sec-gist,details.sec>summary::before{display:none}details.sec{border:0}}.st{display:inline-block;width:10px;height:10px;border-radius:50%;font-size:0;vertical-align:middle;margin-inline-end:3px;position:relative;top:-1px}
.st-ok{background:#2E9E5B}.st-limit{background:linear-gradient(90deg,#D08A00 50%,transparent 50%);box-shadow:inset 0 0 0 1.5px #D08A00}
.st-error{background:#D64545}
.doc p,.doc li{overflow-wrap:break-word}
.doc.front>p:first-of-type{font-size:12.5px;color:var(--muted);margin-bottom:.5em}.doc.front>.sec-ctl{float:inline-end}
.doc.front>ol:first-of-type{font-size:17px;line-height:1.45;padding-inline-start:1.4em}.doc.front>ol:first-of-type>li{margin-bottom:.45em;max-width:70ch}.doc.front>ol:first-of-type a{font-size:13px}
.doc.front>p:nth-of-type(2){font-size:18px}.doc.front>ul:first-of-type{font-size:17px;line-height:1.45;padding-inline-start:1.3em;max-width:none}
.doc.front>ul:first-of-type~ol:first-of-type{font-size:14.5px}
.doc iframe.sv-dec:not([style*="fixed"]){width:100%!important}
.doc p:has(> .pic-live),.doc p:has(> img.pic){max-width:none}.doc .pic-live{display:block}
.doc h1,.doc h2,.doc h3,.doc h4{color:var(--ink-strong);line-height:1.25;margin:1.4em 0 .5em}
.doc h1{font-size:26px}.doc h2{font-size:20px}.doc h3{font-size:16.5px}.doc h4{font-size:15px}
.doc p,.doc li,.doc blockquote,.doc .callout{max-width:75ch}.doc.front>p,.doc.front .caption{max-width:none}.doc p{margin:0 0 .8em}
.doc code{font-family:"IBM Plex Mono",Consolas,monospace;font-size:.92em;background:var(--panel);border:1px solid var(--line);border-radius:4px;padding:0 4px}
.doc pre{background:var(--panel);border:1px solid var(--line);border-radius:6px;padding:10px 12px;overflow:auto;direction:ltr;text-align:left}
.doc pre code{border:0;padding:0;background:none}
.doc blockquote{margin:0 0 1em;padding:6px 14px;border-inline-start:3px solid var(--line);color:var(--muted)}
.doc .callout{border-radius:6px;background:var(--panel);color:var(--ink);border-inline-start-width:4px}
.doc .callout-title{font-weight:600;margin:0 0 4px}
.doc .callout-NOTE,.doc .callout-TIP{border-inline-start-color:#3d8bfd}.doc .callout-WARNING,.doc .callout-IMPORTANT{border-inline-start-color:#e3a008}
.doc .callout-FINDING{border-inline-start-color:#c0392b}
.doc a{color:#2f6fd0;text-underline-offset:2px}[data-theme=dark] .doc a{color:#7fb0ff}
.doc details.more{margin:-.2em 0 1em}.doc details.more>summary{cursor:pointer;font-style:italic;color:var(--muted);max-width:75ch}
.doc details.more[open]>summary{margin-bottom:.4em}
.doc .md-wrap{max-width:100%;overflow-x:auto}@media print{.doc .md-wrap{overflow:visible}}.doc table.md{width:auto;min-width:40%;margin:4px 0 14px}.doc table.md td,.doc table.md th{white-space:normal;text-align:start;direction:inherit;overflow-wrap:break-word}.doc table.md td:first-child{white-space:nowrap}.doc table.md tr:target{background:rgba(240,160,32,.18);outline:2px solid var(--amber)}
.doc table.md td:not(:first-child){direction:inherit;text-align:start}
.doc table.md td.num{direction:ltr;unicode-bidi:isolate}[dir=rtl] .doc table.md td.num{text-align:right}
.doc hr{border:0;border-top:1px solid var(--line);margin:22px 0}
.doc img.pic{max-width:100%;height:auto;border-radius:6px}
.doc .val{font-variant-numeric:tabular-nums;unicode-bidi:isolate;direction:ltr;font-weight:600;color:var(--ink-strong)}
.doc .field-err{unicode-bidi:isolate;color:#c0392b;background:rgba(192,57,43,.1);border-radius:4px;padding:0 4px;font-size:.92em}
.doc .math{vertical-align:middle;max-width:100%;height:auto}
.doc .mathblock{text-align:center;margin:10px 0 14px;direction:ltr}
.doc .mathblock .math{transform-origin:center}
.doc .pagebreak{break-after:page}
.doc .texblock{margin:10px 0 14px;direction:ltr;text-align:center;overflow-x:auto}
.doc .texblock .math{max-width:100%}
[data-theme=dark] .doc .tex-ink{filter:invert(1)}
.doc .tex-src{opacity:.85}
.doc .plot h2{margin:0 0 6px;font-size:16px}
.doc .hint{margin:0 0 4px;font-size:11.5px}
@media print{.doc .pagebreak{border:0}}
"""


_ROW_ID = re.compile(r"^\{#([\w-]+)\}")
_NUM_CELL = re.compile(r"^(?=.*\d)[\s\d.,:%+\-−–()/·×e]*$")


def _esc(s: str) -> str:
    return html.escape(s, quote=False)


def _err(text: str) -> str:
    return '<span class="field-err">⚠ %s</span>' % _esc(text)


def _heading_id(text: str) -> str:
    from app.reportparts import heading_id
    return heading_id(text)


def _asset_url(a: dict) -> str:
    mime = str(a.get("mime") or "image/png")
    if not re.fullmatch(r"image/(png|jpeg|gif|webp)", mime):
        mime = "image/png"
    return "data:%s;base64,%s" % (mime, re.sub(r"[^A-Za-z0-9+/=]", "", str(a.get("data") or "")))


def _img_src(src: str, base: str) -> Optional[str]:
    """A picture of the user's: a web address as it is, a file embedded (the page stays one offline file)."""
    if re.match(r"^(https?:|data:)", src):
        return src
    path = src if os.path.isabs(src) or not base else os.path.join(base, src)
    if not os.path.isfile(path):
        return None
    ext = os.path.splitext(path)[1].lower().lstrip(".")
    mime = {"jpg": "jpeg", "jpeg": "jpeg", "png": "png", "gif": "gif", "svg": "svg+xml", "webp": "webp"}.get(ext)
    if not mime:
        return None
    with open(path, "rb") as f:
        return "data:image/%s;base64,%s" % (mime, base64.b64encode(f.read()).decode("ascii"))


def inline_html(nodes: Inline, items: List[dict], base: str = "") -> str:
    out = []
    for nd in nodes:
        k = nd[0]
        if k == "text":
            out.append(_esc(names_ltr(nd[1])))
        elif k == "b":
            out.append("<strong>%s</strong>" % inline_html(nd[1], items, base))
        elif k == "i":
            out.append("<em>%s</em>" % inline_html(nd[1], items, base))
        elif k == "code":
            out.append("<code>%s</code>" % _esc(nd[1]))
        elif k == "math":
            out.append(math_svg(nd[1]))
        elif k == "br":
            out.append("<br>")
        elif k == "link":
            # a place in the report, or an address outside it (its own tab: never in the report's place); anything else - a path, a
            # script - would load whatever the page is shown in: its words alone
            url, inner = html.escape(nd[2], quote=True), inline_html(nd[1], items, base)
            if re.match(r"(https?://|mailto:)[^\s]", nd[2], re.I):
                out.append('<a href="%s" target="_blank" rel="noopener">%s</a>' % (url, inner))
            else:
                out.append('<a href="%s">%s</a>' % (url, inner) if len(nd[2]) > 1 and nd[2][0] == "#" else inner)
        elif k == "img":
            src = _img_src(nd[2], base)
            live = live_html(src) if src else None           # TR12: a report figure the page shows live (hover, zoom)
            if live:
                out.append('<span class="pic-live" role="img" aria-label="%s">%s</span>' % (html.escape(nd[1], quote=True), live))
                continue
            out.append('<img class="pic" alt="%s" src="%s">' % (html.escape(nd[1], quote=True), html.escape(src, quote=True))
                       if src else _err("picture not found: %s" % nd[2]))
        elif k == "field":
            it = items[nd[1]] if nd[1] < len(items) else {"error": "?"}
            if it.get("kind") != "value":
                out.append(_err(it.get("error") or it.get("label") or "a plot goes on a line of its own"))
            elif it.get("error"):
                out.append(_err("%s: %s" % (it.get("src") or "", it["error"])))
            elif it.get("text"):
                out.append('<span class="val" title="%s">%s</span>' % (html.escape(it.get("src") or "", quote=True), _esc(it["text"])))
    return "".join(out)


def _list_html(items: List[dict], k: int, depth: int, its: List[dict], base: str) -> Tuple[str, int]:
    tag = "ol" if items[k]["ordered"] else "ul"
    out = ["<%s>" % tag]
    while k < len(items) and items[k]["depth"] >= depth:
        it = items[k]
        if it["depth"] > depth:
            sub, k = _list_html(items, k, it["depth"], its, base)
            out[-1] = out[-1][:-5] + sub + "</li>" if out[-1].endswith("</li>") else out[-1] + sub
            continue
        out.append('<li dir="auto">%s</li>' % inline_html(parse_inline(it["text"]), its, base))
        k += 1
    out.append("</%s>" % tag)
    return "".join(out), k


def blocks_html(blocks: List[dict], items: List[dict], S: Dict, theme: str, plots_out: List[dict], base: str = "",
                words: Optional[Dict[str, str]] = None) -> str:
    """The document's body; every plot drawn goes into `plots_out` (the page's one tab, in order)."""
    words = words or {}
    out = []
    for b in blocks:
        t = b["t"]
        k = _block_item(b, items)
        if k is not None:
            out.append(_item_html(items[k], S, theme, plots_out))
        elif t == "heading":
            # RE2: an h2 / h3 has an id, so [[toc]]'s links jump to it
            hid = ' id="%s"' % _esc(_heading_id(MARK.sub("", b["text"]))) if b["level"] in (2, 3) else ""
            out.append('<h%d dir="auto"%s>%s</h%d>' % (b["level"], hid, inline_html(parse_inline(b["text"]), items, base), b["level"]))
        elif t == "para":
            out.append('<p dir="auto">%s</p>' % inline_html(parse_inline(b["text"]), items, base))
        elif t == "list":
            out.append(_list_html(b["items"], 0, b["items"][0]["depth"] if b["items"] else 0, items, base)[0])
        elif t == "table":
            al = b.get("align") or []

            def cell(tag, c, j):
                a = al[j] if j < len(al) and al[j] else ""
                # R48-C3: a cell of numbers only ("4.128 (0.872)") reads left to right in a Hebrew table too
                num = ' class="num"' if tag == "td" and _NUM_CELL.match(c) else ""
                return '<%s dir="auto"%s%s>%s</%s>' % (tag, num, ' style="text-align:%s"' % a if a else "", inline_html(parse_inline(c), items, base), tag)
            head = "".join(cell("th", c, j) for j, c in enumerate(b["head"]))
            def row(r):                                  # {#name} before a row's first words: a link on the page lands on that row
                m = _ROW_ID.match(r[0]) if r else None
                return ('<tr id="%s">' % m.group(1), [r[0][m.end():]] + list(r[1:])) if m else ("<tr>", r)
            rows = "".join("%s%s</tr>" % (row(r)[0], "".join(cell("td", c, j) for j, c in enumerate(row(r)[1]))) for r in b["rows"])
            # a wide table (26 combinations as columns) scrolls on its own, the page keeps its width
            out.append('<div class="md-wrap"><table class="md"><thead><tr>%s</tr></thead><tbody>%s</tbody></table></div>' % (head, rows))
        elif t == "quote":
            inner = blocks_html(b["blocks"], items, S, theme, plots_out, base, words)
            if b.get("kind") == "MORE":
                out.append('<details class="more"><summary dir="auto">%s</summary>%s</details>'
                           % (inline_html(parse_inline(b.get("title") or "…"), items, base), inner))
            elif b.get("kind"):
                title = words.get("callout" + b["kind"], b["kind"].title())
                out.append('<blockquote class="callout callout-%s" dir="auto"><p class="callout-title">%s</p>%s</blockquote>'
                           % (b["kind"], _esc(title), inner))
            else:
                out.append('<blockquote dir="auto">%s</blockquote>' % inner)
        elif t == "code" and b.get("lang") in ("latex", "tex"):
            svg = tex_svg(b["text"], "block", "LaTeX")
            out.append('<div class="texblock">%s</div>' % svg if svg else
                       '<pre class="tex-src"><code>%s</code></pre>' % _esc(b["text"]))     # no TeX here: its source
        elif t == "code":
            out.append("<pre><code>%s</code></pre>" % _esc(b["text"]))
        elif t == "math":
            out.append('<div class="mathblock">%s</div>' % math_svg(b["tex"], 17))
        elif t == "hr":
            out.append("<hr>")
        elif t == "pagebreak":
            out.append('<div class="pagebreak"></div>')
    return "".join(out)


def _paper_pairs(it: dict) -> bool:
    """RP5: a tab of two columns or more goes on paper (PDF, Word) two plots a row (a page is too narrow for three)"""
    g = it.get("grid")
    try:
        return isinstance(g, dict) and int(g.get("cols") or 1) > 1 and it.get("table") != "only"
    except (TypeError, ValueError):
        return False


def _grid_html(grid, parts: List[str]) -> str:
    """RP5 (owner, 2026-12-10): a whole tab keeps its grid on the page (2 by 2, 2 by 3...) - its columns with their
    sizes, one plot per cell in the tab's order; the page's narrow screen and paper fall back to one column (CSS)."""
    if not isinstance(grid, dict) or len(parts) < 2:
        return "".join(parts)
    try:
        cols = max(1, min(4, int(grid.get("cols") or 1)))
    except (TypeError, ValueError):
        return "".join(parts)
    if cols < 2:
        return "".join(parts)
    sizes = grid.get("colSizes")
    sizes = [float(x) for x in sizes] if isinstance(sizes, list) and len(sizes) == cols and all(isinstance(x, (int, float)) and x > 0 for x in sizes) else [1.0] * cols
    tpl = " ".join("minmax(0,%.3gfr)" % x for x in sizes)
    places = _grid_places(grid, cols, len(parts))
    if places:                                   # LY4: a plot over several cells takes them on the page too
        parts = ['<div class="pcell" style="--gr:%d / span %d;--gc:%d / span %d">%s</div>' % (r + 1, rs, c + 1, cs, x)
                 for (r, c, rs, cs), x in zip(places, parts)]
    return '<div class="pgrid pgrid%d" style="grid-template-columns:%s">%s</div>' % (cols, tpl, "".join(parts))


def _grid_places(grid, cols: int, n: int) -> Optional[List[Tuple[int, int, int, int]]]:
    """LY4: (row, column, row span, column span) of each plot of a tab's grid when one of them spans cells, else None."""
    spans, cells = grid.get("spans"), grid.get("cells")
    if not isinstance(spans, list) or not isinstance(cells, list) or len(spans) != n or len(cells) != n:
        return None
    try:
        out = [(int(k) // cols, int(k) % cols, max(1, int(sp[0])), max(1, min(cols - int(k) % cols, int(sp[1])))) for k, sp in zip(cells, spans)]
    except (TypeError, ValueError, IndexError):
        return None
    return out if any(rs > 1 or cs > 1 for _, _, rs, cs in out) else None


def _paper_wide(it: dict, shown: List[dict]) -> List[bool]:
    """LY4: which plots of a tab go on paper alone in their row - those that span two columns or more."""
    g = it.get("grid") if isinstance(it.get("grid"), dict) else {}
    data = it.get("data") or []
    places = _grid_places(g, max(1, int(g.get("cols") or 1)) if g else 1, len(data)) if g else None
    if not places:
        return [False] * len(shown)
    wide = {id(p): cs > 1 for p, (_, _, _, cs) in zip(data, places)}
    return [wide.get(id(p), False) for p in shown]


def _paper_rows(it: dict, shown: List[dict]) -> List[List[dict]]:
    """RP5 / LY4: the plots of a tab on paper - two a row, a plot that spans columns alone in its row."""
    rows: List[List[dict]] = []
    cur: List[dict] = []
    for p, wide in zip(shown, _paper_wide(it, shown)):
        if wide:
            if cur:
                rows.append(cur)
                cur = []
            rows.append([p])
            continue
        cur.append(p)
        if len(cur) == 2:
            rows.append(cur)
            cur = []
    if cur:
        rows.append(cur)
    return rows


def _item_html(it: dict, S: Dict, theme: str, plots_out: List[dict]) -> str:
    kind = it.get("kind")
    if it.get("error"):
        return '<p dir="auto">%s</p>' % _err(it["error"])
    if kind == "plots":
        parts = []
        for p in it.get("data") or []:
            if not p["signals"] and p["mode"] not in ("geo", "3d", "spec", "xyz", "env"):
                parts.append('<p dir="auto">%s</p>' % _err("%s: %s" % (p["title"] or S["plot"], S["notOpen"])))
                continue
            table = R._stats_table(p["signals"], S) if p["mode"] not in ("xy", "spec", "xyz", "geo", "3d", "contour") and it.get("table") != "none" else ""
            if it.get("table") == "only":
                parts.append('<section class="tableonly"><h3 dir="auto">%s</h3>%s</section>' % (_esc(p["title"]), table))
                continue
            parts.append(R.plot_section_html(p, len(plots_out), S, theme, table))
            plots_out.append(p)
        return _grid_html(it.get("grid"), parts)
    if kind == "sections":
        return R._sections_html(R._process_first(it.get("sections") or []))
    if kind == "notes":
        return R._notes_html(it.get("notes") or [], S).replace("<h2>%s</h2>" % S["notes"], "" if it.get("bare") else "<h2>%s</h2>" % S["notes"])
    return ""


def build_doc_html(store, req: Dict, progress=None) -> str:
    """The written report as the live page (the preview shows exactly this; the .html file is this)."""
    lang = req.get("lang", "en")
    S = R.STRINGS.get(lang, R.STRINGS["en"])
    blocks, items = resolve(store, req, progress, for_html=True)
    title = req.get("title") or next((b["text"] for b in blocks if b["t"] == "heading" and b["level"] == 1), "") or "Signal Viewer report"
    if blocks and blocks[0]["t"] == "heading" and blocks[0]["level"] == 1:
        blocks = blocks[1:]                      # the first heading is the page's title (its header)
    plots: List[dict] = []
    def render(bs):
        return blocks_html(bs, items, S, req.get("theme", "light"), plots, req.get("base") or "", req.get("words") or {})
    # RP2: the page being written shows every section open; the delivered page folds them under their status line
    # (but what is only looked up: closed in both)
    body = _details_closed(blocks, render) if req.get("preview") else _folded(blocks, render, S)
    body = _hebrew_dirs(body) if lang == "he" else _latin_dirs(body)
    body = _status_dots(body)
    for p in plots:
        for s in p["signals"]:
            s.pop("stats", None)
    payload_tabs = [{"name": "", "plots": [{k: v for k, v in p.items() if k not in ("spec", "xyz", "hist", "contour", "geo_png", "geo_html")} for p in plots]}]
    replay = R._replay(req.get("replay")) if plots else None
    payload = {"lang": lang, "strings": {"toggle": S["toggle"], "link": S["link"], "unlink": S["unlink"], **({k: S[k] for k in ("rpPlay", "rpPause", "rpStory", "rpStoryHint", "rpStoryPrev", "rpStoryNext", "rpStoryStay")} if replay else {})},
               "tabs": payload_tabs, **({"replay": replay} if replay else {})}
    return R.fill_page({**req, "title": title}, S, payload, replay, intro="", nav="",
                       # the first screen of a report that opens with its bottom line: what it is, small; the answer, the largest thing on it
                       panes='<div class="tabpane doc%s">%s</div>' % (" front" if any(it.get("part") == "bottomline" for it in req.get("items") or []) else "", _with_hint(body, S, replay)), summary="", css=DOC_CSS, hint=False)


_TAG = re.compile(r"<[^>]+>")
_SENTENCE = re.compile(r"^(.{20,}?[.!?])(\s|$)")


_CODE = re.compile(r"<(script|style)\b[\s\S]*?</\1>", re.I)    # a live page's script is no gist, no status


# the headings of what a reader looks up and is not told: closed in the page - also in the preview -, an appendix in PDF / Word. By their text, so
# a report saved before (its *Reference*) opens the same way, and one that a person wrote with other headings is as it was
DETAILS = {"Details - the numbers behind these pages", "פרטים - המספרים שמאחורי הדפים האלה", "Reference - the numbers behind these pages",
           "לעיון - המספרים שמאחורי הדפים האלה", "Every check of this stage", "כל הבדיקות של השלב הזה"}
APPENDIX = {"en": "Appendix - details", "he": "נספח - פרטים"}


def _is_details(b: dict) -> bool:
    return b["t"] == "heading" and b["level"] >= 2 and b["text"].strip() in DETAILS


def _end_of(blocks: List[dict], i: int) -> int:
    """Where the section that heading `i` opens ends. A stage's tables end at its first plot too: the plot of what is off is not looked up, it is shown."""
    if blocks[i]["level"] > 2 and _is_details(blocks[i]):
        plot = next((j for j in range(i + 1, len(blocks)) if blocks[j]["t"] == "para" and MARK.fullmatch(blocks[j]["text"].strip())), len(blocks))
        return min(plot, next((j for j in range(i + 1, len(blocks)) if blocks[j]["t"] == "heading" and blocks[j]["level"] <= blocks[i]["level"]), len(blocks)))
    return next((j for j in range(i + 1, len(blocks)) if blocks[j]["t"] == "heading" and blocks[j]["level"] <= blocks[i]["level"]), len(blocks))


def _details_closed(blocks: List[dict], render) -> str:
    """The blocks with their DETAILS closed under their heading; the rest as `render` writes it."""
    out, i = [], 0
    while i < len(blocks):
        j = next((k for k in range(i, len(blocks)) if _is_details(blocks[k])), len(blocks))
        if j > i:
            out.append(render(blocks[i:j]))
        if j == len(blocks):
            break
        end = _end_of(blocks, j)
        out.append('<details class="sec sec%d sec-more"><summary>%s</summary><div class="sec-body">%s</div></details>' % (min(blocks[j]["level"], 3), render([blocks[j]]), _details_closed(blocks[j + 1:end], render)))
        i = end
    return "".join(out)


def appendix(blocks: List[dict], lang: str = "en") -> List[dict]:
    """A printed report: the DETAILS after everything else, from a page of their own - each under the heading of the section it was taken from."""
    keep: List[dict] = []
    back: List[dict] = []
    i, over = 0, ""
    while i < len(blocks):
        b = blocks[i]
        if _is_details(b):
            end = _end_of(blocks, i)
            part = blocks[i + 1:end]
            if b["level"] > 2 and part:                  # a stage's tables: under the stage's name
                back.append({**b, "level": 3, "text": over or b["text"]})
            back += part
            i = end
            continue
        if b["t"] == "heading" and b["level"] in (2, 3):
            over = b["text"]
        keep.append(b)
        i += 1
    if not back:
        return blocks
    head = {"t": "heading", "level": 2, "text": APPENDIX["he" if lang == "he" else "en"]}
    return keep + [{"t": "pagebreak"}, head] + back


def details_as_sections(blocks: List[dict]) -> List[dict]:
    """A deck has no fold and no appendix: what stands under *Details* are sections of their own, as its slides count and name them."""
    out: List[dict] = []
    inside = False
    for b in blocks:
        if b["t"] == "heading" and b["level"] <= 2:
            inside = b["level"] == 2 and _is_details(b)
            if inside:
                continue
        out.append({**b, "level": b["level"] - 1} if inside and b["t"] == "heading" else b)
    return out


def _folded(blocks: List[dict], render, S: Dict) -> str:
    """RP2 (owner, 2026-12-10: "an HTML that can expand or collapse ... each with an optional expansion"): the text
    before the first `##` is the answer and stays open; every `##` section - and inside it every `###` - is a <details>
    closed under its heading, the worst status its text holds (✖ an error, ◐ or ⚠ a limitation, else ✔ - no count:
    one finding is said in a table, a caption and the text) and its first sentence (shown while closed). A page with
    no `##` is as it was. Print opens them all (viewer.js)."""
    if not any(b["t"] == "heading" and b["level"] == 2 for b in blocks):
        return render(blocks)
    ctl = '<div class="sec-ctl"><button type="button" data-sec="open">%s</button><button type="button" data-sec="close">%s</button></div>' % (
        _esc(S["openAll"]), _esc(S["closeAll"]))
    return ctl + _fold(blocks, 2, render)


def _fold(blocks: List[dict], level: int, render) -> str:
    starts = [i for i, b in enumerate(blocks) if b["t"] == "heading" and b["level"] == level]
    if not starts:
        return _details_closed(blocks, render)
    out = [_details_closed(blocks[:starts[0]], render)]
    for k, i in enumerate(starts):
        part = blocks[i + 1: starts[k + 1] if k + 1 < len(starts) else len(blocks)]
        head = render([blocks[i]])
        inner = _fold(part, level + 1, render) if level < 3 else _details_closed(part, render)
        text = _TAG.sub("", _CODE.sub("", inner))
        for b in part:                                    # what the marks mean is no mark: a passed report's *How it was checked* was red
            if b["t"] == "para" and b.get("text", "").startswith(("**Verdicts.**", "**הכרעות.**")):
                text = text.replace(_TAG.sub("", render([b])), "")
        # the worst status only: a count would repeat one finding said in a table, a caption and the text
        st = "✖" if "✖" in text else "◐" if ("◐" in text or "⚠" in text) else "✔" if "✔" in text else ""
        lead = part[:next((j for j, b in enumerate(part) if b["t"] == "heading"), len(part))]   # its own text, not a subsection's
        own = next((b["text"] for b in lead if b["t"] == "para" and b.get("text", "").startswith("\u2063")), "")
        if own:                                          # a stage's answer that says it is sound; twice: words about the marks, no mark
            st = "" if own.startswith("\u2063\u2063") else "✔"
        gist = ""
        for para in (b for b in lead if b["t"] == "para"):      # the first paragraph with words (not only a picture)
            one_html = render([para])
            if 'class="plot"' in one_html:                      # RG5: a plot's title and caption are not its gist
                continue
            plain = html.unescape(_TAG.sub("", _CODE.sub("", one_html))).strip()
            if not plain:
                continue
            m = _SENTENCE.match(plain)
            one = m.group(1) if m else plain
            gist = one[:180] + ("…" if len(one) > 180 else "")
            break
        # a live page in it (the Sweeps decision page) is the answer itself: open (RP2 closed it - e2e sweeps_decision)
        # ... so is the plot of each finding (the row's name is there), and a recording's own opening in a report of several (reportparts_verdicts.ANSWER)
        live = ' open' if 'class="pic-live"' in inner or any(b["t"] == "para" and b.get("text", "").startswith("\u2064") for b in lead) or ' id="dep-' in inner else ''
        out.append('<details class="sec sec%d"%s><summary>%s%s%s</summary><div class="sec-body">%s</div></details>'
                   % (level, live, head, '<span class="sec-st">%s</span>' % st if st else "",
                      # a Hebrew line that opens with a file or signal name is still right to left (para_rtl); the gist is
                      # drawn from an attribute: it repeats the section's first line, and a reader of the page's text (a
                      # copy, a screen reader, text extraction) read that line twice in a row
                      '<span class="sec-gist" dir="%s" data-gist="%s"></span>' % ("rtl" if HEB.search(gist) else "auto", html.escape(gist, quote=True)) if gist else "", inner))
    return "".join(out)


_STATUS_MARK = {"✔": "ok", "◐": "limit", "✖": "error"}   # ⚠ is in every font: kept as it is
_TEXT_RUN = re.compile(r">([^<]+)")
_MARK_WORD = re.compile("([%s])(\\s*\\w*)" % "".join(_STATUS_MARK))


def _status_dots(body: str) -> str:
    """RP1: a status mark in the text (✔ sound, ◐ limitation, ✖ error, ⚠) as a coloured dot drawn by the page - a
    font without ◐ showed a stray box; the word beside it stays. Only text between tags: never an attribute."""
    def run(m):
        t = m.group(1)
        if not any(c in t for c in _STATUS_MARK):
            return m.group(0)
        return ">" + _MARK_WORD.sub(lambda w: '<span class="stw"><span class="st st-%s" aria-hidden="true">%s</span>%s</span>'
                                    % (_STATUS_MARK[w.group(1)], w.group(1), w.group(2)), t)   # the dot and its word together
    return _TEXT_RUN.sub(run, body)


def _with_hint(body: str, S: Dict, replay: Optional[Dict]) -> str:
    """R48-C7: the zoom hint once, just above the first live plot - a report with none has no hint."""
    at = body.find('<div class="canvas"></div>')
    if at < 0:
        return body
    start = body.rfind('<section class="plot"', 0, at)
    grid = body.rfind('<div class="pgrid', 0, at)
    if grid >= 0 and body.find("</div>", grid, start) < 0 and start > grid:
        start = grid                             # RP5: above the tab's grid, not in its first cell
    return body[:start] + R.hint_html(S, replay) + body[start:] if start >= 0 else body


# ------------------------------------------------------------------------------------------------ text (PDF / Word)

def plain(nodes: Inline, items: List[dict], math: bool = True) -> str:
    """The text of a line as PDF draws it (bold / italic dropped; math kept as $..$ for mathtext)."""
    out = []
    for nd in nodes:
        k = nd[0]
        if k in ("text", "code"):
            out.append(nd[1])
        elif k in ("b", "i", "link"):
            out.append(plain(nd[1], items, math))
        elif k == "math":
            out.append("$%s$" % nd[1] if math else nd[1])
        elif k == "br":
            out.append("\n")
        elif k == "img":
            out.append("[%s]" % (nd[1] or nd[2]))
        elif k == "field":
            it = items[nd[1]] if nd[1] < len(items) else {}
            if it.get("kind") != "value":
                out.append("[%s]" % (it.get("error") or "-"))
            elif it.get("error"):
                out.append("[%s: %s]" % (it.get("src") or "", it["error"]))
            else:
                out.append(it.get("text") or "")
    return "".join(out)


def _plain_err(it: dict) -> str:
    return "⚠ " + str(it.get("error"))


# ------------------------------------------------------------------------------------------------ PDF

def build_doc_pdf(store, req: Dict, path: str, progress=None):
    """A4 pages that flow: text, lists, tables, math, the plots with their statistics."""
    import textwrap
    plt = R._pyplot()
    from matplotlib.backends.backend_pdf import PdfPages
    lang = req.get("lang", "en")
    S = R.STRINGS.get(lang, R.STRINGS["en"])
    blocks, items = resolve(store, req, progress, for_html=False)
    blocks = appendix(blocks, req.get("lang", "en"))
    title = req.get("title") or next((b["text"] for b in blocks if b["t"] == "heading" and b["level"] == 1), "") or "Signal Viewer report"
    ink, muted = "#0f1822", "#5a6979"
    PT = 1 / (11.69 * 72)                       # one point in figure height
    TOP, BOTTOM = 0.93, 0.07
    class Flow:                                  # where the next line goes: the page being drawn and the height on it
        fig: Any = None
        y: float = TOP
        n: int = 0
    st = Flow()

    def rtl_of(text: str) -> bool:
        return para_rtl(text, lang)

    from app import report_brand               # TR20: the logo and organisation top-left (right in Hebrew), the author
    brand = report_brand.brand(req)              # and date and the footer line at the foot of every page
    logo = report_brand.logo_png(brand) if brand else None
    rtl_page = lang == "he"
    stamp = datetime.now().strftime("%Y-%m-%d")

    def new_page():
        if st.fig is not None:
            pdf.savefig(st.fig); plt.close(st.fig)
        st.n += 1
        fig = plt.figure(figsize=(8.27, 11.69))
        near, far = (0.9, 0.1) if rtl_page else (0.1, 0.9)
        ha_near, ha_far = ("right", "left") if rtl_page else ("left", "right")
        at = near
        if logo:
            try:
                img = plt.imread(io.BytesIO(logo), format="png")
                h = 0.028                               # of the page's height
                w = min(0.25, h * 11.69 / 8.27 * img.shape[1] / max(img.shape[0], 1))
                ax = fig.add_axes((near - w if rtl_page else near, 0.952, w, h))
                ax.imshow(img); ax.axis("off")
                at = near - w - 0.01 if rtl_page else near + w + 0.01
            except Exception:                           # a logo that cannot be drawn never stops the report
                pass
        if brand and brand.get("org"):
            fig.text(at, 0.965, R._bidi(brand["org"]), ha=ha_near, fontsize=8, color=muted, weight="bold")
            fig.text(0.5, 0.965, R._bidi(title), ha="center", fontsize=8, color=muted)
        else:
            fig.text(at, 0.965, R._bidi(title), ha=ha_near, fontsize=8, color=muted)
        fig.text(far, 0.965, R._bidi("%s %d" % (S["page"], st.n)), ha=ha_far, fontsize=8, color=muted)
        if brand:
            if brand.get("author"):
                fig.text(near, 0.035, R._bidi("%s · %s" % (brand["author"], stamp)), ha=ha_near, fontsize=7.5, color=muted)
            if brand.get("footer"):
                fig.text(0.5, 0.035, R._bidi(brand["footer"]), ha="center", fontsize=7.5, color=muted)
        st.fig, st.y = fig, TOP

    def need(h: float):
        if st.fig is None or st.y - h < BOTTOM:
            new_page()

    def text(s: str, size: float = 10.5, weight: str = "normal", color: str = ink, indent: float = 0.0, family: Any = None,
             gap: float = 0.4):
        width = max(20, int((0.8 - indent) * 8.27 * 72 / (0.52 * size)))
        for para in s.split("\n"):
            rtl = family is None and rtl_of(para)              # (code is read from the left, whatever names it has)
            # a formula is never split between lines: its spaces held while the line is wrapped
            held = re.sub(r"\$[^$]+\$", lambda m: m.group(0).replace(" ", "\u00a0"), para)
            for line in [x.replace("\u00a0", " ") for x in textwrap.wrap(held, width, break_long_words=False)] or [""]:
                h = size * 1.45 * PT
                need(h)
                x, ha = (0.9 - indent, "right") if rtl else (0.1 + indent, "left")
                if rtl and HEB.search(line) and re.search(r"\$[^$]+\$", line):
                    # matplotlib's math layout has no Hebrew letters: the words and the formulas drawn one after
                    # another from the right, each by its own font
                    fig = st.fig
                    r = fig.canvas.get_renderer()
                    for part in [x for x in re.split(r"(\$[^$]+\$)", line) if x.strip()]:
                        try:
                            tx = fig.text(x, st.y, part.strip() if part.startswith("$") else part, ha="right", va="top", fontsize=size, weight=weight, color=color)
                            x -= tx.get_window_extent(r).width / fig.bbox.width + (0.004 if part.startswith("$") else 0)
                        except Exception:              # a formula mathtext cannot read: as text
                            tx.set_text(part.replace("$", ""))
                    st.y -= h
                    continue
                try:
                    st.fig.text(x, st.y, R._bidi(line, rtl), ha=ha, va="top", fontsize=size, weight=weight, color=color, family=family)
                except Exception:                     # a formula mathtext cannot read: the line without it
                    st.fig.text(x, st.y, R._bidi(line.replace("$", "")), ha=ha, va="top", fontsize=size, weight=weight, color=color)
                st.y -= h
        st.y -= size * gap * PT

    def table(head: List[str], rows: List[List[str]], size: float = 8.5):
        # RE2: a long table (the parts' appendix) goes on over the next pages, its heading repeated; N16: a page holds as
        # many rows as their wrapped lines leave room for
        lay = table_layout(head, rows, size)
        per = max(5, int((TOP - BOTTOM) / (lay["fs"] * 2.0 * PT)) - 1 - lay["head_lines"])
        k = 0
        while True:
            n, used = 0, 0
            while k + n < len(lay["cells"]) and (n == 0 or used + lay["row_lines"][k + n] <= per):
                used += lay["row_lines"][k + n]
                n += 1
            table_page(lay, k, k + max(n, 1))
            k += max(n, 1)
            if k >= len(lay["cells"]):
                break

    def picture(src: Optional[str]) -> bool:
        """RE2: a picture of the user's on its own line, drawn at the page's width (at most a third of a page)."""
        # R48-C3: "svg" looked for in the type only - a PNG's base64 can hold those three letters (a picture was "[Lines]")
        if not src or not src.startswith("data:image/") or ";base64," not in src or "svg" in src.split(",", 1)[0]:
            return False
        try:
            arr = R._png_array(src.split(",", 1)[1])
        except Exception:
            return False
        hgt, wid = arr.shape[0], arr.shape[1]
        w = 0.8
        h = min(0.33, w * 8.27 / 11.69 * hgt / max(wid, 1))
        need(h + 0.01)
        ax = st.fig.add_axes((0.1, st.y - h, 0.8, h)); ax.imshow(arr); ax.set_axis_off()
        st.y -= h + 6 * PT
        return True

    def texpic(got: Optional[Tuple[bytes, float]]) -> bool:
        """RE3: LaTeX's own picture of a formula / block, centred at its natural size (at most the page's width)."""
        if not got:
            return False
        import numpy as np
        from PIL import Image
        im = Image.open(io.BytesIO(got[0])).convert("RGBA")
        ground = Image.new("RGBA", im.size, (255, 255, 255, 255))
        arr = np.asarray(Image.alpha_composite(ground, im).convert("RGB"))
        h = min(TOP - BOTTOM, got[1] * PT)
        w = min(0.8, h * (arr.shape[1] / max(arr.shape[0], 1)) * 11.69 / 8.27)
        h = w * arr.shape[0] / max(arr.shape[1], 1) * 8.27 / 11.69
        need(h + 0.01)
        ax = st.fig.add_axes((0.5 - w / 2, st.y - h, w, h)); ax.imshow(arr); ax.set_axis_off()
        st.y -= h + 8 * PT
        return True

    def table_layout(head: List[str], rows: List[List[str]], size: float = 8.5) -> Dict[str, Any]:
        """R48-C4: each column as wide as its content (a long header wraps, its longest word kept whole); a table too
        wide for the page in a smaller type, down to 7 pt; N16: still too wide, the widest columns are narrowed and
        their cells wrap onto more lines (a row as tall as its tallest cell) - the cells never print over each other"""
        import textwrap
        rtl = any(rtl_of(c) for c in head)
        ncol = max(len(head), max((len(r) for r in rows), default=0))
        hd = (head + [""] * ncol)[:ncol]
        cells = [[str(x) for x in (r + [""] * ncol)[:ncol]] for r in rows] or [[""] * ncol]
        if rtl:
            hd, cells = hd[::-1], [r[::-1] for r in cells]
        need_ch = [max([len(str(r[j])) for r in cells] + [max((len(w) for w in str(hd[j]).split()), default=1), 3]) + 1.5 for j in range(ncol)]
        fs = size
        while fs > 7 and sum(need_ch) > 0.8 * 8.27 * 72 / (fs * 0.56):
            fs -= 0.5
        room = 0.8 * 8.27 * 72 / (fs * 0.56)
        if sum(need_ch) > room:
            # the widest columns narrowed to one cap, so that all of them fit the page's width
            lo, hi = 4.0, max(need_ch)
            for _ in range(40):
                mid = (lo + hi) / 2
                if sum(min(w, mid) for w in need_ch) > room:
                    hi = mid
                else:
                    lo = mid
            need_ch = [min(w, lo) for w in need_ch]
        widths = [w / sum(need_ch) for w in need_ch]
        chars = [max(4, int(w * room) - 1) for w in widths]
        hd = ["\n".join(textwrap.wrap(str(c), n)) or "" for c, n in zip(hd, chars)]
        cells = [["\n".join(textwrap.wrap(c, n, break_long_words=True)) or "" for c, n in zip(r, chars)] for r in cells]
        return {"fs": fs, "widths": widths, "hd": hd, "cells": cells, "head_lines": max([c.count("\n") + 1 for c in hd] + [1]),
                "row_lines": [max([c.count("\n") + 1 for c in r] + [1]) for r in cells]}

    def table_page(lay: Dict[str, Any], a: int, b: int):
        fs, lines = lay["fs"], lay["head_lines"]
        cells, row_lines = lay["cells"][a:b], lay["row_lines"][a:b]
        h = (sum(row_lines) + lines) * fs * 2.0 * PT
        need(min(h, TOP - BOTTOM))
        h = min(h, st.y - BOTTOM)
        tax = st.fig.add_axes((0.1, st.y - h, 0.8, h)); tax.axis("off")
        # a cell with Hebrew in it is laid out right to left as a whole, also when it opens with a name or a number
        # ("A מתחת ל-B", "1.5e-06 (דיוק הכתיבה)") - each wrapped line took the direction of its own first letter
        bidi = lambda c: "\n".join(R._bidi(x, rtl_of(c)) for x in c.split("\n"))   # noqa: E731
        tbl = tax.table(cellText=[[bidi(c) for c in r] for r in cells], colLabels=[bidi(c) for c in lay["hd"]],
                        loc="upper center", cellLoc="center", colWidths=lay["widths"])
        tbl.auto_set_font_size(False); tbl.set_fontsize(fs)
        # every line the same share of the axes: the table fills exactly the room it was given (N16: rows of several lines)
        line = 1.0 / (sum(row_lines) + lines)
        for (r, _c), cl in tbl.get_celld().items():
            cl.set_edgecolor("#d5dce4")
            if r == 0:
                cl.set_facecolor("#eef2f5"); cl.set_text_props(weight="bold", color=ink)
                cl.set_height(line * lines)
            else:
                cl.set_height(line * row_lines[r - 1])
        st.y -= h + 10 * PT

    def plot(p: dict, with_table: str):
        h = 0.34
        if with_table != "only":
            need(h + 0.05)
            text(p["title"] or S["plot"], 12, "bold", gap=0.2)
            ax = st.fig.add_axes((0.1, st.y - h + 0.02, 0.8, h - 0.04))
            if p.get("geo_png"):
                ax.imshow(R._png_array(p["geo_png"])); ax.set_axis_off()
            else:
                R.draw_axes(ax, p, "light")
            st.y -= h + (16 if ax.get_xlabel() else 6) * PT          # room for the axis's label under its numbers
            if p.get("caption"):
                text(p["caption"], 9.5, color=muted)
        else:
            text(p["title"] or S["plot"], 11, "bold", gap=0.2)
        rows = [s for s in p["signals"] if s.get("stats")]
        if rows and p["mode"] not in ("xy",) and with_table != "none":
            cols = [S["signal"], S["min"], S["max"], S["mean"], S["rms"], S["std"]]
            table(cols, [[s["label"]] + ["" if s["stats"].get(k) is None else "%.6g" % s["stats"][k] for k in ("min", "max", "mean", "rms", "std")]
                         for s in rows])

    def plot_row(ps: List[dict], with_table: str):
        """RP5: two plots of a tab's grid side by side, then their tables"""
        h, w = 0.26, 0.8 / len(ps)
        need(h + 24 * PT)
        y0 = st.y
        for j, p in enumerate(ps):
            x = 0.1 + j * w
            title = p["title"] or S["plot"]
            rtl = rtl_of(title)
            st.fig.text(x + w - 0.01 if rtl else x + 0.01, y0, R._bidi(title, rtl), ha="right" if rtl else "left", va="top",
                        fontsize=10.5, weight="bold", color=ink)
            ax = st.fig.add_axes((x + 0.055, y0 - 18 * PT - h + 0.02, w - 0.075, h - 0.04))
            if p.get("geo_png"):
                ax.imshow(R._png_array(p["geo_png"])); ax.set_axis_off()
            else:
                R.draw_axes(ax, p, "light")
        st.y = y0 - 18 * PT - h - 16 * PT
        for p in ps:
            rows = [s for s in p["signals"] if s.get("stats")]
            if rows and p["mode"] not in ("xy",) and with_table != "none":
                table([S["signal"], S["min"], S["max"], S["mean"], S["rms"], S["std"]],
                      [[s["label"]] + ["" if s["stats"].get(k) is None else "%.6g" % s["stats"][k] for k in ("min", "max", "mean", "rms", "std")]
                       for s in rows])

    def walk(bs: List[dict], indent: float = 0.0, color: str = ink):
        for b in bs:
            t = b["t"]
            k = _block_item(b, items)
            if k is not None:
                it = items[k]
                if it.get("error"):
                    text(_plain_err(it), color="#c0392b", indent=indent)
                elif it.get("kind") == "plots":
                    shown = [p for p in it.get("data") or [] if p["signals"] or p.get("env") is not None or p.get("geo_png")]
                    if _paper_pairs(it) and len(shown) > 1:
                        for row in _paper_rows(it, shown):      # LY4: a spanning plot alone in its row
                            plot_row(row, it.get("table") or "")
                        continue
                    for p in shown:
                        plot(p, it.get("table") or "")
                elif it.get("kind") == "sections":
                    for sec in R._process_first(it.get("sections") or []):
                        text(str(sec.get("title") or ""), 13, "bold", gap=0.3)
                        for line in R._section_lines(sec):
                            text(line, 9.5, indent=indent, gap=0.1)
                elif it.get("kind") == "notes":
                    if not it.get("bare"):
                        text(S["notes"], 13, "bold", gap=0.3)
                    for nt in sorted(it.get("notes") or [], key=lambda n: n.get("t") or 0):
                        text("•  %s  %s" % (R._note_when(nt), nt.get("text", "")), 10, indent=indent, gap=0.1)
                continue
            if t == "heading":
                text(plain(parse_inline(b["text"]), items), {1: 20, 2: 16, 3: 13.5}.get(b["level"], 12), "bold", gap=0.5)
            elif t == "para":
                nodes = parse_inline(b["text"])
                if len(nodes) == 1 and nodes[0][0] == "img" and picture(_img_src(nodes[0][2], req.get("base") or "")):
                    continue
                text(plain(nodes, items), indent=indent, color=color)
            elif t == "list":
                num: Dict[int, int] = {}
                for it in b["items"]:
                    num[it["depth"]] = num.get(it["depth"], 0) + 1
                    for d in [d for d in num if d > it["depth"]]:
                        num.pop(d)
                    mark = "%d." % num[it["depth"]] if it["ordered"] else "•"
                    text("%s  %s" % (mark, plain(parse_inline(it["text"]), items)), indent=indent + 0.03 * (it["depth"] + 1), gap=0.1, color=color)
                st.y -= 4 * PT
            elif t == "table":
                table([plain(parse_inline(c), items, False) for c in b["head"]], [[plain(parse_inline(c), items, False) for c in r] for r in b["rows"]])
            elif t == "quote":
                if b.get("kind") == "MORE":           # a printed page shows it open: its title, then its text
                    text(plain(parse_inline(b.get("title") or ""), items), 10, indent=indent, gap=0.1)
                    walk(b["blocks"], indent, muted)
                    continue
                if b.get("kind"):
                    text((req.get("words") or {}).get("callout" + b["kind"], b["kind"].title()), 10.5, "bold", indent=indent + 0.03, gap=0.1)
                walk(b["blocks"], indent + 0.03, muted)
            elif t == "code" and b.get("lang") in ("latex", "tex") and texpic(tex_png(b["text"], "block")):
                pass
            elif t == "code":
                text(b["text"], 9, family=["monospace", *R.plt_fonts()], indent=indent + 0.02)
            elif t == "math":
                if math_png(b["tex"], 14) is not None or not texpic(tex_png(b["tex"], "math")):
                    text("$%s$" % b["tex"], 14)
            elif t == "hr":
                need(12 * PT)
                st.fig.add_artist(plt.Line2D([0.1, 0.9], [st.y - 4 * PT] * 2, color="#d5dce4", lw=0.8))
                st.y -= 12 * PT
            elif t == "pagebreak":
                st.y = BOTTOM - 1

    with PdfPages(path) as pdf:
        new_page()
        if not (blocks and blocks[0]["t"] == "heading" and blocks[0]["level"] == 1):
            text(title, 22, "bold", gap=0.3)
        walk(blocks)
        pdf.savefig(st.fig); plt.close(st.fig)


# ------------------------------------------------------------------------------------------------ Word

def build_doc_docx(store, req: Dict, path: str, progress=None):
    try:
        import docx  # noqa: F401
    except ImportError:
        raise R.ReportNeedsExtra(R.missing("Word reports", "reports")) from None
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Inches, Pt, RGBColor
    lang = req.get("lang", "en")
    S = R.STRINGS.get(lang, R.STRINGS["en"])
    words = req.get("words") or {}
    blocks, items = resolve(store, req, progress, for_html=False)
    blocks = appendix(blocks, req.get("lang", "en"))
    base = req.get("base") or ""
    doc = Document()

    def rtlize(par, text: str):
        if para_rtl(text, lang):                   # each paragraph its own direction, as the page does
            ppr = par._p.get_or_add_pPr()
            b = OxmlElement("w:bidi"); b.set(qn("w:val"), "1"); ppr.append(b)
            # (its lines start at the right by that alone: "right" is counted from its start, and put them at the left)
            for r in par.runs:
                rpr = r._r.get_or_add_rPr()
                rt = OxmlElement("w:rtl"); rt.set(qn("w:val"), "1"); rpr.append(rt)
        return par

    def rtl_table(t):
        """A Hebrew report's table: its first column at the right, each cell in its own direction."""
        if lang != "he":
            return
        t._tbl.tblPr.find(qn("w:tblStyle")).addnext(OxmlElement("w:bidiVisual"))         # (its place in the schema)
        for row in t.rows:
            for cell in row.cells:
                for par in cell.paragraphs:
                    rtlize(par, par.text)

    def runs(par, nodes: Inline, bold=False, italic=False):
        for nd in nodes:
            k = nd[0]
            if k == "text":
                r = par.add_run(names_ltr(nd[1])); r.bold, r.italic = bold or None, italic or None
            elif k == "b":
                runs(par, nd[1], True, italic)
            elif k == "i":
                runs(par, nd[1], bold, True)
            elif k == "link":
                runs(par, nd[1], bold, italic)
            elif k == "code":
                r = par.add_run("\u2066%s\u2069" % nd[1] if HEB.search(nd[1]) else nd[1]); r.font.name = "Consolas"
            elif k == "br":
                par.add_run().add_break()
            elif k == "math":
                png = math_png(nd[1], 12)
                if png:
                    par.add_run().add_picture(io.BytesIO(png), height=Pt(13))
                else:
                    par.add_run("$%s$" % nd[1])
            elif k == "img":
                src = _img_src(nd[2], base)
                if src and src.startswith("data:image/") and ";base64," in src and "svg" not in src.split(",", 1)[0]:
                    par.add_run().add_picture(io.BytesIO(base64.b64decode(src.split(",", 1)[1])), width=Inches(6.0))
                else:
                    par.add_run("[%s]" % (nd[1] or nd[2]))
            elif k == "field":
                r = par.add_run(plain([nd], items))
                it = items[nd[1]] if nd[1] < len(items) else {}
                if it.get("error") or it.get("kind") != "value":
                    r.font.color.rgb = RGBColor(0xC0, 0x39, 0x2B)
                else:
                    r.bold = True

    def para(nodes: Inline, style: Optional[str] = None):
        p = doc.add_paragraph(style=style) if style else doc.add_paragraph()
        runs(p, nodes)
        return rtlize(p, plain(nodes, items))

    def small_table(head: List[str], rows: List[List[str]]):
        t = doc.add_table(rows=1, cols=max(1, len(head)))
        t.style = "Light Grid Accent 1"
        for c, h in enumerate(head):
            t.rows[0].cells[c].text = names_ltr(h)
        for r in rows:
            cells = t.add_row().cells
            for c, v in enumerate(r[:len(head)]):
                cells[c].text = names_ltr(v)
        rtl_table(t)
        for row in t.rows:
            for cell in row.cells:
                for par in cell.paragraphs:
                    for r in par.runs:
                        r.font.size = Pt(9)

    _wide_ids: Dict[int, bool] = {}       # LY4: the plots of the tab being written that span columns

    def pair_rows(rows_of: List[List[dict]], with_table: str):
        """RP5: a tab's grid as a table of two pictures a row, then each plot's numbers (LY4: a plot that spans columns
        takes its row's two cells)"""
        grid = doc.add_table(rows=0, cols=2)
        ps = [p for row in rows_of for p in row]
        for row in rows_of:
            cells = grid.add_row().cells
            wide = len(row) == 1 and bool(_wide_ids.get(id(row[0])))
            if wide:
                cells = [cells[0].merge(cells[1])]
            for c, p in zip(cells, row):
                head = c.paragraphs[0]; head.add_run(p["title"] or S["plot"]).bold = True
                rtlize(head, p["title"] or "")
                png = base64.b64decode(p["geo_png"]) if p.get("geo_png") else \
                    R.figure_bytes(R.render_figure(p, "light", size=(9, 3.6) if wide else (6, 3.8), dpi=170), "png")
                c.add_paragraph().add_run().add_picture(io.BytesIO(png), width=Inches(6.2 if wide else 3.05))
                if p.get("caption"):
                    rtlize(c.add_paragraph(p["caption"]), p["caption"])
        for p in ps:
            rows = [s for s in p["signals"] if s.get("stats")]
            if rows and p["mode"] != "xy" and with_table != "none":
                small_table([S["signal"], S["min"], S["max"], S["mean"], S["rms"], S["std"]],
                            [[s["label"]] + ["" if s["stats"].get(c) is None else f"{s['stats'][c]:.6g}" for c in ("min", "max", "mean", "rms", "std")]
                             for s in rows])

    def walk(bs: List[dict], quoted: bool = False):
        for b in bs:
            t = b["t"]
            k = _block_item(b, items)
            if k is not None:
                it = items[k]
                if it.get("error"):
                    p = doc.add_paragraph(); r = p.add_run(_plain_err(it)); r.font.color.rgb = RGBColor(0xC0, 0x39, 0x2B)
                elif it.get("kind") == "plots":
                    shown = [p for p in it.get("data") or [] if p["signals"] or p.get("env") is not None or p.get("geo_png")]
                    if _paper_pairs(it) and len(shown) > 1:
                        _wide_ids.clear()
                        _wide_ids.update({id(p): w for p, w in zip(shown, _paper_wide(it, shown))})
                        pair_rows(_paper_rows(it, shown), it.get("table") or "")
                        continue
                    for p in shown:
                        rtlize(doc.add_heading(p["title"] or S["plot"], 3), p["title"] or "")
                        if it.get("table") != "only":
                            png = base64.b64decode(p["geo_png"]) if p.get("geo_png") else \
                                R.figure_bytes(R.render_figure(p, "light", size=(7, 5) if p["mode"] in ("xyz", "contour") else (9, 3.6), dpi=170), "png")
                            doc.add_picture(io.BytesIO(png), width=Inches(6.3))
                            if p.get("caption"):
                                rtlize(doc.add_paragraph(p["caption"]), p["caption"])
                        rows = [s for s in p["signals"] if s.get("stats")]
                        if rows and p["mode"] != "xy" and it.get("table") != "none":
                            small_table([S["signal"], S["min"], S["max"], S["mean"], S["rms"], S["std"]],
                                        [[s["label"]] + ["" if s["stats"].get(c) is None else f"{s['stats'][c]:.6g}" for c in ("min", "max", "mean", "rms", "std")]
                                         for s in rows])
                elif it.get("kind") == "sections":
                    for sec in R._process_first(it.get("sections") or []):
                        rtlize(doc.add_heading(str(sec.get("title") or ""), 2), str(sec.get("title") or ""))
                        for line in str(sec.get("text") or "").split("\n"):
                            if line.strip():
                                rtlize(doc.add_paragraph(line), line)
                        for x in sec.get("items") or []:
                            rtlize(doc.add_paragraph(str(x), style="List Bullet"), str(x))
                        tb = sec.get("table")
                        if tb and tb.get("rows"):
                            small_table([str(h) for h in tb.get("head") or []], [[str(c) for c in r] for r in tb["rows"]])
                elif it.get("kind") == "notes":
                    if not it.get("bare"):
                        rtlize(doc.add_heading(S["notes"], 2), S["notes"])
                    for nt in sorted(it.get("notes") or [], key=lambda n: n.get("t") or 0):
                        s = f"{R._note_when(nt)}  {nt.get('text', '')}"
                        rtlize(doc.add_paragraph(s, style="List Bullet"), s)
                continue
            if t == "heading":
                nodes = parse_inline(b["text"])
                h = doc.add_heading(level=min(b["level"] - 1, 9) if b["level"] > 1 else 0)
                runs(h, nodes)
                rtlize(h, plain(nodes, items))
            elif t == "para":
                p = para(parse_inline(b["text"]), "Quote" if quoted else None)
            elif t == "list":
                for it in b["items"]:
                    style = ("List Number" if it["ordered"] else "List Bullet") + ("" if it["depth"] == 0 else " %d" % min(3, it["depth"] + 1))
                    para(parse_inline(it["text"]), style)
            elif t == "table":
                head = [plain(parse_inline(c), items, False) for c in b["head"]]
                tbl = doc.add_table(rows=1, cols=max(1, len(head)))
                tbl.style = "Light Grid Accent 1"
                for c, cell_text in enumerate(b["head"]):
                    runs(tbl.rows[0].cells[c].paragraphs[0], parse_inline(cell_text))
                for r in b["rows"]:
                    cells = tbl.add_row().cells
                    for c, cell_text in enumerate(r[:len(head)]):
                        runs(cells[c].paragraphs[0], parse_inline(cell_text))
                rtl_table(tbl)
                doc.add_paragraph()
            elif t == "quote":
                if b.get("kind") == "MORE":
                    p = doc.add_paragraph()
                    runs(p, parse_inline(b.get("title") or ""))
                    walk(b["blocks"], False)
                    continue
                if b.get("kind"):
                    p = doc.add_paragraph()
                    r = p.add_run(words.get("callout" + b["kind"], b["kind"].title())); r.bold = True
                    rtlize(p, r.text)
                walk(b["blocks"], True)
            elif t == "code":
                got = tex_png(b["text"], "block") if b.get("lang") in ("latex", "tex") else None
                p = doc.add_paragraph()
                if got:                                  # RE3: a LaTeX block as LaTeX draws it
                    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    p.add_run().add_picture(io.BytesIO(got[0]), height=Pt(min(got[1], 600)))
                else:
                    r = p.add_run(b["text"]); r.font.name = "Consolas"; r.font.size = Pt(9)
            elif t == "math":
                eq = math_png(b["tex"], 15)
                got = None if eq else tex_png(b["tex"], "math")
                p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                if eq:
                    p.add_run().add_picture(io.BytesIO(eq), height=Pt(22))
                elif got:
                    p.add_run().add_picture(io.BytesIO(got[0]), height=Pt(min(got[1], 600)))
                else:
                    p.add_run("$$%s$$" % b["tex"])
            elif t == "hr":
                doc.add_paragraph("―" * 30).alignment = WD_ALIGN_PARAGRAPH.CENTER
            elif t == "pagebreak":
                doc.add_page_break()

    from app import report_brand               # TR20: the signature in the page header and footer of every page
    from docx.enum.text import WD_TAB_ALIGNMENT
    brand = report_brand.brand(req)
    sec = doc.sections[0]
    # BR1: as the PDF - the logo and organisation at the start, the report's title in the middle, the page at the end
    title = req.get("title") or next((b["text"] for b in blocks if b["t"] == "heading" and b["level"] == 1), "") or "Signal Viewer report"
    width = int(sec.page_width or Inches(8.5)) - int(sec.left_margin or 0) - int(sec.right_margin or 0)
    hp = sec.header.paragraphs[0]
    if lang == "he":                                    # a right-to-left paragraph: its tabs count from the right
        ppr = hp._p.get_or_add_pPr()
        b_ = OxmlElement("w:bidi"); b_.set(qn("w:val"), "1"); ppr.append(b_)
    stops = hp.paragraph_format.tab_stops
    stops.add_tab_stop(int(width / 2), WD_TAB_ALIGNMENT.CENTER)
    stops.add_tab_stop(int(width), WD_TAB_ALIGNMENT.RIGHT)
    grey = RGBColor(0x5A, 0x69, 0x79)

    def small(text: str, bold: bool = False):
        r = hp.add_run(text); r.font.size = Pt(8 if not bold else 9); r.font.color.rgb = grey; r.bold = bold or None
        if para_rtl(text, lang):
            rt = OxmlElement("w:rtl"); rt.set(qn("w:val"), "1"); r._r.get_or_add_rPr().append(rt)
        return r
    logo = report_brand.logo_png(brand) if brand else None
    if logo:
        try:
            hp.add_run().add_picture(io.BytesIO(logo), height=Inches(0.35))
            hp.add_run(" ")
        except Exception:                               # a logo Word cannot take never stops the report
            pass
    if brand and brand.get("org"):
        small(brand["org"], True)
    small("\t" + names_ltr(title) + "\t" + S["page"] + " ")
    page = small("")                                    # Word's PAGE field: the number of the page it is printed on
    for kind, text in (("begin", None), (None, " PAGE "), ("separate", None), (None, "1"), ("end", None)):
        if kind:
            el = OxmlElement("w:fldChar"); el.set(qn("w:fldCharType"), kind)
        elif text == " PAGE ":
            el = OxmlElement("w:instrText"); el.set(qn("xml:space"), "preserve"); el.text = text
        else:
            el = OxmlElement("w:t"); el.text = text
        page._r.append(el)
    if brand:
        fp = sec.footer.paragraphs[0]
        line = " · ".join(x for x in (brand.get("author") or "", datetime.now().strftime("%Y-%m-%d"), brand.get("footer") or "") if x)
        r = fp.add_run(line); r.font.size = Pt(8); r.font.color.rgb = grey
        fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        if lang == "he":
            rtlize(fp, line)
    if not (blocks and blocks[0]["t"] == "heading" and blocks[0]["level"] == 1) and req.get("title"):
        rtlize(doc.add_heading(req["title"], 0), req["title"])
    walk(blocks)
    if req.get("lang") == "he":
        R.word_ltr(doc)
    doc.save(path)


def build_doc(store, req: Dict, fmt: str, path: str, progress=None) -> Optional[str]:
    """One entry for the job: the page's text for html (written by the caller), else the file written here."""
    if fmt == "html":
        return build_doc_html(store, req, progress)
    if fmt == "md":                              # AG13: Markdown, the plots as pictures beside it
        from app.reportmd import build_doc_md
        return build_doc_md(store, req, path, progress)
    if fmt == "deck":                            # RP 8: the report as a deck - one offline page of slides
        from app.reportdeck import build_deck_html
        return build_deck_html(store, req, progress)
    if fmt == "pptx":                            # RP 8: the report as an editable PowerPoint deck
        from app.reportdeck import build_deck_pptx
        build_deck_pptx(store, req, path, progress)
        return None
    if fmt == "pdf":
        build_doc_pdf(store, req, path, progress)
    elif fmt == "docx":
        build_doc_docx(store, req, path, progress)
    elif fmt == "tex":                           # RE3: the LaTeX project (.zip) - Overleaf, another computer
        from app.reportlatex import build_zip
        build_zip(store, req, path, progress)
    elif fmt == "texpdf":                        # RE3: typeset by this computer's LaTeX
        from app.reportlatex import build_pdf
        build_pdf(store, req, path, progress)
    return None
