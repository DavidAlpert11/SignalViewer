// LY (owner, 2026-12-16): remove a plot (LY1); a change of layout keeps every plot in its row and column (LY2)
import { beforeEach, expect, test } from "vitest";
import { actions, activeTab, newPlot, useApp, type Plot } from "./store";
import { gridWithout, layoutDrops, remapGrid } from "./store/actions/layout";
import { reset, run } from "./test/fixtures";

const lined = (title: string): Plot => ({ ...newPlot(), title, signals: [{ sig: "a/x", color: "#1F6FC5", width: 1.5, scale: 1, offset: 0 }] });
const empty = (title: string): Plot => ({ ...newPlot(), title });
/** the active tab as `rows` × `cols`, its plots named by `cells` ("A" has a line, "a" is empty, "" a nameless empty plot) */
function grid(rows: number, cols: number, cells: string[], extra: Record<string, unknown> = {}) {
  useApp.getState().commit((ws) => {
    Object.assign(ws.tabs[0], { rows, cols, active: 0, plots: cells.map((c) => (c && c === c.toUpperCase() ? lined(c) : empty(c))), ...extra });
    return ws;
  });
  useApp.setState({ past: [], future: [], toasts: [] });
}
const tab = () => activeTab(useApp.getState().ws);
const shape = () => [tab().rows, tab().cols];
const names = () => tab().plots.map((p) => p.title);
const idOf = (title: string) => tab().plots.find((p) => p.title === title)!.id;

beforeEach(() => reset([run("a", ["x"])]));

/* ---- LY1: remove this plot ----------------------------------------------------------------------- */

test("LY1 one column: 3 x 1 minus the middle -> 2 x 1, the sizes of the rows left kept", () => {
  grid(3, 1, ["A", "B", "C"], { rowSizes: [2, 1, 3] });
  actions.removePlot(idOf("B"));
  expect(shape()).toEqual([2, 1]);
  expect(names()).toEqual(["A", "C"]);
  expect(tab().rowSizes).toEqual([2, 3]);
});

test("LY1 one row: 1 x 3 minus the first -> 1 x 2", () => {
  grid(1, 3, ["A", "B", "C"]);
  actions.removePlot(idOf("A"));
  expect(shape()).toEqual([1, 2]);
  expect(names()).toEqual(["B", "C"]);
});

test("LY1 / LY4 2 x 2 all with lines, minus one -> the plot left in its row takes the whole row (owner, 2026-12-16)", () => {
  grid(2, 2, ["A", "B", "C", "D"]);
  actions.removePlot(idOf("B"));
  expect(shape()).toEqual([2, 2]);
  expect(names()).toEqual(["A", "", "C", "D"]);
  expect(tab().plots[0].colSpan).toBe(2);
  grid(2, 2, ["A", "B", "C", "D"]);
  actions.removePlot(idOf("A"));                      // the neighbour on the right moves into the row's first cell
  expect(names()).toEqual(["B", "", "C", "D"]);
  expect(tab().plots[0].colSpan).toBe(2);
});

test("LY1 2 x 2: the rest of its row empty -> the row goes, the other row keeps its columns", () => {
  grid(2, 2, ["A", "b", "C", "D"]);
  actions.removePlot(idOf("A"));
  expect(shape()).toEqual([1, 2]);
  expect(names()).toEqual(["C", "D"]);
});

test("LY1 2 x 2: the rest of its column empty (its row not) -> the column goes", () => {
  grid(2, 2, ["A", "B", "c", "D"]);
  actions.removePlot(idOf("A"));
  expect(shape()).toEqual([2, 1]);
  expect(names()).toEqual(["B", "D"]);
});

test("LY1 / LY4 3 x 3 full, minus the centre -> its row's neighbour takes the cell, nothing else moves", () => {
  grid(3, 3, ["A", "B", "C", "D", "E", "F", "G", "H", "I"]);
  actions.removePlot(idOf("E"));
  expect(shape()).toEqual([3, 3]);
  expect(names()).toEqual(["A", "B", "C", "D", "", "F", "G", "H", "I"]);
  expect(tab().plots[3].colSpan).toBe(2);
  expect(tab().plots[4].signals).toEqual([]);
});

test("LY1 the last plot of a tab -> an empty plot stays (a tab is never without a plot)", () => {
  grid(1, 1, ["A"]);
  const id = idOf("A");
  actions.removePlot(id);
  expect(shape()).toEqual([1, 1]);
  expect(tab().plots).toHaveLength(1);
  expect(tab().plots[0].id).not.toBe(id);
  expect(tab().plots[0].signals).toEqual([]);
});

test("LY1 one Undo brings the plot back with its lines, axes and place; the toast offers it", () => {
  grid(2, 2, ["A", "B", "C", "D"], { colSizes: [2, 1] });
  useApp.getState().commit((ws) => { ws.tabs[0].plots[1].ylim = [0, 5]; return ws; });
  const before = structuredClone(tab());
  actions.removePlot(idOf("B"));
  expect(useApp.getState().toasts.at(-1)?.action).toBeTruthy();
  useApp.getState().undo();
  expect(tab()).toEqual(before);
});

test("LY1 the selected line, the legend selection and an open dialog on the removed plot are let go; others stay", () => {
  grid(1, 2, ["A", "B"]);
  const a = idOf("A"), b = idOf("B");
  useApp.setState({ selected: { plotId: a, sig: "a/x" }, multi: [{ plotId: a, sig: "a/x" }, { plotId: b, sig: "a/x" }], axisDialog: a });
  actions.removePlot(a);
  const s = useApp.getState();
  expect(s.selected).toBeNull();
  expect(s.multi).toEqual([{ plotId: b, sig: "a/x" }]);
  expect(s.axisDialog).toBeNull();
});

test("LY1 the active plot: another plot stays active; the removed one hands over to the cell where it was", () => {
  grid(1, 3, ["A", "B", "C"]);
  useApp.setState({ ws: { ...useApp.getState().ws, tabs: [{ ...tab(), active: 2 }] } });
  actions.removePlot(idOf("A"));
  expect(names()[tab().active]).toBe("C");
  actions.removePlot(idOf("C"));
  expect(names()[tab().active]).toBe("B");
});

test("LY1 gridWithout is pure (the tab it reads is not changed)", () => {
  grid(2, 2, ["A", "B", "C", "D"]);
  const t0 = structuredClone(tab());
  gridWithout(tab(), 0);
  expect(tab()).toEqual(t0);
});

/* ---- LY2: a change of layout keeps every plot in its row and column -------------------------------- */

test("LY2 3 x 1 -> 3 x 2: the three stay in the first column, the new column is empty", () => {
  grid(3, 1, ["A", "B", "C"]);
  actions.setLayout(3, 2);
  expect(names()).toEqual(["A", "", "B", "", "C", ""]);
});

test("LY2 2 x 2 -> 2 x 3 keeps the 2 x 2 block; -> 3 x 3 too", () => {
  grid(2, 2, ["A", "B", "C", "D"]);
  actions.setLayout(2, 3);
  expect(names()).toEqual(["A", "B", "", "C", "D", ""]);
  actions.setLayout(3, 3);
  expect(names()).toEqual(["A", "B", "", "C", "D", "", "", "", ""]);
});

test("LY2 3 x 2 -> 3 x 1: the first column stays; the second column's plots with lines go to free cells, else are removed with Undo", () => {
  grid(3, 2, ["A", "B", "c", "D", "e", "f"]);
  actions.setLayout(3, 1);
  // B and D lose their cells; the empty plots c and e give theirs, and B stays above D
  expect(names()).toEqual(["A", "B", "D"]);
  expect(useApp.getState().toasts).toHaveLength(0);
});

test("LY2 a plot with lines that finds no cell is counted, the toast offers Undo, and Undo brings the grid back", () => {
  grid(2, 2, ["A", "B", "C", "D"]);
  expect(layoutDrops(tab(), 1, 2)).toBe(2);
  actions.setLayout(1, 2);
  expect(names()).toEqual(["A", "B"]);
  expect(useApp.getState().toasts.at(-1)?.action).toBeTruthy();
  useApp.getState().undo();
  expect(names()).toEqual(["A", "B", "C", "D"]);
});

test("LY2 a line turned the other way: 3 x 1 -> 1 x 3 keeps the order (each goes to the free cell nearest it)", () => {
  grid(3, 1, ["A", "B", "C"]);
  actions.setLayout(1, 3);
  expect(names()).toEqual(["A", "B", "C"]);
});

test("LY2 2 x 2 -> 3 x 1: the first column stays; of the second, the plot nearest the new cell takes it", () => {
  grid(2, 2, ["A", "B", "C", "D"]);
  actions.setLayout(3, 1);
  expect(names()).toEqual(["A", "C", "D"]);       // D (bottom right) is nearer the bottom cell than B
  expect(useApp.getState().toasts.at(-1)?.text).toMatch(/1/);
});

test("LY2 empty plots without a cell just go (no toast); the active plot keeps being active", () => {
  grid(2, 2, ["A", "b", "C", "d"]);
  useApp.setState({ ws: { ...useApp.getState().ws, tabs: [{ ...tab(), active: 2 }] } });
  actions.setLayout(2, 1);
  expect(names()).toEqual(["A", "C"]);
  expect(names()[tab().active]).toBe("C");
  expect(useApp.getState().toasts).toHaveLength(0);
});

test("US-1 the layout grows under a plot with lines: the first new empty plot becomes the active one; an empty active plot stays", () => {
  grid(1, 1, ["A"]);
  actions.setLayout(2, 1);
  expect(names()).toEqual(["A", ""]);
  expect(tab().active).toBe(1);
  actions.setLayout(1, 1);
  expect(tab().active).toBe(0);
  grid(1, 1, ["a"]);
  actions.setLayout(2, 2);
  expect(tab().active).toBe(0);
  grid(3, 1, ["A", "B", "C"]);
  actions.setLayout(3, 2);
  expect(tab().active).toBe(1);
});

test("LY2 remapGrid from 1 x 1 grows as before (the first plot stays first)", () => {
  const a = lined("A");
  const m = remapGrid([a], 1, 1, 2, 2);
  expect(m.plots[0]).toBe(a);
  expect(m.plots).toHaveLength(4);
  expect(m.dropped).toBe(0);
});

/* ---- LY3: an empty plot beside / below; one recording's lines out of a plot ------------------------------ */

test("LY3 an empty plot beside: a new column after the plot's column, the others keep row and column, it is active", () => {
  grid(2, 2, ["A", "B", "C", "D"], { colSizes: [2, 1] });
  expect(actions.addPlotNextTo(idOf("A"), "beside")).toBe(true);
  expect(shape()).toEqual([2, 3]);
  expect(names()).toEqual(["A", "", "B", "C", "", "D"]);
  expect(tab().colSizes).toEqual([2, 2, 1]);
  expect(tab().active).toBe(1);
  useApp.getState().undo();
  expect(names()).toEqual(["A", "B", "C", "D"]);
});

test("LY3 an empty plot below: a new row after the plot's row; refused past nine plots", () => {
  grid(1, 2, ["A", "B"]);
  actions.addPlotNextTo(idOf("B"), "below");
  expect(shape()).toEqual([2, 2]);
  expect(names()).toEqual(["A", "B", "", ""]);
  expect(tab().active).toBe(3);
  grid(3, 3, ["A", "B", "C", "D", "E", "F", "G", "H", "I"]);
  expect(actions.addPlotNextTo(idOf("E"), "beside")).toBe(false);
  expect(shape()).toEqual([3, 3]);
});

test("LY3 one recording's lines out of one plot; the other recording's stay, other plots untouched", () => {
  reset([run("a", ["x"]), run("b", ["x"])]);
  const line = (sig: string) => ({ sig, color: "#1F6FC5", width: 1.5, scale: 1, offset: 0 });
  useApp.getState().commit((ws) => {
    Object.assign(ws.tabs[0], { rows: 1, cols: 2, plots: [{ ...newPlot(), title: "P", signals: [line("a/x"), line("b/x")] }, { ...newPlot(), title: "Q", signals: [line("b/x")] }] });
    return ws;
  });
  actions.removeRecordingFromPlot(idOf("P"), ["b"]);
  expect(tab().plots[0].signals.map((s) => s.sig)).toEqual(["a/x"]);
  expect(tab().plots[1].signals.map((s) => s.sig)).toEqual(["b/x"]);
});
