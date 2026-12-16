/* The plot grid of the active tab (A3: moved out of App.tsx). */
import { useRef } from "react";
import { useT } from "../i18n";
import { useSize } from "./chartUtil";
import { actions, activeTab, gridCells, useApp } from "../store";
import PlotView from "./PlotView";

/** Plot grid; drag the gaps between plots to resize rows and columns (V-02). */
export default function PlotGrid() {
  const tab = useApp((s) => activeTab(s.ws));
  const ref = useRef<HTMLDivElement>(null);
  const rows = tab.rowSizes && tab.rowSizes.length === tab.rows ? tab.rowSizes : Array(tab.rows).fill(1);
  const cols = tab.colSizes && tab.colSizes.length === tab.cols ? tab.colSizes : Array(tab.cols).fill(1);
  const startDrag = (axis: "row" | "col", i: number) => (e: React.MouseEvent) => {
    e.preventDefault();
    const el = ref.current;
    if (!el) return;
    const sizes = (axis === "row" ? rows : cols).slice();
    const total = sizes.reduce((a, b) => a + b, 0);
    const px = axis === "row" ? el.clientHeight : el.clientWidth;
    const rtl = document.documentElement.dir === "rtl" && axis === "col";
    const start = axis === "row" ? e.clientY : e.clientX;
    const a0 = sizes[i], b0 = sizes[i + 1];
    const move = (ev: MouseEvent) => {
      let d = ((axis === "row" ? ev.clientY : ev.clientX) - start) / px * total;
      if (rtl) d = -d;
      const min = total * 0.08;
      const a = Math.max(min, Math.min(a0 + b0 - min, a0 + d));
      sizes[i] = a; sizes[i + 1] = a0 + b0 - a;
      if (axis === "row") actions.setSizes(sizes.slice(), tab.colSizes); else actions.setSizes(tab.rowSizes, sizes.slice());
    };
    const up = () => { window.removeEventListener("mousemove", move); window.removeEventListener("mouseup", up); };
    window.addEventListener("mousemove", move); window.addEventListener("mouseup", up);
  };
  // one plot at a time: the active plot alone, as large as the grid (the others keep their place in the tab)
  const solo = useApp((s) => s.soloPlot) && tab.plots.length > 1;
  // T50: plots too short to read (less than ~90 px each): say so, with the way out
  const t = useT();
  const size = useSize(ref);
  const tooMany = !solo && rows.length > 1 && size.h > 0 && size.h / rows.length < 90;
  if (solo) return (
    <div className="grid solo" ref={ref}>
      <PlotView key={tab.plots[tab.active].id} tab={tab} plot={tab.plots[tab.active]} index={tab.active} active />
    </div>
  );
  const frac = (arr: number[]) => arr.map((v) => `minmax(0, ${v}fr)`).join(" ");
  const sum = (arr: number[], n: number) => arr.slice(0, n).reduce((a, b) => a + b, 0) / arr.reduce((a, b) => a + b, 0);
  // LY4: each plot at its row and column, over the cells its span covers (those cells' empty plots are not drawn)
  const { cells, by } = gridCells(tab);
  const C = Math.max(1, tab.cols);
  /* a gutter between two rows (columns) is cut where one plot spans across it - in pieces between the plots it parts */
  const pieces = (n: number, apart: (k: number) => boolean) => {
    const out: [number, number][] = [];
    for (let k = 0; k < n; k++) if (apart(k)) { const last = out[out.length - 1]; if (last && last[1] === k) last[1] = k + 1; else out.push([k, k + 1]); }
    return out;
  };
  const along = (arr: number[], [a, b]: [number, number], start: "insetInlineStart" | "top", size: "width" | "height") => ({
    [start]: `calc(8px + ${sum(arr, a)} * (100% - 16px))`, [size]: `calc(${sum(arr, b) - sum(arr, a)} * (100% - 16px))`,
    ...(start === "top" ? { bottom: "auto" } : { insetInlineEnd: "auto" }) });
  return (
    <div className="grid" ref={ref} style={{ gridTemplateRows: frac(rows), gridTemplateColumns: frac(cols) }}
      onMouseDown={(e) => { if (e.target === e.currentTarget && useApp.getState().plotSel.length) useApp.setState({ plotSel: [] }); }}>
      {cells.map(({ i, r, c, rs, cs }) => (
        <PlotView key={tab.plots[i].id} tab={tab} plot={tab.plots[i]} index={i} active={i === tab.active}
          cell={{ gridRow: `${r + 1} / span ${rs}`, gridColumn: `${c + 1} / span ${cs}` }} />
      ))}
      {tooMany && <p className="too-many-plots" role="status">{t("tooManyPlots")}
        <button className="linklike" onClick={() => useApp.setState({ soloPlot: true })}>{t("tooManyPlotsSolo")}</button></p>}
      {rows.slice(0, -1).flatMap((_, i) => pieces(cols.length, (c) => by[i * C + c] !== by[(i + 1) * C + c]).map((pc) => (
        <div key={`r${i}.${pc[0]}`} className="gutter-h" style={{ top: `calc(${sum(rows, i + 1) * 100}% - 4px)`, ...along(cols, pc, "insetInlineStart", "width") }} onMouseDown={startDrag("row", i)}
          onDoubleClick={() => actions.setSizes(undefined, tab.colSizes)} role="separator" aria-orientation="horizontal" />
      )))}
      {cols.slice(0, -1).flatMap((_, i) => pieces(rows.length, (r) => by[r * C + i] !== by[r * C + i + 1]).map((pc) => (
        <div key={`c${i}.${pc[0]}`} className="gutter-v" style={{ insetInlineStart: `calc(${sum(cols, i + 1) * 100}% - 4px)`, ...along(rows, pc, "top", "height") }} onMouseDown={startDrag("col", i)}
          onDoubleClick={() => actions.setSizes(tab.rowSizes, undefined)} role="separator" aria-orientation="vertical" />
      )))}
    </div>
  );
}
