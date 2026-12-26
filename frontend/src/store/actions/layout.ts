/* Tabs and the plot grid: add / close / move tabs, layout, linked axes, sizes. Through commit. */
import { translate } from "../../i18n";
import { MAX_PLOTS, clone, newPlot, newTab, uid, type Plot, type Tab, type Workspace } from "../model";
import { activeTab, carried, colorLines, coveredCells, gridCells, plotHasContent, rangeKey } from "../selectors";
import { useApp } from "../state";
import { viewActions } from "./view";

/** L10: a plot dragged by its handle carries its id under this type (also PLOT_MIME, its index, for N2's swap) */
export const PLOT_ID_MIME = "application/x-sv-plot-id";
/** L10: where a plot is (its tab and cell), or null. */
function findPlotIn(ws: Workspace, plotId: string): { tab: Tab; i: number } | null {
  for (const tab of ws.tabs) { const i = tab.plots.findIndex((p) => p.id === plotId); if (i >= 0) return { tab, i }; }
  return null;
}
const isEmpty = (p: Plot) => !plotHasContent(p) && !p.xSignal;
/** L10: the kind of content a plot holds, for merging: time / XY lines, or the objects of a map / 3D view. */
export const mergeKind = (p: Plot) => (p.mode === "geo" || p.mode === "3d" ? "objects" : p.mode === "xy" ? "xy" : (p.mode ?? "time") === "time" ? "time" : p.mode);
/** L10: the grid a full tab grows to for one more plot (a column while it is not wider than tall, else a
 *  row), within MAX_PLOTS; null when it cannot. */
function grown(tab: Tab): { rows: number; cols: number } | null {
  const r = Math.max(1, tab.rows), c = Math.max(1, tab.cols);
  if (c <= r && r * (c + 1) <= MAX_PLOTS) return { rows: r, cols: c + 1 };
  if ((r + 1) * c <= MAX_PLOTS) return { rows: r + 1, cols: c };
  if (r * (c + 1) <= MAX_PLOTS) return { rows: r, cols: c + 1 };
  return null;
}
/** L10: can `tab` take one more plot - an empty cell (`cell` first), or by growing? */
function hasRoom(tab: Tab, cell?: number): boolean {
  const cov = coveredCells(tab);                    // LY4: a cell under another plot's span is not free
  return (cell !== undefined && !!tab.plots[cell] && !cov.has(cell) && isEmpty(tab.plots[cell])) || tab.plots.some((p, k) => !cov.has(k) && isEmpty(p)) || !!grown(tab);
}
/** L10: put `plot` into `tab` (`cell` when empty, else the first empty cell, else after growing the grid,
 *  every old plot keeping its row and column); returns its index. Assumes hasRoom. */
function placeIn(tab: Tab, plot: Plot, cell?: number): number {
  const cov = coveredCells(tab);
  let k = cell !== undefined && tab.plots[cell] && !cov.has(cell) && isEmpty(tab.plots[cell]) ? cell : tab.plots.findIndex((p, n) => !cov.has(n) && isEmpty(p));
  if (k < 0) {
    const g = grown(tab)!;
    const old = tab.plots, c0 = Math.max(1, tab.cols);
    tab.plots = Array.from({ length: g.rows * g.cols }, (_, n) => {
      const row = Math.floor(n / g.cols), col = n % g.cols;
      return col < c0 ? old[row * c0 + col] ?? newPlot() : newPlot();
    });
    tab.rows = g.rows; tab.cols = g.cols; tab.rowSizes = undefined; tab.colSizes = undefined;
    k = tab.plots.findIndex((p, n) => isEmpty(p) && !old.includes(p) && n >= 0);
  }
  tab.plots[k] = plot;
  return k;
}
/* LY (owner, 2026-12-16): plots keep their place on the screen when the grid changes. A cell's place is its centre
   in the grid drawn as a unit square, so a 3 × 1 grid's middle plot and a 1 × 3 grid's middle plot are at the same
   place; how far a plot moves is the distance between its old and its new centre. */
const centre = (k: number, rows: number, cols: number): [number, number] => [((k % cols) + 0.5) / cols, (Math.floor(k / cols) + 0.5) / rows];
const dist = (a: [number, number], b: [number, number]) => Math.hypot(a[0] - b[0], a[1] - b[1]);

/** LY2: the plots of a `rows` × `cols` grid laid into `rows2` × `cols2` by their ROW and COLUMN, not by their order:
 *  a plot whose row and column are in the new grid stays there (3 × 1 → 3 × 2 keeps the first column, 2 × 2 → 2 × 3
 *  the 2 × 2 block). Plots with lines whose cell is gone go to free cells (new, or an empty plot's): the nearest
 *  (plot, free cell) pairs first decide which plots find a cell and which cells are used, and the plots fill those
 *  cells in their reading order; one that finds none is dropped and counted (`dropped`). Empty plots whose
 *  cell is gone just go. New cells get new empty plots. Only a CHANGE of layout uses this; a saved tab is read as
 *  it was written (its plots in reading order). */
export function remapGrid(plots: Plot[], rows: number, cols: number, rows2: number, cols2: number): { plots: Plot[]; dropped: number } {
  const cells: (Plot | null)[] = Array(rows2 * cols2).fill(null);
  const out: { p: Plot; at: [number, number] }[] = [];
  const { by } = gridCells({ rows, cols, plots });
  plots.forEach((p, k) => {
    const r = Math.floor(k / cols), c = k % cols;
    if (by[k] !== undefined && by[k] !== k) return;               // LY4: a cell under a span - it goes with the span
    if (r < rows2 && c < cols2) {
      // LY4: a span the new grid still holds stays; otherwise the plot shrinks to its first cell
      if (((p.rowSpan ?? 1) > 1 || (p.colSpan ?? 1) > 1) && (r + (p.rowSpan ?? 1) > rows2 || c + (p.colSpan ?? 1) > cols2)) p = { ...p, rowSpan: undefined, colSpan: undefined };
      cells[r * cols2 + c] = p;
    } else if (!isEmpty(p)) out.push({ p, at: centre(k, rows, cols) });
  });
  const cov = coveredCells({ rows: rows2, cols: cols2, plots: cells.map((p) => p ?? newPlot()) });
  const free = cells.map((p, k) => ((!p || isEmpty(p)) && !cov.has(k) ? k : -1)).filter((k) => k >= 0);
  const pairs = out.flatMap((o, i) => free.map((k) => ({ i, k, d: dist(o.at, centre(k, rows2, cols2)) })))
    .sort((a, b) => a.d - b.d || a.i - b.i || a.k - b.k);
  const placed = new Set<number>(), taken = new Set<number>();
  for (const { i, k } of pairs) {
    if (placed.has(i) || taken.has(k)) continue;
    placed.add(i); taken.add(k);
  }
  // the nearest pairs chose WHICH plots find a cell and WHICH cells they take; they fill them in their reading order
  // (3 × 2 → 3 × 1: B above D stays above it)
  const ks = [...taken].sort((a, b) => a - b);
  [...placed].sort((a, b) => a - b).forEach((i, n) => { cells[ks[n]] = out[i].p; });
  return { plots: cells.map((p) => p ?? newPlot()), dropped: out.length - placed.size };
}

/** LY2: how many plots with lines a change of the active tab's layout to `rows` × `cols` would remove (the layout
 *  chooser says so before the click). */
export function layoutDrops(tab: Tab, rows: number, cols: number): number {
  if (rows * cols > MAX_PLOTS) return 0;
  return remapGrid(tab.plots, Math.max(1, tab.rows), Math.max(1, tab.cols), rows, cols).dropped;
}

/** LY1: the grid without the plot in cell `i`, every other plot kept where it was as far as the grids allow:
 *   - the tab's only plot: a new empty plot takes its place (a tab always has a plot);
 *   - one row or one column (1 × N, N × 1): the cell goes, the line is one shorter (3 × 1 → 2 × 1);
 *   - no other plot with lines in its row: the row goes (2 × 2 → 1 × 2), else the same for its column;
 *   - else: the grid that holds exactly the plots left, filled in reading order, when that moves them less (the sum
 *     of their moves) than one empty cell costs (1, the side of the grid): 2 × 2 → 3 × 1 (moves 0.88; 1 × 3 is as
 *     far - rows win, the plots share their time axis); else (2 × 3, 3 × 3...) its cell is left as an empty plot and
 *     nothing else moves.
 *  The sizes of the rows / columns that stay are kept when a line goes. Returns the new grid and the active cell. */
export function gridWithout(tab: Tab, i: number): Pick<Tab, "rows" | "cols" | "plots" | "rowSizes" | "colSizes" | "active"> {
  return collapsed(gridWithoutRaw(tab, i));
}

/** LY4: columns (rows) that every plot spans whole are one column (row): 1 x 2 with one plot across it is 1 x 1. */
function collapsed(g: ReturnType<typeof gridWithoutRaw>): ReturnType<typeof gridWithoutRaw> {
  const activeId = g.plots[g.active]?.id;
  let out = g;
  for (const dir of ["col", "row"] as const) {
    const t = { ...out } as Tab;
    const { cells } = gridCells(t);
    const n = dir === "col" ? t.cols : t.rows;
    if (n <= 1 || !cells.every((x) => (dir === "col" ? x.cs : x.rs) === n)) continue;
    // the first cell of each row (column): an anchor, or a cell under a span the other way
    const keep = dir === "col" ? t.plots.filter((_, k) => k % t.cols === 0) : t.plots.slice(0, t.cols);
    const plots = keep.map((q) => { const p = { ...q }; delete p[dir === "col" ? "colSpan" : "rowSpan"]; return p; });
    out = dir === "col" ? { ...out, cols: 1, plots, colSizes: undefined } : { ...out, rows: 1, plots, rowSizes: undefined };
  }
  if (out === g) return g;
  return { ...out, active: Math.max(0, out.plots.findIndex((p) => p.id === activeId)) };
}

function gridWithoutRaw(tab: Tab, i: number): Pick<Tab, "rows" | "cols" | "plots" | "rowSizes" | "colSizes" | "active"> {
  const R = Math.max(1, tab.rows), C = Math.max(1, tab.cols), plots = tab.plots;
  const r0 = Math.floor(i / C), c0 = i % C;
  const cut = (s: number[] | undefined, n: number, k: number) => (s && s.length === n ? s.filter((_, j) => j !== k) : undefined);
  const g = gridCells(tab);
  const spanning = g.cells.some((x) => x.rs > 1 || x.cs > 1);
  if (g.cells.length <= 1) return { rows: 1, cols: 1, plots: [newPlot()], rowSizes: undefined, colSizes: undefined, active: 0 };
  // LY4: a grid with spans - the neighbour takes the freed cell, or the cells left empty (whole empty lines go)
  if (spanning) return withoutSpanning(tab, i);
  const rest = plots.filter((_, k) => k !== i);
  const keep = (rows: number, cols: number, ps: Plot[], rowSizes?: number[], colSizes?: number[]) =>
    ({ rows, cols, plots: ps, rowSizes, colSizes, active: Math.min(i, ps.length - 1) });
  if (C === 1 || R === 1) return keep(C === 1 ? R - 1 : 1, C === 1 ? 1 : C - 1, rest, C === 1 ? cut(tab.rowSizes, R, r0) : tab.rowSizes, R === 1 ? cut(tab.colSizes, C, c0) : tab.colSizes);
  const inRow = plots.filter((p, k) => k !== i && Math.floor(k / C) === r0 && !isEmpty(p));
  if (!inRow.length) {
    const ps = plots.filter((_, k) => Math.floor(k / C) !== r0);
    return { ...keep(R - 1, C, ps, cut(tab.rowSizes, R, r0), tab.colSizes), active: Math.min(r0, R - 2) * C + c0 };
  }
  const inCol = plots.filter((p, k) => k !== i && k % C === c0 && !isEmpty(p));
  if (!inCol.length) {
    const ps = plots.filter((_, k) => k % C !== c0);
    return { ...keep(R, C - 1, ps, tab.rowSizes, cut(tab.colSizes, C, c0)), active: r0 * (C - 1) + Math.min(c0, C - 2) };
  }
  // LY4 (owner, 2026-12-16: "4 plots 2 × 2, one removed - the one left in that row takes the whole row"): the plot beside
  // it in its row (else in its column) takes its cell, before the grid is laid out again
  const nb = neighbourTakes(tab, i);
  if (nb) return nb;
  let best: { rows: number; cols: number } | null = null, bestCost = 1;
  for (let rows = rest.length; rows >= 1; rows--) {
    if (rest.length % rows) continue;
    const cols = rest.length / rows;
    const cost = rest.reduce((s, p, k) => s + dist(centre(plots.indexOf(p), R, C), centre(k, rows, cols)), 0);
    if (cost < bestCost - 1e-9) { best = { rows, cols }; bestCost = cost; }
  }
  if (best) return keep(best.rows, best.cols, rest);
  const ps = plots.slice(); ps[i] = newPlot();
  return { rows: R, cols: C, plots: ps, rowSizes: tab.rowSizes, colSizes: tab.colSizes, active: i };
}

/** LY4: the plot beside cell `i` in its row (left first, then right), else in its column (above, then below), a plot
 *  with lines whose rectangle is exactly as tall (wide) as the cell, takes the cell: its span grows by one and its cell
 *  is the rectangle's top-left one. Null when no neighbour can. The cell's plot must take one cell. */
function neighbourTakes(tab: Tab, i: number): ReturnType<typeof gridWithout> | null {
  const C = Math.max(1, tab.cols), R = Math.max(1, tab.rows), r0 = Math.floor(i / C), c0 = i % C;
  const { cells, by } = gridCells(tab);
  const me = cells.find((x) => x.i === i);
  if (!me || me.rs > 1 || me.cs > 1) return null;
  const rect = (k: number) => cells.find((x) => x.i === by[k]);
  const tries: [number, (x: GridCellT) => boolean, "cs" | "rs", boolean][] = [
    [c0 > 0 ? i - 1 : -1, (x) => x.r === r0 && x.rs === 1 && x.c + x.cs === c0, "cs", false],
    [c0 < C - 1 ? i + 1 : -1, (x) => x.r === r0 && x.rs === 1 && x.c === c0 + 1, "cs", true],
    [r0 > 0 ? i - C : -1, (x) => x.c === c0 && x.cs === 1 && x.r + x.rs === r0, "rs", false],
    [r0 < R - 1 ? i + C : -1, (x) => x.c === c0 && x.cs === 1 && x.r === r0 + 1, "rs", true],
  ];
  for (const [k, fits, axis, moves] of tries) {
    const x = k >= 0 ? rect(k) : undefined;
    if (!x || !fits(x) || isEmpty(tab.plots[x.i])) continue;
    const ps = tab.plots.slice();
    const grown = { ...ps[x.i], [axis === "cs" ? "colSpan" : "rowSpan"]: x[axis] + 1 };
    if (moves) { ps[i] = grown; ps[x.i] = newPlot(); } else { ps[x.i] = grown; ps[i] = newPlot(); }
    return { rows: R, cols: C, plots: ps, rowSizes: tab.rowSizes, colSizes: tab.colSizes, active: moves ? i : x.i };
  }
  return null;
}
type GridCellT = ReturnType<typeof gridCells>["cells"][number];

/** LY4: row `r` out of the grid (`colsOut`: column `r` instead) - spans across it are one shorter, a plot whose span
 *  starts on it moves to the next line. Returns the new plots (the caller sets rows / cols and sizes). */
function dropLine(tab: Pick<Tab, "rows" | "cols" | "plots">, k: number, col: boolean): Plot[] {
  const R = Math.max(1, tab.rows), C = Math.max(1, tab.cols);
  const ps = tab.plots.slice();
  for (const x of gridCells(tab).cells) {
    const [a, n] = col ? [x.c, x.cs] : [x.r, x.rs];
    if (n <= 1 || k < a || k >= a + n) continue;
    const p = { ...ps[x.i], [col ? "colSpan" : "rowSpan"]: n - 1 > 1 ? n - 1 : undefined };
    if (k === a) { ps[col ? x.i + 1 : x.i + C] = p; ps[x.i] = newPlot(); } else ps[x.i] = p;
  }
  return ps.filter((_, j) => (col ? j % C : Math.floor(j / C)) !== k).slice(0, (col ? R * (C - 1) : (R - 1) * C));
}

/** LY4: gridWithout in a grid with spans: a neighbour takes the cell (a one-cell plot); else the plot's cells are left
 *  empty, and the rows / columns it took that are now wholly empty go (the grid never below one cell). */
function withoutSpanning(tab: Tab, i: number): ReturnType<typeof gridWithout> {
  const nb = neighbourTakes(tab, i);
  if (nb) return nb;
  const me = gridCells(tab).cells.find((x) => x.i === i)!;
  let cur: Pick<Tab, "rows" | "cols" | "plots" | "rowSizes" | "colSizes"> = { rows: Math.max(1, tab.rows), cols: Math.max(1, tab.cols), plots: tab.plots.slice(), rowSizes: tab.rowSizes, colSizes: tab.colSizes };
  cur.plots[i] = newPlot();
  const blankLine = (k: number, col: boolean) => {
    const { by } = gridCells(cur);
    const C = cur.cols, n = col ? cur.rows : cur.cols;
    return Array.from({ length: n }, (_, j) => (col ? j * C + k : k * C + j)).every((x) => by[x] === x && isEmpty(cur.plots[x]) && !cur.plots[x].title);
  };
  const cut = (s: number[] | undefined, n: number, k: number) => (s && s.length === n ? s.filter((_, j) => j !== k) : undefined);
  for (let r = me.r + me.rs - 1; r >= me.r; r--) if (cur.rows > 1 && blankLine(r, false))
    cur = { ...cur, plots: dropLine(cur, r, false), rows: cur.rows - 1, rowSizes: cut(cur.rowSizes, cur.rows, r) };
  for (let c = me.c + me.cs - 1; c >= me.c; c--) if (cur.cols > 1 && blankLine(c, true))
    cur = { ...cur, plots: dropLine(cur, c, true), cols: cur.cols - 1, colSizes: cut(cur.colSizes, cur.cols, c) };
  const at = Math.min(me.r, cur.rows - 1) * cur.cols + Math.min(me.c, cur.cols - 1);
  return { ...cur, active: Math.min(at, cur.plots.length - 1) };
}

/** LY4: can the plot at `i` take its whole row ("row": every column, its rows) / column ("col") - the cells it would
 *  cover have no lines (empty plots there go) - or go back to one cell ("one": it spans now)? */
export function canSpan(tab: Tab, i: number, how: "row" | "col" | "one"): boolean {
  const me = gridCells(tab).cells.find((x) => x.i === i);
  if (!me) return false;
  if (how === "one") return me.rs > 1 || me.cs > 1;
  const C = Math.max(1, tab.cols), R = Math.max(1, tab.rows);
  if (how === "row" ? me.cs === C : me.rs === R) return false;
  const [r1, r2, c1, c2] = how === "row" ? [me.r, me.r + me.rs, 0, C] : [0, R, me.c, me.c + me.cs];
  const { cells } = gridCells(tab);
  // every other plot in the rectangle lies wholly inside it and has nothing in it
  return cells.every((x) => x.i === i || x.r + x.rs <= r1 || x.r >= r2 || x.c + x.cs <= c1 || x.c >= c2
    || (x.r >= r1 && x.r + x.rs <= r2 && x.c >= c1 && x.c + x.cs <= c2 && isEmpty(tab.plots[x.i])));
}

/** LY3: room for a column (beside) / a row (below) more within MAX_PLOTS */
export const canAddNextTo = (tab: Tab, where: "beside" | "below") =>
  (where === "beside" ? Math.max(1, tab.rows) * (Math.max(1, tab.cols) + 1) : (Math.max(1, tab.rows) + 1) * Math.max(1, tab.cols)) <= MAX_PLOTS;

/** LY3: an empty plot inserted beside (a new column after its column) or below (a new row after its row) plot `plotId`
 *  of tab `tabId`, inside a commit; every other plot keeps its row and column relative to it, the new cell takes the
 *  size of the plot's line. The new plot becomes the active one; returned. Assumes canAddNextTo. */
function insertNextTo(ws: Workspace, tabId: string, plotId: string, where: "beside" | "below"): Plot {
  const tab = ws.tabs.find((t) => t.id === tabId)!;
  const R = Math.max(1, tab.rows), C = Math.max(1, tab.cols), i = tab.plots.findIndex((p) => p.id === plotId);
  // LY4: after the plot's last column / row (it may span); a span the new line crosses grows with it
  const { cells } = gridCells(tab);
  const me = cells.find((x) => x.i === i) ?? { r: Math.floor(i / C), c: i % C, rs: 1, cs: 1 };
  const r0 = where === "below" ? me.r + me.rs - 1 : me.r, c0 = where === "beside" ? me.c + me.cs - 1 : me.c;
  for (const x of cells) {
    const p = tab.plots[x.i];
    if (where === "beside" && x.cs > 1 && x.c <= c0 && x.c + x.cs - 1 > c0) p.colSpan = x.cs + 1;
    if (where === "below" && x.rs > 1 && x.r <= r0 && x.r + x.rs - 1 > r0) p.rowSpan = x.rs + 1;
  }
  const R2 = where === "below" ? R + 1 : R, C2 = where === "beside" ? C + 1 : C;
  const fresh = newPlot();
  tab.plots = Array.from({ length: R2 * C2 }, (_, k) => {
    const r = Math.floor(k / C2), c = k % C2;
    if (where === "beside" ? c === c0 + 1 : r === r0 + 1) return (where === "beside" ? r === r0 : c === c0) ? fresh : newPlot();
    const ro = where === "below" && r > r0 ? r - 1 : r, co = where === "beside" && c > c0 ? c - 1 : c;
    return tab.plots[ro * C + co] ?? newPlot();
  });
  const grow = (s: number[] | undefined, n: number, k: number) => (s && s.length === n ? [...s.slice(0, k + 1), s[k], ...s.slice(k + 1)] : undefined);
  if (where === "beside") tab.colSizes = grow(tab.colSizes, C, c0); else tab.rowSizes = grow(tab.rowSizes, R, r0);
  tab.rows = R2; tab.cols = C2;
  tab.active = tab.plots.indexOf(fresh);
  ws.activeTab = tab.id;
  return fresh;
}
const isMapMode = (m: string) => m === "geo" || m === "3d";

const toast = (key: "plotMoveFull" | "plotMergeKinds" | "plotMoveSame", vars: Record<string, string | number> = {}) => {
  const st = useApp.getState();
  st.toast({ kind: "info", text: translate(st.lang, key, vars) });
};

export const layoutActions = {
  /** L10: a plot to another tab (`"new"`: a new tab named after it) - the same plot, so its axes, cursors,
   *  objects, pair and map state go with it; one Undo. The source cell is left empty (the grid does not
   *  reflow); the target tab and the plot become active. `copy` (Ctrl while dropping): a copy goes instead.
   *  Returns false when it cannot (the target full, the same tab) - with a toast that says why. */
  movePlotToTab(plotId: string, tabId: string | "new", cell?: number, copy = false): boolean {
    const st = useApp.getState();
    const at = findPlotIn(st.ws, plotId);
    if (!at) return false;
    if (tabId === at.tab.id && !copy) { toast("plotMoveSame"); return false; }
    const target = tabId === "new" ? null : st.ws.tabs.find((t) => t.id === tabId);
    if (tabId !== "new" && !target) return false;
    if (target && !hasRoom(target, cell)) { toast("plotMoveFull", { tab: target.name || translate(st.lang, "tab"), n: MAX_PLOTS }); return false; }
    st.commit((ws) => {
      const src = findPlotIn(ws, plotId)!;
      const plot = src.tab.plots[src.i];
      const moved: Plot = copy ? { ...clone(plot), id: uid("p") } : plot;
      if (!copy) src.tab.plots[src.i] = newPlot();
      let tab: Tab;
      if (tabId === "new") {
        tab = { ...newTab(ws.tabs.length + 1), name: plot.title || translate(useApp.getState().lang, "plotMovedTab") };
        tab.plots = [moved];
        ws.tabs.push(tab);
        tab.active = 0;
      } else {
        tab = ws.tabs.find((t) => t.id === tabId)!;
        tab.active = placeIn(tab, moved, cell);
      }
      ws.activeTab = tab.id;
      return ws;
    });
    return true;
  },
  /** L10: a plot's lines join another plot (time into time, XY into XY, a map's / 3D view's objects into a
   *  map / 3D view); a line or object already there is not added twice; styles and axes kept. The source
   *  is emptied (its cell stays), or kept for *Copy into*. One Undo; false (with the reason) otherwise. */
  mergePlotInto(plotId: string, targetPlotId: string, keepSource = false): boolean {
    const st = useApp.getState();
    const a = findPlotIn(st.ws, plotId), b = findPlotIn(st.ws, targetPlotId);
    if (!a || !b || plotId === targetPlotId) return false;
    const P = a.tab.plots[a.i], T = b.tab.plots[b.i];
    if (mergeKind(P) !== mergeKind(T)) { toast("plotMergeKinds", { a: String(mergeKind(P)), b: String(mergeKind(T)) }); return false; }
    st.commit((ws) => {
      const src = findPlotIn(ws, plotId)!, dst = findPlotIn(ws, targetPlotId)!;
      const p = src.tab.plots[src.i], q = dst.tab.plots[dst.i];
      for (const s of p.signals) if (!q.signals.some((x) => x.sig === s.sig && !!x.state === !!s.state)) q.signals.push(carried(clone(s)));
      colorLines(q, useApp.getState().runs, ws);      // MR2: lines of another recording - coloured by recording
      if (p.objects?.length) {
        q.objects ??= [];
        for (const o of p.objects) if (!q.objects.some((x) => x.lat === o.lat && x.lon === o.lon)) q.objects.push({ ...clone(o), id: q.objects.some((x) => x.id === o.id) ? uid("o") : o.id });
      }
      if (!keepSource) src.tab.plots[src.i] = newPlot();
      ws.activeTab = dst.tab.id; dst.tab.active = dst.i;
      return ws;
    });
    return true;
  },
  /** Owner, 2026-11-18: a full copy of a plot into another plot, the source kept. An empty target becomes the
   *  plot itself (its type, lines, styles, axes, objects); a target with lines gets every line copied in
   *  (as *Add its lines*, same kind only). One Undo; false (with the reason) otherwise. */
  copyPlotInto(plotId: string, targetPlotId: string): boolean {
    const st = useApp.getState();
    const a = findPlotIn(st.ws, plotId), b = findPlotIn(st.ws, targetPlotId);
    if (!a || !b || plotId === targetPlotId) return false;
    if (plotHasContent(b.tab.plots[b.i])) return layoutActions.mergePlotInto(plotId, targetPlotId, true);
    st.commit((ws) => {
      const src = findPlotIn(ws, plotId)!, dst = findPlotIn(ws, targetPlotId)!;
      dst.tab.plots[dst.i] = { ...clone(src.tab.plots[src.i]), id: targetPlotId };
      ws.activeTab = dst.tab.id; dst.tab.active = dst.i;
      return ws;
    });
    return true;
  },
  /** N2: two plots of the active tab change places (one Undo). The cells keep their sizes; the active
   *  plot stays the one that moved; everything keyed by plot id (axes, cursors, map / 3D) moves with it. */
  swapPlots(i: number, j: number) {
    const tab0 = activeTab(useApp.getState().ws);
    if (i === j || i < 0 || j < 0 || i >= tab0.plots.length || j >= tab0.plots.length) return;
    useApp.getState().commit((ws) => {
      const tab = activeTab(ws);
      // LY4: a span belongs to the cell - the plots change places, the big cell stays where it is
      const span = (p: Plot) => ({ rowSpan: p.rowSpan, colSpan: p.colSpan });
      const [si, sj] = [span(tab.plots[i]), span(tab.plots[j])];
      [tab.plots[i], tab.plots[j]] = [{ ...tab.plots[j], ...si }, { ...tab.plots[i], ...sj }];
      for (const k of [i, j]) { if (tab.plots[k].rowSpan === undefined) delete tab.plots[k].rowSpan; if (tab.plots[k].colSpan === undefined) delete tab.plots[k].colSpan; }
      tab.active = tab.active === i ? j : tab.active === j ? i : tab.active;
      return ws;
    });
  },
  /** N2: the active plot swapped with its neighbour in the grid (false: there is none that way). */
  moveActivePlot(dir: "left" | "right" | "up" | "down"): boolean {
    const tab = activeTab(useApp.getState().ws);
    const { cells, by } = gridCells(tab);
    const me = cells.find((x) => x.i === tab.active) ?? cells[0];
    const i = me.i, c = Math.max(1, tab.cols), R = Math.max(1, tab.rows);
    const rtl = document.documentElement.dir === "rtl";   // left / right as seen on the screen
    const d = dir === "left" ? (rtl ? 1 : -1) : dir === "right" ? (rtl ? -1 : 1) : 0;
    // LY4: the neighbour beyond its rectangle's edge (a spanning plot is one cell wide / tall no more)
    const cell = d < 0 ? (me.c > 0 ? me.r * c + me.c - 1 : -1) : d > 0 ? (me.c + me.cs < c ? me.r * c + me.c + me.cs : -1)
      : dir === "up" ? (me.r > 0 ? (me.r - 1) * c + me.c : -1) : (me.r + me.rs < R ? (me.r + me.rs) * c + me.c : -1);
    const j = cell >= 0 ? by[cell] ?? -1 : -1;
    if (j < 0 || j >= tab.plots.length) return false;
    layoutActions.swapPlots(i, j);
    return true;
  },
  /** LY1: the plot goes from its tab - lines, axes, objects and all - and the grid becomes the natural one for the
   *  plots left (gridWithout). One Undo brings it back in its place (the toast offers it). The UI state that names
   *  it (the selected line, an open dialog on it) is let go; what is kept by its id (its zoom, its highlighted
   *  recording) stays for the Undo. */
  removePlot(plotId: string) {
    const st = useApp.getState();
    const at = findPlotIn(st.ws, plotId);
    if (!at) return;
    st.commit((ws) => {
      const tab = ws.tabs.find((t) => t.id === at.tab.id)!;
      const g = gridWithout(tab, tab.plots.findIndex((p) => p.id === plotId));
      const activeId = tab.plots[tab.active]?.id;
      Object.assign(tab, g);
      const a = activeId === plotId ? -1 : tab.plots.findIndex((p) => p.id === activeId);
      tab.active = a >= 0 ? a : g.active;
      return ws;
    });
    const s = useApp.getState();
    const mine = (x: { plotId?: string | null } | null) => !!x && x.plotId === plotId;
    useApp.setState({
      ...(mine(s.selected) ? { selected: null } : {}),
      ...(s.multi.some((x) => x.plotId === plotId) ? { multi: s.multi.filter((x) => x.plotId !== plotId) } : {}),
      ...(mine(s.legendFocus) ? { legendFocus: null } : {}), ...(mine(s.hover) ? { hover: null } : {}),
      ...(mine(s.pointer) ? { pointer: null } : {}), ...(mine(s.preview) ? { preview: null } : {}),
      ...(mine(s.objectDialog) ? { objectDialog: null } : {}), ...(mine(s.compareDialog) ? { compareDialog: null } : {}),
      ...(mine(s.placeEdit) ? { placeEdit: null } : {}),
      ...(s.axisDialog === plotId ? { axisDialog: null } : {}), ...(s.placesPanel === plotId ? { placesPanel: null } : {}),
      ...(s.compareOffer === plotId ? { compareOffer: null } : {}), ...(s.placeDialog === plotId ? { placeDialog: null } : {}),
      ...(s.plotDrag === plotId ? { plotDrag: null } : {}),
    });
    s.toast({ kind: "info", text: translate(s.lang, "lyPlotRemoved"),
      action: { label: translate(s.lang, "undo"), run: () => useApp.getState().undo() }, undoesWs: true });
  },
  /** LY4: several plots out of their tab at once (the selected ones) - each as *Remove this plot* does; one Undo. */
  removePlots(plotIds: string[]) {
    const st = useApp.getState();
    const tabId = findPlotIn(st.ws, plotIds[0] ?? "")?.tab.id;
    if (!tabId) return;
    st.commit((ws) => {
      const tab = ws.tabs.find((t) => t.id === tabId)!;
      // the last in reading order first: the cells of the ones before do not move meanwhile
      for (const id of [...plotIds].sort((a, b) => tab.plots.findIndex((p) => p.id === b) - tab.plots.findIndex((p) => p.id === a))) {
        const i = tab.plots.findIndex((p) => p.id === id);
        if (i >= 0) Object.assign(tab, gridWithout(tab, i));
      }
      return ws;
    });
    const s = useApp.getState();
    useApp.setState({ plotSel: [], ...(s.selected && plotIds.includes(s.selected.plotId) ? { selected: null } : {}), multi: s.multi.filter((x) => !plotIds.includes(x.plotId)) });
    s.toast({ kind: "info", text: translate(s.lang, "ly4PlotsRemoved", { n: plotIds.length }),
      action: { label: translate(s.lang, "undo"), run: () => useApp.getState().undo() }, undoesWs: true });
  },
  /** LY4: several plots to another tab (`"new"`: a new tab laid out for them) at once - their cells left empty; one Undo.
   *  Those that find no room there stay (the toast says how many). */
  movePlotsToTab(plotIds: string[], tabId: string | "new") {
    const st = useApp.getState();
    let left = 0;
    st.commit((ws) => {
      let tab: Tab;
      if (tabId === "new") {
        const moved: Plot[] = [];
        for (const id of plotIds) {
          const at = findPlotIn(ws, id);
          if (!at) continue;
          moved.push(at.tab.plots[at.i]);
          at.tab.plots[at.i] = newPlot();
        }
        if (!moved.length) return ws;
        tab = { ...newTab(ws.tabs.length + 1), name: translate(useApp.getState().lang, "plotMovedTab") };
        const n = moved.length, cols = n <= 3 ? 1 : Math.ceil(Math.sqrt(n));
        tab.cols = cols; tab.rows = Math.ceil(n / cols);
        tab.plots = Array.from({ length: tab.rows * tab.cols }, (_, k) => { const p = moved[k]; if (p) { delete p.rowSpan; delete p.colSpan; } return p ?? newPlot(); });
        ws.tabs.push(tab);
      } else {
        tab = ws.tabs.find((t) => t.id === tabId)!;
        for (const id of plotIds) {
          const at = findPlotIn(ws, id);
          if (!at || at.tab.id === tabId) continue;
          if (!hasRoom(tab)) { left++; continue; }             // it stays where it is
          const p = at.tab.plots[at.i];
          at.tab.plots[at.i] = newPlot();
          delete p.rowSpan; delete p.colSpan;
          placeIn(tab, p);
        }
      }
      tab.active = 0; ws.activeTab = tab.id;
      return ws;
    });
    useApp.setState({ plotSel: [] });
    if (left) toast("plotMoveFull", { tab: st.ws.tabs.find((t) => t.id === tabId)?.name || translate(st.lang, "tab"), n: MAX_PLOTS });
  },
  /** LY3: an empty plot beside this one (a new column after its column) or below it (a new row after its row); every
   *  other plot keeps its row and column relative to it, the new cell takes the size of the plot's line. The new
   *  plot becomes the active one; one Undo. False when the grid would pass MAX_PLOTS. */
  addPlotNextTo(plotId: string, where: "beside" | "below"): boolean {
    const st = useApp.getState();
    const at = findPlotIn(st.ws, plotId);
    if (!at || !canAddNextTo(at.tab, where)) return false;
    st.commit((ws) => { insertNextTo(ws, at.tab.id, plotId, where); return ws; });
    return true;
  },
  /** LY4 (audit, 2026-12-16): a legend line to a NEW plot beside its plot (below when no column fits) - moved, or copied
   *  with `copy`; one Undo. False (and the tab-is-full toast) when the grid has no room either way. */
  lineToNewPlot(plotId: string, sig: string, copy = false): boolean {
    const st = useApp.getState();
    const at = findPlotIn(st.ws, plotId);
    if (!at || !at.tab.plots[at.i].signals.some((s) => s.sig === sig)) return false;
    const where = canAddNextTo(at.tab, "beside") ? "beside" : canAddNextTo(at.tab, "below") ? "below" : null;
    if (!where) { toast("plotMoveFull", { tab: at.tab.name || translate(st.lang, "tab"), n: MAX_PLOTS }); return false; }
    st.commit((ws) => {
      const fresh = insertNextTo(ws, at.tab.id, plotId, where);
      const src = ws.tabs.find((t) => t.id === at.tab.id)!.plots.find((p) => p.id === plotId)!;
      const item = src.signals.find((s) => s.sig === sig)!;
      if (!copy) src.signals = src.signals.filter((s) => s !== item);
      fresh.signals.push(carried(clone(item)));
      if (src.mode && src.mode !== "time" && !isMapMode(src.mode)) { fresh.mode = src.mode; fresh.xSignal = src.xSignal ?? null; }
      const runs = useApp.getState().runs;
      colorLines(src, runs, ws); colorLines(fresh, runs, ws);
      return ws;
    });
    return true;
  },
  /** LY4: the plot takes its whole row ("row") / column ("col") - the empty plots in the cells it covers go - or goes
   *  back to one cell ("one"); one Undo. False when it cannot (canSpan). */
  spanPlot(plotId: string, how: "row" | "col" | "one"): boolean {
    const st = useApp.getState();
    const at = findPlotIn(st.ws, plotId);
    if (!at || !canSpan(at.tab, at.i, how)) return false;
    st.commit((ws) => {
      const tab = ws.tabs.find((t) => t.id === at.tab.id)!;
      const C = Math.max(1, tab.cols), R = Math.max(1, tab.rows);
      const me = gridCells(tab).cells.find((x) => x.i === at.i)!;
      const p = tab.plots[at.i];
      if (how === "one") { delete p.rowSpan; delete p.colSpan; return ws; }
      const [r1, r2, c1, c2] = how === "row" ? [me.r, me.r + me.rs, 0, C] : [0, R, me.c, me.c + me.cs];
      for (let r = r1; r < r2; r++) for (let c = c1; c < c2; c++) tab.plots[r * C + c] = newPlot();     // empty plots go
      const k = r1 * C + c1;
      tab.plots[k] = { ...p, rowSpan: r2 - r1 > 1 ? r2 - r1 : undefined, colSpan: c2 - c1 > 1 ? c2 - c1 : undefined };
      if (tab.plots[k].rowSpan === undefined) delete tab.plots[k].rowSpan;
      if (tab.plots[k].colSpan === undefined) delete tab.plots[k].colSpan;
      tab.active = k; ws.activeTab = tab.id;
      return ws;
    });
    return true;
  },
  /** Any rows x cols with at most MAX_PLOTS plots. Every plot keeps its row and column (LY2, remapGrid); a plot
   *  with lines that has no cell left goes to a free one, else it is removed - the toast says how many, with Undo. */
  setLayout(rows: number, cols: number) {
    rows = Math.max(1, Math.min(MAX_PLOTS, Math.round(rows)));
    cols = Math.max(1, Math.min(MAX_PLOTS, Math.round(cols)));
    if (rows * cols > MAX_PLOTS) return;
    const st = useApp.getState();
    const before = activeTab(st.ws);
    const dropped = layoutDrops(before, rows, cols);
    st.commit((ws) => {
      const tab = activeTab(ws);
      delete tab.fold;                                  // a layout that is chosen is of all of them
      const activeId = tab.plots[tab.active]?.id;
      const had = new Set(tab.plots.map((p) => p.id));
      // LY2: by row and column (remapGrid), not by order
      const m = remapGrid(tab.plots, Math.max(1, tab.rows), Math.max(1, tab.cols), rows, cols);
      tab.plots = m.plots;
      tab.rows = rows; tab.cols = cols; tab.rowSizes = undefined; tab.colSizes = undefined;
      const a = tab.plots.findIndex((p) => p.id === activeId);
      tab.active = a >= 0 ? a : Math.min(tab.active, tab.plots.length - 1);
      // US-1: the layout grew while the active plot already holds lines - the first NEW empty plot is where the next
      // signal goes (it says "click one in the list"); an empty active plot stays the active one
      const cov = coveredCells(tab);
      const fresh = tab.plots.findIndex((p, k) => !had.has(p.id) && !cov.has(k) && isEmpty(p));
      if (fresh >= 0 && tab.plots[tab.active] && !isEmpty(tab.plots[tab.active])) tab.active = fresh;
      return ws;
    });
    if (dropped) {
      const L = useApp.getState().lang;
      useApp.getState().toast({ kind: "info", text: translate(L, "plotsRemoved", { n: dropped }),
        action: { label: translate(L, "undo"), run: () => useApp.getState().undo() }, undoesWs: true });
    }
  },
  setActivePlot(index: number) {
    const st = useApp.getState();
    const tab = activeTab(st.ws);
    index = gridCells(tab).by[index] ?? index;          // LY4: a cell under a span - its plot
    if (index < 0 || index >= tab.plots.length || index === tab.active) return;
    // selection is not an undoable edit
    useApp.setState({ ws: { ...st.ws, tabs: st.ws.tabs.map((t) => (t.id === tab.id ? { ...t, active: index } : t)) } });
  },
  /** KB-1 (PgDn / PgUp): the next / previous plot of the tab, around the ends (a selection, not an Undo step). */
  stepActivePlot(dir: 1 | -1) {
    const st = useApp.getState();
    const tab = activeTab(st.ws), n = tab.plots.length;
    if (n < 2) return;
    const active = (tab.active + dir + n) % n;
    useApp.setState({ ws: { ...st.ws, tabs: st.ws.tabs.map((t) => (t.id === tab.id ? { ...t, active } : t)) } });
  },
  /** M5: the caption under the plot in reports ("" removes it) */
  setPlotCaption(plotId: string, caption: string) {
    useApp.getState().commit((ws) => {
      ws.tabs.forEach((t) => t.plots.forEach((p) => { if (p.id === plotId) { if (caption) p.caption = caption; else delete p.caption; } }));
      return ws;
    });
  },
  renamePlot(plotId: string, title: string) {
    useApp.getState().commit((ws) => {
      ws.tabs.forEach((t) => t.plots.forEach((p) => { if (p.id === plotId) p.title = title; }));
      return ws;
    });
  },
  addTab() {
    useApp.getState().commit((ws) => {
      const t = newTab(ws.tabs.length + 1);
      ws.tabs.push(t);
      ws.activeTab = t.id;
      return ws;
    });
  },
  duplicateTab(id: string) {
    useApp.getState().commit((ws) => {
      const src = ws.tabs.find((t) => t.id === id);
      if (!src) return ws;
      const copy: Tab = { ...clone(src), id: uid("t"), name: src.name ? `${src.name} (2)` : "" };
      copy.plots = copy.plots.map((p) => ({ ...p, id: uid("p") }));
      ws.tabs.splice(ws.tabs.indexOf(src) + 1, 0, copy);
      ws.activeTab = copy.id;
      return ws;
    });
  },
  closeTab(id: string) {
    useApp.getState().commit((ws) => {
      if (ws.tabs.length === 1) {
        // a fresh tab in its place - the rest of the workspace stays (joined recordings, conditions, the signals'
        // colours: MRp - closing the last tab split the joined recordings and restarted the colours)
        const t = newTab(1);
        ws.tabs = [t]; ws.activeTab = t.id;
        return ws;
      }
      const i = ws.tabs.findIndex((t) => t.id === id);
      ws.tabs.splice(i, 1);
      if (ws.activeTab === id) ws.activeTab = ws.tabs[Math.max(0, i - 1)].id;
      return ws;
    });
  },
  renameTab(id: string, name: string) {
    useApp.getState().commit((ws) => {
      const t = ws.tabs.find((x) => x.id === id);
      if (t) t.name = name;
      return ws;
    });
  },
  /** The line over the tab that says what stands out (RunAnswerBar): taken off or put back here, saved with the tab. */
  /** Every plot of a folded step (GEN 8) - or its first ones again. */
  setFold(tabId: string, fold: number | undefined) {
    useApp.getState().commit((ws) => { const t = ws.tabs.find((x) => x.id === tabId); if (t) { if (fold) { t.fold = fold; t.active = Math.min(t.active, fold - 1); } else delete t.fold; } return ws; });
  },
  setRunLine(tabId: string, runLine: "hidden" | "shown") {
    useApp.getState().commit((ws) => { const t = ws.tabs.find((x) => x.id === tabId); if (t) t.runLine = runLine; return ws; });
  },
  /** The next / previous tab, wrapping around (Ctrl+PageDown / Ctrl+PageUp, F22). */
  cycleTab(dir: 1 | -1) {
    const { ws } = useApp.getState();
    const i = ws.tabs.findIndex((t) => t.id === ws.activeTab);
    const next = ws.tabs[(i + dir + ws.tabs.length) % ws.tabs.length];
    if (next && next.id !== ws.activeTab) layoutActions.switchTab(next.id);
  },
  switchTab(id: string) {
    const st = useApp.getState();
    // ANB F10: *…and every tab* - the tab opens on the time window of the one left
    const from = activeTab(st.ws), to = st.ws.tabs.find((t) => t.id === id);
    if (st.linkXTabs && to) viewActions.carryView(from, to);
    useApp.setState({ ws: { ...useApp.getState().ws, activeTab: id }, selected: null, plotSel: [] });
  },
  /** ANB F10: *Link X ▾ → …and every tab* (UI only, not saved). */
  toggleLinkXTabs() {
    useApp.setState({ linkXTabs: !useApp.getState().linkXTabs });
  },
  toggleLinkX() {
    useApp.getState().commit((ws) => { const t = activeTab(ws); t.linkX = !t.linkX; return ws; });
  },
  closeOtherTabs(id: string) {
    useApp.getState().commit((ws) => ({ ...ws, tabs: ws.tabs.filter((t) => t.id === id), activeTab: id }));
  },
  moveTab(id: string, toIndex: number) {
    useApp.getState().commit((ws) => {
      const i = ws.tabs.findIndex((t) => t.id === id);
      if (i < 0) return ws;
      const [t] = ws.tabs.splice(i, 1);
      ws.tabs.splice(Math.max(0, Math.min(ws.tabs.length, toIndex)), 0, t);
      return ws;
    });
  },
  setAxisLimits(plotId: string, xlim: [number, number] | null, ylim: [number, number] | null, wholeTab: boolean) {
    const st = useApp.getState();
    st.commit((ws) => {
      const tab = activeTab(ws);
      tab.plots.forEach((p) => { if (p.id === plotId || wholeTab) { p.xlim = xlim; p.ylim = ylim; } });
      return ws;
    });
    const tab = activeTab(useApp.getState().ws);
    tab.plots.forEach((p) => { if (p.id === plotId || wholeTab) viewActions.setRange(rangeKey(tab, p), xlim); });
    const ys = { ...useApp.getState().yRanges };
    tab.plots.forEach((p) => { if (p.id === plotId || wholeTab) { delete ys[p.id]; delete ys[`${tab.id}:y`]; } });
    useApp.setState({ yRanges: ys });
  },
  toggleLinkY() {
    useApp.getState().commit((ws) => { const t = activeTab(ws); t.linkY = !t.linkY; return ws; });
  },
  setSizes(rowSizes: number[] | undefined, colSizes: number[] | undefined) {
    // live resizing is not an undoable step: write directly
    const st = useApp.getState();
    useApp.setState({ ws: { ...st.ws, tabs: st.ws.tabs.map((t) => (t.id === st.ws.activeTab ? { ...t, rowSizes, colSizes } : t)) } });
  },
};
