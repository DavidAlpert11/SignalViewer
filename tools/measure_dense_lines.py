"""Measure drawing dense lines in headless Chromium (MR4 / MRi, 2026-12-16): a real canvas stroke at 1 device px and at
width 2 (solid and dotted) against the fast path of frontend/src/components/denseLine.ts (pixel columns filled as rects
of the line's width). 4 dense lines of 3200 min/max points on a 1600 px canvas, the way W4 measured; prints the median
ms of one redraw (all four lines). Needs Playwright and Node (frontend/node_modules: TypeScript strips the types).

    SV_CHROMIUM=/opt/pw-browsers/chromium python tools/measure_dense_lines.py [--runs 15]
"""
import argparse
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "frontend", "src", "components", "denseLine.ts")

PAGE = """<!doctype html><html><body style="margin:0"><canvas id="c" width="1600" height="500"></canvas><script>
var exports = {};
%s
var denseShapes = exports.denseShapes;
const W = 1600, H = 500, N = 3200, LINES = 4;
const xs = Array.from({length: N}, (_, i) => i / 2);
const lines = Array.from({length: LINES}, (_, l) => xs.map((x, i) =>
  H / 2 + Math.sin(x / 90 + l) * 120 + (i %% 2 ? 1 : -1) * (25 + 20 * Math.sin(x / 13 + l * 3))));
const COLORS = ['#1F6FC5', '#D55E00', '#00936B', '#8E5CD9'];   // the app's palette (store/model.ts)
const ctx = document.getElementById('c').getContext('2d');
function stroke(w, dash) {
  for (let l = 0; l < LINES; l++) { const ys = lines[l], p = new Path2D(); p.moveTo(xs[0], ys[0]);
    for (let i = 1; i < N; i++) p.lineTo(xs[i], ys[i]);
    ctx.lineWidth = w; ctx.setLineDash(dash); ctx.strokeStyle = COLORS[l]; ctx.stroke(p); }
}
function fast(w, dash) {
  for (let l = 0; l < LINES; l++) {
    const s = denseShapes(xs, lines[l], 0, N - 1, (v) => v, (v) => v, { w, pattern: dash.length ? dash : null, origin: 0 });
    ctx.fillStyle = COLORS[l];       // FINB: fillRect per column, as TimeChart's drawDenseRects (a Path2D of rects: 5-90x slower)
    for (let k = 0; k < s.rects.length; k += 4) ctx.fillRect(s.rects[k], s.rects[k + 1], s.rects[k + 2], s.rects[k + 3]); }
}
window.measure = (kind, w, dash, runs) => {
  const t = [];
  for (let r = 0; r < runs + 2; r++) {
    const t0 = performance.now();
    ctx.clearRect(0, 0, W, H);
    (kind === 'stroke' ? stroke : fast)(w, dash);
    ctx.getImageData(0, 0, 1, 1);           // wait until it is really drawn
    if (r >= 2) t.push(performance.now() - t0);
  }
  t.sort((a, b) => a - b);
  return t[Math.floor(t.length / 2)];
};
</script></body></html>"""

CASES = [("stroke", 1, [], "stroke, 1 device px (the old fast path)"),
         ("stroke", 2, [], "stroke, 2 px"),
         ("stroke", 2, [1.5, 3], "stroke, 2 px dotted"),
         ("fast", 2, [], "fast path, 2 px"),
         ("fast", 2, [1.5, 3], "fast path, 2 px dotted"),
         ("fast", 2, [6, 3, 1.5, 3], "fast path, 2 px dash-dot"),
         ("fast", 1, [], "fast path, 1 px"),
         ("fast", 4, [], "fast path, 4 px (highlighted)")]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--runs", type=int, default=15)
    a = ap.parse_args()
    js = subprocess.check_output(
        ["node", "-e", "const ts=require('typescript');const fs=require('fs');process.stdout.write(ts.transpileModule("
         "fs.readFileSync(process.argv[1],'utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2020}}).outputText)",
         SRC], cwd=os.path.join(ROOT, "frontend"), text=True)
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        exe = os.environ.get("SV_CHROMIUM")
        b = p.chromium.launch(executable_path=exe if exe else None)
        pg = b.new_page(viewport={"width": 1600, "height": 500})
        pg.set_content(PAGE % js)
        out = {}
        for kind, w, dash, label in CASES:
            ms = pg.evaluate(f"window.measure({json.dumps(kind)}, {w}, {json.dumps(dash)}, {a.runs})")
            out[label] = round(ms, 1)
            print(f"{label:40s} {ms:8.1f} ms", flush=True)
        b.close()
    if "--json" in sys.argv:
        print(json.dumps(out))


if __name__ == "__main__":
    main()
