"""TR12 (owner, 2026-12-06: "I want it interactive"): a report figure live in the HTML page.

A figure function draws with matplotlib as always; for PDF and Word it is a PNG. When the report is a page, the same
function is run again with `render(make)`: the figure is written as SVG (the text as text, so Hebrew is laid out by
the browser) and every drawn artist gets an id and its points' words - the value under the mouse, a legend entry that
turns its set off and on, the wheel and a drag to zoom and move, a double click back. The page needs no library.

`register(png, make)` keeps, by the picture's bytes, how to make it live; `live_html(src)` is asked by the report page
(app/reportdoc.py) for each picture - a picture with no live twin stays a picture. Every point drawn in the PNG is in the
SVG (the same figure); nothing is sampled.
"""
import base64
import hashlib
import html
import io
import json
import re
import threading
from collections import OrderedDict
from typing import Any, Callable, Dict, List, Optional

_state = threading.local()
_LIVE: "OrderedDict[str, Callable[[], Optional[str]]]" = OrderedDict()
LIVE_SIZE = 48              # pictures remembered (a report has a dozen; the answers they hold are memoized anyway)
_lock = threading.Lock()


def capturing() -> bool:
    """True while `render` runs a figure function: its text stays logical (no visual bidi), its end is `capture`."""
    return bool(getattr(_state, "on", False))


def _key(b64: str) -> str:
    return hashlib.sha1(b64.encode("ascii")).hexdigest()


def register(png: bytes, make: Callable[[], Any]) -> None:
    """The picture `png` can be made live by running `make` (a figure function that ends in `capture` when capturing)."""
    k = _key(base64.b64encode(png).decode("ascii"))
    with _lock:
        _LIVE[k] = lambda: render(make)
        _LIVE.move_to_end(k)
        while len(_LIVE) > LIVE_SIZE:
            _LIVE.popitem(last=False)


def register_html(png: bytes, make: Callable[[], Optional[str]]) -> None:
    """TR16: the picture `png` has a live twin that is not a figure - `make` returns its HTML (the decision page's
    block in the report's page; PDF and Word keep the picture)."""
    k = _key(base64.b64encode(png).decode("ascii"))
    with _lock:
        _LIVE[k] = make
        _LIVE.move_to_end(k)
        while len(_LIVE) > LIVE_SIZE:
            _LIVE.popitem(last=False)


def live_html(src: str) -> Optional[str]:
    """The live twin of a picture's data URL, or None (not ours, or it could not be made: the picture stays)."""
    if not src.startswith("data:image/png;base64,"):
        return None
    with _lock:
        fn = _LIVE.get(_key(src[len("data:image/png;base64,"):]))
    if fn is None:
        return None
    try:
        return fn()
    except Exception:                       # the picture is still there: a live copy is a bonus, never a failure
        import logging
        logging.getLogger(__name__).debug("live figure failed", exc_info=True)
        return None


def render(make: Callable[[], Any]) -> Optional[str]:
    _state.on, _state.out = True, None
    try:
        make()
        return _state.out
    finally:
        _state.on, _state.out = False, None


def words(artist: Any, tips: Optional[List[str]] = None, tip: Optional[str] = None, set_: Optional[str] = None,
          cells: Optional[List[List[str]]] = None) -> None:
    """A figure's own words for an artist's points (tips, in its points' order), for a shape (tip), its set's name, or a
    heat map's cells (rows of words) - what the mouse shows over it in the live page."""
    for k, v in (("_sv_tips", tips), ("_sv_tip", tip), ("_sv_set", set_), ("_sv_cells", cells)):
        if v is not None:
            setattr(artist, k, v)


def _fmt(v: Any) -> str:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return str(v)
    if f != f:
        return "–"
    if f == int(f) and abs(f) < 1e12:
        return str(int(f))
    return f"{f:.4g}"


def _colour(a: Any) -> Optional[str]:
    from matplotlib.colors import to_hex
    try:
        if hasattr(a, "get_color") and not hasattr(a, "get_offsets"):
            return to_hex(a.get_color())
        fc = a.get_facecolor()
        if len(fc):
            return to_hex(fc[0])
        ec = a.get_edgecolor()
        return to_hex(ec[0]) if len(ec) else None
    except Exception:
        return None


def _xname(ax, x: float) -> str:
    """The x tick's own word under a point (the values are categories along x), else the number; charts one over the
    other share the bottom one's words."""
    ticks = list(ax.get_xticks())
    labels = [t.get_text() for t in ax.get_xticklabels()]
    if not any(labels):
        for other in ax.figure.axes:
            if other is not ax and ax.get_shared_x_axes().joined(ax, other) and any(t.get_text() for t in other.get_xticklabels()):
                ticks, labels = list(other.get_xticks()), [t.get_text() for t in other.get_xticklabels()]
                break
    if ticks and any(labels):
        i = min(range(len(ticks)), key=lambda j: abs(ticks[j] - x))
        step = min((abs(b - a) for a, b in zip(ticks, ticks[1:]) if b != a), default=1.0)
        if abs(ticks[i] - x) <= step / 2 + 1e-9 and i < len(labels) and labels[i]:
            return labels[i]
    return _fmt(x)


_HEB = re.compile("[\u0590-\u05FF]")
_RTL_TEXT = re.compile(r'<text ([^>]*)>([^<]*)</text>')


def _rtl(m: "re.Match[str]") -> str:
    """A text with Hebrew in it reads right to left (its words in order), anchored where matplotlib put it: its start
    is then its right end, so start and end swap. Every other text stays left to right (numbers, '2 / 6 / 20')."""
    attrs, body = m.group(1), m.group(2)
    if not _HEB.search(body):
        return m.group(0)
    found = re.search(r"text-anchor:\s*(start|middle|end)", attrs)
    was = found.group(1) if found else "start"
    attrs = re.sub(r";?\s*text-anchor:\s*(start|middle|end)", "", attrs)
    put = "direction: rtl; text-anchor: %s; " % {"start": "end", "end": "start"}.get(was, was)
    attrs = attrs.replace('style="', 'style="' + put, 1) if 'style="' in attrs else attrs + f' style="{put}"'
    return f"<text {attrs}>{body}</text>"


def capture(fig) -> bytes:
    """Called by a figure's own `_png` while capturing: the figure as a live SVG block (kept for `render`)."""
    import numpy as np
    from matplotlib.collections import LineCollection, PathCollection
    from matplotlib.image import AxesImage
    from matplotlib.lines import Line2D
    uid = "svl" + hashlib.sha1(str(id(fig)).encode() + str(getattr(_state, "n", 0)).encode()).hexdigest()[:8]
    _state.n = getattr(_state, "n", 0) + 1
    items: List[Dict[str, Any]] = []         # one per artist: its id, its set, its points' words (or one word)
    series: Dict[str, str] = {}              # a labelled artist's colour -> its label (the unlabelled same-colour points join it)
    for ax in fig.axes:
        for a in [*ax.lines, *ax.collections]:
            lab = a.get_label() or ""
            if not lab.startswith("_"):
                c = _colour(a)
                if c and c not in series:
                    series[c] = lab
    n = 0
    for ax in fig.axes:
        ylab = ax.get_ylabel()
        for a in [*ax.lines, *ax.collections, *ax.images, *[p for p in ax.patches if getattr(p, "_sv_tip", None)]]:
            gid = f"{uid}-{n}"
            n += 1
            own = getattr(a, "_sv_tips", None)
            lab = a.get_label() or ""
            name = getattr(a, "_sv_set", None) or (lab if not lab.startswith("_") else series.get(_colour(a) or "", ""))
            it: Dict[str, Any] = {"id": gid, "set": name}
            if isinstance(a, AxesImage):
                cells = getattr(a, "_sv_cells", None)
                if not cells:
                    continue
                it["cells"] = cells
            elif own is not None:
                it["tips"] = [str(t) for t in own]
            elif getattr(a, "_sv_tip", None):
                it["tip"] = str(a._sv_tip)
            elif isinstance(a, Line2D):
                xs, ys = np.asarray(a.get_xdata(), float), np.asarray(a.get_ydata(), float)
                if not len(xs):
                    continue
                if a.get_marker() not in (None, "", "None", " "):
                    it["tips"] = [f"{_xname(ax, float(x))}: {_fmt(y)}" for x, y in zip(xs, ys)]
                else:
                    it["tip"] = ""
            elif isinstance(a, PathCollection):
                off = np.asarray(a.get_offsets(), float)
                if not len(off):
                    continue
                it["tips"] = [f"{_xname(ax, float(x))}: {_fmt(y)}" for x, y in off]
            elif isinstance(a, LineCollection):
                it["tip"] = ""
            else:
                continue
            if ylab and "tips" in it and own is None:         # a figure's own words say what they are
                it["y"] = ylab
            a.set_gid(gid)
            items.append(it)
        leg = ax.get_legend()
        if leg is not None:
            for k, t in enumerate(leg.get_texts()):
                gid = f"{uid}-lg{n}-{k}"
                t.set_gid(gid)
                items.append({"id": gid, "legend": t.get_text()})
            for k, h in enumerate(getattr(leg, "legend_handles", None) or getattr(leg, "legendHandles", [])):
                if h is not None and k < len(leg.get_texts()):
                    gid = f"{uid}-lh{n}-{k}"
                    h.set_gid(gid)
                    items.append({"id": gid, "legend": leg.get_texts()[k].get_text()})
    import matplotlib
    buf = io.StringIO()
    with matplotlib.rc_context({"svg.fonttype": "none", "svg.hashsalt": uid}):
        fig.savefig(buf, format="svg", facecolor="white")
    from app.report import _pyplot
    _pyplot().close(fig)
    svg = buf.getvalue()
    svg = svg[svg.find("<svg"):]
    svg = re.sub(r"<metadata>.*?</metadata>", "", svg, flags=re.S)
    svg = re.sub(r'<svg ([^>]*?)width="[^"]*" height="[^"]*"', r'<svg \1', svg, count=1)
    svg = svg.replace("<svg ", '<svg class="svl-svg" preserveAspectRatio="xMidYMid meet" ', 1)
    svg = _RTL_TEXT.sub(_rtl, svg)
    vb = re.search(r'viewBox="[-\d.]+ [-\d.]+ ([\d.]+) ', svg)
    if vb:                                   # R48-H1: never smaller than 1 px per point - a phone scrolls the chart sideways
        svg = svg.replace('class="svl-svg"', f'class="svl-svg" style="min-width:{float(vb.group(1)):.0f}px"', 1)
    data = json.dumps(items, ensure_ascii=False).replace("</", "<\\/")
    _state.out = (f'<div class="svl" dir="ltr" id="{uid}">{svg}<div class="svl-tip" hidden></div><div class="svl-bar"></div>'
                  f'<script type="application/json" class="svl-data">{data}</script></div>{_SCRIPT}')
    return b"live"


# the page's own code: once per page (each block carries it; the first one runs, the rest see it is there)
_SCRIPT = """<style>.svl{position:relative;margin:6px 0 14px;background:#fff;border-radius:8px;overflow-x:auto;overflow-y:hidden;cursor:grab;touch-action:pan-x pan-y}
.svl svg{display:block;width:100%;height:auto;direction:ltr}.svl svg text{pointer-events:none}.svl .svl-off{opacity:.08}.svl [data-svl-leg]{cursor:pointer}
.svl use.svl-hit{stroke:#111;stroke-width:1.5px}.svl path.svl-hit{stroke-width:3px!important;stroke-opacity:1!important}.svl-tip{position:absolute;pointer-events:none;background:#1d2430;color:#fff;
font:12px/1.35 system-ui,sans-serif;padding:4px 7px;border-radius:5px;max-width:340px;white-space:pre-line;z-index:3;unicode-bidi:plaintext}
.svl-bar{position:absolute;inset-inline-start:8px;bottom:3px;font:11px system-ui,sans-serif;color:#667;display:none}.svl:hover .svl-bar{display:block}
@media print{.svl-tip,.svl-bar{display:none}}</style>
<script>(function(){if(window.__svl)return;window.__svl=1;
var HE=/^he/.test(document.documentElement.lang||'');
var HINT=HE?'Ctrl+גלגלת: זום · גרירה: הזזה · לחיצה כפולה: חזרה · לחיצה על מקרא: הסתרה':'Ctrl+wheel: zoom · drag: move · double-click: back · click a legend entry: hide it';
function hits(ps){return Array.prototype.map.call(ps,function(p){if(getComputedStyle(p).fill!=='none')return p;var q=p.cloneNode();
 q.removeAttribute('id');q.setAttribute('style','fill:none;stroke:transparent;stroke-width:7px;pointer-events:stroke');q.setAttribute('class','svl-h');p.parentNode.insertBefore(q,p.nextSibling);
 q.__line=p;return q})}
function setup(box){if(box.dataset.on)return;box.dataset.on=1;var svg=box.querySelector('svg'),tip=box.querySelector('.svl-tip');box.querySelector('.svl-bar').textContent=HINT;
var items=JSON.parse(box.querySelector('.svl-data').textContent),by={},sets={},maps=[];
items.forEach(function(it){var el=svg.getElementById?svg.getElementById(it.id):svg.querySelector('#'+CSS.escape(it.id));if(!el)return;it.el=el;
 if(it.legend!==undefined){el.setAttribute('data-svl-leg',it.legend);return}
 if(it.set){(sets[it.set]=sets[it.set]||[]).push(el)}
 if(it.tips){var us=el.querySelectorAll('use');if(!us.length)us=hits(el.querySelectorAll('path'));us.forEach(function(u,i){if(i<it.tips.length){u.__svl=[it,i]}})}
 else if(it.tip){el.querySelectorAll('path').forEach(function(p){p.__svl=[it,-1]})}
 else if(it.cells){var im=el.querySelector('image')||el;im.__svl=[it,-2];maps.push([im,it])}});
var vb0=svg.viewBox.baseVal,vb=[vb0.x,vb0.y,vb0.width,vb0.height],home=vb.slice();
function view(){svg.setAttribute('viewBox',vb.join(' '))}
function pt(e){var r=svg.getBoundingClientRect();return[vb[0]+(e.clientX-r.left)/r.width*vb[2],vb[1]+(e.clientY-r.top)/r.height*vb[3]]}
var last=null;function show(e){var t=e.target,h=null;while(t&&t!==svg&&!(h=t.__svl))t=t.parentNode;
 if(!h)maps.forEach(function(m){var r=m[0].getBoundingClientRect();if(e.clientX>=r.left&&e.clientX<r.right&&e.clientY>=r.top&&e.clientY<r.bottom){t=m[0];h=m[0].__svl}});
 if(last&&last!==(t&&t.__line||t)){last.classList.remove('svl-hit');last=null}
 if(!h){tip.hidden=true;return}var it=h[0],s='';
 if(h[1]===-2){var r=t.getBoundingClientRect(),c=it.cells,j=Math.floor((e.clientX-r.left)/r.width*c[0].length),i=Math.floor((e.clientY-r.top)/r.height*c.length);if(!c[i]||c[i][j]===undefined){tip.hidden=true;return}s=c[i][j]}
 else{s=(it.set?it.set+'\\n':'')+(h[1]>=0?(it.y?it.y+' · ':'')+it.tips[h[1]]:(it.tip||''));var v=t.__line||t;if(v.classList){v.classList.add('svl-hit');last=v}}
 if(!s.trim()){tip.hidden=true;return}tip.textContent=s.trim();tip.hidden=false;var b=box.getBoundingClientRect(),x=e.clientX-b.left+12,y=e.clientY-b.top+12;
 if(x+tip.offsetWidth>b.width)x=Math.max(0,e.clientX-b.left-tip.offsetWidth-12);tip.style.left=x+'px';tip.style.top=y+'px'}
box.addEventListener('pointermove',function(e){if(drag){var p=pt(e);vb[0]-=p[0]-drag[0];vb[1]-=p[1]-drag[1];view();return}show(e)});
box.addEventListener('pointerleave',function(){tip.hidden=true});
var drag=null;box.addEventListener('pointerdown',function(e){if(e.button!==0||e.target.closest('[data-svl-leg]'))return;drag=pt(e);box.setPointerCapture(e.pointerId);box.style.cursor='grabbing'});
box.addEventListener('pointerup',function(){drag=null;box.style.cursor=''});
box.addEventListener('wheel',function(e){if(!e.ctrlKey&&vb[2]>=home[2])return;e.preventDefault();var p=pt(e),k=e.deltaY<0?0.8:1.25;
 var w=Math.min(home[2],vb[2]*k),h=Math.min(home[3],vb[3]*k);vb=[p[0]-(p[0]-vb[0])*w/vb[2],p[1]-(p[1]-vb[1])*h/vb[3],w,h];view()},{passive:false});
box.addEventListener('dblclick',function(){vb=home.slice();view()});
svg.querySelectorAll('[data-svl-leg]').forEach(function(g){g.addEventListener('click',function(e){e.stopPropagation();var n=g.getAttribute('data-svl-leg'),els=sets[n]||[];if(!els.length)return;
 var off=!els[0].classList.contains('svl-off');els.forEach(function(x){x.classList.toggle('svl-off',off)});
 svg.querySelectorAll('[data-svl-leg]').forEach(function(l){if(l.getAttribute('data-svl-leg')===n)l.classList.toggle('svl-off',off)})})})}
function all(){document.querySelectorAll('.svl').forEach(setup)}
function go(){all();new MutationObserver(all).observe(document.body,{childList:true,subtree:true})}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',go);else go()})();</script>"""
