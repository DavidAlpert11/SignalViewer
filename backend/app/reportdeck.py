"""
RP 8 (owner, 2026-12-10: "can examples of exporting to a presentation be supported, to give as a lecture ... a clear
short presentation with the main points"): the written report as a deck, made from the same Markdown and parts as the
page, PDF and Word (`reportdoc.resolve`) - nothing written twice.

Two readings (`req["deck"]`):
- **short** - the answer (the title and the text before the first `##`), then one slide per `##` section: its first
  sentence and its key plot (the first one it holds); the section's full text as the speaker notes.
- **lecture** - every `##` and `###` section: its paragraphs as points (each one's first sentence), its lists, its
  formulas and a small table on a slide; a section's first plots each on a slide of its own, the rest on one slide of
  small multiples (A2: an overview of eight plots made eight slides in a row); the full paragraphs as speaker notes.

Two outputs from one outline (`outline`):
- `build_deck_html` - one self-contained page (offline): arrows / Space / Page keys, F full screen, N the notes,
  print = one slide a page.
- `build_deck_pptx` - an editable PowerPoint (python-pptx): titles, points, pictures, tables, formulas as pictures,
  the notes in each slide's notes; Hebrew right to left.
"""
import base64
import html
import io
import re
from typing import Dict, List

from app import report as R
from app.reportdoc import MARK, _SENTENCE, _block_item, details_as_sections, math_png, math_svg, para_rtl, parse_inline, plain, resolve

MAX_POINTS = 7            # a slide holds this many points; the rest go to the notes
MAX_ROWS = 8              # a table on a slide: this many rows, then "… N more" (fewer when they do not fit)
MAX_CELL = 70             # a cell on a slide: this many characters
OWN_PLOTS = 2             # lecture: a section's first plots on slides of their own; with more, the rest on one slide
MAX_SMALL = 6             # of small multiples (this many; the others named in its notes) - at most 3 plot slides a section
DECK_STRINGS = {
    "en": {"lead": "In short", "short": "short", "lecture": "lecture", "notes": "Notes", "more": "… {n} more", "keys": "← → move · F full screen · N notes · P print",
           "slide": "Slide", "also": "Also in the report: {names}"},
    "he": {"lead": "בקצרה", "short": "קצרה", "lecture": "הרצאה", "notes": "הערות", "more": "… ועוד {n}", "keys": "← → מעבר · F מסך מלא · N הערות · P הדפסה",
           "slide": "שקופית", "also": "עוד בדוח: {names}"},
}


def _first(text: str) -> str:
    m = _SENTENCE.match(text.strip())
    one = (m.group(1) if m else text).strip()
    return one[:240] + ("…" if len(one) > 240 else "")


_GO = re.compile(r"\s*·\s*\[[^\]]*\]\(#[^)]*\)")      # a link to a section of the page (the summary's "details"): no page here


_GREEK = {n: chr(c) for n, c in zip(
    "alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu nu xi omicron pi rho sigma tau upsilon phi chi psi omega".split(),
    range(0x3B1, 0x3CA)) if n != "omicron"}
_GREEK.update({n.capitalize(): chr(c) for n, c in zip("gamma delta theta lambda xi pi sigma phi psi omega".split(),
                                                       (0x393, 0x394, 0x398, 0x39B, 0x39E, 0x3A0, 0x3A3, 0x3A6, 0x3A8, 0x3A9))})
_GREEK.update({"varphi": "φ", "varepsilon": "ε", "cdot": "·", "times": "×", "approx": "≈", "le": "≤", "leq": "≤", "ge": "≥", "geq": "≥",
               "ne": "≠", "neq": "≠", "pm": "±", "infty": "∞", "partial": "∂", "nabla": "∇", "to": "→", "rightarrow": "→", "leftarrow": "←",
               "sum": "Σ", "int": "∫", "degree": "°", "circ": "°", "quad": " ", "qquad": "  ", "dots": "…", "ldots": "…"})
_SUP = str.maketrans("0123456789+-=()niT", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ⁿⁱᵀ")
_SUB = str.maketrans("0123456789+-=()aeoxhklmnpst", "₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎ₐₑₒₓₕₖₗₘₙₚₛₜ")


def _tex_text(tex: str) -> str:
    """Inline TeX as plain characters for a slide line (the deck's text is text, not a picture): Greek letters and
    symbols, x^2 / x_0 raised and lowered where Unicode has the character, \frac{a}{b} as a/b, the rest unwrapped."""
    t = tex
    t = re.sub(r"\\(?:left|right|big|Big|bigg|Bigg)\b", "", t)
    t = re.sub(r"\\(?:mathbf|mathrm|mathit|boldsymbol|operatorname|text|textrm|mathcal|vec|hat|bar|dot|ddot)\s*\{([^{}]*)\}", r"\1", t)
    for _ in range(3):
        t = re.sub(r"\\[dt]?frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}", lambda m: (f"({m.group(1)})" if len(m.group(1)) > 1 else m.group(1)) + "/" +
                   (f"({m.group(2)})" if len(m.group(2)) > 1 else m.group(2)), t)
        t = re.sub(r"\\sqrt\s*\{([^{}]*)\}", r"√(\1)", t)
    t = re.sub(r"\\([A-Za-z]+)", lambda m: _GREEK.get(m.group(1), m.group(1)), t)
    t = re.sub(r"\\[,;:!> ]", " ", t)

    def script(m):
        body, tab = m.group(2) or m.group(3), _SUP if m.group(1) == "^" else _SUB
        out = body.translate(tab)
        return out if all(ch != o for ch, o in zip(body, out)) or not body.strip() else m.group(1) + body
    t = re.sub(r"([\^_])(?:\{([^{}]*)\}|([A-Za-z0-9]))", script, t)
    return re.sub(r"\s+", " ", t.replace("{", "").replace("}", "")).strip()


_INLINE_MATH = re.compile(r"\$([^$]+)\$")


def _line(text: str, items: List[dict]) -> str:
    """A line of the deck: its plain text, without links into the page, its inline formulas as characters; ◐ (missing
    from many fonts) as ⚠."""
    line = plain(parse_inline(_GO.sub("", text)), items, math=True)
    return _INLINE_MATH.sub(lambda m: _tex_text(m.group(1)), line).strip().replace("◐", "⚠")


def _shown(it: dict) -> List[dict]:
    return [p for p in it.get("data") or [] if p.get("signals") or p.get("env") is not None or p.get("geo_png")]


_PIC = re.compile(r"!\[([^\]]*)\]\(data:image/png;base64,([A-Za-z0-9+/=]+)\)")


def _content(blocks: List[dict], items: List[dict]) -> Dict:
    """What a run of blocks holds, for slides: paragraphs (their text), list points, formulas, tables, plots."""
    out: Dict = {"paras": [], "points": [], "math": [], "tables": [], "plots": []}

    def walk(bs: List[dict]):
        for b in bs:
            t = b["t"]
            k = _block_item(b, items)
            if k is not None:
                it = items[k]
                if it.get("kind") == "plots" and not it.get("error"):
                    out["plots"].extend(_shown(it))
                continue
            m = _PIC.fullmatch(b["text"].strip()) if t == "para" else None
            if m:                                   # a figure a part drew (Sweeps): a picture on its slide
                out["plots"].append({"geo_png": m.group(2), "title": m.group(1), "signals": []})
                continue
            if t == "para":
                txt = _line(b["text"], items)
                if txt and not MARK.fullmatch(txt):
                    out["paras"].append(txt)
            elif t == "list":
                out["points"].extend(_line(x["text"], items) for x in b["items"] if x["depth"] == 0)
            elif t == "math":
                out["math"].append(b["tex"])
            elif t == "table":
                cell = lambda c: _line(c, items)   # noqa: E731
                out["tables"].append({"head": [cell(c) for c in b["head"]], "rows": [[cell(c) for c in r] for r in b["rows"]]})
            elif t == "quote":
                walk(b["blocks"])
    walk(blocks)
    return out


def _split(blocks: List[dict], level: int):
    """(blocks before the first heading of `level`, [(heading text, its blocks), ...])."""
    starts = [i for i, b in enumerate(blocks) if b["t"] == "heading" and b["level"] == level]
    if not starts:
        return blocks, []
    return blocks[:starts[0]], [(blocks[i]["text"], blocks[i + 1: starts[k + 1] if k + 1 < len(starts) else len(blocks)])
                                for k, i in enumerate(starts)]


def _plot_title(section: str, plot: str, lang: str) -> str:
    """A plot slide's title. In Hebrew the plot's own title (signal names, units in brackets, often Latin) is not joined
    to the section's name - the directions mixed ("[Pa] BARO[0].Press · ההקלטה"); it is on the caption line, which
    takes its own direction (A2)."""
    if not plot or lang == "he":
        return section
    return f"{section} · {_clip(plot, 60)}"


def _clip(text: str, n: int) -> str:
    text = text or ""
    return text if len(text) <= n else text[:n - 1].rstrip() + "…"


def _table(tb: Dict, S: Dict) -> Dict:
    """A table on a slide: its first rows and columns, long cells cut (the whole table is in the page)."""
    rows = [[_clip(c, MAX_CELL) for c in r] for r in tb["rows"][:MAX_ROWS]]
    if len(tb["rows"]) > MAX_ROWS:
        rows = rows + [[S["more"].format(n=len(tb["rows"]) - MAX_ROWS)] + [""] * (len(tb["head"]) - 1)]
    return {"head": [_clip(c, MAX_CELL) for c in tb["head"][:6]], "rows": [r[:6] for r in rows], "total": len(tb["rows"])}


def _plot_slides(name: str, plots: List[Dict], S: Dict, lang: str) -> List[Dict]:
    """A lecture's slides for a section's plots: up to OWN_PLOTS + 1 each on its own; with more, the first OWN_PLOTS
    and then one slide of small multiples - a section never takes more than three slides of plots."""
    own_n = len(plots) if len(plots) <= OWN_PLOTS + 1 else OWN_PLOTS
    out: List[Dict] = []
    for p in plots[:own_n]:                 # several plots of one section: each slide named by its plot, not ten "The recording"
        cap = p.get("title") or ""
        out.append({"kind": "plot", "title": _plot_title(name, cap, lang) if len(plots) > 1 else name, "caption": cap,
                    "plot": p, "notes": p.get("caption") or ""})
    rest = plots[own_n:]
    if rest:                                # the others at a glance; past MAX_SMALL named in the notes
        small, unnamed = rest[:MAX_SMALL], rest[MAX_SMALL:]
        notes = [f"{p.get('title') or ''}: {p.get('caption') or ''}".strip(" :") for p in small]
        if unnamed:
            notes.append(S["also"].format(names="; ".join(p.get("title") or "?" for p in unnamed)))
        out.append({"kind": "plots", "title": name, "plots": small, "notes": "\n\n".join(x for x in notes if x)})
    return out


def outline(blocks: List[dict], items: List[dict], mode: str, title: str, lang: str = "en") -> Dict:
    """The deck as data: {title, mode, slides: [{kind: title|text|plot, title, points, math, table, plot, notes}]}."""
    S = DECK_STRINGS.get(lang, DECK_STRINGS["en"])
    head = next((b for b in blocks if b["t"] == "heading" and b["level"] == 1), None)
    if head is not None:
        title = plain(parse_inline(head["text"]), items, math=False) or title
        blocks = [b for b in blocks if b is not head]
    lead, sections = _split(blocks, 2)
    c = _content(lead, items)
    pts = c["paras"] + c["points"]
    # the title slide: the title and the report's first line (its question); the rest of the answer on the next slide
    slides: List[Dict] = [{"kind": "title", "title": title, "points": pts[:1], "notes": "\n\n".join(c["paras"])}]
    if len(pts) > 1:
        slides.append({"kind": "text", "title": S["lead"], "points": pts[1:1 + MAX_POINTS], "notes": "\n\n".join(pts[1 + MAX_POINTS:])})
    if c["plots"] and mode == "lecture":
        slides += _plot_slides(S["lead"], c["plots"], S, lang)     # the opening's evidence: "In short", not the file's name
    for name, part in sections:
        name = plain(parse_inline(name), items, math=False)
        if mode != "lecture":
            own, subs = _split(part, 3)
            oc = _content(own, items)
            # a section that is only its subsections (the chain's stages): a slide for each of them
            for sub_name, sub in ([(f"{name} · {plain(parse_inline(n), items, math=False)}", b) for n, b in subs]
                                  if subs and not (oc["paras"] or oc["points"] or oc["plots"]) else [(name, part)]):
                c = _content(sub, items)
                gist = _first(c["paras"][0]) if c["paras"] else (c["points"][0] if c["points"] else "")
                if c["plots"]:
                    slides.append({"kind": "plot", "title": sub_name, "points": [gist] if gist else [], "plot": c["plots"][0],
                                   "caption": c["plots"][0].get("title") or "", "notes": "\n\n".join(c["paras"] + c["points"])})
                else:                       # no plot: its few points and its table, not one line on an empty slide
                    pts = ([gist] if gist else []) + c["points"][:3]
                    slides.append({"kind": "text", "title": sub_name, "points": pts, "math": c["math"][:1],
                                   "table": _table(c["tables"][0], S) if c["tables"] else None, "notes": "\n\n".join(c["paras"] + c["points"])})
            continue
        own, subs = _split(part, 3)
        for sub_name, sub in [(name, own)] + [(f"{name} · {plain(parse_inline(n), items, math=False)}", b) for n, b in subs]:
            c = _content(sub, items)
            pts = [_first(p) for p in c["paras"]] + c["points"]
            if pts or c["math"] or c["tables"]:
                slides.append({"kind": "text", "title": sub_name, "points": pts[:MAX_POINTS], "math": c["math"][:3],
                               "table": _table(c["tables"][0], S) if c["tables"] else None,
                               "notes": "\n\n".join(c["paras"] + pts[MAX_POINTS:])})
            slides += _plot_slides(sub_name, c["plots"], S, lang)
    return {"title": title, "mode": "lecture" if mode == "lecture" else "short", "slides": slides}


SMALL = (4.8, 2.7)         # a plot among small multiples: drawn smaller, so its labels stay legible when shrunk


def _multi_cols(n: int) -> int:
    return 1 if n == 1 else 2 if n <= 4 else 3


def _plot_png(p: Dict, size=(7.2, 3.4)) -> bytes:
    """A plot as a picture for a slide: drawn small and sharp (dpi 220), so the figure's 7-8 pt labels come out about
    twice as large across a slide's width - legible from the back of a room."""
    if p.get("geo_png"):
        return base64.b64decode(p["geo_png"])
    return R.figure_bytes(R.render_figure(p, "light", size=(5.6, 4.2) if p.get("mode") in ("xyz", "contour") else size, dpi=220), "png")


def _deck(store, req: Dict, progress=None) -> Dict:
    blocks, items = resolve(store, {**req, "preview": False}, progress, for_html=False)
    blocks = details_as_sections(blocks)
    return outline(blocks, items, str(req.get("deck") or "short"), str(req.get("title") or ""), req.get("lang", "en"))


# ---------------------------------------------------------------------------------------------- the HTML deck

_CSS = """
:root { --bg: #ffffff; --ink: #1f2a36; --muted: #5a6979; --line: #d5dce4; --accent: #945d0b; --band: #f3f6f9; }
* { box-sizing: border-box; }
html, body { margin: 0; height: 100%; background: #0e141b; font: 16px/1.4 system-ui, -apple-system, "Segoe UI", Arial, sans-serif; }
.deck { position: fixed; inset: 0; display: flex; align-items: center; justify-content: center; }
.slide { display: none; width: min(100vw, calc(100vh * 16 / 9)); aspect-ratio: 16 / 9; background: var(--bg); color: var(--ink);
  padding: 4.2% 5.5% 5%; position: relative; overflow: hidden; flex-direction: column; font-size: min(2.1vw, 3.7vh); }
.slide.on { display: flex; }
.slide h1 { font-size: 2.1em; margin: 0 0 .5em; line-height: 1.15; color: var(--ink); }
.slide h2 { font-size: 1.45em; margin: 0 0 .55em; padding-bottom: .25em; border-bottom: 3px solid var(--accent); line-height: 1.2; }
.slide.title { justify-content: center; background: linear-gradient(160deg, var(--band), var(--bg) 60%); }
.slide.title ul { font-size: 1.15em; list-style: none; padding: 0; color: var(--muted); }
.slide ul { margin: 0; padding-inline-start: 1.2em; }
.slide li { margin: .3em 0; }
.slide .math { margin: .5em 0; text-align: center; } .slide .math svg { max-width: 100%; height: auto; max-height: 4em; }
.slide figure { flex: 1; margin: 0; display: flex; align-items: center; justify-content: center; min-height: 0; }
.slide figure { flex-direction: column; }
.slide figure img { max-width: 100%; max-height: calc(100% - 1.6em); object-fit: contain; }
.slide figcaption { font-size: .6em; color: var(--muted); margin-top: .3em; }
.slide .multi { flex: 1; min-height: 0; display: grid; gap: .4em .8em; grid-auto-rows: minmax(0, 1fr); }
.slide .multi figure { min-height: 0; min-width: 0; }
.slide .multi figcaption { font-size: .5em; max-width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.slide .gist { margin: 0 0 .5em; font-size: 1.05em; }
.slide table { border-collapse: collapse; font-size: .62em; margin-top: .6em; }
.slide th, .slide td { border: 1px solid var(--line); padding: .25em .6em; text-align: start; }
.slide th { background: var(--band); }
.slide .no { position: absolute; bottom: 2.2%; inset-inline-end: 3%; font-size: .55em; color: var(--muted); }
.slide .notes { display: none; position: absolute; inset: auto 0 0 0; max-height: 45%; overflow: auto; background: #fffbe6; border-top: 2px solid var(--accent);
  padding: .6em 1em; font-size: .6em; white-space: pre-wrap; }
body.shownotes .slide .notes { display: block; }
.keys { position: fixed; bottom: 6px; inset-inline-start: 10px; color: #8e9cad; font-size: 12px; }
@media print {
  @page { size: 13.333in 7.5in; margin: 0; }
  html, body { background: #fff; height: auto; }
  .deck { position: static; display: block; }
  .slide { display: flex !important; width: 13.333in; height: 7.5in; aspect-ratio: auto; font-size: 22px; page-break-after: always; break-after: page; }
  .keys, .slide .notes { display: none !important; }
}
"""

_JS = """
(function () {
  var s = Array.prototype.slice.call(document.querySelectorAll('.slide')), i = 0;
  function show(k) { i = Math.max(0, Math.min(s.length - 1, k)); s.forEach(function (x, j) { x.classList.toggle('on', j === i); });
    history.replaceState(null, '', '#' + (i + 1)); }
  // each slide fits its frame: its text smaller (to 60 %), then the table's last rows out, said in a last row
  function alone(x, f) {           // measure a slide shown by itself (two shown share the frame, each squeezed)
    var was = s.filter(function (y) { return y.classList.contains('on'); });
    was.forEach(function (y) { y.classList.remove('on'); }); x.classList.add('on');
    var r = f(); x.classList.remove('on'); was.forEach(function (y) { y.classList.add('on'); }); return r;
  }
  function fit(x) { alone(x, function () { fit1(x); }); }
  function fit1(x) {
    x.style.fontSize = ''; var z = 1;
    var over = function () { return x.scrollHeight > x.clientHeight + 1 || x.scrollWidth > x.clientWidth + 1; };
    while (over() && z > 0.6) { z -= 0.05; x.style.fontSize = 'calc(min(2.1vw, 3.7vh) * ' + z.toFixed(2) + ')'; }
    var t = x.querySelector('table');
    if (t) {
      var old = t.querySelector('tr.cut'); if (old) old.remove();
      var data = Array.prototype.slice.call(t.rows, 1), rest = +t.getAttribute('data-rest') || 0, cut = 0, row = null;
      data.forEach(function (r) { r.style.display = ''; });
      if (rest) { row = t.insertRow(-1); row.className = 'cut'; row.insertCell(0).colSpan = t.rows[0].cells.length; }
      var say = function () { if (row) row.cells[0].textContent = (t.getAttribute('data-more') || '… {n}').replace('{n}', cut + rest); };
      say();
      while (over() && cut < data.length - 1) {
        cut++; data[data.length - cut].style.display = 'none';
        if (!row) { row = t.insertRow(-1); row.className = 'cut'; row.insertCell(0).colSpan = t.rows[0].cells.length; }
        say();
      }
    }
  }
  function fitAll() { s.forEach(fit); }
  fitAll(); var rz; addEventListener('resize', function () { clearTimeout(rz); rz = setTimeout(fitAll, 150); });
  addEventListener('load', fitAll);
  var h = parseInt((location.hash || '#1').slice(1), 10); show(isFinite(h) ? h - 1 : 0);
  var rtl = document.documentElement.dir === 'rtl';
  document.addEventListener('keydown', function (e) {
    var k = e.key;
    if (k === 'ArrowRight') show(i + (rtl ? -1 : 1));
    else if (k === 'ArrowLeft') show(i + (rtl ? 1 : -1));
    else if (k === ' ' || k === 'PageDown' || k === 'ArrowDown') show(i + 1);
    else if (k === 'PageUp' || k === 'ArrowUp' || k === 'Backspace') show(i - 1);
    else if (k === 'Home') show(0); else if (k === 'End') show(s.length - 1);
    else if (k === 'f' || k === 'F') { if (document.fullscreenElement) document.exitFullscreen(); else document.documentElement.requestFullscreen().catch(function () {}); }
    else if (k === 'n' || k === 'N') document.body.classList.toggle('shownotes');
    else if (k === 'p' || k === 'P') window.print();
    else return;
    e.preventDefault();
  });
  document.addEventListener('click', function (e) { if (e.target.closest('a, .notes')) return; var x = e.clientX / innerWidth; show(i + ((x < 0.5) !== rtl ? -1 : 1)); });
  window.__deck = { count: s.length, get index() { return i; }, go: show,      // for tests
    overflow: function () { return s.map(function (x, j) { return alone(x, function () {
      return x.scrollHeight > x.clientHeight + 1 || x.scrollWidth > x.clientWidth + 1; }) ? j + 1 : 0; }).filter(Boolean); },
    scale: function () { return s.map(function (x) { return x.style.fontSize ? +(/\\* ([\\d.]+)/.exec(x.style.fontSize) || [0, 1])[1] : 1; }); } };
})();
"""


def _esc(s: str) -> str:
    return html.escape(s or "", quote=True)


def deck_html(d: Dict, lang: str = "en") -> str:
    S = DECK_STRINGS.get(lang, DECK_STRINGS["en"])
    n = len(d["slides"])
    out = []

    def D(text: str) -> str:            # each line its direction as the PowerPoint has it: a Hebrew sentence that holds a
        # signal name or opens with one ("3D error - שגיאת מיקום מול 6dof") is right to left; dir="auto" made it left to right
        return 'dir="rtl"' if para_rtl(text or "", lang) else 'dir="auto"' if lang != "he" else 'dir="ltr"'

    for k, sl in enumerate(d["slides"]):
        body = []
        tag = "h1" if sl["kind"] == "title" else "h2"
        body.append(f'<{tag} {D(sl["title"])}>{_esc(sl["title"])}</{tag}>')
        pts = sl.get("points") or []
        if sl["kind"] == "plot" and len(pts) == 1:
            body.append(f'<p class="gist" {D(pts[0])}>{_esc(pts[0])}</p>')
        elif pts:
            body.append("<ul>" + "".join(f'<li {D(p)}>{_esc(p)}</li>' for p in pts) + "</ul>")
        for tex in sl.get("math") or []:
            svg = math_svg(tex, 22)
            body.append(f'<div class="math">{svg if svg else _esc("$" + tex + "$")}</div>')
        tb = sl.get("table")
        if tb:
            rest = max(0, tb.get("total", len(tb["rows"])) - len(tb["rows"]))
            rows = [r for r in tb["rows"] if not (rest and str(r[0]).startswith("…"))]
            tb = {**tb, "rows": rows}
            body.append(f'<table data-rest="{rest}" data-more="{_esc(S["more"])}"><tr>' + "".join(f'<th {D(h)}>{_esc(h)}</th>' for h in tb["head"]) + "</tr>"
                        + "".join("<tr>" + "".join(f'<td {D(c)}>{_esc(c)}</td>' for c in r) + "</tr>" for r in tb["rows"]) + "</table>")
        if sl.get("plot"):
            png = base64.b64encode(_plot_png(sl["plot"])).decode()
            cap = f'<figcaption {D(sl["caption"])}>{_esc(sl["caption"])}</figcaption>' if sl.get("caption") else ""
            body.append(f'<figure><img alt="{_esc(sl["plot"].get("title") or "")}" src="data:image/png;base64,{png}">{cap}</figure>')
        if sl.get("plots"):                 # small multiples: the section's other plots at a glance
            ps = sl["plots"]
            figs = "".join(f'<figure><img alt="{_esc(p.get("title") or "")}" src="data:image/png;base64,{base64.b64encode(_plot_png(p, SMALL)).decode()}">'
                           f'<figcaption {D(p.get("title") or "")} title="{_esc(p.get("title") or "")}">{_esc(p.get("title") or "")}</figcaption></figure>' for p in ps)
            body.append(f'<div class="multi" style="grid-template-columns: repeat({_multi_cols(len(ps))}, minmax(0, 1fr))">{figs}</div>')
        if sl.get("notes"):
            body.append(f'<div class="notes" {D(sl["notes"])}><b>{_esc(S["notes"])}:</b> {_esc(sl["notes"])}</div>')
        body.append(f'<span class="no" dir="ltr">{k + 1} / {n}</span>')
        out.append(f'<section class="slide {sl["kind"]}" aria-label="{_esc(S["slide"])} {k + 1}">' + "".join(body) + "</section>")
    he = lang == "he"
    return (f'<!doctype html><html lang="{"he" if he else "en"}" dir="{"rtl" if he else "ltr"}"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width, initial-scale=1"><title>{_esc(d["title"])}</title>'
            f'<!-- Signal Viewer: the report as a {d["mode"]} deck ({n} slides), one offline page --><style>{_CSS}</style></head>'
            f'<body><div class="deck">{"".join(out)}</div><div class="keys">{_esc(S["keys"])}</div><script>{_JS}</script></body></html>')


def build_deck_html(store, req: Dict, progress=None) -> str:
    page = deck_html(_deck(store, req, progress), req.get("lang", "en"))
    return R.page_ltr(page) if req.get("lang") == "he" else page


# ---------------------------------------------------------------------------------------------- PowerPoint

def deck_pptx(d: Dict, path: str, lang: str = "en") -> None:
    try:
        import pptx  # noqa: F401
    except ImportError:
        raise R.ReportNeedsExtra(R.missing("PowerPoint decks", "reports")) from None
    from pptx import Presentation
    from pptx.dml.color import RGBColor
    from pptx.enum.text import PP_ALIGN
    from pptx.util import Emu, Inches, Pt
    prs = Presentation()
    W, H = int(Inches(13.333)), int(Inches(7.5))          # 16:9, in EMU
    prs.slide_width, prs.slide_height = Emu(W), Emu(H)
    ACC, INK = RGBColor(0x94, 0x5D, 0x0B), RGBColor(0x1F, 0x2A, 0x36)

    def rtl(par, text: str):
        if para_rtl(text, lang):                 # each paragraph its own direction, as the page does
            par.alignment = PP_ALIGN.RIGHT
            par._p.get_or_add_pPr().set("rtl", "1")

    GREY = RGBColor(0x5A, 0x69, 0x79)
    IN = int(Inches(1))

    def tall(lines: List[str], size: float, width: int, gap: float = 0.45) -> int:
        """The height (EMU) `lines` take at `size` pt in a box `width` wide: each wraps at about 0.52 x size a character
        (Calibri and the fonts that stand in for it are narrower; a little room to spare)."""
        per = max(1, int(width / IN * 72 / (0.52 * size)))
        n = sum(max(1, -(-len(x) // per)) for x in lines)
        return int((n * size * 1.2 + len(lines) * size * gap) / 72 * IN) + int(Inches(0.15))

    def box(sl, x, y, w, h, lines: List[str], size: float, bold=False, bullets=False, color=INK):
        tf = sl.shapes.add_textbox(x, y, w, h).text_frame
        tf.word_wrap = True
        for k, line in enumerate(lines):
            par = tf.paragraphs[0] if k == 0 else tf.add_paragraph()
            par.text = ("• " if bullets else "") + line
            par.font.size, par.font.bold, par.font.color.rgb = Pt(size), bold, color
            par.space_after = Pt(size * 0.45)
            rtl(par, line)
        return tf

    def fitted(lines: List[str], sizes, width: int, room: int):
        """The largest size at which `lines` fit `room`; at the smallest, the lines that fit (the rest are in the notes)."""
        for z in sizes:
            if tall(lines, z, width) <= room:
                return lines, z
        z = sizes[-1]
        while len(lines) > 1 and tall(lines, z, width) > room:
            lines = lines[:-1]
        return lines, z

    def picture(sl, png: bytes, x, y, w, h):
        from PIL import Image
        im = Image.open(io.BytesIO(png))
        k = min(w / im.width, h / im.height)
        pw, ph = int(im.width * k), int(im.height * k)
        sl.shapes.add_picture(io.BytesIO(png), x + (w - pw) // 2, y + (h - ph) // 2, Emu(pw), Emu(ph))

    def grid(sl, tb: Dict, x, y, w, room: int, S: Dict) -> int:
        """A table that fits `room`: columns as wide as their text asks, rows measured with their wrapping, the rows
        that do not fit said in a last row. Its height (EMU), 0 when not even its header and a row fit."""
        head, rows = tb["head"], list(tb["rows"])
        cols = max(1, len(head))
        size = 12 if cols <= 4 else 11
        want = [max([len(head[c]) if c < len(head) else 0] + [len(r[c]) if c < len(r) else 0 for r in rows] + [4]) for c in range(cols)]
        want = [min(v, 34) for v in want]
        widths = [int(w * v / sum(want)) for v in want]
        pad = int(Inches(0.1))

        def rh(cells: List[str]) -> int:
            return max(tall([cells[c] if c < len(cells) else ""], size, max(widths[c] - pad, IN // 4), gap=0) for c in range(cols))
        heights = [rh(head)]
        shown: List[List[str]] = []
        total = tb.get("total", len(rows))
        for r in rows:
            if sum(heights) + rh(r) > room:
                break
            shown.append(r)
            heights.append(rh(r))
        if not shown:
            return 0
        if len(shown) < total and not str(shown[-1][0]).startswith("…"):
            more = [S["more"].format(n=total - len(shown) + (1 if sum(heights) + rh(["…"]) > room else 0))] + [""] * (cols - 1)
            if sum(heights) + rh(more) > room:
                shown.pop()
                heights.pop()
                more[0] = S["more"].format(n=total - len(shown))
            shown.append(more)
            heights.append(rh(more))
        shape = sl.shapes.add_table(len(shown) + 1, cols, x, y, w, sum(heights))
        t = shape.table
        if lang == "he":          # the columns from the right, as the page shows them (in the cells: viewers ignore a table's rtl)
            flip = lambda r: (list(r) + [""] * (cols - len(r)))[::-1]   # noqa: E731
            head, shown, widths = flip(head), [flip(r) for r in shown], widths[::-1]
        for c in range(cols):
            t.columns[c].width = Emu(widths[c])
        for r, row in enumerate([head] + shown):
            t.rows[r].height = Emu(heights[r])
            for c in range(cols):
                cell = t.cell(r, c)
                cell.text = row[c] if c < len(row) else ""
                cell.margin_top = cell.margin_bottom = Emu(int(Inches(0.03)))
                for par in cell.text_frame.paragraphs:
                    par.font.size = Pt(size)
                    rtl(par, par.text)
                    if lang == "he":             # numbers too: a column reads from one edge
                        par.alignment = PP_ALIGN.RIGHT
        return sum(heights)

    S = DECK_STRINGS.get(lang, DECK_STRINGS["en"])
    blank = prs.slide_layouts[6]
    m = int(Inches(0.6))
    bottom = H - int(Inches(0.4))
    for sl_d in d["slides"]:
        sl = prs.slides.add_slide(blank)
        if sl_d["kind"] == "title":
            ttl, tz = fitted([sl_d["title"]], (40, 34, 28), W - 2 * m, int(Inches(1.9)))
            box(sl, m, Inches(1.2), W - 2 * m, Inches(1.9), ttl, tz, bold=True)
            pts, z = fitted(sl_d.get("points") or [], (22, 20, 18, 16, 14), W - 2 * m, bottom - int(Inches(3.2)))
            box(sl, m, Inches(3.2), W - 2 * m, bottom - int(Inches(3.2)), pts, z, color=GREY)
        else:
            ttl, tz = fitted([sl_d["title"]], (28, 24, 20), W - 2 * m, int(Inches(0.95)))
            box(sl, m, Inches(0.3), W - 2 * m, Inches(0.95), ttl, tz, bold=True, color=ACC)
            y = int(Inches(1.3))
            pts = sl_d.get("points") or []
            tb = sl_d.get("table")
            maths = [png for png in (math_png(tex, 24) for tex in sl_d.get("math") or []) if png]
            cap = int(Inches(0.4)) if sl_d.get("plot") and sl_d.get("caption") else 0
            # what must stay: a plot at least half the slide, a table its header and three rows, the formulas
            keep = (int(Inches(3.4)) + cap if sl_d.get("plot") else 0) + (int(Inches(1.4)) if tb else 0) + len(maths) * int(Inches(0.9))
            if pts:
                one = sl_d.get("plot") and len(pts) == 1
                pts, z = fitted(pts, (18, 16, 14) if sl_d.get("plot") else (20, 18, 16, 14), W - 2 * m, max(int(Inches(0.6)), bottom - y - keep))
                hh = tall(pts, z, W - 2 * m)
                box(sl, m, y, W - 2 * m, hh, pts, z, bullets=not one)
                y += hh + int(Inches(0.05))
            for png in maths:
                picture(sl, png, m, y, W - 2 * m, int(Inches(0.8)))
                y += int(Inches(0.9))
            if tb:
                y += grid(sl, tb, m, y, W - 2 * m, bottom - y - (int(Inches(3.4)) + cap if sl_d.get("plot") else 0), S) + int(Inches(0.1))
            if sl_d.get("plot"):
                picture(sl, _plot_png(sl_d["plot"]), m, y, W - 2 * m, bottom - y - cap)
                if cap:
                    box(sl, m, H - int(Inches(0.8)), W - 2 * m, Inches(0.4), [_clip(sl_d["caption"], 160)], 12, color=GREY)
            if sl_d.get("plots"):          # small multiples in a grid, each with its title under it
                ps = sl_d["plots"]
                cols = _multi_cols(len(ps))
                rows = -(-len(ps) // cols)
                gap, capH = int(Inches(0.15)), int(Inches(0.3))
                cw, ch = (W - 2 * m - (cols - 1) * gap) // cols, (bottom - y - (rows - 1) * gap) // rows
                for k, p in enumerate(ps):
                    c, r = k % cols, k // cols
                    if lang == "he":           # the first plot on the right, as the page reads
                        c = cols - 1 - c
                    x0, y0 = m + c * (cw + gap), y + r * (ch + gap)
                    picture(sl, _plot_png(p, SMALL), x0, y0, cw, ch - capH)
                    box(sl, x0, y0 + ch - capH, cw, capH, [_clip(p.get("title") or "", 70)], 10, color=GREY)
        if sl_d.get("notes"):
            sl.notes_slide.notes_text_frame.text = sl_d["notes"]
    prs.save(path)


def build_deck_pptx(store, req: Dict, path: str, progress=None) -> None:
    deck_pptx(_deck(store, req, progress), path, req.get("lang", "en"))

