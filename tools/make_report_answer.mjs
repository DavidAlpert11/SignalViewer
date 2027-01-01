/* The report's page draws the answer on the signal with the app's own two files: this writes them, types off, as
   backend/app/report_assets/answer.js (window.svAnswer). Run after a change to either:  node tools/make_report_answer.mjs
   (frontend/src/answerPaint.test.ts fails while it is old). It writes the places of backend/tests/data/answer_places.json too: what the rule
   gives for its plots, which the page's rule and the report's Python one (backend/app/answer_plot.py) are both held to. */
import { readFileSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, join } from "node:path";
import vm from "node:vm";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const ts = createRequire(join(root, "frontend", "package.json"))("typescript");
export const ASSET = join(root, "backend", "app", "report_assets", "answer.js");

/** The two files as one script of a page. */
export function made() {
  const one = (name) => ts.transpileModule(readFileSync(join(root, "frontend", "src", name), "utf8").replace(/\r\n/g, "\n"),
    { compilerOptions: { target: "ES2018", module: "ESNext", removeComments: true, newLine: "lf" } }).outputText.replace(/^import .*$/gm, "").replace(/^export /gm, "").trim();
  return "/* made by tools/make_report_answer.mjs from frontend/src/answerPlaces.ts and answerPaint.ts: change them, not this */\nwindow.svAnswer = (function () {\n"
    + `${one("answerPlaces.ts")}\n${one("answerPaint.ts")}\nreturn { place, columnsOf, answerFont, paintUnder, paintOver };\n})();\n`;
}
export const CASES = join(root, "backend", "tests", "data", "answer_places.json");
/** A case's plot: `lines` in values, straight between their points; a letter is `letter` px wide. */
export function geomOf(sv, c) {
  const { box, d, step } = c, [t0, t1] = c.view, [v0, v1] = c.values;
  const x = (t) => box.left + ((t - t0) / (t1 - t0)) * box.width, y = (v) => box.top + ((v1 - v) / (v1 - v0)) * box.height;
  return { box, d, step, x, y, measure: (s, big) => s.length * c.letter[big ? 0 : 1] * d, lines: c.lines.map((l) => sv.columnsOf(l.map((p) => p && [x(p[0]), y(p[1])]), box.left, box.width, step)) };
}
export const rounded = (o) => JSON.parse(JSON.stringify(o, (_k, v) => (typeof v === "number" ? Math.round(v * 1000) / 1000 : v)));
export function placed() {
  const w = {};
  vm.runInNewContext(made(), { window: w });
  return JSON.parse(readFileSync(CASES, "utf8")).map((c) => ({ ...c, placed: rounded(w.svAnswer.place(c, geomOf(w.svAnswer, c))) }));
}
if (process.argv[1] === fileURLToPath(import.meta.url)) {
  writeFileSync(ASSET, made());
  writeFileSync(CASES, `[\n${placed().map((c) => JSON.stringify(c)).join(",\n")}\n]\n`);
}
