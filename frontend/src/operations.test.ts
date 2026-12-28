/* ARCH-3: an operation nobody here has heard of, given by its card alone, is offered everywhere (a new one is one file:
   svcore/operations). */
import { afterAll, beforeAll, expect, it, vi } from "vitest";
vi.mock("./clip", () => ({ copyForConfluence: vi.fn(), sendToConfluence: vi.fn() }));
import React, { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import AnalysisPanel from "./components/AnalysisPanel";
import TransformDialog from "./components/TransformDialog";
import type { OperationCard } from "./api";
import { COMMANDS, context, entryOf, rankEntries } from "./commands";
import { createSignalItem } from "./createSignalMenu";
import { canEditHowMade } from "./fxActions";
import { keep } from "./kept";
import { selectionOps } from "./pairs";
import { changeIs, setOperations } from "./operations";
import { alsoTargets } from "./peers";
import { quickOpItems } from "./quickOps";
import { useApp } from "./store";
import { reset, run } from "./test/fixtures";
import kept from "./test/operations.json";

const words = (en: string) => ({ en, he: `${en} (he)` });
const place = (order: number) => ({ order, label: null, title: null, find: null, help: null, command: "" });
const base = { hint: words("What it is for."), needs: null, order: 5, rules: [], editable: true, formula: false, in_place: true, change: null, components: null };
const option = { key: "strength", label: words("Strength"), kind: "number", default: 3, auto: null, unit: "m", min: 0, choices: [], hint: null };
const NEW: OperationCard[] = [
  { ...base, id: "soften", label: words("Soften"), takes: "one", reads: "soften({A})", offered: { quick: place(1), change: place(1) }, change: "soften(x, {strength})", options: [option] },
  { ...base, id: "blend", label: words("Blend of A and B"), takes: "two", reads: "blend({A}, {B})", offered: { selection: place(1), together: place(1) }, options: [option] },
  { ...base, id: "crowd", label: words("Crowd"), takes: "many", reads: "crowd({A})", offered: { selection: place(1), together: place(1) }, options: [] },
];
beforeAll(() => {
  vi.spyOn(React, "useSyncExternalStore").mockImplementation(((_s: unknown, get: () => unknown) => get()) as never);
  setOperations([...kept as never as OperationCard[], ...NEW]);
  reset([run("a", ["Roll", "Pitch", "Yaw"]), run("b", ["Roll", "Pitch"])]); useApp.setState({ lang: "en" });
});
afterAll(() => setOperations(kept as never));
const ctx = (sel: string[]) => ({ ...context(), sel, line: { plotId: "p", sig: "a/Roll" } });
const found = (q: string, sel: string[]) => rankEntries(COMMANDS.map((c) => entryOf(c, "en", ctx(sel))).filter((e) => !!e), q)[0];

it("Create lists it with its fields, for one signal, two and several", () => {
  for (const [kind, op] of [["one", "soften"], ["two", "blend"], ["many", "crowd"]]) {
    keep("cr.kind", kind); keep("cr.op", op);
    const html = renderToStaticMarkup(createElement(AnalysisPanel));
    expect(html).toContain(`<option value="${op}" selected="">`);
    expect(html).toContain("What it is for.");
    if (op !== "crowd") expect(html).toMatch(/<span>Strength \(m\)<\/span><input[^>]*value="3"/);
  }
});
it("the menus of one signal and of a selection, and the Change dialog", () => {
  expect(createSignalItem("a/Roll").items![0].label).toBe("Soften");
  expect(quickOpItems(["a/Roll", "a/Pitch"]).map((x) => x.label)).toContain("blend(Roll, Pitch)");
  expect(quickOpItems(["a/Roll", "a/Pitch", "a/Yaw"]).map((x) => x.label)).toContain("crowd(Roll, Pitch, Yaw)");
  expect(selectionOps(["a/Roll", "a/Pitch"], (k) => k)[0].label).toBe("blend(Roll, Pitch)");
  expect(changeIs("soften(x, 7)")).toEqual({ op: "soften", typed: { strength: "7" } });
  useApp.setState({ transformTargets: ["a/Roll"] });
  expect(renderToStaticMarkup(createElement(TransformDialog))).toContain('<option value="soften">Soften</option>');
});
it("Ctrl+K by its name", () => {
  expect(found("blend", ["a/Roll", "a/Pitch"])).toMatchObject({ id: "sel-blend", label: "blend(Roll, Pitch)", help: "What it is for." });
  expect(found("crowd", []).unmet).toBeTruthy();
  const line = found("soften", []);
  expect(line.id).toBe("line-create");
  expect(line.sub!()[0].label).toBe("Soften");
});
it("a signal made by it can be edited, and made for another file", () => {
  const made = { id: "derived/m", name: "m", op: "soften", params: {}, sources: ["a/Roll"] };
  const runs = [...useApp.getState().runs, run("derived", [], { format: "derived", signals: [made] as never })];
  expect(canEditHowMade(made as never)).toBe(true);
  expect(alsoTargets(runs, "derived/m").map((x) => [x.rec.id, x.has, x.can])).toEqual([["b", false, true]]);
});
it("the cards that did not come are asked for again, and said when they never do", async () => {
  const { api } = await import("./api");
  const { loadOperations, setOperations, toldMissing, cardsOf } = await import("./operations");
  const had = [...cardsOf("one"), ...cardsOf("two"), ...cardsOf("many")], real = api.operations;
  const log = console.error;
  let asked = 0;
  try {
    console.error = () => {};
    setOperations([]);
    api.operations = async () => { if (++asked < 3) throw new Error("no answer"); return had; };
    await loadOperations([0, 0]);
    expect([asked, cardsOf("one").length > 0]).toEqual([3, true]);
    const n = useApp.getState().toasts.length;
    toldMissing();
    expect(useApp.getState().toasts.length).toBe(n);
    setOperations([]);
    api.operations = async () => { throw new Error("no answer"); };
    await loadOperations([0, 0]);
    toldMissing();
    expect(useApp.getState().toasts.at(-1)?.text).toContain("could not be read");
  } finally { api.operations = real; console.error = log; setOperations(had); }
});
it("the report prints of a made signal only what its card reads", async () => {
  const { recipeParams } = await import("./investigation");
  expect(recipeParams("soften", { strength: 5, cutoff: 10, gain: 1 })).toEqual({ strength: 5 });
});
