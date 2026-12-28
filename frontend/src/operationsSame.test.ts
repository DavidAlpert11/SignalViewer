/* ARCH-3: what the screen offers of the operations on signals, written down from the code of 1.64 before the cards
   (svcore/operations) - Create's list and fields for each operation, the menus, Ctrl+K, what a click asks the server for,
   the Change dialog - in both languages. The snapshots are that code's: never write them again from a changed one. */
import { beforeAll, expect, it, vi } from "vitest";
vi.mock("./clip", () => ({ copyForConfluence: vi.fn(), sendToConfluence: vi.fn() }));
import { renderToStaticMarkup } from "react-dom/server";
import React, { createElement, type ReactElement } from "react";
import AnalysisPanel from "./components/AnalysisPanel";
import TransformDialog from "./components/TransformDialog";
import { api, type RunInfo } from "./api";
import { COMMANDS, entryOf, type Ctx } from "./commands";
import { createSignalItem } from "./createSignalMenu";
import { canEditHowMade } from "./fxActions";
import { keep } from "./kept";
import { createPairGroup, pairNames, selectionOps } from "./pairs";
import { findDerived } from "./peers";
import { gridNote, loadVectorOps, quickOpItems } from "./quickOps";
import { translate, type Lang } from "./i18n";
import { useApp, type MenuItem } from "./store";
import { reset, run } from "./test/fixtures";

const ONE = ["derivative", "integral", "abs", "negate", "normalize", "affine", "smooth", "rms", "lowpass", "highpass", "exprx", "shift", "unwrap", "wrap360",
  "wrap180", "todeg", "torad", "demean", "detrend", "bandpass", "movstd", "envelope"];
const TWO = ["sub", "add", "mul", "div", "absdiff"], MANY = ["mean", "sum", "min", "max", "norm", "rmsof", "vecsmooth"];
const A = run("a", ["Roll [deg]", "Pitch [deg]", "Speed [m/s]"], { tag: "A" }), B = run("b", ["Roll [deg]", "Pitch [deg]"], { tag: "B" });
const LANGS: Lang[] = ["en", "he"];
const asked: unknown[] = [];

beforeAll(async () => {
  await loadVectorOps();
  // drawn without a page: the store as it is now (a server's drawing reads the one it started with)
  vi.spyOn(React, "useSyncExternalStore").mockImplementation(((_s: unknown, get: () => unknown) => get()) as never);
  vi.spyOn(api, "createDerived").mockImplementation(async (op, sources, params, name, unit) => {
    asked.push({ op, sources, params, ...(name !== undefined ? { name } : {}), ...(unit !== undefined ? { unit } : {}) });
    return { id: `derived/n${asked.length}`, name: "n", runs: useApp.getState().runs };
  });
});
const snap = (name: string, v: unknown) => expect(JSON.stringify(v, null, 1) + "\n").toMatchFileSnapshot(`./test/operations_1_64/${name}.json`);
const inBoth = <T>(f: (l: Lang) => T): Record<string, T> => Object.fromEntries(LANGS.map((l) => { useApp.setState({ lang: l }); return [l, f(l)]; }));
/** the class of a field and the order of what is written in its tag are not seen */
const html = (el: ReactElement) => renderToStaticMarkup(el).replace(/<input ([^>]*?)\/>/g, (_m, a: string) =>
  `<input ${(a.match(/[\w-]+="[^"]*"/g) ?? []).filter((x) => !x.startsWith("class=")).sort().join(" ")}/>`);
/** what differs from `base`, the rest being the same */
const part = (s: string, base: string) => {
  let i = 0, j = 0;
  while (i < base.length && s[i] === base[i]) i++;
  while (j < base.length - i && j < s.length - i && s[s.length - 1 - j] === base[base.length - 1 - j]) j++;
  while (i > 0 && s[i] !== "<") i--;
  return s.slice(i, s.length - j);
};
/** offered beside the derivative since 1.65 (DRV-1 (6)): not in what 1.64 showed, everything else is as it was */
const SINCE = ["× a number…", "× מספר…", "Degrees → radians", "מעלות ← רדיאנים"];
const rows = (items: MenuItem[] | undefined): unknown[] => (items ?? []).map((m) => (m.items ? { cmd: m.cmd, label: m.label, items: rows(m.items) } : m.sep ? "-" : { cmd: m.cmd, label: m.label }));

it("Create: the list of operations and the fields of each", async () => {
  reset([A, B]);
  const out = inBoth(() => {
    const draw = (kind: string, op: string) => {
      keep("cr.kind", kind); keep("cr.op", op); keep("cr.a", "a/Roll [deg]"); keep("cr.b", "b/Roll [deg]"); keep("cr.many", ["a/Roll [deg]", "a/Pitch [deg]"]);
      return html(createElement(AnalysisPanel));
    };
    return { one: draw("one", "abs"), two: draw("two", "sub"), many: draw("many", "mean"),
      ...Object.fromEntries(([["one", ONE, "abs"], ["two", TWO, "sub"], ["many", MANY, "mean"]] as const).flatMap(([k, ops, b]) => { const base = draw(k, b); return ops.map((op) => [op, part(draw(k, op), base)]); })) };
  });
  await snap("create", out);
});

it("the Change dialog: its functions, and which one a change is", async () => {
  const out = inBoth(() => {
    const draw = (transform?: object) => {
      reset([run("a", ["Roll [deg]"], { signals: [{ id: "a/Roll [deg]", name: "Roll [deg]", ...(transform ? { transform } : {}) }] as RunInfo["signals"] })]);
      useApp.setState({ transformTargets: ["a/Roll [deg]"] });
      return html(createElement(TransformDialog)).replace(/<option value="\w*"/g, "<option");      // (its value is not seen)
    };
    const base = draw();
    return { base, ...Object.fromEntries(["abs(x)", "-x", "deriv(x)", "deriv(x, 10)", "integ(x)", "smooth_s(x, 0.5)", "smooth(x, 5)", "lowpass(x,3)", "highpass(x, 2.5)", "norm01(x)", "x * 8"].map((expr) => [expr, part(draw({ expr }), base)])) };
  });
  useApp.setState({ transformTargets: null });
  await snap("change", out);
});

it("the menus, and what each asks for", async () => {
  const pick = { one: ["a/Roll [deg]"], two: ["a/Roll [deg]", "a/Pitch [deg]"], across: ["a/Roll [deg]", "b/Roll [deg]"], three: ["a/Roll [deg]", "a/Pitch [deg]", "a/Speed [m/s]"], pairs: ["a/Roll [deg]", "a/Pitch [deg]", "b/Roll [deg]", "b/Pitch [deg]"] };
  const out: Record<string, unknown> = {};
  for (const lang of LANGS) for (const [k, ids] of Object.entries(pick)) {
    reset([A, B]); useApp.setState({ lang });
    const now = createSignalItem(ids), create = { ...now, items: now.items!.filter((x) => !SINCE.includes(x.label)) };
    expect(now.items!.length - create.items.length).toBe(k === "three" ? 1 : 2);             // (three: one of them is no angle)
    const quick = quickOpItems(ids), pairs = selectionOps(ids, (w, p) => translate(lang, w, p));
    asked.length = 0;
    if (lang === "en") for (const r of [...(create.items ?? []), ...quick, ...pairs.map((x) => ({ ...x, sep: false, items: undefined }))])
      if (!r.sep && !("cmd" in r && r.cmd && !r.cmd.startsWith("sel-")) && !r.items) { asked.push(`> ${r.label}`); r.run(); await new Promise((d) => setTimeout(d, 0)); await new Promise((d) => setTimeout(d, 0)); }
    out[`${k}.${lang}`] = { create: rows([create]), quick: rows(quick), pairs: pairs.map((x) => x.label), ...(lang === "en" ? { asked: [...asked] } : {}) };
  }
  asked.length = 0;
  reset([A, B]);
  for (const op of TWO) await createPairGroup(op, [["a/Roll [deg]", "b/Roll [deg]"], ["a/Pitch [deg]", "b/Pitch [deg]"]], ["A", "B"], {});
  out.pairGroups = [...asked];
  out.pairNames = TWO.map((op) => pairNames([["a/Roll [deg]", "b/Roll [deg]"]], op, ["A", "B"], (id) => id));
  await snap("menus", out);
});

it("Ctrl+K: the operations' rows, found by what, and where among the others", async () => {
  reset([A, B]);
  const ctx = (sel: string[]): Ctx => ({ plot: null, line: null, file: A, files: [A, B], sel, span: null });
  const out = inBoth((l) => [[], ["a/Roll [deg]", "a/Pitch [deg]"], ["a/Roll [deg]", "a/Pitch [deg]", "a/Speed [m/s]"]].map((sel) =>
    COMMANDS.filter((c) => c.id.startsWith("sel-")).map((c) => { const { run: _r, sub: _s, ...e } = entryOf(c, l, ctx(sel))!; return e; })));
  await snap("ctrlk", { order: COMMANDS.map((c) => c.id), ...out });
});

it("which can be edited, which say their samples, which are the same made again", async () => {
  const made = [...ONE, ...TWO, ...MANY, "expr", "frame", "vector", "relate", "py", "ins"];
  const out = made.map((op) => {
    const s = { id: "derived/d", name: "d", op, sources: ["a/Roll [deg]", "b/Roll [deg]"] };
    const with_ = (params: Record<string, unknown>) => findDerived([A, B, run("derived", [], { format: "derived", signals: [{ ...s, params }] as unknown as RunInfo["signals"] })], op, {}, s.sources) !== null;
    return { op, edit: canEditHowMade(s as never), grid: gridNote("derived/d", [A, B, run("derived", [], { format: "derived", signals: [s] as unknown as RunInfo["signals"] })], "en"),
      same: Object.fromEntries([{}, { nan: "propagate" }, { hold: true }, { sampling: "time" }, { holes: true }, { nan: "skip" }, { hold: false }, { sampling: "samples" }].map((p) => [JSON.stringify(p), with_(p)])) };
  });
  await snap("rules", out);
});
