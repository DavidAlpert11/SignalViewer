/* The plot grid of the active tab (A3: moved out of App.tsx). */
import { useEffect, useMemo, useRef, type RefObject } from "react";
import { useT } from "../i18n";
import { useSize } from "./chartUtil";
import { actions, activeTab, gridCells, useApp } from "../store";
import { foldedTab, isFolded } from "../foldedTab";
import PlotView from "./PlotView";

/** LK-1: the plots of one row start their curves at the same height. A head is as tall as its chips need (one line
 *  beside the title, or wrapped under it), so two neighbours' axes stood at different heights; here every head of a
 *  row gets the tallest one's height (--head-h; index.css packs a head's lines at its top, so what it needs is read
 *  from its children whatever height it was given). */
function useAlignedHeads(ref: RefObject<HTMLDivElement | null>, key: string) {
  useEffect(() => {
    const grid = ref.current;
    if (!grid || typeof ResizeObserver === "undefined") return;
    let raf = 0;
    const sync = () => {
      raf = 0;
      const rows = new Map<string, { head: HTMLElement; need: number }[]>();
      for (const plot of grid.querySelectorAll<HTMLElement>(":scope > .plot")) {
        const head = plot.querySelector<HTMLElement>(":scope > .plot-head");
        if (!head) continue;
        const cs = getComputedStyle(head);
        let bottom = parseFloat(cs.paddingTop) + 24;                      // the head's strut (.plot-head::before)
        for (const c of head.children) if (c instanceof HTMLElement && !c.classList.contains("plot-more") && c.offsetParent === head) bottom = Math.max(bottom, c.offsetTop + c.offsetHeight);
        const row = plot.style.gridRowStart || "1";
        rows.set(row, [...(rows.get(row) ?? []), { head, need: Math.ceil(bottom + parseFloat(cs.paddingBottom)) }]);
      }
      for (const heads of rows.values()) {
        const h = Math.max(...heads.map((x) => x.need));
        for (const { head, need } of heads) {
          // one row of chips more is evened out; a head two rows taller is not copied to its neighbours - the room
          // goes to their curves (FR2, test_plot_room: the first curve starts in the window's first 200 px)
          const want = heads.length > 1 && need < h && h - need <= 28 ? `${h}px` : "";
          if (head.style.getPropertyValue("--head-h") !== want) { if (want) head.style.setProperty("--head-h", want); else head.style.removeProperty("--head-h"); }
        }
      }
    };
    const later = () => { if (!raf) raf = requestAnimationFrame(sync); };
    const ro = new ResizeObserver(later);
    // a head's parts come and go (the legend with the first line, the type button of the active plot) and change size
    // (a chip more, a narrower plot): its direct children are watched - not what is inside them (the values under the
    // pointer change there on every move)
    const watch = () => { ro.disconnect(); for (const el of grid.querySelectorAll<HTMLElement>(":scope > .plot > .plot-head, :scope > .plot > .plot-head > *")) ro.observe(el); later(); };
    const mo = new MutationObserver(watch);
    for (const head of grid.querySelectorAll<HTMLElement>(":scope > .plot > .plot-head")) mo.observe(head, { childList: true });
    watch();
    return () => { ro.disconnect(); mo.disconnect(); if (raf) cancelAnimationFrame(raf); };
  }, [ref, key]);
}

/** Plot grid; drag the gaps between plots to resize rows and columns (V-02). */
export default function PlotGrid() {
  const whole = useApp((s) => activeTab(s.ws));
  // GEN 8: a step of a run's check opens with the plots that prove its answer; the others are a press away. A plot of theirs
  // that was gone to (a finding, a key) opens them
  const folded = isFolded(whole);
  const tab = useMemo(() => (folded ? foldedTab(whole) : whole), [whole, folded]);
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
  useAlignedHeads(ref, `${solo}|${tab.id}|${tab.rows}x${tab.cols}|${tab.plots.map((p) => p.id).join()}`);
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
  const grid = (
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
  return folded ? <div className="grid-fold">{grid}
    <button className="linkbtn fold-more" aria-expanded={false} onClick={() => actions.setFold(whole.id, undefined)}>{t("foldMore", { n: whole.plots.length - whole.fold! })}</button></div> : grid;
}
