// LY4 (audit, 2026-12-16): the everyday actions on recordings, lines and plots
import { beforeEach, expect, test } from "vitest";
import { actions, activeTab, newPlot, useApp, type Plot } from "./store";
import { reset, run } from "./test/fixtures";
import { clearFileItem } from "./clearing";

const line = (sig: string, color = "#1F6FC5") => ({ sig, color, width: 1.5, scale: 1, offset: 0 });
const plotOf = (title: string, sigs: string[]): Plot => ({ ...newPlot(), title, signals: sigs.map((s) => line(s)) });
function grid(rows: number, cols: number, plots: Plot[], extra: Record<string, unknown> = {}) {
  useApp.getState().commit((ws) => { Object.assign(ws.tabs[0], { rows, cols, active: 0, plots, ...extra }); return ws; });
  useApp.setState({ past: [], future: [], toasts: [] });
}
const tab = () => activeTab(useApp.getState().ws);
const idOf = (title: string) => tab().plots.find((p) => p.title === title)!.id;
const sigsOf = (k: number) => tab().plots[k].signals.map((s) => s.sig);

beforeEach(() => reset([run("a", ["x", "y"])]));

/* ---- 1: a line to a new plot -------------------------------------------------------------------- */

test("LY4.1 Move to + New plot: the only plot gets a neighbour with the line, one Undo", () => {
  grid(1, 1, [plotOf("P", ["a/x", "a/y"])]);
  expect(actions.lineToNewPlot(idOf("P"), "a/y")).toBe(true);
  expect([tab().rows, tab().cols]).toEqual([1, 2]);
  expect(sigsOf(0)).toEqual(["a/x"]);
  expect(sigsOf(1)).toEqual(["a/y"]);
  expect(tab().active).toBe(1);
  useApp.getState().undo();
  expect([tab().rows, tab().cols]).toEqual([1, 1]);
  expect(sigsOf(0)).toEqual(["a/x", "a/y"]);
});

test("LY4.1 Copy to + New plot keeps the line; a full row of columns goes below; nine plots: refused", () => {
  grid(1, 1, [plotOf("P", ["a/x"])]);
  actions.lineToNewPlot(idOf("P"), "a/x", true);
  expect(sigsOf(0)).toEqual(["a/x"]);
  expect(sigsOf(1)).toEqual(["a/x"]);
  grid(8, 1, Array.from({ length: 8 }, (_, k) => plotOf(`P${k}`, ["a/x"])));
  actions.lineToNewPlot(idOf("P0"), "a/x", true);
  expect([tab().rows, tab().cols]).toEqual([9, 1]);
  expect(sigsOf(1)).toEqual(["a/x"]);
  grid(1, 9, Array.from({ length: 9 }, (_, k) => plotOf(`P${k}`, ["a/x"])));
  expect(actions.lineToNewPlot(idOf("P0"), "a/x")).toBe(false);
  expect(tab().plots.length).toBe(9);
});

/* ---- 2: Show all for one plot ------------------------------------------------------------------- */

test("LY4.2 Show all on one plot: only its zoom goes when its X is not linked; linked - the tab's together", () => {
  grid(1, 2, [plotOf("P", ["a/x"]), plotOf("Q", ["a/y"])], { linkX: false });
  const [p, q] = [idOf("P"), idOf("Q")];
  useApp.setState({ ranges: { [p]: [1, 2], [q]: [3, 4] }, yRanges: { [p]: [0, 1], [q]: [0, 2] } });
  actions.resetPlotZoom(p);
  expect(useApp.getState().ranges).toEqual({ [q]: [3, 4] });
  expect(useApp.getState().yRanges).toEqual({ [q]: [0, 2] });
  grid(1, 2, [plotOf("P", ["a/x"]), plotOf("Q", ["a/y"])], { linkX: true });
  const t = tab();
  useApp.setState({ ranges: { [t.id]: [1, 2] }, yRanges: { [idOf("Q")]: [0, 2] } });
  actions.resetPlotZoom(idOf("P"));
  expect(useApp.getState().ranges).toEqual({});
  expect(useApp.getState().yRanges).toEqual({});
});

/* ---- 4: a recording's lines out of this tab only ---------------------------------------------- */

test("LY4.4 Clear > lines in this tab only: the other tab keeps them; one Undo", async () => {
  reset([run("a", ["x"]), run("b", ["x"])]);
  useApp.getState().commit((ws) => {
    ws.tabs[0].plots = [plotOf("P", ["a/x", "b/x"])];
    ws.tabs.push({ ...structuredClone(ws.tabs[0]), id: "t2", plots: [plotOf("Q", ["a/x"])] });
    return ws;
  });
  useApp.setState({ past: [] });
  const item = clearFileItem("a").items!.find((x) => x.label.includes("this tab"))!;
  expect(item.label).toContain("(1)");
  item.run();
  await new Promise((r) => setTimeout(r, 0));
  const ws = useApp.getState().ws;
  expect(ws.tabs[0].plots[0].signals.map((s) => s.sig)).toEqual(["b/x"]);
  expect(ws.tabs[1].plots[0].signals.map((s) => s.sig)).toEqual(["a/x"]);
  expect(useApp.getState().past.length).toBe(1);
  useApp.getState().undo();
  expect(useApp.getState().ws.tabs[0].plots[0].signals.map((s) => s.sig)).toEqual(["a/x", "b/x"]);
});

/* ---- 5: closing a file says what went ---------------------------------------------------------- */

test("LY4.5 the count of a file's lines and plots; the workspace retargeted to the file opened again", async () => {
  const { linesOfRun, retargetRun } = await import("./files");
  reset([run("a1b2c3d4", ["x", "y"]), run("b", ["x"])]);
  grid(1, 2, [plotOf("P", ["a1b2c3d4/x", "b/x"]), { ...plotOf("Q", ["a1b2c3d4/y"]), xSignal: "a1b2c3d4/x" }]);
  expect(linesOfRun(useApp.getState().ws, "a1b2c3d4")).toEqual({ lines: 3, plots: 2 });
  const ws = retargetRun(useApp.getState().ws, "a1b2c3d4", "ffff0000");
  expect(ws.tabs[0].plots[0].signals.map((s) => s.sig)).toEqual(["ffff0000/x", "b/x"]);
  expect(ws.tabs[0].plots[1].xSignal).toBe("ffff0000/x");
});

/* ---- 6: show B instead of A -------------------------------------------------------------------- */

test("LY4.6 B instead of A: the same signal of B (a unit after the name too), a signal B lacks stays A's, one Undo", () => {
  reset([run("a", ["Roll", "Pitch", "Yaw"], { tag: "A", color: "#0072B2" }), run("b", ["Roll [deg]", "Pitch"], { tag: "B", color: "#D55E00" }),
    run("c", ["Roll"], { tag: "C", color: "#009E73" })]);
  grid(1, 2, [plotOf("P", ["a/Roll", "a/Pitch", "a/Yaw"]), plotOf("Q", ["a/Roll", "c/Roll"])]);
  const r = actions.showRecordingInstead([idOf("P"), idOf("Q")], "a", "b");
  expect(r).toEqual({ swapped: 3, kept: 1 });
  expect(sigsOf(0)).toEqual(["b/Roll [deg]", "b/Pitch", "a/Yaw"]);
  expect(sigsOf(1)).toEqual(["b/Roll [deg]", "c/Roll"]);
  // Q shows two recordings: coloured by recording (B's colour); P: by name - Roll keeps its colour
  expect(tab().plots[1].signals[0].color).toBe("#D55E00");
  expect(useApp.getState().past.length).toBe(1);
  useApp.getState().undo();
  expect(sigsOf(0)).toEqual(["a/Roll", "a/Pitch", "a/Yaw"]);
});

test("LY4.6 a line B already shows is not drawn twice; nothing to swap - no Undo step", () => {
  reset([run("a", ["x"]), run("b", ["x"])]);
  grid(1, 1, [plotOf("P", ["a/x", "b/x"])]);
  actions.showRecordingInstead([idOf("P")], "a", "b");
  expect(sigsOf(0)).toEqual(["b/x"]);
  useApp.setState({ past: [] });
  expect(actions.showRecordingInstead([idOf("P")], "a", "b")).toEqual({ swapped: 0, kept: 0 });
  expect(useApp.getState().past.length).toBe(0);
});

/* ---- 7: show / hide a recording everywhere --------------------------------------------------- */

test("LY4.7 a hidden recording's lines (and its X axis) are left out of what is drawn; UI only - no Undo step", async () => {
  const { shownPlot } = await import("./store");
  const { plotSpec } = await import("./plotSpec");
  reset([run("a", ["x"]), run("b", ["x"])]);
  grid(1, 2, [plotOf("P", ["a/x", "b/x"]), { ...plotOf("Q", ["a/x"]), mode: "xy", xSignal: "b/x" }]);
  const runs = useApp.getState().runs;
  const [p, q] = tab().plots;
  expect(shownPlot(p, runs, [])).toBe(p);
  actions.toggleRecHidden("b");
  expect(useApp.getState().hiddenRecs).toEqual(["b"]);
  expect(useApp.getState().past.length).toBe(0);
  expect(shownPlot(p, runs, ["b"]).signals.map((s) => s.sig)).toEqual(["a/x"]);
  expect(shownPlot(q, runs, ["b"]).signals).toEqual([]);
  expect(plotSpec(tab(), p, 0, "Plot {n}").signals.map((s) => s.id)).toEqual(["a/x"]);   // reports / pictures: as on screen
  actions.toggleRecHidden("b");
  expect(useApp.getState().hiddenRecs).toEqual([]);
});

/* ---- 8: the recordings' order - who is A ------------------------------------------------------- */

test("LY4.8 a recording moved first: the backend's new marks, the plots recoloured by the rule, one Undo", async () => {
  const { vi } = await import("vitest");
  const { api } = await import("./api");
  const { movedOrder, moveRecording } = await import("./recOrder");
  expect(movedOrder(["a", "b", "c"], "c", 0)).toEqual(["c", "a", "b"]);
  expect(movedOrder(["a", "b", "c"], "a", 2)).toEqual(["b", "c", "a"]);
  const A = "#0072B2", B = "#D55E00";
  reset([run("a", ["x"], { tag: "A", color: A }), run("b", ["x"], { tag: "B", color: B })]);
  grid(1, 1, [{ ...newPlot(), title: "P", signals: [line("a/x", A), line("b/x", B)] }]);
  const spy = vi.spyOn(api, "putRunOrder").mockResolvedValue({ changed: true,
    runs: [run("b", ["x"], { tag: "A", color: A }), run("a", ["x"], { tag: "B", color: B })] });
  await moveRecording("b", 0);
  expect(spy).toHaveBeenCalledWith(["b", "a"]);
  expect(useApp.getState().ws.recordingOrder).toEqual(["b", "a"]);
  expect(tab().plots[0].signals.map((s) => s.color)).toEqual([B, A]);      // a/x now B's colour, b/x A's
  useApp.getState().undo();
  expect(useApp.getState().ws.recordingOrder).toEqual(["a", "b"]);         // the watcher tells the backend this order
  expect(tab().plots[0].signals.map((s) => s.color)).toEqual([A, B]);
  spy.mockRestore();
});

/* ---- 9: a plot over a whole row or column --------------------------------------------------------- */

const named = (cells: string[]) => cells.map((c) => (c && c === c.toUpperCase() ? plotOf(c, ["a/x"]) : { ...newPlot(), title: c }));

test("LY4.9 gridCells: a span shows over blank cells only - never hides a plot", async () => {
  const { gridCells } = await import("./store");
  const ps = named(["A", "", "C", "D"]);
  ps[0].colSpan = 2;
  expect(gridCells({ rows: 2, cols: 2, plots: ps }).cells.map((x) => [x.i, x.rs, x.cs])).toEqual([[0, 1, 2], [2, 1, 1], [3, 1, 1]]);
  ps[1] = plotOf("B", ["a/x"]);                       // a plot in the covered cell: the span is not drawn
  expect(gridCells({ rows: 2, cols: 2, plots: ps }).cells.length).toBe(4);
  const old = named(["A", "B"]);                      // an old session: no spans - every plot its cell
  expect(gridCells({ rows: 1, cols: 2, plots: old }).cells.map((x) => x.i)).toEqual([0, 1]);
});

test("LY4.9 Take the whole row / column (empty plots there go), Back to one cell; one Undo each", async () => {
  const { canSpan } = await import("./store/actions/layout");
  grid(2, 2, named(["A", "b", "C", "D"]));
  expect(canSpan(tab(), 0, "row")).toBe(true);
  expect(canSpan(tab(), 0, "col")).toBe(false);       // C has lines
  expect(actions.spanPlot(idOf("A"), "row")).toBe(true);
  expect(tab().plots[0].colSpan).toBe(2);
  expect(tab().plots[1].title).toBe("");             // the empty plot "b" went
  expect(canSpan(tab(), 0, "one")).toBe(true);
  actions.spanPlot(idOf("A"), "one");
  expect(tab().plots[0].colSpan).toBeUndefined();
  useApp.getState().undo(); useApp.getState().undo();
  expect(tab().plots.map((p) => p.title)).toEqual(["A", "b", "C", "D"]);
  grid(2, 2, named(["A", "B", "c", "D"]));
  actions.spanPlot(idOf("D"), "col");                 // D (bottom right) over the right column: its cell is the top one?
  expect(canSpan(tab(), 1, "col")).toBe(false);
  grid(2, 2, named(["A", "b", "C", "D"]));
  actions.spanPlot(idOf("D"), "col");
  expect(tab().plots[1].title).toBe("D");
  expect(tab().plots[1].rowSpan).toBe(2);
});

test("LY4.9 remove in a grid with a span: the neighbour takes the cell, else the cells are left empty", async () => {
  const p = named(["A", "", "B", "C", "D", "E"]); p[0].colSpan = 2;
  grid(2, 3, p);
  actions.removePlot(idOf("C"));                       // D, beside it in its row, takes its cell
  expect(tab().plots.map((x) => x.title)).toEqual(["A", "", "B", "D", "", "E"]);
  expect([tab().plots[0].colSpan, tab().plots[3].colSpan]).toEqual([2, 2]);
  actions.removePlot(idOf("D"));                       // two cells wide: nobody takes them, they are left empty
  expect([tab().rows, tab().cols]).toEqual([2, 3]);
  expect(tab().plots.map((x) => x.title)).toEqual(["A", "", "B", "", "", "E"]);
  useApp.getState().undo();
  expect(tab().plots.map((x) => x.title)).toEqual(["A", "", "B", "D", "", "E"]);
});

test("LY4.9 columns every plot spans whole become one: 2 x 2 with a row across, minus one of the other row -> 2 x 1", async () => {
  const p = named(["A", "", "C", "D"]); p[0].colSpan = 2;
  grid(2, 2, p);
  actions.removePlot(idOf("C"));
  expect([tab().rows, tab().cols]).toEqual([2, 1]);
  expect(tab().plots.map((x) => x.title)).toEqual(["A", "D"]);
  expect(tab().plots.map((x) => x.colSpan)).toEqual([undefined, undefined]);
  actions.removePlot(idOf("D"));
  expect([tab().rows, tab().cols, tab().plots[0].title]).toEqual([1, 1, "A"]);
});

test("LY4.9 a change of layout keeps a span that fits, shrinks one that does not; a column added inside a span widens it", async () => {
  const { remapGrid } = await import("./store/actions/layout");
  const p = named(["A", "", "C", "D"]); p[0].colSpan = 2;
  const kept = remapGrid(p, 2, 2, 3, 2).plots;
  expect(kept[0].colSpan).toBe(2);
  const shrunk = remapGrid(p, 2, 2, 2, 1).plots;
  expect(shrunk[0].colSpan).toBeUndefined();
  expect(shrunk.map((x) => x.title)).toEqual(["A", "C"]);   // D found no cell: dropped and counted
  grid(2, 2, structuredClone(p));
  actions.addPlotNextTo(idOf("C"), "beside");
  expect([tab().rows, tab().cols]).toEqual([2, 3]);
  expect(tab().plots[0].colSpan).toBe(3);
});

test("LY4.9 swapping plots keeps the big cell in its place; Ctrl+Shift+arrow steps past a span", () => {
  const p = named(["A", "", "C", "D"]); p[0].colSpan = 2;
  grid(2, 2, p);
  actions.swapPlots(0, 2);
  expect(tab().plots.map((x) => x.title)).toEqual(["C", "", "A", "D"]);
  expect(tab().plots[0].colSpan).toBe(2);
  expect(tab().plots[2].colSpan).toBeUndefined();
  useApp.setState({ ws: { ...useApp.getState().ws, tabs: [{ ...tab(), active: 0 }] } });
  expect(actions.moveActivePlot("down")).toBe(true);   // the plot under the span's first column
  expect(tab().plots[2].title).toBe("C");
});

test("LY4.9 a template keeps the cells under a span (cover) and the span itself", async () => {
  const { templateFromTabs } = await import("./templates");
  const p = named(["A", "", "C", "D"]); p[0].colSpan = 2;
  grid(2, 2, p);
  const tt = templateFromTabs([tab()], "t").template.tabs![0];
  expect(tt.plots.map((x) => [x.title, x.colSpan ?? 1, !!x.cover])).toEqual([["A", 2, false], ["", 1, true], ["C", 1, false], ["D", 1, false]]);
});

/* ---- 10: several plots at once ------------------------------------------------------------------------- */

test("LY4.10 the selection: Ctrl adds / takes out (the active plot joins), Shift a range in reading order, plain clears", async () => {
  const { nextPlotSel } = await import("./store");
  const order = ["p1", "p2", "p3", "p4"];
  expect(nextPlotSel([], order, "p1", "p3", "ctrl")).toEqual(["p1", "p3"]);
  expect(nextPlotSel(["p1", "p3"], order, "p1", "p2", "ctrl")).toEqual(["p1", "p2", "p3"]);
  expect(nextPlotSel(["p1", "p3"], order, "p1", "p3", "ctrl")).toEqual(["p1"]);
  expect(nextPlotSel([], order, "p4", "p2", "shift")).toEqual(["p2", "p3", "p4"]);
  expect(nextPlotSel(["p1", "p2"], order, "p1", "p4", "plain")).toEqual([]);
});

test("LY4.10 remove three selected plots / clear two - one Undo each; move several to a new tab", () => {
  grid(2, 2, named(["A", "B", "C", "D"]));
  actions.removePlots([idOf("A"), idOf("B"), idOf("D")]);
  expect(tab().plots.filter((p) => p.title).map((p) => p.title)).toEqual(["C"]);
  expect(useApp.getState().past.length).toBe(1);
  useApp.getState().undo();
  expect(tab().plots.map((p) => p.title)).toEqual(["A", "B", "C", "D"]);
  actions.clearPlots([idOf("A"), idOf("C")]);
  expect(tab().plots.map((p) => p.signals.length)).toEqual([0, 1, 0, 1]);
  useApp.getState().undo();
  expect(tab().plots.map((p) => p.signals.length)).toEqual([1, 1, 1, 1]);
  actions.movePlotsToTab([idOf("B"), idOf("D")], "new");
  const ws = useApp.getState().ws;
  expect(ws.tabs.length).toBe(2);
  expect(ws.tabs[1].plots.map((p) => p.title)).toEqual(["B", "D"]);
  expect(ws.tabs[0].plots.map((p) => p.title)).toEqual(["A", "", "C", ""]);
  useApp.getState().undo();
  expect(useApp.getState().ws.tabs.length).toBe(1);
});

test("US-1: a filter of a line on the right axis goes on the right axis with it; a derivative (another size) does not", async () => {
  const { actions, activeTab, useApp } = await import("./store");
  const { reset, run, sig } = await import("./test/fixtures");
  const drv = run("derived", [], { format: "derived", signals: [
    sig("derived", "lowpass(Pressure)", { op: "lowpass", sources: ["a/Pressure"], params: { cutoff: 10 } }),
    sig("derived", "derivative(Pressure)", { op: "derivative", sources: ["a/Pressure"] }),
    sig("derived", "lowpass(Speed)", { op: "lowpass", sources: ["a/Speed"] }),
  ] });
  reset([run("a", ["Speed", "Pressure"]), drv]);
  useApp.getState().commit((ws) => {
    ws.tabs[0].plots[0].signals = [{ sig: "a/Speed", color: "#000000", width: 1, scale: 1, offset: 0 }, { sig: "a/Pressure", color: "#111111", width: 1, scale: 1, offset: 0, axis: "right" }];
    return ws;
  });
  actions.addSignal("derived/lowpass(Pressure)");
  actions.addSignal("derived/derivative(Pressure)");
  actions.addSignals(["derived/lowpass(Speed)"]);
  const axes = Object.fromEntries(activeTab(useApp.getState().ws).plots[0].signals.map((s) => [s.sig, s.axis ?? "left"]));
  expect(axes).toMatchObject({ "derived/lowpass(Pressure)": "right", "derived/derivative(Pressure)": "left", "derived/lowpass(Speed)": "left" });
});
