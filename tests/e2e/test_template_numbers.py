"""NC2-A (2026-12-25): an engine-rig engineer converted units and lined two loggers up, made signals by formula from them,
saved a template and opened it again: the made signals came back computed from rad/s and pounds under the names kW and kg/h -
and nothing said so. The same numbers come back from a template and from a session, or the app says why not."""
import json
import os
import urllib.request

import numpy as np
import pytest

pytest.importorskip("playwright.sync_api")
from test_features import S, env, open_files, pg, save_as_template, settled  # noqa: E402,F401

FILES = ("ctrl.csv", "daq.csv", "fuel.csv")


def rig(d, shift=2.4, unit="rad/s"):
    w = lambda n, head, cols: np.savetxt(os.path.join(d, n), np.column_stack(cols), delimiter=",", header=head, comments="", fmt="%.6f")  # noqa: E731
    t = np.arange(0, 60, 0.02)
    rpm = lambda t: 1500 + 700 * np.clip((t - 20) / 5, 0, 1)                                                                          # noqa: E731
    w("ctrl.csv", "time,Engine speed [rpm]", [t, rpm(t)])
    td = np.arange(0, 55, 0.01)
    w("daq.csv", f"time,Shaft [{unit}],Torque [Nm]", [td, rpm(td + shift) * np.pi / 30, 20 + 20 * np.clip((td + shift - 20) / 5, 0, 1)])
    tf = np.arange(0, 58, 0.5)
    w("fuel.csv", "time,Fuel [lb/h]", [tf, 5 + 5 * np.clip((tf + 0.5 - 20) / 5, 0, 1)])


JS = """async (ids) => { const post = (u, b, m = 'POST') => fetch(u, { method: m, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(b) }).then(r => r.json());
  await post('/api/runs/' + ids.d, { timeOffset: 2.4 }, 'PATCH'); await post('/api/runs/' + ids.f, { timeOffset: 0.5 }, 'PATCH');
  await post('/api/transforms', { signals: [ids.d + '/Shaft [rad/s]'], transform: { scale: 30 / Math.PI, unit: 'rpm' } });
  await post('/api/transforms', { signals: [ids.f + '/Fuel [lb/h]'], transform: { scale: 0.45359237, unit: 'kg/h' } });
  const E = (name, expr, src, unit) => post('/api/derived', { op: 'expr', sources: src, params: { expr }, name, unit });
  let r = await E('Power', 'v0 * v1 / 9549.3', [ids.d + '/Torque [Nm]', ids.d + '/Shaft [rad/s]'], 'kW');
  if (!r.id) throw new Error(JSON.stringify(r));
  const P = r.id, G = (await E('Speed error', 'v0 - v1', [ids.c + '/Engine speed [rpm]', ids.d + '/Shaft [rad/s]'], 'rpm')).id;
  r = await E('SFC', '1000 * v0 / v1', [ids.f + '/Fuel [lb/h]', P], 'g/kWh'); const Q = r.id;
  r = await post('/api/transforms', { signals: [Q], transform: { scale: 0.001, unit: 'kg/kWh' } });
  window.__sv.setState({ runs: r.runs });
  const line = (sig) => ({ sig, color: '#aa3377', width: 1.5, scale: 1, offset: 0 });
  window.__sv.state().commit((ws) => { const p = ws.tabs[0].plots[0], mk = (id, sigs) => ({ ...structuredClone(p), id, title: '', signals: sigs.map(line) });
    ws.tabs[0].name = 'Rig'; ws.tabs[0].rows = 2; ws.tabs[0].cols = 2;
    ws.tabs[0].plots = [mk('p1', [P]), mk('p2', [Q]), mk('p3', [ids.d + '/Shaft [rad/s]']), mk('p4', [])];
    ws.tabs.push({ ...structuredClone(ws.tabs[0]), id: 't2', name: 'Speeds', rows: 1, cols: 1, plots: [mk('p5', [G, ids.c + '/Engine speed [rpm]'])] });
    return ws; }); }"""


def numbers(pg):
    """What the plots' made signals and conversions read at 40 s, by name, with the unit shown."""
    runs = S(pg, "s.runs")
    ids = {s["name"]: (s["id"], (s.get("transform") or {}).get("unit") or s.get("unit")) for r in runs for s in r["signals"]}
    want = [n for n in ("Power [kW]", "SFC [g∕kWh]", "Speed error [rpm]", "Shaft [rad/s]") if n in ids]
    r = json.loads(urllib.request.urlopen(urllib.request.Request(pg.env["url"] + "/api/cursor", json.dumps({"signals": [ids[n][0] for n in want], "t": 40}).encode(),
                                                                 {"Content-Type": "application/json"})).read())["values"]
    return {n.split(" [")[0]: (round(r[ids[n][0]], 3), ids[n][1]) for n in want}


def make(pg):
    rig(pg.env["data"])
    open_files(pg, *FILES)
    ids = {k: S(pg, f"s.runs.find(r => r.name === '{n}').id") for k, n in zip("cdf", FILES)}
    pg.evaluate(JS, ids)
    got = numbers(pg)
    assert got["Power"][0] == pytest.approx(9.215, abs=0.01) and got["SFC"][0] == pytest.approx(0.492, abs=0.002) and abs(got["Speed error"][0]) < 0.5, got
    return got


def save_all(pg, name):
    save_as_template(pg)
    pg.locator(".tpl-editor input").first.fill(name)
    said = pg.locator(".tpl-says").inner_text()
    assert "1 of 2 tabs" in said and "Not saved: Speeds" in said, said                        # before saving, not after
    pg.locator(".tpl-add-rest").click()
    said = pg.locator(".tpl-says").inner_text()
    assert "all 2 tabs" in said, said
    assert "3 made signals" in said and "2 changed signals" in said and "2 time shifts" in said, said
    pg.locator(".tpl-editor .btn.primary").click()
    pg.wait_for_selector(f".tpl-details h3:has-text('{name}')")
    pg.keyboard.press("Escape")


def start_again(pg):
    """A new start with nothing open. (Not while the page still brings its last work back: it made the old made signals again
    behind the deletes, over files that were gone, and their names were taken.)"""
    wipe = """async () => { for (let k = 0; k < 40; k++) { const l = await fetch('/api/runs').then(r => r.json()); if (!l.length) return true;
      for (const s of l.find(r => r.format === 'derived')?.signals ?? []) await fetch('/api/derived/' + encodeURIComponent(s.name), { method: 'DELETE' });
      for (const r of l) if (r.format !== 'derived') await fetch('/api/runs/' + r.id, { method: 'DELETE' }); await new Promise(r => setTimeout(r, 150)); } return false; }"""
    pg.goto("about:blank")
    pg.goto(pg.env["url"] + "/api/diagnostics")                       # (the same address, without the app)
    assert pg.evaluate(wipe)
    pg.goto(pg.env["url"])
    pg.wait_for_selector(".app")
    pg.wait_for_function("window.__sv && !window.__sv.state().restoring && window.__sv.state().runs.length === 0")


def apply(pg, name, tabs=2):
    pg.evaluate("window.__sv.setState({ templatesOpen: true })")
    pg.locator(".tpl-item", has_text=name).click()
    pg.locator(".tpl-actions .btn.primary").click()
    pg.wait_for_function(f"window.__sv.state().ws.tabs.length === {tabs}", timeout=30000)


def test_a_template_brings_back_the_same_numbers(pg):
    was = make(pg)
    save_all(pg, "Rig view")
    start_again(pg)
    open_files(pg, *FILES)
    apply(pg, "Rig view")
    assert numbers(pg) == was
    said = " ".join(pg.locator(".toast").all_inner_texts())
    assert "left out" not in said.lower(), said                          # an empty cell of the grid is nothing left out
    assert "Shaft" in said and "rpm" in said and "daq.csv +2.4" in said, said
    assert len(S(pg, "s.ws.tabs[0].plots")) == 4                          # ... and stays where it was


def test_on_other_files_it_says_what_it_cannot_know(pg):
    """The next run: its own start difference is not the last one's, and a signal already in rpm is not multiplied again."""
    make(pg)
    save_all(pg, "Rig view 2")
    start_again(pg)
    rig(pg.env["data"], shift=1.0)                                       # the next run, lined up by nobody yet
    np.savetxt(os.path.join(pg.env["data"], "fuel.csv"), np.column_stack([np.arange(0, 70, 0.5), np.full(140, 4.0)]), delimiter=",", header="time,Fuel [kg/h]", comments="", fmt="%.4f")
    rows = open(os.path.join(pg.env["data"], "daq.csv")).read().splitlines()
    open(os.path.join(pg.env["data"], "daq.csv"), "w").write("\n".join(rows[:-300]) + "\n")
    open_files(pg, *FILES)
    apply(pg, "Rig view 2")
    assert S(pg, "s.runs.filter(r => r.timeOffset).length") == 0
    note = pg.locator(".toast", has_text="lined up")
    note.wait_for()
    assert "daq.csv" in note.inner_text() and "Speed error" in note.inner_text(), note.inner_text()


def test_a_template_of_before_says_what_it_does_not_know(pg):
    make(pg)
    save_all(pg, "Old rig")
    pg.evaluate("""async () => { const l = await fetch('/api/templates').then(r => r.json()); const t = l.templates.find(x => x.name === 'Old rig');
      delete t.inputs; t.slots.forEach(s => { delete s.shift; delete s.span; }); t.made.forEach(m => delete m.transform);
      await fetch('/api/templates', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ template: t, replace: true }) }); }""")
    start_again(pg)
    open_files(pg, *FILES)
    apply(pg, "Old rig")
    note = pg.locator(".toast", has_text="older version")
    note.wait_for()
    assert "Power" in note.inner_text() and "units" in note.inner_text(), note.inner_text()
    assert numbers(pg)["Power"][0] == pytest.approx(0.965, abs=0.01)     # as 1.62 made it


def test_a_session_brings_back_the_same_numbers(pg):
    was = make(pg)
    from test_features import save_as
    pg.keyboard.press("Control+s")
    save_as(pg, "rig.svsession")
    pg.locator(".toast", has_text="Session saved").wait_for()
    start_again(pg)
    from test_cases import _open_session
    _open_session(pg, "rig.svsession")
    pg.wait_for_function("window.__sv.state().runs.length === 4", timeout=30000)
    settled(pg)
    assert numbers(pg) == was
