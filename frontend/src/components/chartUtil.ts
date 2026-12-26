import { drawn } from "../i18n/drawn";
import { useEffect, useState } from "react";
import type uPlot from "uplot";
import { isClockTime } from "../moment";
import { gridCells, useApp, type Tab } from "../store";

/* Plot colors per theme. Read from this table (not from CSS) because React runs
   chart effects before App sets <html data-theme>. Keep in sync with index.css. */
/** The right axis' range with its zero at the height of the left one's: a difference put there read "20" on the left axis where it is 0. Only where both
 *  hold a zero, and while its lines keep a third of the height or more. */
export function zeroWith(left: [number, number], right: [number, number]): [number, number] {
  const at = -left[0] / (left[1] - left[0]), [a, b] = right;
  if (!(at > 0.02 && at < 0.98) || !(a <= 0 && b >= 0) || b <= a) return right;
  const hi = Math.max(b, (-a * (1 - at)) / at), lo = (-hi * at) / (1 - at);
  return hi - lo <= 3 * (b - a) ? [lo, hi] : right;
}

export const PLOT_THEME = {
  dark: { axis: "#8796a8", grid: "#1a2330", amber: "#f2a93b", amberInk: "#1b1305", label: "#d9e1ea", bg: "#0b1016", text: "#d9e1ea", danger: "#ef6b73" },
  light: { axis: "#5a6979", grid: "#edf1f5", amber: "#945d0b", amberInk: "#ffffff", label: "#1f2a36", bg: "#ffffff", text: "#1f2a36", danger: "#b9343e" },
} as const;

/** Dash patterns of preview lines, in order: axis 1, 2, 3 of a frame conversion are told apart by
 *  these (in the plot, in the separate preview charts and in their key in the panel). */
export const PREVIEW_DASH = [[6, 4], [2, 3], [12, 3, 2, 3]];

export type ThemeName = keyof typeof PLOT_THEME;

/* 26.U2: a line must stand out from the plot's background in either theme (WCAG: 3:1 for graphics).
   A colour that already does is drawn as it is - the user's own colours too; one that does not (a
   yellow on white, a dark blue on the dark plot) is lightened or darkened just enough. Session files
   keep the colour as chosen; only the drawing adapts. */
const lum = (hex: string): number => {
  const v = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255).map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
  return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2];
};
const contrast = (a: string, b: string) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
const mix = (hex: string, to: number, f: number) =>
  "#" + [1, 3, 5].map((i) => Math.round(parseInt(hex.slice(i, i + 2), 16) * (1 - f) + to * f).toString(16).padStart(2, "0")).join("");
const inkCache = new Map<string, string>();
export function ink(color: string, theme: ThemeName): string {
  if (!/^#[0-9a-fA-F]{6}$/.test(color)) return color;          // named / rgba colours: as given
  const key = `${theme}|${color}`;
  const hit = inkCache.get(key);
  if (hit) return hit;
  const bg = PLOT_THEME[theme].bg;
  let out = color.toLowerCase();
  const toward = theme === "dark" ? 255 : 0;                    // lighter on dark, darker on light
  for (let f = 0.08; contrast(out, bg) < 3 && f <= 1; f += 0.08) out = mix(color, toward, f);
  inkCache.set(key, out);
  return out;
}

/** UI text scale (accessibility): canvas text follows the same setting as the page. */
export const uiScale = () => parseFloat(getComputedStyle(document.documentElement).getPropertyValue("--ui-scale")) || 1;

/** B4: numbers on the canvas (axes, the cursor's flag) in the mono face of the design system, the page's
 *  font where it is not defined. */
function monoFamily(): string {
  const v = getComputedStyle(document.documentElement).getPropertyValue("--mono").trim();
  return v || getComputedStyle(document.body).fontFamily;
}

export function axisStyle(theme: ThemeName): uPlot.Axis {
  const pt = PLOT_THEME[theme];
  const font = `${Math.round(10 * uiScale())}px ${monoFamily()}`;
  return { stroke: pt.axis, grid: { stroke: pt.grid, width: 1 }, ticks: { stroke: pt.grid, width: 1 }, font, labelFont: font };
}

export function useSize(ref: React.RefObject<HTMLElement | null>) {
  const [size, setSize] = useState({ w: 0, h: 0 });
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => {
      const w = Math.floor(e.contentRect.width), h = Math.floor(e.contentRect.height);
      setSize((s) => (s.w === w && s.h === h ? s : { w, h }));
    });
    ro.observe(el);
    return () => ro.disconnect();
  }, [ref]);
  return size;
}

export const dpr = () => window.devicePixelRatio || 1;

/** Draw a small filled label (used for the cursor flag and state values). */
export function flag(ctx: CanvasRenderingContext2D, x: number, top: number, text: string, bg: string, fg: string,
  bounds: { left: number; width: number }, alpha = 1, place: "after" | "before" | "centre" = "after"): [number, number, number, number] {
  const r = dpr();
  ctx.font = `${11 * r * uiScale()}px ${monoFamily()}`;
  ctx.textBaseline = "middle";
  ctx.textAlign = "left"; // uPlot leaves textAlign set by its axis labels
  const tw = ctx.measureText(text).width + 10 * r, th = 17 * r * uiScale();
  let fx = place === "after" ? x + 1 : place === "before" ? x - tw : x - tw / 2;
  if (place === "after") { if (fx + tw > bounds.left + bounds.width) fx = x - tw; }
  else fx = Math.max(bounds.left, Math.min(bounds.left + bounds.width - tw, fx));      // kept whole inside the bounds
  ctx.globalAlpha = alpha;
  ctx.fillStyle = bg;
  ctx.fillRect(fx, top, tw, th);
  ctx.globalAlpha = 1;
  ctx.fillStyle = fg;
  ctx.fillText(drawn(text), fx + 5 * r, top + th / 2 + r);
  return [fx, top, tw, th];
}

/** Lines that connect points in the given order (X need not be monotonic). For X-Y plots. */
/** Index range [i0, i1) of the samples whose time is within `span` (times ascending), or everything. */
export function indexSpan(times: ArrayLike<number>, span: [number, number] | null): [number, number] {
  const n = times.length;
  if (!span || !n) return [0, n];
  const find = (v: number) => {                     // first index with times[i] >= v
    let lo = 0, hi = n;
    while (lo < hi) { const m = (lo + hi) >> 1; if (times[m] < v) lo = m + 1; else hi = m; }
    return lo;
  };
  const a = Number.isFinite(span[0]) ? find(span[0]) : 0;
  let b = find(span[1]);
  while (b < n && times[b] === span[1]) b++;        // include samples exactly at the time
  return [a, Math.max(a, b)];
}

/** orderedLines limited to an index range per series (the timeline's "up to the time" / window). */
export const orderedLinesIn = (range: (si: number) => [number, number]): uPlot.Series.PathBuilder => (u, si) => {
  const [i0, i1] = range(si);
  return orderedLinesFrom(u, si, i0, i1);
};

function orderedLinesFrom(u: uPlot, si: number, i0: number, i1: number) {
  const [xs, ys] = u.data[si] as unknown as [ArrayLike<number>, ArrayLike<number | null>];
  const stroke = new Path2D();
  let pen = false;
  for (let i = Math.max(0, i0); i < Math.min(xs.length, i1); i++) {
    const y = ys[i];
    if (y === null || y === undefined || !Number.isFinite(y)) { pen = false; continue; }
    const cx = u.valToPos(xs[i], "x", true), cy = u.valToPos(y, "y", true);
    if (pen) stroke.lineTo(cx, cy); else {
      stroke.moveTo(cx, cy); pen = true;
      if (!Number.isFinite(ys[i + 1] ?? NaN)) stroke.arc(cx, cy, 1.5 * dpr(), 0, 7);      // alone between two gaps: a dot - no point is left out of a picture
    }
  }
  const { left, top, width, height } = u.bbox;
  const clip = new Path2D();
  clip.rect(left, top, width, height);
  return { stroke, fill: null, clip, band: null, gaps: null, flags: 0 } as unknown as uPlot.Series.Paths;
}

/** Tick labels that stay readable on log axes (1e-5 instead of "0"). A small or large value keeps
 *  every digit it needs (2.5e-4, not "3e-4": one digit made neighbouring ticks wrong or equal). */
export function tickValues(_u: uPlot, splits: number[]): string[] {
  return splits.map((v) => {
    if (v === null || v === undefined || !Number.isFinite(v)) return "";
    const a = Math.abs(v);
    const r = +v.toPrecision(6);                 // drops float noise (3.0000000000000004e-4)
    if (a !== 0 && (a < 1e-3 || a >= 1e6)) return r.toExponential().replace("e+", "e");
    return String(r);
  });
}

/** FR1: the height of a time axis - its tick marks, a gap and one line of numbers (they scale with the text size). */
export const xAxisSize = () => Math.round(10 * uiScale()) + 12;
const axisNum = new Intl.NumberFormat(undefined, { maximumFractionDigits: 9 });
/** OR-S2b: a time that is a clock's (seconds since 1970 that fall in 2000 .. 2100, as the server's `clock_start`) is
 *  read as the time of day in UTC - "10:42:07", the date on the first tick ("2026-03-01 10:42:07"), tenths where the
 *  ticks are closer than a second - not 1,772,359,327. null for any other time. */
export function clockTicks(splits: number[], unit: string): string[] | null {
  const ok = splits.filter((v) => v !== null && v !== undefined && Number.isFinite(v));
  if (!ok.length || (unit && unit !== "s") || !ok.every(isClockTime)) return null;
  const step = ok.length > 1 ? Math.abs(ok[1] - ok[0]) : 1;
  const digits = step >= 1 ? 0 : step >= 0.1 ? 1 : step >= 0.01 ? 2 : 3;
  let shown = "", wide = false;
  return splits.map((v) => {
    if (v === null || v === undefined || !Number.isFinite(v)) return "";
    const iso = new Date(Math.round(v * 1000)).toISOString();      // 2026-03-01T10:42:07.123Z
    const day = iso.slice(0, 10);
    const time = iso.slice(11, digits ? 20 + digits : 19).replace(/\.$/, "");
    // the date where it starts and where it changes; the tick after it stays unnumbered - the date reaches over its place
    const dated = day !== shown, room = !wide;
    wide = dated;
    shown = day;
    return dated ? `${day} ${time}` : room ? time : "";
  });
}

/** FR1: the time axis' numbers, the last one with the unit ("220  240 s") - no line of its own for it. */
export function timeTicks(splits: number[], unit: string): string[] {
  const clock = clockTicks(splits, unit);
  if (clock) return clock;
  const out = splits.map((v) => (v === null || v === undefined || !Number.isFinite(v) ? "" : axisNum.format(+v.toPrecision(12))));
  if (unit && out.length) out[out.length - 1] += ` ${unit}`;
  return out;
}


/* F24: with linked time the plots of a column must start and end at the same x, or the same moment
   sits at different places (a value axis with a unit or long labels is wider). Each chart reports
   the room it needs left and right of its plot area; every chart of the column uses the largest. */
const ALIGNED_MODES = new Set(["time", "spec", "env"]);

function columnPeers(tab: Tab, plotId: string): string[] {
  // LY4: the plots drawn over the same columns (a plot spanning two columns lines up with the others that do)
  const { cells } = gridCells(tab);
  const me = cells.find((x) => tab.plots[x.i].id === plotId);
  if (!me) return [plotId];
  return cells.filter((x) => x.c === me.c && x.cs === me.cs && ALIGNED_MODES.has(tab.plots[x.i].mode ?? "time")).map((x) => tab.plots[x.i].id);
}

export function reportGutter(plotId: string, l: number, r: number) {
  const g = useApp.getState().gutters[plotId];
  if (g && g[0] === l && g[1] === r) return;
  useApp.setState((s) => ({ gutters: { ...s.gutters, [plotId]: [l, r] } }));
}

/** U3: a time plot's shown time window, for the tab's band above the plots (UI only). */
export function publishXView(plotId: string, u: { scales: Record<string, { min?: number | null; max?: number | null }> }) {
  const a = u.scales.x?.min, b = u.scales.x?.max;
  if (a == null || b == null || !(b > a)) return;
  const cur = useApp.getState().xViews[plotId];
  if (cur && cur[0] === a && cur[1] === b) return;
  useApp.setState((s) => ({ xViews: { ...s.xViews, [plotId]: [a, b] } }));
}

/** The room left and right of the plot area that this plot's column uses (px; 0 before anyone reported). */
export function useGutter(tab: Tab, plotId: string, on = true): [number, number] {
  const ids = columnPeers(tab, plotId);
  const L = useApp((s) => Math.max(0, ...ids.map((id) => s.gutters[id]?.[0] ?? 0)));
  const R = useApp((s) => Math.max(0, ...ids.map((id) => s.gutters[id]?.[1] ?? 0)));
  useEffect(() => () => {
    if (!on) return;
    useApp.setState((s) => {
      if (!(plotId in s.gutters)) return {};
      const g = { ...s.gutters };
      delete g[plotId];
      return { gutters: g };
    });
  }, [plotId, on]);
  return [L, R];
}


/* F27: a wheel step's size from what the device sends. A mouse notch is ~100 px (or 3 lines) and
   zooms by 25 %, as before; a trackpad sends many small steps and zooms in proportion (it zoomed
   25 % per event - far too fast). `deltaMode` 1 = lines, 2 = pages. */
export function wheelPixels(e: WheelEvent): { dx: number; dy: number } {
  const k = e.deltaMode === 1 ? 16 : e.deltaMode === 2 ? (window.innerHeight || 800) : 1;
  return { dx: e.deltaX * k, dy: e.deltaY * k };
}
/** The zoom factor of one wheel step (< 1 = in), or null when it is not a vertical scroll. */
export function wheelZoom(e: WheelEvent): number | null {
  const { dx, dy } = wheelPixels(e);
  if (dy === 0 || Math.abs(dx) > Math.abs(dy)) return null;
  return Math.min(2, Math.max(0.5, Math.exp(Math.max(-120, Math.min(120, dy)) * 0.00223)));   // 100 px -> 1.25
}
/** Wheel steps in one gesture (closer than this) make one zoom-history step, not one each. */
export const WHEEL_GESTURE_MS = 400;

/* A drag on a time plot zooms by its direction (the owner, 2026-11-16 - no zoom-mode button): nearly sideways =
   time only, nearly up / down = values only, diagonal = a box. uPlot's `drag.uni` is a pixel threshold - an axis
   zooms when the drag along it reaches it - so it is set during the drag to a share of the longer side: a drag
   within about 17° of an axis (22° until a person's own box, 50 by 130 pixels, zoomed the values alone) stays on that axis, whatever its length. */
export const DRAG_UNI_MIN = 20;
const DRAG_STRAIGHT = 0.3;
export const dragUni = (dx: number, dy: number) => Math.max(DRAG_UNI_MIN, DRAG_STRAIGHT * Math.max(dx, dy));
/** What a drag of (dx, dy) pixels zooms, as uPlot decides it with dragUni (for tests and hints). */
export function dragAxes(dx: number, dy: number): "x" | "y" | "xy" {
  const uni = dragUni(dx, dy);
  const x = dx >= uni, y = dy >= uni;
  return x && y ? "xy" : x ? "x" : y ? "y" : dy > dx ? "y" : "x";
}

/* Z1 (owner, 2026-11-22: "I still cannot zoom on the y axis, only x - fix it everywhere"): a zoom of both axes for
   the plots that have their own axes - XY, FFT, step response, the envelope's values. As on a time plot: the drag's
   direction picks the axes (sideways x, up / down y, diagonal a box); the wheel zooms around the pointer - both axes
   in an XY plot, else x; as on a time plot over the value axis or with Shift the values, over the x axis or with Alt
   x only, with Ctrl both; a double click shows everything. The
   zoom is kept here and given back by each scale's range: uPlot re-ranges an automatic y whenever x changes. */
export type BoxZoom = { x: [number, number] | null; y: [number, number] | null };

/** A scale's range that keeps the zoom; else `base` (the plot's own: limits, padding, a log axis). */
export function zoomRange(z: BoxZoom, key: "x" | "y", base: (mn: number, mx: number) => [number, number]) {
  return (_u: uPlot, mn: number, mx: number): uPlot.Range.MinMax => {
    const r = z[key];
    return r ? [r[0], r[1]] : base(mn, mx);
  };
}

/** The selection as a zoom: which axes by the box's shape (uPlot spans the whole of an axis it does not zoom). */
export function boxZoomSelect(z: BoxZoom, onX?: (a: number, b: number) => void) {
  return (u: uPlot) => {
    const s = { left: u.select.left, top: u.select.top, width: u.select.width, height: u.select.height };   // a copy: cleared below
    u.setSelect({ left: 0, top: 0, width: 0, height: 0 }, false);
    const W = u.over.clientWidth, H = u.over.clientHeight;
    const xs = s.width >= 4 && s.width < W - 1, ys = s.height >= 4 && s.height < H - 1;
    if (!xs && !ys) return;
    if (xs) {
      const a = u.posToVal(s.left, "x"), b = u.posToVal(s.left + s.width, "x");
      if (onX) onX(Math.min(a, b), Math.max(a, b)); else z.x = [Math.min(a, b), Math.max(a, b)];
    }
    if (ys) {
      const a = u.posToVal(s.top + s.height, "y"), b = u.posToVal(s.top, "y");
      z.y = [Math.min(a, b), Math.max(a, b)];
    }
    u.setData(u.data, true);
  };
}

/** The wheel and the double click; returns what undoes them. `both`: the wheel zooms x and y together (XY). */
export function attachBoxZoom(u: uPlot, z: BoxZoom, opts: { both?: boolean; logY?: boolean; onX?: (r: [number, number] | null) => void } = {}) {
  const root = u.root;
  (root as unknown as { svPlot?: uPlot }).svPlot = u;          // the tests read its scales here
  const onWheel = (e: WheelEvent) => {
    const f = wheelZoom(e);
    if (f === null) return;
    const r = u.over.getBoundingClientRect();
    const inside = e.clientX >= r.left && e.clientX <= r.right && e.clientY >= r.top && e.clientY <= r.bottom;
    const onValueAxis = !inside && e.clientX < r.left && e.clientY >= r.top && e.clientY <= r.bottom;
    const onTimeAxis = !inside && e.clientY > r.bottom && e.clientX >= r.left && e.clientX <= r.right;
    if (!inside && !onValueAxis && !onTimeAxis) return;
    e.preventDefault();
    // as on a time plot: Shift the values, Alt x only, Ctrl both; else XY both, the others x
    const doY = onValueAxis || (inside && (e.shiftKey || e.ctrlKey || (!!opts.both && !e.altKey)));
    const doX = onTimeAxis || (inside && (e.altKey || e.ctrlKey || (!e.shiftKey && !doY) || (!!opts.both && !e.shiftKey)));
    if (doX) {
      const xv = u.posToVal(Math.min(Math.max(e.clientX - r.left, 0), r.width), "x"), sx = u.scales.x;
      const nx: [number, number] = [xv - (xv - sx.min!) * f, xv + (sx.max! - xv) * f];
      if (opts.onX) opts.onX(nx); else z.x = nx;
    }
    if (doY) {
      const sy = u.scales.y, yv = u.posToVal(Math.min(Math.max(e.clientY - r.top, 0), r.height), "y");
      if (opts.logY && sy.min! > 0 && yv > 0) {             // a log axis: around the pointer in decades
        const l = Math.log10(yv), lo = Math.log10(sy.min!), hi = Math.log10(sy.max!);
        z.y = [10 ** (l - (l - lo) * f), 10 ** (l + (hi - l) * f)];
      } else z.y = [yv - (yv - sy.min!) * f, yv + (sy.max! - yv) * f];
    }
    u.setData(u.data, true);
  };
  const onDbl = () => { z.x = null; z.y = null; if (opts.onX) opts.onX(null); u.setData(u.data, true); };
  root.addEventListener("wheel", onWheel, { passive: false });
  u.over.addEventListener("dblclick", onDbl);
  return () => { root.removeEventListener("wheel", onWheel); u.over.removeEventListener("dblclick", onDbl); };
}

/** A line's value at sample `i` of the joined time axis - ONE instant for every line, as the cursor reads it: where the line has no
 *  sample there (undefined: another line's), between its own two neighbours; a state holds the one before. The nearest samples of two
 *  signals at different rates read as a difference that was not there (2026-12-25: 2.3 for 2.0 degrees). `turn`: a full turn of an angle's
 *  unit - from 179 to −179 it goes the short way, as the angle did. Null: a gap, or outside. */
export function valueAt(xs: ArrayLike<number>, ys: ArrayLike<number | null | undefined>, i: number, holds = false, turn = 0): number | null {
  const v = ys[i];
  if (v !== undefined) return v;
  let a = i - 1, b = i + 1;
  while (a >= 0 && ys[a] === undefined) a--;
  if (a < 0 || ys[a] === null) return null;
  if (holds) return ys[a] as number;
  while (b < xs.length && ys[b] === undefined) b++;
  if (b >= xs.length || ys[b] === null) return null;
  const p = ys[a] as number;
  let q = ys[b] as number;
  if (turn && Math.abs(q - p) > turn / 2) {
    q += q < p ? turn : -turn;
    const v0 = p + ((q - p) * (xs[i] - xs[a])) / (xs[b] - xs[a]);
    const from = Math.min(p, ys[b] as number) < 0 ? -turn / 2 : 0;       // written -180..180, or 0..360
    return ((((v0 - from) % turn) + turn) % turn) + from;
  }
  return p + ((q - p) * (xs[i] - xs[a])) / (xs[b] - xs[a]);
}

const wraps = new WeakMap<object, boolean>();
/** `full` when a drawn line is an angle that goes through its wrap - it stays inside one turn and jumps by nearly a whole one - else
 *  0: a servo or a crank angle in degrees is read straight (the server's rule for the cursor: reportparts.py turns_over). */
export function turnSeen(ys: ArrayLike<number | null | undefined>, full: number): number {
  if (!full) return 0;
  let w = wraps.get(ys as object);
  if (w === undefined) {
    let lo = Infinity, hi = -Infinity, jump = 0, was: number | null = null;
    for (let i = 0; i < ys.length; i++) { const v = ys[i]; if (v === undefined || v === null || !Number.isFinite(v)) continue;
      if (v < lo) lo = v; if (v > hi) hi = v; if (was !== null) jump = Math.max(jump, Math.abs(v - was)); was = v; }
    wraps.set(ys as object, w = hi - lo <= full * 1.01 && jump > 0.8 * full);
  }
  return w ? full : 0;
}
