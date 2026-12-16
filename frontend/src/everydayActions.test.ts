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
