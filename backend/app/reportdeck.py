"""
RP 8 (owner, 2026-12-10: "can examples of exporting to a presentation be supported, to give as a lecture ... a clear
short presentation with the main points"): the written report as a deck, made from the same Markdown and parts as the
page, PDF and Word (`reportdoc.resolve`) - nothing written twice.

Two readings (`req["deck"]`):
- **short** - the answer (the title and the text before the first `##`), then one slide per `##` section: its first
  sentence and its key plot (the first one it holds); the section's full text as the speaker notes.
- **lecture** - every `##` and `###` section: its paragraphs as points (each one's first sentence), its lists, its
  formulas and a small table on a slide; each plot on a slide of its own; the full paragraphs as speaker notes.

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
from typing import Dict, List, Optional

from app import report as R
from app.reportdoc import MARK, _SENTENCE, _block_item, math_png, math_svg, para_rtl, parse_inline, plain, resolve

MAX_POINTS = 7            # a slide holds this many points; the rest go to the notes
MAX_ROWS = 8              # a table on a slide: this many rows, then "… N more"
DECK_STRINGS = {
    "en": {"lead": "In short", "short": "short", "lecture": "lecture", "notes": "Notes", "more": "… {n} more", "keys": "← → move · F full screen · N notes · P print",
           "slide": "Slide"},
    "he": {"lead": "בקצרה", "short": "קצרה", "lecture": "הרצאה", "notes": "הערות", "more": "… ועוד {n}", "keys": "← → מעבר · F מסך מלא · N הערות · P הדפסה",
           "slide": "שקופית"},
}


def _first(text: str) -> str:
    m = _SENTENCE.match(text.strip())
    one = (m.group(1) if m else text).strip()
    return one[:240] + ("…" if len(one) > 240 else "")


_GO = re.compile(r"\s*·\s*\[[^\]]*\]\(#[^)]*\)")      # a link to a section of the page (the summary's "details"): no page here


def _line(text: str, items: List[dict]) -> str:
    """A line of the deck: its plain text, without links into the page; ◐ (missing from many fonts) as ⚠."""
    return plain(parse_inline(_GO.sub("", text)), items, math=False).strip().replace("◐", "⚠")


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


def _table(tb: Dict, S: Dict) -> Dict:
    rows = tb["rows"][:MAX_ROWS]
    if len(tb["rows"]) > MAX_ROWS:
        rows = rows + [[S["more"].format(n=len(tb["rows"]) - MAX_ROWS)] + [""] * (len(tb["head"]) - 1)]
    return {"head": tb["head"][:6], "rows": [r[:6] for r in rows]}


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
        slides += [{"kind": "plot", "title": title, "caption": p.get("title") or "", "plot": p, "notes": p.get("caption") or ""} for p in c["plots"]]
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
                slides.append({"kind": "text" if not c["plots"] else "plot", "title": sub_name, "points": [gist] if gist else [],
                               "plot": c["plots"][0] if c["plots"] else None,
                               "caption": (c["plots"][0].get("title") or "") if c["plots"] else "", "notes": "\n\n".join(c["paras"] + c["points"])})
            continue
        own, subs = _split(part, 3)
        for sub_name, sub in [(name, own)] + [(f"{name} · {plain(parse_inline(n), items, math=False)}", b) for n, b in subs]:
            c = _content(sub, items)
            pts = [_first(p) for p in c["paras"]] + c["points"]
            if pts or c["math"] or c["tables"]:
                slides.append({"kind": "text", "title": sub_name, "points": pts[:MAX_POINTS], "math": c["math"][:3],
                               "table": _table(c["tables"][0], S) if c["tables"] else None,
                               "notes": "\n\n".join(c["paras"] + pts[MAX_POINTS:])})
            for p in c["plots"]:
                slides.append({"kind": "plot", "title": sub_name, "caption": p.get("title") or "", "plot": p, "notes": p.get("caption") or ""})
    return {"title": title, "mode": "lecture" if mode == "lecture" else "short", "slides": slides}


def _plot_png(p: Dict, size=(11, 5.2)) -> bytes:
    if p.get("geo_png"):
        return base64.b64decode(p["geo_png"])
    return R.figure_bytes(R.render_figure(p, "light", size=(8, 6) if p.get("mode") in ("xyz", "contour") else size, dpi=150), "png")


def _deck(store, req: Dict, progress=None) -> Dict:
    blocks, items = resolve(store, {**req, "preview": False}, progress, for_html=False)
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
  window.__deck = { count: s.length, get index() { return i; }, go: show };      // for tests
})();
"""


def _esc(s: str) -> str:
    return html.escape(s or "", quote=True)


def deck_html(d: Dict, lang: str = "en") -> str:
    S = DECK_STRINGS.get(lang, DECK_STRINGS["en"])
    n = len(d["slides"])
    out = []
    for k, sl in enumerate(d["slides"]):
        body = []
        tag = "h1" if sl["kind"] == "title" else "h2"
        body.append(f'<{tag} dir="auto">{_esc(sl["title"])}</{tag}>')
        pts = sl.get("points") or []
        if sl["kind"] == "plot" and len(pts) == 1:
            body.append(f'<p class="gist" dir="auto">{_esc(pts[0])}</p>')
        elif pts:
            body.append("<ul>" + "".join(f'<li dir="auto">{_esc(p)}</li>' for p in pts) + "</ul>")
        for tex in sl.get("math") or []:
            svg = math_svg(tex, 22)
            body.append(f'<div class="math">{svg if svg else _esc("$" + tex + "$")}</div>')
        tb = sl.get("table")
        if tb:
            body.append("<table><tr>" + "".join(f'<th dir="auto">{_esc(h)}</th>' for h in tb["head"]) + "</tr>"
                        + "".join("<tr>" + "".join(f'<td dir="auto">{_esc(c)}</td>' for c in r) + "</tr>" for r in tb["rows"]) + "</table>")
        if sl.get("plot"):
            png = base64.b64encode(_plot_png(sl["plot"])).decode()
            cap = f'<figcaption dir="auto">{_esc(sl["caption"])}</figcaption>' if sl.get("caption") else ""
            body.append(f'<figure><img alt="{_esc(sl["plot"].get("title") or "")}" src="data:image/png;base64,{png}">{cap}</figure>')
        if sl.get("notes"):
            body.append(f'<div class="notes" dir="auto"><b>{_esc(S["notes"])}:</b> {_esc(sl["notes"])}</div>')
        body.append(f'<span class="no">{k + 1} / {n}</span>')
        out.append(f'<section class="slide {sl["kind"]}" aria-label="{_esc(S["slide"])} {k + 1}">' + "".join(body) + "</section>")
    he = lang == "he"
    return (f'<!doctype html><html lang="{"he" if he else "en"}" dir="{"rtl" if he else "ltr"}"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width, initial-scale=1"><title>{_esc(d["title"])}</title>'
            f'<!-- Signal Viewer: the report as a {d["mode"]} deck ({n} slides), one offline page --><style>{_CSS}</style></head>'
            f'<body><div class="deck">{"".join(out)}</div><div class="keys">{_esc(S["keys"])}</div><script>{_JS}</script></body></html>')


def build_deck_html(store, req: Dict, progress=None) -> str:
    return deck_html(_deck(store, req, progress), req.get("lang", "en"))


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

    def box(sl, x, y, w, h, lines: List[str], size: int, bold=False, bullets=False, color=INK):
        tf = sl.shapes.add_textbox(x, y, w, h).text_frame
        tf.word_wrap = True
        for k, line in enumerate(lines):
            par = tf.paragraphs[0] if k == 0 else tf.add_paragraph()
            par.text = ("• " if bullets else "") + line
            par.font.size, par.font.bold, par.font.color.rgb = Pt(size), bold, color
            par.space_after = Pt(size * 0.45)
            rtl(par, line)
        return tf

    def picture(sl, png: bytes, x, y, w, h):
        from PIL import Image
        im = Image.open(io.BytesIO(png))
        k = min(w / im.width, h / im.height)
        pw, ph = int(im.width * k), int(im.height * k)
        sl.shapes.add_picture(io.BytesIO(png), x + (w - pw) // 2, y + (h - ph) // 2, Emu(pw), Emu(ph))

    blank = prs.slide_layouts[6]
    m = Inches(0.6)
    for sl_d in d["slides"]:
        sl = prs.slides.add_slide(blank)
        if sl_d["kind"] == "title":
            box(sl, m, Inches(1.4), W - 2 * m, Inches(1.4), [sl_d["title"]], 40, bold=True)
            box(sl, m, Inches(3.0), W - 2 * m, Inches(4.0), sl_d.get("points") or [], 22, color=RGBColor(0x5A, 0x69, 0x79))
        else:
            box(sl, m, Inches(0.35), W - 2 * m, Inches(0.9), [sl_d["title"]], 28, bold=True, color=ACC)
            y = int(Inches(1.35))
            pts = sl_d.get("points") or []
            if pts:
                lines = sum(1 + len(x) // 105 for x in pts)          # about 105 characters a line at 18-20 pt
                hh = Inches(min(1.6 if sl_d.get("plot") else 5.2, 0.36 * lines + 0.2 * len(pts)))
                box(sl, m, y, W - 2 * m, hh, pts, 18 if sl_d.get("plot") else 20, bullets=not sl_d.get("plot") or len(pts) > 1)
                y += hh + Inches(0.1)
            for tex in sl_d.get("math") or []:
                png = math_png(tex, 24)
                if png:
                    picture(sl, png, m, y, W - 2 * m, Inches(0.8))
                    y += Inches(0.9)
            tb = sl_d.get("table")
            if tb and y < H - Inches(1.2):
                rows, cols = len(tb["rows"]) + 1, max(1, len(tb["head"]))
                th = min(H - y - Inches(0.4), Inches(0.36) * rows)
                t = sl.shapes.add_table(rows, cols, m, y, W - 2 * m, th).table
                for c, v in enumerate(tb["head"]):
                    t.cell(0, c).text = v
                for r, row in enumerate(tb["rows"], 1):
                    for c in range(cols):
                        t.cell(r, c).text = row[c] if c < len(row) else ""
                for r in range(rows):
                    for c in range(cols):
                        for par in t.cell(r, c).text_frame.paragraphs:
                            par.font.size = Pt(12)
                            rtl(par, par.text)
            if sl_d.get("plot"):
                cap = Inches(0.4) if sl_d.get("caption") else 0
                picture(sl, _plot_png(sl_d["plot"]), m, y, W - 2 * m, H - y - Inches(0.35) - cap)
                if cap:
                    box(sl, m, H - Inches(0.75), W - 2 * m, Inches(0.4), [sl_d["caption"]], 12, color=RGBColor(0x5A, 0x69, 0x79))
        if sl_d.get("notes"):
            sl.notes_slide.notes_text_frame.text = sl_d["notes"]
    prs.save(path)


def build_deck_pptx(store, req: Dict, path: str, progress=None) -> None:
    deck_pptx(_deck(store, req, progress), path, req.get("lang", "en"))

