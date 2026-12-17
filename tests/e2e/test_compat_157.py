"""BC1 (1.58.0 release check): files saved by Signal Viewer 1.57.0 itself (data/compat157, made by its make_fixtures.py
with the 1.57.0 app) open exactly as they were - no error and no notice, the same signals in the same plots at the same
grid places, every colour and style as saved (on opening nothing is recoloured: the 1.58 colour rule only acts on lines
added or removed later), the formulas give the same values, and saving again then reopening changes nothing. Also the
user templates and the autosave of 1.57.0."""
import json
import os
import shutil

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import S, env, frames, goto_folder, menu_item, pg, save_as, settled  # noqa: E402,F401

FIX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "compat157")
SESSIONS = ["one_recording", "two_recordings", "three_recordings", "layouts", "plot_kinds", "derived", "notes_report",
            "builtin_templates"]
# what a line / plot / tab must keep (the fields 1.57.0 saved)
LINE_KEYS = ("color", "width", "scale", "offset", "label", "state", "axis", "limits", "dash", "lineStyle", "tOffset")
PLOT_KEYS = ("mode", "title", "caption", "ylim", "xlim", "legend", "fftWindow", "fftLog", "histBins", "histNorm")
TAB_KEYS = ("name", "rows", "cols", "rowSizes", "colSizes", "linkX")

LOG_TOASTS = """(() => { const s = window.__sv.state(); window.__toasts = [];
  if (!s.__logged) { const t = s.toast; window.__sv.setState({ __logged: true, toast: (x) => { window.__toasts.push({ kind: x.kind, text: x.text }); return t(x); } }); } })()"""


def _norm(ws, names):
    """The workspace with run ids as file names (a file's id may differ where the folder was copied)."""
    def sig(s):
        if not isinstance(s, str) or "/" not in s:
            return s
        rid, rest = s.split("/", 1)
        return names.get(rid, rid) + "/" + rest
    tabs = []
    for t in ws["tabs"]:
        plots = []
        for p in t["plots"]:
            lines = [dict({k: s.get(k) for k in LINE_KEYS if s.get(k) is not None}, sig=sig(s["sig"])) for s in p["signals"]]
            for ln in lines:
                if "color" in ln:
                    ln["color"] = ln["color"].upper()
            objs = [{k: sig(o.get(k)) for k in ("name", "kind", "color", "lat", "lon", "alt", "yaw", "pitch", "roll")} for o in p.get("objects") or []]
            plots.append(dict({k: p.get(k) for k in PLOT_KEYS if p.get(k) not in (None, "time")}, signals=lines,
                              x=sig(p.get("xSignal")), objects=objs))
        tabs.append(dict({k: t.get(k) for k in TAB_KEYS if t.get(k) is not None}, plots=plots,
                         lanes=[sig(x) for x in t.get("sharedStates") or []]))
    return {"tabs": tabs, "notes": ws.get("notes") or [], "conditions": ws.get("conditions") or [],
            "report": {k: (ws.get("report") or {}).get(k) for k in ("title", "intro", "summary", "doc", "scope")}}


def _same(got, want):
    """Compared as indented text: a difference is shown as the lines that differ."""
    assert json.dumps(got, indent=1, sort_keys=True).splitlines() == json.dumps(want, indent=1, sort_keys=True).splitlines()


def _names(runs):
    return {r["id"]: r["name"] for r in runs if r.get("name") and r.get("format") not in ("derived", "group")}


def _copy(pg):
    dst = os.path.join(pg.env["out"], "compat157")
    if not os.path.isdir(dst):
        shutil.copytree(FIX, dst)
    return dst


def _open(pg, folder, name):
    pg.evaluate(LOG_TOASTS)
    pg.keyboard.press("Control+Shift+O")
    goto_folder(pg, folder)
    pg.locator(".dialog .dialog-body .fs-row", has_text=name + ".svsession").click()
    pg.click(".dialog-foot .btn.primary")
    # unsaved work on screen: asked first (the question comes after the file is chosen)
    pg.wait_for_function("window.__toasts.some((t) => /opened|converted/i.test(t.text || '')) || !!document.querySelector('.dialog-foot .btn.primary')", timeout=30000)
    anyway = pg.locator(".dialog .btn", has_text="Open anyway")
    if anyway.count():
        anyway.click()
    pg.wait_for_function("window.__toasts.some((t) => /opened|converted/i.test(t.text || ''))", timeout=30000)
    settled(pg, 30000)


def _ws(pg):
    return _norm(S(pg, "s.ws"), _names(S(pg, "s.runs")))


def _grid_places(pg):
    """Each tab: the plots in their order, where they are drawn (row, column of the grid), from the page itself."""
    out = []
    for i in range(S(pg, "s.ws.tabs.length")):
        pg.evaluate(f"window.__sv.setState({{ ws: {{ ...window.__sv.state().ws, activeTab: window.__sv.state().ws.tabs[{i}].id }} }})")
        ids = S(pg, f"s.ws.tabs[{i}].plots.map((p) => p.id)")
        pg.wait_for_function("(ids) => ids.every((id) => document.querySelector(`.grid [data-plot='${id}']`))", arg=ids, timeout=15000)
        rects = pg.evaluate("(ids) => ids.map((id) => { const r = document.querySelector(`.grid [data-plot='${id}']`).getBoundingClientRect(); return [Math.round(r.top), Math.round(r.left)]; })", ids)
        rows = sorted({r[0] for r in rects})
        cols = sorted({r[1] for r in rects})
        out.append([(rows.index(r[0]), cols.index(r[1])) for r in rects])
    return out


def _expected_places(saved_ws):
    return [[(k // t["cols"], k % t["cols"]) for k in range(len(t["plots"]))] for t in saved_ws["tabs"]]


@pytest.mark.parametrize("name", SESSIONS)
def test_a_1_57_session_opens_as_it_was_saved(pg, name):
    folder = _copy(pg)
    with open(os.path.join(folder, name + ".svsession"), encoding="utf-8") as f:
        saved = json.load(f)
    want = _norm(saved["ws"], {r["id"]: r["name"] for r in saved["runs"]})
    _open(pg, folder, name)
    toasts = pg.evaluate("window.__toasts")
    assert [t for t in toasts if not (t["kind"] == "info" and "opened" in (t["text"] or "").lower())] == [], toasts
    _same(_ws(pg), want)
    assert _grid_places(pg) == _expected_places(saved["ws"])
    if name == "derived":
        with open(os.path.join(FIX, "expect.json"), encoding="utf-8") as f:
            exp = json.load(f)["derived"]
        stats = pg.evaluate("""async (names) => { const s = window.__sv.state();
            const ids = names.map((n) => { const [file, sig] = n.includes('/') ? n.split('/') : [null, n];
              const r = s.runs.find((x) => (file ? x.name === file : x.format === 'derived'));
              return r.signals.find((x) => x.name === sig).id; });
            const r = await (await fetch('/api/stats', { method: 'POST', headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ signals: ids }) })).json();
            return names.map((n, i) => r.stats[ids[i]] || null); }""", list(exp))
        for n, got in zip(exp, stats):
            assert got, n
            for k, v in exp[n].items():
                assert got[k] == pytest.approx(v, rel=1e-6, abs=1e-9), (n, k)
    # saved again by this version and opened again: the same work
    first = _ws(pg)
    pg.keyboard.press("Control+s")
    save_as(pg, name + "_again", folder)
    pg.wait_for_function(f"window.__toasts.some((t) => (t.text || '').includes('{name}_again'))", timeout=15000)
    pg.evaluate("window.__sv.setState({ ws: { tabs: [{ id: 'x', name: '', rows: 1, cols: 1, plots: [{ id: 'px', title: '', signals: [] }], active: 0, linkX: true }], activeTab: 'x' } })")
    _open(pg, folder, name + "_again")
    _same(_ws(pg), first)


def test_the_1_57_autosave_is_offered_and_opens(pg):
    folder = _copy(pg)
    with open(os.path.join(FIX, "autosave.json"), encoding="utf-8") as f:
        st = json.load(f)
    want = _norm(st["ws"], {r["id"]: r["name"] for r in st["runs"]})
    for r in st["runs"]:                       # the autosave keeps absolute paths: the fixture's copy here
        r["path"] = os.path.join(folder, "data", r["path"].replace("\\", "/").split("/")[-1])
    auto = os.path.join(pg.env["home"], ".signalviewer", "autosave.json")
    with open(auto, "w", encoding="utf-8") as f:
        json.dump(st, f)
    pg.reload()
    pg.wait_for_selector(".last-work-open")
    pg.evaluate(LOG_TOASTS)
    pg.click(".last-work-open")
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots.some((p) => p.signals.length)", timeout=30000)
    settled(pg, 30000)
    assert [t for t in pg.evaluate("window.__toasts") if t["kind"] == "error"] == []
    _same(_ws(pg), want)
    assert S(pg, "s.cursor.t1") == st["view"]["cursor"]["t1"] and S(pg, "s.cursor.dual") is True


def test_the_1_57_user_templates_load_and_give_the_same_plots(pg):
    tdir = os.path.join(pg.env["home"], ".signalviewer", "templates")
    os.makedirs(tdir, exist_ok=True)
    for f in os.listdir(os.path.join(FIX, "templates")):
        shutil.copy(os.path.join(FIX, "templates", f), os.path.join(tdir, "compat_" + f))
    got = pg.evaluate("async () => (await (await fetch('/api/templates')).json()).templates")
    mine = {t["name"]: t for t in got}
    for f in os.listdir(os.path.join(FIX, "templates")):
        with open(os.path.join(FIX, "templates", f), encoding="utf-8") as fh:
            old = json.load(fh)
        new = mine[old["name"]]
        strip = lambda t: [[[(s.get("name"), s.get("color"), s.get("axis"), s.get("state"), s.get("lineStyle")) for s in p["signals"]]  # noqa: E731
                            for p in tb["plots"]] for tb in t["tabs"]]
        assert strip(new) == strip(old) and [(tb["rows"], tb["cols"]) for tb in new["tabs"]] == [(tb["rows"], tb["cols"]) for tb in old["tabs"]]
    # applied from the library on the recording it was made from: the same plots, the colour by hand and the styles kept
    _open(pg, _copy(pg), "one_recording")
    n = S(pg, "s.ws.tabs.length")
    pg.click(".stage-bar .more-tabs"); menu_item(pg, "Open a template")
    pg.locator(".tpl-item", has_text="Compat one_recording").click()
    pg.locator(".tpl-actions .btn.primary").click()
    pg.wait_for_function(f"window.__sv.state().ws.tabs.length === {n + 1}", timeout=15000)
    settled(pg)
    with open(os.path.join(FIX, "templates", "one_recording.json"), encoding="utf-8") as fh:
        tpl = json.load(fh)
    got = S(pg, "s.ws.tabs.at(-1).plots.map((p) => p.signals.map((x) => [x.sig.split('/')[1], x.axis ?? null, x.state ?? null, x.lineStyle ?? null, x.label ?? null]))")
    assert got == [[[x["name"], x.get("axis"), x.get("state"), x.get("lineStyle"), x.get("label")] for x in p["signals"]] for p in tpl["tabs"][0]["plots"] if p["signals"]]   # (an empty plot is left out, as 1.57.0 did)
    assert S(pg, "s.ws.tabs.at(-1).plots[0].signals[0].color.toUpperCase()") == "#123456"


def _add_to(pg, plot, name, nth):
    """A line added as a user does: the plot clicked (made active), then the signal's row in the data panel."""
    pg.evaluate(LOG_TOASTS)
    pg.evaluate(f"(() => {{ const ws = structuredClone(window.__sv.state().ws); ws.activeTab = ws.tabs[0].id; ws.tabs[0].active = {plot}; window.__sv.setState({{ ws }}); }})()")
    frames(pg, 2)
    while pg.locator(".run-head.closed").count():                  # every recording's list open: row nth is recording nth
        pg.locator(".run-head.closed").first.click()
        frames(pg, 2)
    pg.locator(".sig", has_text=name).nth(nth).click()
    pg.wait_for_function(f"window.__sv.state().ws.tabs[0].plots[{plot}].signals.some((x) => x.sig.endsWith('/{name}'))")
    settled(pg)
    frames(pg, 3)


def _colours(pg, plot):
    return S(pg, f"s.ws.tabs[0].plots[{plot}].signals.map((x) => x.color.toUpperCase())")


@pytest.mark.parametrize("name", ["one_recording", "two_recordings", "three_recordings"])
def test_editing_a_1_57_plot_keeps_the_colours_it_had(pg, name):
    """What the 1.58 colour rule changes in an old file, and only when a plot is edited: one recording - nothing (a
    colour by hand is not its name's colour, the name's other lines keep theirs); a plot of two recordings coloured by
    file - only the line styles, without the notice; a plot of recordings in palette colours - by recording, said."""
    folder = _copy(pg)
    _open(pg, folder, name)
    said = lambda: [t for t in pg.evaluate("window.__toasts") if "Coloured by recording" in (t["text"] or "")]  # noqa: E731
    if name == "one_recording":
        _add_to(pg, 2, "Yaw", 0)
        assert _colours(pg, 2)[:3] == ["#D55E00", "#56B4E9", "#E69F00"] and _colours(pg, 0) == ["#123456", "#009E73"]
    elif name == "two_recordings":
        _add_to(pg, 0, "Roll", 1)
        assert _colours(pg, 0) == ["#3D8BFD", "#E5677A", "#E5677A"]
        assert S(pg, "s.ws.tabs[0].plots[0].signals.map((x) => x.autoStyle)") == ["solid", "solid", "dot"]
        assert not said()
    else:
        _add_to(pg, 0, "Roll", 2)
        assert _colours(pg, 0) == ["#3D8BFD", "#E5677A", "#2FBF9F", "#2FBF9F"]
        assert said()
    # saved by this version after the edit (1.57.0 opens it too - checked by hand for the 1.58.0 release, BC1)
    pg.keyboard.press("Control+s")
    save_as(pg, "edited_" + name, folder)
    pg.wait_for_function(f"window.__toasts.some((t) => (t.text || '').includes('edited_{name}'))", timeout=15000)
