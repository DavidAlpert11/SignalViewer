// MR8: *On which recordings? / How?* - one question for every automation that binds a file
import { beforeEach, expect, test, vi } from "vitest";

// the colour the resolved template gives every line (a template saves each line's colour); null: none
const tplColour = vi.hoisted(() => ({ value: null as string | null }));
vi.mock("./api", async (orig) => {
  const real = await orig<typeof import("./api")>();
  // the backend's resolve, small: each name from the file its slot is bound to, or from every data file ("*all")
  const resolveTemplate = vi.fn(async (_t: unknown, _all: unknown, bind: Record<string, string>, _chosen: unknown,
    extraTabs: { name: string; rows: number; cols: number; plots: { title: string; signals: { name: string; slot: string }[] }[] }[]) => {
    const { useApp } = await import("./store");
    const runs = useApp.getState().runs.filter((r) => r.format !== "derived");
    const ids = (name: string, slot: string) => (bind[slot] === "*all" ? runs : runs.filter((r) => r.id === bind[slot]))
      .filter((r) => r.signals.some((s) => s.name === name)).map((r) => `${r.id}/${name}`);
    return { dropped: [], missing: [], tabs: extraTabs.map((tb) => ({ ...tb, plots: tb.plots.map((p) => ({ title: p.title, mode: "time",
      signals: p.signals.flatMap((s) => ids(s.name, s.slot).map((sig) => ({ sig, color: tplColour.value, width: 1.5, scale: 1, offset: 0 })) ) })) })) };
  });
  return { ...real, api: { ...real.api, resolveTemplate } };
});

import type { Template } from "./api";
import { useApp } from "./store";
import { applyTemplate, askableRecordings } from "./templates";
import { lineLook, setpointsIn } from "./desired";
import { reset, run } from "./test/fixtures";
import { answerRecordings, askRecordings, chosenOf, initialChoice, plotPairsAsked } from "./whichRecordings";

const QUICK: Template = { version: 2, id: "bi-quick", name: "Quick look", builtin: true, generator: "quicklook",
  slots: [{ id: "main", name: "@tplSlotFile" }], tabs: [] };
const two = () => reset([run("a", ["Roll", "Pitch"], { tag: "A", color: "#0072B2" }), run("b", ["Roll", "Pitch"], { tag: "B", color: "#D55E00" })]);

beforeEach(() => { two(); useApp.setState({ whichRec: null, whichRecLast: null }); });

test("one recording (or none): no question", async () => {
  reset([run("a", ["Roll"])]);
  await expect(askRecordings()).resolves.toEqual({ recordings: ["a"], layout: "tabs" });
  expect(useApp.getState().whichRec).toBeNull();
  await expect(askRecordings({ candidates: ["b"] })).resolves.toEqual({ recordings: ["b"], layout: "tabs" });
});

test("two recordings: the dialog asks, the answer is remembered, Cancel gives null", async () => {
  const p = askRecordings({ preselect: "b/Roll" });
  expect(useApp.getState().whichRec).toEqual({ preselect: "b/Roll", candidates: ["a", "b"] });
  answerRecordings({ recordings: ["a", "b"], layout: "together" });
  await expect(p).resolves.toEqual({ recordings: ["a", "b"], layout: "together" });
  expect(useApp.getState().whichRec).toBeNull();
  expect(useApp.getState().whichRecLast).toEqual({ recordings: ["a", "b"], layout: "together" });
  const q = askRecordings();
  answerRecordings(null);
  await expect(q).resolves.toBeNull();
  expect(useApp.getState().whichRecLast?.layout).toBe("together");       // a cancel does not forget the last answer
});

test("the dialog starts on the preselected recording, else on the last answer", () => {
  const runs = useApp.getState().runs;
  expect(initialChoice(runs, ["a", "b"], "b", null)).toEqual({ mode: "this", picked: ["b"], layout: "tabs" });
  const last = { recordings: ["a", "b"], layout: "together" as const };
  expect(initialChoice(runs, ["a", "b"], undefined, last)).toEqual({ mode: "all", picked: ["a", "b"], layout: "together" });
  expect(initialChoice(runs, ["a", "b"], "b", last)).toEqual({ mode: "this", picked: ["b"], layout: "together" });
  expect(initialChoice(runs, ["a", "b", "c"], undefined, last).mode).toBe("chosen");
  expect(chosenOf("chosen", ["b", "a"], ["a", "b", "c"], "c")).toEqual(["a", "b"]);
  expect(chosenOf("this", [], ["a", "b"], "b")).toEqual(["b"]);
  expect(chosenOf("all", [], ["a", "b"], "b")).toEqual(["a", "b"]);
});

test("which templates ask: one file slot yes; several slots, Compare and the envelope no", () => {
  const runs = useApp.getState().runs;
  expect(askableRecordings(QUICK, [QUICK], runs)).toEqual(["a", "b"]);
  const pairs = { ...QUICK, id: "bi-pairs", generator: "pairs" as const };
  expect(askableRecordings(pairs, [pairs], runs)).toEqual([]);            // no commanded / measured names here
  expect(askableRecordings({ ...QUICK, generator: "compare" }, [], runs)).toBeNull();
  const own: Template = { version: 2, id: "t1", name: "Att", slots: [{ id: "main", name: "F" }],
    tabs: [{ name: "Attitude", rows: 1, cols: 1, plots: [{ title: "", signals: [{ name: "Roll" }] }] }] };
  expect(askableRecordings(own, [own], runs, { a: 1, b: 0 })).toEqual(["a"]);
  expect(askableRecordings({ ...own, slots: [...own.slots, { id: "f2", name: "G" }] }, [], runs, { a: 1, b: 1 })).toBeNull();
});

test("a tab for each recording: Quick look · A and Quick look · B, one Undo", async () => {
  const before = useApp.getState().past.length;
  const res = await applyTemplate(QUICK, [QUICK], { main: "a" }, undefined, { on: { recordings: ["a", "b"], layout: "tabs" } });
  const tabs = useApp.getState().ws.tabs;
  expect(tabs.map((t) => t.name)).toEqual(["Quick look 1 · A", "Quick look 1 · B"]);
  expect(tabs[0].plots.flatMap((p) => p.signals.map((s) => s.sig))).toEqual(["a/Roll", "a/Pitch"]);
  expect(tabs[1].plots.flatMap((p) => p.signals.map((s) => s.sig))).toEqual(["b/Roll", "b/Pitch"]);
  expect(res.tabs).toBe(2);
  expect(useApp.getState().past.length).toBe(before + 1);
  // MR1: one recording a tab - by the signal's name: Roll has one colour in both tabs, Pitch another
  const col = (k: number) => tabs[k].plots.flatMap((p) => p.signals.map((s) => s.color));
  expect(col(1)).toEqual(col(0));
  expect(col(0)[0]).not.toBe(col(0)[1]);
});

test("together, with the real colour rule: each recording its colour, each signal its style; setpoints dashed", async () => {
  await applyTemplate(QUICK, [QUICK], { main: "a" }, undefined, { on: { recordings: ["a", "b"], layout: "together" } });
  const plots = useApp.getState().ws.tabs[0].plots;
  expect(plots[0].signals.map((s) => s.color.toUpperCase())).toEqual(["#0072B2", "#D55E00"]);
  // a template saved with automatic colours does not pin them (they would hide the recordings' colours)
  tplColour.value = "#CC79A7";                                          // a palette's colour (before MR1)
  reset([run("a", ["Roll", "Pitch"], { tag: "A", color: "#0072B2" }), run("b", ["Roll", "Pitch"], { tag: "B", color: "#D55E00" })]);
  try { await applyTemplate(QUICK, [QUICK], { main: "a" }, undefined, { on: { recordings: ["a", "b"], layout: "together" } }); }
  finally { tplColour.value = null; }
  const p = useApp.getState().ws.tabs.at(-1)!;
  expect(p.plots.flatMap((q) => q.signals).map((s) => [s.sig, s.color.toUpperCase(), s.autoStyle])).toEqual([
    ["a/Roll", "#0072B2", "solid"], ["b/Roll", "#D55E00", "solid"], ["a/Pitch", "#0072B2", "solid"], ["b/Pitch", "#D55E00", "solid"]]);   // a plot a name (the quick look)
});

test("together in one tab: each plot has the chosen recordings' lines only, a joined recording once", async () => {
  useApp.setState({ runs: [...useApp.getState().runs, run("c", ["Roll", "Pitch"], { tag: "C" })] });
  await applyTemplate(QUICK, [QUICK], { main: "a" }, undefined, { on: { recordings: ["a", "c"], layout: "together" } });
  let tabs = useApp.getState().ws.tabs;
  expect(tabs.map((t) => t.name)).toEqual(["Quick look 1"]);
  expect(tabs[0].plots.map((p) => p.signals.map((s) => s.sig))).toEqual([["a/Roll", "c/Roll"], ["a/Pitch", "c/Pitch"]]);
  // a joined recording (the group run holds its files' signals; its files stay open too): its own lines, not its files'
  reset([run("g", ["Roll"], { format: "group", group: { members: ["m1", "m2"] } } as never), run("m1", ["Roll"]), run("m2", ["Pitch"]),
    run("b", ["Roll"], { tag: "B" })]);
  await applyTemplate(QUICK, [QUICK], { main: "g" }, undefined, { on: { recordings: ["g", "b"], layout: "together" } });
  tabs = useApp.getState().ws.tabs;
  expect(tabs[0].plots.map((p) => p.signals.map((s) => s.sig))).toEqual([["g/Roll", "b/Roll"]]);
});

test("the pairs: one recording with pairs - no question; two - a tab for each or together", async () => {
  reset([run("a", ["Pos_cmd", "Pos"], { tag: "A" }), run("b", ["x"], { tag: "B" })]);
  expect(await plotPairsAsked()).toBe(1);
  expect(useApp.getState().whichRec).toBeNull();
  expect(useApp.getState().ws.tabs.at(-1)!.name).toBe("Commanded / measured");
  reset([run("a", ["Pos_cmd", "Pos"], { tag: "A" }), run("b", ["Pos_cmd", "Pos"], { tag: "B" })]);
  let p = plotPairsAsked("b");
  expect(useApp.getState().whichRec).toEqual({ preselect: "b", candidates: ["a", "b"] });
  answerRecordings({ recordings: ["a", "b"], layout: "tabs" });
  await p;
  expect(useApp.getState().ws.tabs.map((t) => t.name)).toEqual(["Commanded / measured · A", "Commanded / measured · B"]);
  reset([run("a", ["Pos_cmd", "Pos"], { tag: "A", color: "#0072B2" }), run("b", ["Pos_cmd", "Pos"], { tag: "B", color: "#D55E00" })]);
  p = plotPairsAsked();
  answerRecordings({ recordings: ["a", "b"], layout: "together" });
  await p;
  const tabs = useApp.getState().ws.tabs;
  expect(tabs.length).toBe(1);
  expect(tabs[0].plots[0].signals.map((s) => s.sig)).toEqual(["a/Pos", "a/Pos_cmd", "b/Pos", "b/Pos_cmd"]);
  // MR2: by recording; the setpoint dashed beside its measured value (desired.ts), never a style of the rule
  const sigs = tabs[0].plots[0].signals, sp = setpointsIn(sigs);
  expect(sigs.map((s) => s.color.toUpperCase())).toEqual(sigs.map((s) => useApp.getState().runs.find((r) => r.id === s.sig.split("/")[0])!.color!.toUpperCase()));
  expect(sigs.map((s) => lineLook(s, sp).style)).toEqual(["solid", "dash", "solid", "dash"]);
});
