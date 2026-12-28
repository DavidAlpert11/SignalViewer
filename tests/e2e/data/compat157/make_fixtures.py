"""BC1 (1.58.0 release check): make the files of this folder with Signal Viewer 1.57.0 itself - sessions, user templates,
an autosave and the values its formulas gave - for test_compat_157.py (they must open in every later version as
1.57.0 saved them). Run once; the files are kept in git. To make them again:

    git worktree add ../sv157 v1.57.0
    # the test hook only: expose the app's own functions to the script (nothing that is saved changes)
    #   frontend/src/main.tsx: `__sv = { ..., actions, files: <import * from "./files">, tpl: <"./templates">, api }`
    cd ../sv157/frontend && npm ci && npm run build && cd -
    SV_CHROMIUM=/opt/pw-browsers/chromium python tests/e2e/data/compat157/make_fixtures.py ../sv157

The data files (data/*.csv) are made here (deterministic); the sessions refer to them by a path relative to the
session (B2), so the folder opens wherever it is. `expect.json`: the derived signals' statistics as 1.57.0 computed them,
and what its backend's session restore and template resolve gave (`--backend`, run by itself at the end).
"""
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


def make_data(folder):
    os.makedirs(folder, exist_ok=True)
    t = np.round(np.arange(0, 60, 0.1), 3)
    for k, name in enumerate(("rec_a", "rec_b", "rec_c")):
        g = 1 + 0.03 * k
        speed = g * (20 + 10 * np.tanh(t - 10 - k) - 8 * np.tanh(t - 40))
        cols = {
            "Time": t, "Speed": speed, "RPM": 95 * speed + 30 * np.sin(2 * np.pi * 3 * t), "Gear": np.floor(t / 12),
            "Alt": 100 + 40 * np.sin(t / 9 + k), "Lat": 32.0 + t * 1e-4 + k * 1e-3, "Lon": 34.8 + 1.2e-4 * t,
            "Roll": 10 * np.sin(t / 3), "Pitch": 5 * np.cos(t / 4), "Yaw": (t * 6) % 360,
        }
        np.savetxt(os.path.join(folder, name + ".csv"), np.column_stack(list(cols.values())), delimiter=",",
                   header=",".join(cols), comments="", fmt="%.6g")


def _port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


# The page side: the 1.57 app's own actions (store.ts `actions`), files.ts and templates.ts through the test hook.
HELPERS = r"""
window.H = {
  st: () => window.__sv.state(),
  A: () => window.__sv.actions,
  tab: () => { const s = window.__sv.state(); return s.ws.tabs.find((t) => t.id === s.ws.activeTab); },
  pid: (i) => H.tab().plots[i].id,
  run: (name) => window.__sv.state().runs.find((r) => r.name === name + ".csv").id,
  sig: (rec, name) => H.run(rec) + "/" + name,
  idle: () => new Promise((res) => { const f = () => (window.__sv.state().busy === 0 ? res(true) : setTimeout(f, 100)); setTimeout(f, 300); }),
  open: async (paths) => { await window.__sv.files.openPaths(paths, undefined, { autoView: false }); await H.idle();
    window.__sv.actions.clearAllPlots && window.__sv.actions.clearAllPlots(); },
  fresh: (r, c) => { const A = window.__sv.actions; A.setLayout(r, c);
    window.__sv.state().commit((ws) => { const t = ws.tabs.find((x) => x.id === ws.activeTab); t.plots.forEach((p) => { p.signals = []; }); return ws; }); },
  add: (i, sig) => window.__sv.actions.addSignal(sig, H.pid(i)),
  addLinked: (i, sig) => window.__sv.actions.addSignalLinked(sig, H.pid(i)),
  line: (i, sig, patch) => window.__sv.actions.updateSignal(H.pid(i), sig, patch),
  plot: (i, patch) => window.__sv.actions.updatePlot(H.pid(i), patch),
  mode: (i, m) => window.__sv.actions.setPlotMode(H.pid(i), m),
  newTab: (name, r, c) => { const A = window.__sv.actions; A.addTab(); const t = window.__sv.state().ws.tabs.at(-1);
    A.switchTab(t.id); A.renameTab(t.id, name); H.fresh(r, c); },
  derived: async (op, sources, params, name, unit) => { const r = await window.__sv.api.createDerived(op, sources, params, name, unit);
    window.__sv.state().set({ runs: r.runs }); return r.id; },
  save: async (path) => { await H.idle(); await new Promise((r) => setTimeout(r, 400));
    return window.__sv.api.saveSession(path, window.__sv.files.currentState()); },
};
"""


def scenarios():
    """(name, async JS body run after the files opened, files). Each builds the work one way a user does."""
    return [
        ("one_recording", ["rec_a"], r"""
          H.fresh(2, 2);
          H.add(0, H.sig('rec_a', 'Speed')); H.add(0, H.sig('rec_a', 'RPM'));
          H.line(0, H.sig('rec_a', 'RPM'), { axis: 'right' });
          H.line(0, H.sig('rec_a', 'Speed'), { color: '#123456', width: 2.5 });                // chosen by hand
          H.add(1, H.sig('rec_a', 'Alt')); H.line(1, H.sig('rec_a', 'Alt'), { lineStyle: 'dot', width: 3, label: 'Height' });
          H.add(1, H.sig('rec_a', 'Roll')); H.line(1, H.sig('rec_a', 'Roll'), { dash: true, scale: 2, offset: 1 });
          H.add(2, H.sig('rec_a', 'Speed')); H.add(2, H.sig('rec_a', 'Gear')); H.line(2, H.sig('rec_a', 'Gear'), { state: true });
          H.add(2, H.sig('rec_a', 'Pitch')); H.line(2, H.sig('rec_a', 'Pitch'), { limits: { lo: -3, hi: 3 } });
          H.A().addTabLane(H.sig('rec_a', 'Gear'));
          H.plot(0, { title: 'Engine', ylim: [0, 4000] }); H.plot(2, { caption: 'States', legend: 'side' });
          H.newTab('Second', 1, 2); H.add(0, H.sig('rec_a', 'Yaw')); H.add(1, H.sig('rec_a', 'Speed'));
        """),
        ("two_recordings", ["rec_a", "rec_b"], r"""
          H.fresh(2, 1);
          H.add(0, H.sig('rec_a', 'Speed')); H.add(0, H.sig('rec_b', 'Speed'));
          H.add(1, H.sig('rec_a', 'RPM')); H.add(1, H.sig('rec_b', 'RPM')); H.add(1, H.sig('rec_a', 'Alt'));
          H.line(1, H.sig('rec_b', 'RPM'), { color: '#AA2200' });                              // chosen by hand
          H.newTab('One each', 1, 2); H.add(0, H.sig('rec_a', 'Alt')); H.add(1, H.sig('rec_b', 'Alt')); H.add(1, H.sig('rec_b', 'Roll'));
        """),
        ("three_recordings", ["rec_a", "rec_b", "rec_c"], r"""
          window.__sv.setState({ linkRuns: true });
          H.fresh(2, 2);
          H.addLinked(0, H.sig('rec_a', 'Speed'));
          H.addLinked(1, H.sig('rec_a', 'Alt')); H.addLinked(1, H.sig('rec_a', 'Pitch'));
          H.add(2, H.sig('rec_c', 'RPM'));
          H.add(3, H.sig('rec_a', 'Roll')); H.add(3, H.sig('rec_b', 'Roll')); H.line(3, H.sig('rec_b', 'Roll'), { lineStyle: 'dashdot' });
          window.__sv.setState({ linkRuns: false });
        """),
        ("layouts", ["rec_a"], r"""
          const L = [[1, 1], [2, 1], [3, 1], [1, 2], [2, 2], [3, 2], [3, 3]];
          L.forEach(([r, c], k) => {
            if (k === 0) { H.fresh(r, c); window.__sv.actions.renameTab(H.tab().id, '1x1'); } else H.newTab(r + 'x' + c, r, c);
            // every other plot filled (the rest stay empty), the last one always
            const n = r * c;
            for (let i = 0; i < n; i += 2) H.add(i, H.sig('rec_a', ['Speed', 'RPM', 'Alt', 'Roll', 'Pitch'][i % 5]));
            if (n > 1 && (n - 1) % 2) H.add(n - 1, H.sig('rec_a', 'Yaw'));
          });
          // sizes dragged on one tab
          window.__sv.state().commit((ws) => { const t = ws.tabs.find((x) => x.name === '2x2'); t.rowSizes = [2, 1]; t.colSizes = [1, 3]; return ws; });
        """),
        ("plot_kinds", ["rec_a"], r"""
          H.fresh(3, 2);
          H.add(0, H.sig('rec_a', 'Roll')); H.add(0, H.sig('rec_a', 'Pitch')); H.mode(0, 'xy');
          H.add(1, H.sig('rec_a', 'RPM')); H.mode(1, 'fft'); H.plot(1, { fftWindow: 'hamming', fftLog: true });
          H.add(2, H.sig('rec_a', 'Lon')); H.add(2, H.sig('rec_a', 'Lat')); H.mode(2, 'geo');
          window.__sv.actions.addObject(H.pid(2), { id: 'o1', name: 'Car', kind: 'vehicle', color: '#D55E00',
            lat: H.sig('rec_a', 'Lat'), lon: H.sig('rec_a', 'Lon'), alt: H.sig('rec_a', 'Alt'), yaw: H.sig('rec_a', 'Yaw') });
          H.mode(3, '3d');
          window.__sv.actions.addObject(H.pid(3), { id: 'o2', name: 'Plane', kind: 'aircraft', color: '#0072B2',
            lat: H.sig('rec_a', 'Lat'), lon: H.sig('rec_a', 'Lon'), alt: H.sig('rec_a', 'Alt'),
            yaw: H.sig('rec_a', 'Yaw'), pitch: H.sig('rec_a', 'Pitch'), roll: H.sig('rec_a', 'Roll') });
          H.add(4, H.sig('rec_a', 'Speed')); H.add(4, H.sig('rec_a', 'Alt')); H.mode(4, 'hist'); H.plot(4, { histBins: 25, histNorm: 'pct' });
          H.add(5, H.sig('rec_a', 'RPM')); H.mode(5, 'spec');
        """),
        ("derived", ["rec_a", "rec_b"], r"""
          const s = (r, n) => H.sig(r, n);
          const f1 = await H.derived('expr', [s('rec_a', 'Speed'), s('rec_a', 'RPM')], { expr: 'v0 * 2 + v1 / 100', text: '{Speed} * 2 + {RPM} / 100' }, 'Mix');
          const f2 = await H.derived('derivative', [s('rec_a', 'Alt')], {}, 'Climb');
          const f3 = await H.derived('lowpass', [s('rec_a', 'RPM')], { cutoff: 1 }, 'RPM_lp');
          const f4 = await H.derived('expr', [s('rec_a', 'Speed'), s('rec_b', 'Speed')], { expr: 'v0 - v1', text: '{A:Speed} - {B:Speed}' }, 'SpeedDiff');
          const f5 = await H.derived('smooth', [s('rec_b', 'Alt')], { seconds: 2 }, 'Alt_smooth');
          const f6 = await H.derived('expr', [f1], { expr: 'sqrt(abs(v0)) + 1', text: 'sqrt(abs({Mix})) + 1' }, 'OfMix');
          await window.__sv.api.setTransforms([s('rec_b', 'RPM')], { scale: 0.001, offset: 2, unit: 'krpm' }).then((r) => window.__sv.state().set({ runs: r.runs }));
          H.fresh(2, 2);
          H.add(0, f1); H.add(0, s('rec_a', 'Speed')); H.add(1, f2); H.add(1, f5); H.add(2, f3); H.add(2, s('rec_b', 'RPM'));
          H.add(3, f4); H.add(3, f6);
          window.__DERIVED = [f1, f2, f3, f4, f5, f6, s('rec_b', 'RPM')];
        """),
        ("notes_report", ["rec_a"], r"""
          H.fresh(2, 1); H.add(0, H.sig('rec_a', 'Speed')); H.add(1, H.sig('rec_a', 'Alt'));
          const tab = H.tab().id;
          window.__sv.state().commit((ws) => {
            ws.notes = [{ id: 'n1', t: 12, text: 'Gear change' }, { id: 'n2', t: 20, t2: 26, text: 'Climb', status: 'open',
              view: { tab, ranges: {}, t1: 20, t2: 26 } }];
            ws.conditions = [{ id: 'c1', name: 'Fast', color: '#E69F00', visible: true, text: '{Speed} > 25', minDur: 0.5 },
              { id: 'c2', name: 'High', color: '#56B4E9', visible: false, text: '{Alt} > 120' },
              { id: 'c3', name: 'Fast and high', color: '#CC79A7', visible: true, text: '', combine: { op: 'and', ids: ['c1', 'c2'] } }];
            ws.report = { title: 'Run 7', intro: 'Bench run.', summary: 'Fine.', lang: 'en', theme: 'light', scope: 'all',
              doc: { v: 1, text: '# Run 7\n\nThe speed peaked at {{max(Speed)}}.\n\n[[plots]]\n' } };
            return ws;
          });
          window.__sv.setState({ cursor: { on: true, dual: true, t1: 15, t2: 30 }, ranges: {} });
          window.__sv.actions.openReport();
        """),
        ("builtin_templates", ["rec_a", "rec_b"], r"""
          H.fresh(1, 1); H.add(0, H.sig('rec_a', 'Speed'));
          const all = (await window.__sv.api.templates()).builtin;
          for (const id of ['bi-quicklook', 'bi-compare-files']) {
            const t = all.find((x) => x.id === id);
            if (!t) continue;
            await window.__sv.tpl.applyTemplate(t, all, { main: H.run('rec_a') });
            await H.idle();
          }
        """),
    ]


def portable(out):
    """The absolute paths written while making them name this computer's folder: as if made on another computer (the
    sessions find their files by relPath, the templates by name, the test puts the autosave's paths back)."""
    for root, _, files in os.walk(out):
        for f in files:
            if f.endswith((".svsession", ".json")):
                p = os.path.join(root, f)
                with open(p, encoding="utf-8") as fh:
                    txt = fh.read()
                with open(p, "w", encoding="utf-8") as fh:
                    fh.write(txt.replace(json.dumps(out)[1:-1], "/old-pc/compat157"))


def record_backend(app_root, F=HERE):
    """In a process of its own (`--backend`): what the 1.57.0 backend's session restore and template resolve give for
    these files - expect.json's `restore` / `resolve` (backend/tests/test_compat_157_api.py)."""
    import glob
    os.environ["HOME"] = tempfile.mkdtemp()
    sys.path.insert(0, os.path.join(app_root, "backend"))
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app, base_url="http://127.0.0.1")
    out: dict = {"restore": {}, "resolve": {}}
    for f in sorted(glob.glob(F + "/*.svsession")):
        n = os.path.basename(f)[:-10]
        st = c.post("/api/session/load", json={"path": f}).json()["state"]
        r = c.post("/api/session/restore", json={"runs": st["runs"]}).json()
        out["restore"][n] = sorted((x["name"], x.get("tag"), (x.get("color") or "").upper()) for x in r["restored"])
        assert not r["missing"], (n, r["missing"])
        for x in r["restored"]:
            c.delete("/api/runs/" + x["id"])
    c.post("/api/session/restore", json={"runs": [{"id": "ra", "path": F + "/data/rec_a.csv", "name": "rec_a.csv"}, {"id": "rb", "path": F + "/data/rec_b.csv", "name": "rec_b.csv"}]})
    for n in ("one_recording", "two_recordings"):
        t = json.load(open(F + "/templates/" + n + ".json"))
        bind = {s["id"]: ("ra" if i == 0 else "rb") for i, s in enumerate(t["slots"])}
        r = c.post("/api/templates/resolve", json={"template": t, "all": [t], "bind": bind, "chosen": None, "extraTabs": []}).json()
        out["resolve"][n] = {"tabs": [[tb["name"], tb["rows"], tb["cols"], [[[s["sig"], (s.get("color") or "").upper(), s.get("axis"), s.get("state"), s.get("lineStyle")] for s in p["signals"]] for p in tb["plots"]]] for tb in r["tabs"]], "dropped": r["dropped"], "missing": r["missing"]}
    with open(os.path.join(F, "expect.json"), encoding="utf-8") as f:
        expect = json.load(f)
    expect.update(out)
    with open(os.path.join(F, "expect.json"), "w", encoding="utf-8") as f:
        json.dump(expect, f, indent=1)


def main(app_root):
    out = HERE
    data = os.path.join(out, "data")
    make_data(data)
    home = tempfile.mkdtemp(prefix="sv157home")
    port = _port()
    proc = subprocess.Popen([sys.executable, os.path.join(app_root, "run.py"), "--port", str(port), "--no-open", "--no-build"],
                            env=dict(os.environ, HOME=home, USERPROFILE=home), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    url = f"http://127.0.0.1:{port}"
    for _ in range(120):
        try:
            urllib.request.urlopen(url + "/api/diagnostics", timeout=1)
            break
        except Exception:
            time.sleep(0.25)
    from playwright.sync_api import sync_playwright
    expect = {}
    try:
        with sync_playwright() as p:
            exe = os.environ.get("SV_CHROMIUM")
            b = p.chromium.launch(args=["--no-sandbox"], **({"executable_path": exe} if exe else {}))
            for name, recs, body in scenarios():
                for r in json.loads(urllib.request.urlopen(url + "/api/runs").read()):
                    if r["format"] == "derived":
                        for s in r["signals"]:
                            urllib.request.urlopen(urllib.request.Request(url + "/api/derived/" + urllib.request.quote(s["name"], safe=""), method="DELETE"))
                    else:
                        urllib.request.urlopen(urllib.request.Request(f"{url}/api/runs/{r['id']}", method="DELETE"))
                ctx = b.new_context(viewport={"width": 1440, "height": 900}, locale="en-US")
                pg = ctx.new_page()
                errors = []
                pg.on("pageerror", lambda e: errors.append(str(e)))
                pg.goto(url)
                pg.wait_for_selector(".app")
                pg.evaluate(HELPERS)
                paths = [os.path.join(data, r + ".csv") for r in recs]
                pg.evaluate("async (p) => { await H.open(p); }", paths)
                pg.evaluate("async () => {" + body + "}")
                pg.wait_for_timeout(800)
                pg.evaluate("async (p) => { await H.save(p); }", os.path.join(out, name + ".svsession"))
                if name == "derived":
                    ids = pg.evaluate("window.__DERIVED")
                    st = pg.evaluate("async (ids) => (await (await fetch('/api/stats', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ signals: ids }) })).json()).stats", ids)
                    names = pg.evaluate("""(ids) => ids.map((id) => { const r = window.__sv.state().runs.find((x) => x.id === id.split('/')[0]);
                        return (r.format === 'derived' ? '' : r.name + '/') + id.slice(id.indexOf('/') + 1); })""", ids)
                    expect["derived"] = {n: {k: st[i][k] for k in ("mean", "min", "max") if k in st[i]} for n, i in zip(names, ids)}
                if name in ("one_recording", "two_recordings"):              # a user template of the first tab
                    tpl = pg.evaluate("""async (n) => { const s = window.__sv.state();
                        const made = window.__sv.tpl.templateFromTabs([s.ws.tabs[0]], n);
                        return (await window.__sv.api.saveTemplate(made.template, true)).template; }""", "Compat " + name)
                    os.makedirs(os.path.join(out, "templates"), exist_ok=True)
                    with open(os.path.join(out, "templates", name + ".json"), "w", encoding="utf-8") as f:
                        json.dump(tpl, f, indent=1, ensure_ascii=False)
                if name == "notes_report":                                   # the autosave of the last work, as written
                    pg.wait_for_timeout(2500)
                    shutil.copy(os.path.join(home, ".signalviewer", "autosave.json"), os.path.join(out, "autosave.json"))
                ctx.close()
                assert not errors, (name, errors)
                print("made", name)
            b.close()
    finally:
        proc.terminate()
    with open(os.path.join(out, "expect.json"), "w", encoding="utf-8") as f:
        json.dump(expect, f, indent=1)
    subprocess.run([sys.executable, os.path.abspath(__file__), app_root, "--backend"], check=True)
    portable(out)


if __name__ == "__main__":
    if "--backend" in sys.argv:
        record_backend(os.path.abspath(sys.argv[1]))
    else:
        main(os.path.abspath(sys.argv[1]))
