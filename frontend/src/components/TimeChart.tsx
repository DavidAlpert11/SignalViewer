import { drawn } from "../i18n/drawn";
import { asPlotted, shownAnswer } from "../answer";
import { answerOn, drawAnswerOver, drawAnswerUnder, type AnswerDrawing, type AnswerHere } from "./answerDraw";
import { shownPlaces } from "../whereElse";
import { countRender } from "../perf";
import { momentFull, stretchText } from "../moment";
import { useEffect, useMemo, useRef, useState } from "react";
import uPlot from "uplot";
import { api, isAborted, type Series, latest } from "../api";
import { joinTables } from "../joinTables";
import { actions, recordingLook, rangeKey, shownSpan, yRangeKey, useApp, type Plot, type PlotSignal, type PreviewLine, type Range, type Tab, tabBandLanes } from "../store";
import { cursorDecimals, cursorTimeText, labelsOf, labelText, runsBehind, runsDataKey } from "../values";
import { fmtNum, translate } from "../i18n";
import { plotSignalUnit, signalUnit, turnIn } from "../units";
import { timeUnitOf } from "../timeAxis";
import { DASH, fade, lineLook, setpointPairs, setpointsIn } from "../desired";
import { drawCondsOn, drawLogMarksOn, drawStatesOn, laneCss, laneRows, type StateMarks } from "./timeChartDraw";
import { axisStyle, tickValues, timeTicks, xAxisSize, dpr, DRAG_UNI_MIN, dragUni, flag, ink, PLOT_THEME, PREVIEW_DASH, publishXView, reportGutter, uiScale, useGutter, useSize, WHEEL_GESTURE_MS, wheelPixels, wheelZoom, turnSeen, valueAt, zeroWith } from "./chartUtil";
import { PRESENTER_LINE, shownScale } from "../presenter";
import { denseShapes } from "./denseLine";
import { countInfinite, lonePoints, padFlat, type Cell } from "./lonePoints";
import { laneInPlot, laneName } from "../stripRows";

interface Props {
  tab: Tab; plot: Plot; index: number; onLoading: (b: boolean) => void;
  /** A preview plot of its own (not in the workspace): only these dashed lines, index -1. */
  previewOnly?: PreviewLine[];
}

/** MRi: a dense line's path builder - its pixel columns filled at its width `w` (device px), its dash pattern along x
 *  (components/denseLine.ts). Not stroked: a wide stroke over a dense zig-zag costs 25-90x without a GPU.
 *  FINB (1.58, the 1.57 comparison): an opaque line's column rects are not one Path2D (Skia rasterises thousands of
 *  overlapping rects in a path 5-90x slower) but fillRect calls in the drawSeries hook (drawDenseRects) - as fast as
 *  1.57's 1 px stroke at every width. A translucent line (a faded setpoint) keeps the path: overlapping fillRects would
 *  darken where columns overlap. The joins across empty columns stay a path either way. */
const DENSE_RECTS = new WeakMap<uPlot, Map<number, { rects: number[]; color: string }>>();
const OPAQUE = /^#(?:[0-9a-f]{3}|[0-9a-f]{6})$/i;
function densePaths(color: string, w: number, dash: number[] | null): uPlot.Series.PathBuilder {
  const direct = OPAQUE.test(color);
  return (u, si, i0, i1) => {
    const xs = u.data[0] as ArrayLike<number>, ys = u.data[si] as ArrayLike<number | null>;
    const sk = u.series[si].scale ?? "y";
    const { rects, quads } = denseShapes(xs, ys, Math.max(0, i0 - 1), Math.min(xs.length - 1, i1 + 1),
      (v) => u.valToPos(v, "x", true), (v) => u.valToPos(v, sk, true), { w, pattern: dash, origin: u.bbox.left });
    const p = new Path2D();
    let byU = DENSE_RECTS.get(u);
    if (!byU) DENSE_RECTS.set(u, byU = new Map());
    if (direct) byU.set(si, { rects, color });
    else {
      byU.delete(si);
      for (let k = 0; k < rects.length; k += 4) p.rect(rects[k], rects[k + 1], rects[k + 2], rects[k + 3]);
    }
    for (let k = 0; k < quads.length; k += 8) {
      p.moveTo(quads[k], quads[k + 1]); p.lineTo(quads[k + 2], quads[k + 3]); p.lineTo(quads[k + 4], quads[k + 5]); p.lineTo(quads[k + 6], quads[k + 7]); p.closePath();
    }
    return { stroke: null, fill: p, _fill: color, flags: 0 };
  };
}
/** FINB: the drawSeries hook - an opaque dense line's columns, right after uPlot drew its series (the order of the lines kept). */
function drawDenseRects(u: uPlot, si: number) {
  const d = DENSE_RECTS.get(u)?.get(si);
  if (!d || !d.rects.length) return;
  const ctx = u.ctx, b = u.bbox, r = d.rects;
  ctx.save();
  ctx.beginPath(); ctx.rect(b.left, b.top, b.width, b.height); ctx.clip();
  ctx.fillStyle = d.color;
  // x on whole device pixels: neighbouring columns meet without a lighter seam (each rect is smoothed on its own)
  for (let k = 0; k < r.length; k += 4) { const x0 = Math.round(r[k]); ctx.fillRect(x0, r[k + 1], Math.max(1, Math.round(r[k] + r[k + 2]) - x0), r[k + 3]); }
  ctx.restore();
}

/** W13.2: the tabs whose first plot drew in already (this session), and the size above which it does not */
const drawnIn = new Map<string, number>();
const DRAW_IN_MAX = 400_000;

export default function TimeChart({ tab, plot, index, onLoading, previewOnly }: Props) {
  countRender("TimeChart");
  const theme = useApp((s) => s.theme);
  const lang = useApp((s) => s.lang);
  const scale = useApp(shownScale);
  const presenter = useApp((s) => s.presenter);       // RL-I: thicker lines (the plot is rebuilt: scale changes too)
  const runs = useApp((s) => s.runs);
  const highlight = useApp((s) => s.highlightRec[plot.id] ?? null);     // MR3: *Highlight one recording* (UI only)
  const dataVersion = useApp((s) => s.dataVersion);
  const gutter = useGutter(tab, plot.id, !previewOnly);
  const key = rangeKey(tab, plot);
  const yKey = yRangeKey(tab, plot);
  const yZoom = useApp((s) => s.yRanges[yKey] ?? null);
  const yZoomRef = useRef<Range>(yZoom);
  /* flight-log events (ArduPilot .bin) of the files in this plot, as markers along the top */
  const logs = useApp((s) => s.logs);
  const logMarkers = useApp((s) => s.logMarkers);
  const notes = useApp((s) => s.ws.notes);
  const markRef = useRef<{ t: number; t2?: number; text: string; level: string }[]>([]);
  // OR-D2: an event's name is written once - in the tab's active plot; the others keep its line and marker
  const namesHere = tab.plots.length < 2 || tab.active === index;
  const namesRef = useRef(namesHere);
  namesRef.current = namesHere;
  useEffect(() => { uRef.current?.redraw(false); }, [namesHere]);
  yZoomRef.current = yZoom;
  const storeRange = useApp((s) => s.ranges[key]);
  const range = storeRange === undefined ? (plot.xlim ?? null) : storeRange;
  const rangeRef = useRef(range);
  rangeRef.current = range;
  const cursor = useApp((s) => s.cursor);
  const storePreview = useApp((s) => (s.preview && !s.preview.separate && s.preview.plotId === plot.id ? s.preview : null));
  const preview = previewOnly ? { lines: previewOnly } : storePreview;
  const valuesOnPlot = useApp((s) => s.valuesOnPlot);
  const cvals = useApp((s) => s.cvals);
  const linkY = !!tab.linkY;
  const yUnion = useApp((s) => {
    if (!tab.linkY) return null;
    let lo = Infinity, hi = -Infinity;
    for (const p of tab.plots) {
      if ((p.mode ?? "time") !== "time" || p.ylim) continue;
      const e = s.yExtents[p.id];
      if (e) { lo = Math.min(lo, e[0]); hi = Math.max(hi, e[1]); }
    }
    return Number.isFinite(lo) && hi > lo ? `${lo}|${hi}` : null;
  });
  const playMode = useApp((s) => s.playMode);
  const windowSec = useApp((s) => s.windowSec);
  const valRef = useRef({ cvals, valuesOnPlot, signals: plot.signals, playMode, windowSec });
  valRef.current = { cvals, valuesOnPlot, signals: plot.signals, playMode, windowSec };

  const wrapRef = useRef<HTMLDivElement>(null);
  const uRef = useRef<uPlot | null>(null);
  const overlayRef = useRef<((u: uPlot) => void) | null>(null);
  const cursorRef = useRef(cursor);
  const gestRef = useRef<"x" | "y" | "xy">("x");             // T19: the mode of the drag in progress
  cursorRef.current = cursor;
  const size = useSize(wrapRef);
  const [series, setSeries] = useState<Series[]>([]);
  const [states, setStates] = useState<StateMarks>({});
  const statesRef = useRef(states);
  statesRef.current = states;
  // named conditions shown on this plot: their stretches in the files this plot draws from
  const condRef = useRef<{ color: string; focus: boolean; iv: [number, number][]; wash?: boolean }[]>([]);
  const conditions = useApp((s) => s.ws.conditions);
  const condResults = useApp((s) => s.condResults);
  const autoMarks = useApp((s) => s.autoMarks);
  const autoShade = useApp((s) => s.autoEvents.shade);
  const condFocus = useApp((s) => s.condFocus);
  const whereElse = useApp((s) => s.whereElse);
  const stripSel = useApp((s) => s.stripSel);
  const changeMarks = useApp((s) => s.changeMarks);
  // LEAP C: the answer drawn on this plot's signal (drawn by the hooks below; the value axis makes room for it)
  const checksOf = useApp((s) => (plot.answer ? s.checksOf : null));
  const answer = useMemo(() => (checksOf ? shownAnswer(plot, checksOf) : null), [checksOf, plot]);
  const answerRef = useRef(answer);
  answerRef.current = answer;
  const changeRef = useRef<{ t: number; color: string }[]>([]);

  const sigIds = plot.signals.map((s) => s.sig);
  const sigKey = sigIds.join("|");
  // the tab's shared lanes (e.g. the flight mode on every plot) and the ones on every plot of every
  // tab, unless this plot already shows them - each lane once
  const globalStates = useApp((s) => s.ws.globalStates);
  // U3: lanes the tab shows once above its plots are not repeated here (unless this plot asks for them)
  const inBand = plot.ownBand ? [] : tabBandLanes(globalStates, tab);
  // WA: a lane inside a plot is the recording of the plot's lines (laneInPlot) - one swapped to B by *Show B instead
  // of A* draws B's lane itself, the band above keeps the tab's. Drawn id -> the tab's lane (its menu, its tooltip)
  const laneFrom = new Map<string, string>();
  for (const id of new Set([...(globalStates ?? []), ...(tab.sharedStates ?? [])])) {
    const d = laneInPlot(runs, id, sigIds);
    if (plot.signals.some((s) => s.sig === d) || (d === id && inBand.includes(id)) || laneFrom.has(d)) continue;
    laneFrom.set(d, id);
  }
  const shared = [...laneFrom.keys()];
  const stateIds = [...plot.signals.filter((s) => s.state).map((s) => s.sig), ...shared];
  const stateKey = stateIds.join("|");
  const runsKey = runsDataKey(runs);
  const runsRef = useRef(runs);
  runsRef.current = runs;
  const labelsKey = sigIds.map((id) => Object.keys(labelsOf(runs, id) ?? {}).length).join("|");

  /* ------------------------ fetch display points ------------------------ */
  const widthBucket = Math.max(400, Math.ceil(size.w / 200) * 200);
  useEffect(() => {
    if (!sigIds.length) { setSeries([]); return; }
    let cancelled = false;
    // P3: a pan or zoom burst makes a request per step - the older ones are aborted, not waited for
    const ctl = new AbortController();
    const h = window.setTimeout(async () => {
      onLoading(true);
      try {
        // signals with their own time offset are fetched for their shifted window
        const groups = new Map<number, string[]>();
        plot.signals.forEach((ps) => { const o = ps.tOffset ?? 0; groups.set(o, [...(groups.get(o) ?? []), ps.sig]); });
        const parts = await Promise.all(Array.from(groups, ([off, ids]) =>
          api.data(ids, range ? range[0] - off : null, range ? range[1] - off : null, widthBucket * 2, ctl.signal)));
        if (!cancelled) setSeries(parts.flat());
      } catch (e) {
        if (!cancelled && !isAborted(e)) useApp.getState().toast({ kind: "error", text: String((e as Error).message) });
      } finally {
        if (!cancelled) onLoading(false);
      }
    }, 60);
    return () => { cancelled = true; window.clearTimeout(h); ctl.abort(); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sigKey, range?.[0], range?.[1], widthBucket, dataVersion, runsKey, plot.signals.map((p) => p.tOffset ?? 0).join("|")]);

  /* state transitions in the visible range */
  useEffect(() => {
    if (!stateIds.length) { setStates({}); return; }
    let cancelled = false;
    const h = window.setTimeout(async () => {
      try {
        const r = await latest(`states:${plot.id}`, () => api.states(stateIds, range?.[0] ?? null, range?.[1] ?? null, Math.max(200, Math.round(size.w))));
        if (!cancelled) setStates(r.states);
      } catch { /* non-fatal: line still drawn */ }
    }, 80);
    return () => { cancelled = true; window.clearTimeout(h); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [stateKey, range?.[0], range?.[1], dataVersion, runsKey, Math.round(size.w / 100)]);

  useEffect(() => {
    const shown = series.reduce((a, s) => a + s.n, 0), total = series.reduce((a, s) => a + s.total, 0);
    const st = useApp.getState();
    useApp.setState({ decimation: { ...st.decimation, [plot.id]: { shown, total } } });
  }, [series, plot.id]);

  /* ------------------------- build aligned data ------------------------- */
  const styleKey = plot.signals.map((s) => `${s.sig}:${s.color}:${s.width}:${s.scale}:${s.offset}:${s.state ? 1 : 0}:${s.tOffset ?? 0}:${s.limits?.lo ?? ""}:${s.limits?.hi ?? ""}:${s.axis ?? ""}:${s.dash ?? ""}:${s.lineStyle ?? ""}:${s.autoStyle ?? ""}`).join("|");
  const aligned = useMemo(() => {
    const ok = plot.signals
      .map((ps) => ({ ps, s: series.find((x) => x.id === ps.sig) }))
      .filter((v): v is { ps: typeof v.ps; s: Series } => !!v.s && !v.s.missing && v.s.n > 0);
    // RV10 (review §4.5): a setpoint is drawn after (above) the other lines - under its measured value it was hidden
    const sp = setpointsIn(ok.map((v) => v.ps));
    if (sp.size) ok.sort((a, b) => (sp.has(a.ps.sig) ? 1 : 0) - (sp.has(b.ps.sig) ? 1 : 0));
    const pv = preview?.lines.filter((l) => l.x.length) ?? [];
    if (!ok.length && !pv.length) return null;           // an empty plot still shows a preview
    let infinite = 0;                                    // RB-1: +/-inf is not drawn nor scaled to; the plot says how many
    const tables = ok.map(({ ps, s }) => {
      infinite += countInfinite(s.y);
      const y: (number | null)[] = new Array(s.n);
      for (let i = 0; i < s.n; i++) {
        const v = s.y[i];
        y[i] = Number.isFinite(v) ? v * ps.scale + ps.offset : null;
      }
      const off = ps.tOffset ?? 0;
      return [off ? Array.from(s.x, (v) => v + off) : Array.from(s.x), y] as uPlot.AlignedData;
    });
    // MR3: a repeated recording colour drawn wider / thinner, a highlighted recording wider and the others thin grey
    const look = recordingLook(plot, runsRef.current, highlight, PLOT_THEME[theme].axis);
    const sigs = ok.map((v) => { const lk = look?.get(v.ps.sig);
      return { ...v.ps, color: ink(lk?.color ?? v.ps.color, theme), width: lk ? Math.max(0.5, v.ps.width * lk.widthMul) : v.ps.width }; });    // 26.U2: readable in either theme
    for (const l of pv) tables.push([Array.from(l.x), Array.from(l.y, (v) => (Number.isFinite(v) ? v : null))] as uPlot.AlignedData);
    const data = joinTables(tables, ok.map(({ ps }) => !!ps.state || !!labelsOf(runsRef.current, ps.sig)));                     // P3: uPlot.join's result, 2x faster for many signals
    // dense: about a point per pixel or more (decimated min/max) - drawn by the fast path (densePaths below)
    const dense = ok.map(({ s }) => s.decimated || s.n >= widthBucket * 0.75);
    return { data, sigs, dense, infinite, previewLabels: pv.map((l) => l.label) };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [series, styleKey, preview, widthBucket, theme, highlight, runsKey]);
  const alignedRef = useRef(aligned);
  alignedRef.current = aligned;
  const builtWith = useRef<typeof aligned>(null);
  /* W13.2: the first time a tab's plot draws, its traces draw in left to right (~400 ms) - once per tab,
     never on a zoom / pan / refresh, not for big data (above DRAW_IN_MAX points) nor for reduced motion */
  const hasLines = !!aligned && aligned.sigs.length > 0;
  useEffect(() => {
    const el = wrapRef.current;
    // the tab's plots that draw together (within a second of its first) draw in together
    const first = drawnIn.get(tab.id);
    if (!hasLines || !el || previewOnly || (first !== undefined && performance.now() - first > 1000)) return;
    if (first === undefined) drawnIn.set(tab.id, performance.now());
    const points = series.reduce((a, x) => a + x.n, 0);
    if (points > DRAW_IN_MAX || window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return;
    el.classList.add("draw-in");
    (window as unknown as { __svDrawIn?: number }).__svDrawIn = ((window as unknown as { __svDrawIn?: number }).__svDrawIn ?? 0) + 1;
    const h = window.setTimeout(() => el.classList.remove("draw-in"), 450);
    return () => window.clearTimeout(h);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [hasLines]);
  /* what the plot is BUILT from (series, their styles, a preview line): new data alone is set
     into the existing plot instead of destroying and recreating it on every zoom step */
  const structKey = aligned
    // limits too: they are drawn by a hook that reads the sigs the plot was built with - a new limit
    // alone set no new data, so its dashed line never appeared (only after another style change)
    ? aligned.sigs.map((s) => `${s.sig}:${s.color}:${s.width}:${s.state ? 1 : 0}:${s.axis === "right" ? "R" : ""}:${s.limits?.lo ?? ""}:${s.limits?.hi ?? ""}:${s.dash ?? ""}:${s.lineStyle ?? ""}:${s.autoStyle ?? ""}`).join("|") + `|${aligned.previewLabels.join("|")}`
    : "none";
  /* every line is drawn at its width. A dense one is not stroked (MR4 measured, Chromium without a GPU, 4 lines x 3200
     min/max points on 1600 px: a 2 px stroke 240-880 ms a redraw against 5-10 ms at 1 device px): its pixel columns are
     filled as rects of its width (densePaths, components/denseLine.ts; tools/measure_dense_lines.py). */
  const lineWidth = (a: NonNullable<typeof aligned>, k: number) => (presenter ? a.sigs[k].width * PRESENTER_LINE : a.sigs[k].width);

  /* report this plot's visible value range (for linked value axes) */
  useEffect(() => {
    if (!aligned) return;
    const d = aligned.data;
    const xs = d[0] as number[];
    const lo0 = range ? range[0] : -Infinity, hi0 = range ? range[1] : Infinity;
    let lo = Infinity, hi = -Infinity;
    for (let k = 1; k < d.length; k++) {
      const ys = d[k] as (number | null)[];
      for (let i = 0; i < xs.length; i++) {
        const v = ys[i];
        if (v === null || v === undefined || xs[i] < lo0 || xs[i] > hi0) continue;
        if (v < lo) lo = v; if (v > hi) hi = v;
      }
    }
    if (!Number.isFinite(lo)) return;
    const st = useApp.getState();
    const cur = st.yExtents[plot.id];
    if (!cur || cur[0] !== lo || cur[1] !== hi) useApp.setState({ yExtents: { ...st.yExtents, [plot.id]: [lo, hi] } });
  }, [aligned, range?.[0], range?.[1], plot.id]);

  // NC-6: the axis is built with its unit: a conversion (F to C) kept the numbers of one beside the name of the other
  const unitsKey = plot.signals.map((s) => plotSignalUnit(runs, s) ?? "").join("|");
  /* ----------------------------- create uPlot ----------------------------- */
  useEffect(() => {
    const host = wrapRef.current;
    uRef.current?.destroy();
    uRef.current = null;
    const aligned = alignedRef.current;
    builtWith.current = aligned;
    if (!host || !aligned || size.w < 50 || size.h < 50) return;

    const pt = PLOT_THEME[theme];
    const axis = axisStyle(theme);
    const sigs = aligned.sigs;
    const setpoints = setpointsIn(sigs);
    let left: [number, number] = [0, 1];                 // the left axis' range, as last worked out: the right one's zero stands at its zero

    /* State signals: one lane each, a coloured block per state with its text (or value) inside.
       Shared with ordinary lines: thin lanes along the bottom (the value axis makes room for them).
       Only states in the plot: the lanes fill it, one under the other, each with its name. */
    const ownStates = sigs.filter((s) => s.state);
    const onlyStates = ownStates.length > 0 && ownStates.length === sigs.length;
    const stateSigs = [...ownStates, ...shared.filter((id) => runsRef.current.some((r) => r.signals.some((x) => x.id === id)))
      .map((id) => ({ sig: id, label: laneName(runsRef.current, id, sigIds), color: "#8B949E", width: 1, scale: 1, offset: 0, state: true, shared: true } as typeof sigs[number] & { shared: boolean }))];
    const laneLayout = (u: uPlot) => laneRows(u, stateSigs.length, onlyStates);
    const drawConds = (u: uPlot) => drawCondsOn(u, condRef.current, changeRef.current);
    const hatch: { p: CanvasPattern | null } = { p: null };       // made once per plot, on the first draw
    const drawLogMarks = (u: uPlot) => drawLogMarksOn(u, markRef.current, theme, namesRef.current);
    const drawStates = (u: uPlot) => drawStatesOn(u, { stateSigs, onlyStates, marks: statesRef.current, runs: runsRef.current, theme, hatch });

    const drawCursor = (u: uPlot, ctx: CanvasRenderingContext2D) => {
      const c = cursorRef.current;
      if (!c.on) { delete ctx.canvas.dataset.flags; return; }
      const { left, top, width, height } = u.bbox;
      ctx.save();
      const boxes: number[][] = [];
      // FR3: the cursors' times are written in the time axis' margin, under the plot - not on the curves. One
      // cursor: centred on its line; two: each on the outer side of its line, so nothing sits between them
      const both = c.dual && c.t1 !== null && c.t2 !== null;
      for (const [tv, tag] of [[c.t1, "1"], [c.dual ? c.t2 : null, "2"]] as [number | null, string][]) {
        if (tv === null) continue;
        const x = Math.round(u.valToPos(tv, "x", true)) + 0.5;
        if (x < left - 1 || x > left + width + 1) continue;
        // B4: both cursors dashed amber (the plot's lines stay solid and in front); cursor 2 a finer dash
        ctx.strokeStyle = pt.amber;
        ctx.lineWidth = dpr() * (tag === "1" ? 1.5 : 1.25);
        ctx.setLineDash(tag === "1" ? [4 * dpr(), 3 * dpr()] : [2 * dpr(), 3 * dpr()]);
        ctx.beginPath(); ctx.moveTo(x, top); ctx.lineTo(x, top + height); ctx.stroke();
        ctx.setLineDash([]);
        const other = tag === "1" ? c.t2 : c.t1;
        const place = !both ? "centre" : tv < other! || (tv === other && tag === "1") ? "before" : "after";
        const fy = Math.min(top + height + 2 * dpr(), ctx.canvas.height - 17 * dpr() * uiScale());
        boxes.push(flag(ctx, x, fy, (c.dual ? `${tag}  ` : "") + cursorTimeText(tv, cursorDecimals(runsRef.current)), pt.amber, pt.amberInk, { left: 0, width: ctx.canvas.width }, 1, place).map((v) => Math.round(v / dpr())));
      }
      // where the labels are, in CSS px of this layer (for the tests: they must stay off the plot area)
      ctx.canvas.dataset.flags = JSON.stringify(boxes);
      ctx.restore();
    };

    /* draw-mode playback: series are clipped at the cursor, so the plot "draws itself" */
    let clipped = false;
    // the timeline's mode: the series only up to the time ("draw") or over the last seconds ("window")
    const clipStart = (u: uPlot) => {
      const span = shownSpan({ playMode: valRef.current.playMode, windowSec: valRef.current.windowSec, cursor: cursorRef.current });
      if (!span) return;
      const { left, top, width, height } = u.bbox;
      const px = (v: number) => (Number.isFinite(v) ? Math.max(left, Math.min(left + width, u.valToPos(v, "x", true))) : left);
      const a = px(span[0]), b = px(span[1]);
      u.ctx.save();
      u.ctx.beginPath();
      u.ctx.rect(a, top, Math.max(0, b - a), height);
      u.ctx.clip();
      clipped = true;
    };
    const clipEnd = (u: uPlot) => { if (clipped) { u.ctx.restore(); clipped = false; } };

    const drawValues = (u: uPlot, ctx: CanvasRenderingContext2D) => {
      const c = cursorRef.current;
      const { cvals: cv, valuesOnPlot: on, signals } = valRef.current;
      if (!c.on || c.t1 === null) return;
      const { left, width, top, height } = u.bbox;
      const x = Math.round(u.valToPos(c.t1, "x", true));
      if (x < left || x > left + width) return;
      ctx.save();
      // only what this plot was built with: a signal just added (or moved to the right axis) has its value at the cursor
      // before its samples - its scale is not there yet, and asking for a place on it took the whole plot down
      const built = new Set(builtWith.current?.sigs.map((x) => `${x.axis === "right"}|${x.sig}`));
      signals.forEach((s) => {
        if (!built.has(`${s.axis === "right"}|${s.sig}`)) return;
        const raw = cv[s.sig]?.[0];
        if (raw === null || raw === undefined) return;
        if (s.state) return;                     // a lane already shows its state at every time
        const v = raw * s.scale + s.offset;
        const y = u.valToPos(v, s.axis === "right" ? "y2" : "y", true);
        if (y < top || y > top + height) return;
        // B4: a dot where cursor 1 meets every line (its value is in the legend); the value beside it on request
        ctx.beginPath(); ctx.arc(x, y, 3.5 * dpr(), 0, Math.PI * 2); ctx.fillStyle = ink(s.color, theme); ctx.fill();
        ctx.lineWidth = 1.5 * dpr(); ctx.strokeStyle = pt.bg; ctx.stroke();
        if (on) flag(ctx, x + 4 * dpr(), y - 9 * dpr(), labelText(labelsOf(runsRef.current, s.sig), raw) ?? fmtNum(v, "en", 5), s.color, "#ffffff", { left, width }, 0.92);
      });
      ctx.restore();
    };

    /* The cursor, its flag and the values at it live on their own canvas over the plot: moving the
       cursor clears and redraws only that, instead of every series (a full redraw per move made
       dragging and cursor playback crawl). */
    const overlay = document.createElement("canvas");
    overlay.className = "u-cursor-layer";
    overlay.style.cssText = "position:absolute;left:0;top:0;pointer-events:none";
    const octx = overlay.getContext("2d")!;
    const syncOverlay = (u: uPlot) => {
      const c = u.ctx.canvas;
      if (overlay.width !== c.width || overlay.height !== c.height) { overlay.width = c.width; overlay.height = c.height; }
      overlay.style.width = c.style.width; overlay.style.height = c.style.height;
      overlay.style.left = c.offsetLeft + "px"; overlay.style.top = c.offsetTop + "px";
    };
    /* T13: limits as dashed lines on the plotted value - B4: in the danger colour (a limit is a warning line, not
       one more trace), with a short tick in the signal's colour at the start so several limits are told apart */
    const drawLimits = (u: uPlot) => {
      const lim = sigs.filter((s) => !s.state && s.limits && (s.limits.lo != null || s.limits.hi != null));
      if (!lim.length) return;
      const ctx = u.ctx, { left, top, width, height } = u.bbox, d = dpr() * uiScale();
      ctx.save();
      ctx.beginPath(); ctx.rect(left, top, width, height); ctx.clip();
      ctx.setLineDash([6 * d, 4 * d]); ctx.lineWidth = 1.25 * d; ctx.globalAlpha = 0.9;
      lim.forEach((s) => [s.limits!.lo, s.limits!.hi].forEach((v) => {
        if (v == null || !Number.isFinite(v)) return;
        const y = Math.round(u.valToPos(v, s.axis === "right" ? "y2" : "y", true)) + 0.5;
        if (y < top || y > top + height) return;
        ctx.strokeStyle = pt.danger; ctx.beginPath(); ctx.moveTo(left, y); ctx.lineTo(left + width, y); ctx.stroke();
        ctx.save(); ctx.setLineDash([]); ctx.lineWidth = 3 * d; ctx.strokeStyle = ink(s.color, theme);
        ctx.beginPath(); ctx.moveTo(left, y); ctx.lineTo(left + 10 * d, y); ctx.stroke(); ctx.restore();
      }));
      ctx.restore();
    };
    /* the answer's places are worked out once for each drawing: under the lines first, then over them */
    let answered: AnswerDrawing | null = null;
    const answerHere = (): AnswerHere | null => {
      // (the lines as they are now: a scale, an offset or a shift in time is new data in the same plot, not a new plot)
      const a = answerRef.current, sigs = builtWith.current?.sigs ?? [], k = a ? sigs.findIndex((s) => s.sig === a.signal.sig) : -1;
      if (k < 0) return null;
      const r = sigs.findIndex((s) => s.sig === `${a!.runId}/${a!.page.ref}`);
      return { page: a!.page, series: k + 1, axis: sigs[k].axis === "right" ? "y2" : "y", y: asPlotted(a!.page, sigs[k]), dt: sigs[k].tOffset ?? 0,
        ref: r + 1, refV: (v) => (r < 0 ? v : (v - sigs[r].offset) / sigs[r].scale) };
    };
    const answerUnder = (u: uPlot) => { const a = answerHere(); answered = a && answerOn(u, a, theme); if (answered) drawAnswerUnder(u, answered); else delete u.ctx.canvas.dataset.answer; };
    const answerOver = (u: uPlot) => { if (answered) drawAnswerOver(u, answered); };
    /** the values its marks are at, and room for its words beyond them */
    const withAnswer = (mn: number, mx: number): [number, number] => {
      const a = answerHere();
      if (!a || a.axis !== "y") return uPlot.rangeNum(mn, mx, 0.1, true) as [number, number];
      const r: [number, number] = [mn, mx];
      for (const p of a.page.marks.flatMap((m) => m.parts)) for (const v of p.type === "level" ? [p.y] : p.type === "peak" ? [p.y, p.from] : p.type === "band" || p.type === "corridor" ? [p.lo, p.hi] : []) { r[0] = Math.min(r[0], a.y(v)); r[1] = Math.max(r[1], a.y(v)); }
      const air = (r[1] - r[0] || Math.abs(r[1]) || 1) * 0.05;
      r[0] -= air; r[1] += air;
      const room = ((r[1] - r[0]) * Math.min(0.3, (30 * uiScale()) / Math.max(60, size.h)));
      return a.page.marks.some((m) => m.parts.some((p) => p.type === "peak" && p.y < p.from)) ? [r[0] - room, r[1]] : [r[0], r[1] + room];
    };
    const drawOverlay = (u: uPlot) => {
      syncOverlay(u);
      octx.clearRect(0, 0, overlay.width, overlay.height);
      drawCursor(u, octx);
      drawValues(u, octx);
    };
    overlayRef.current = drawOverlay;

    let hoverIdx = -1, hoverRaf = 0;
    // T47: signals on the right axis have their own scale ("y2"), range and unit label
    const onRight = (s: PlotSignal) => s.axis === "right" && !s.state;
    const hasRight = sigs.some(onRight);
    const unitOfSig = (s: PlotSignal) => plotSignalUnit(runsRef.current, s);   // a converted or scaled signal: its new unit (FI 12)
    const units = sigs.filter((s) => !onRight(s) && !(hasRight && s.state)).map(unitOfSig);
    const xUnit = timeUnitOf(runsRef.current, sigs.map((x) => x.sig));
    const commonUnit = units.length && units.every((x) => x && x === units[0]) ? units[0] : null;
    const rUnits = sigs.filter(onRight).map(unitOfSig);
    const rightUnit = rUnits.length && rUnits.every((x) => x && x === rUnits[0]) ? rUnits[0] : null;
    const yFixed = plot.ylim ?? (linkY && yUnion ? (yUnion.split("|").map(Number) as [number, number]) : null);
    // text values on the value axis: when every line in the plot uses the same texts (e.g. a mode)
    const lineSigs = sigs.filter((s) => !s.state && !onRight(s));
    const lineLabels = lineSigs.map((s) => (s.scale === 1 && s.offset === 0 ? labelsOf(runsRef.current, s.sig) : undefined));
    const axisLabels = lineLabels.length && lineLabels.every((l) => l && JSON.stringify(l) === JSON.stringify(lineLabels[0])) ? lineLabels[0]! : null;
    const axisCodes = axisLabels ? Object.keys(axisLabels).map(Number).sort((a, b) => a - b) : [];
    const longest = axisLabels ? Math.max(...Object.values(axisLabels).map((v) => v.length)) : 0;
    const laneFrac = () => {                     // share of the plot height the bottom lanes take
      if (!stateSigs.length || onlyStates) return 0;
      const plotH = Math.max(60, size.h - 16 - xAxisSize());
      return Math.min(0.6, (stateSigs.length * (laneCss(plotH, stateSigs.length) + 2) + 4) / plotH);
    };
    // T50: a short plot (many plots in a small window) kept one value label ("0"): the labels may
    // come closer there, so there are about four of them
    const valueSpace = (_u: uPlot, _i: number, _mn: number, _mx: number, dim: number) => Math.max(12, Math.min(30, dim / 4));
    // LK-1: the value axis is stretched down to make room for the state lanes - a tick there ("16" under the lowest
    // value) stood beside the lane, cut by it. No tick, number or grid line in the lanes' part.
    const clearOfLanes: uPlot.Axis.Filter = (u, splits, axisIdx) => {
      const f = laneFrac(), sc = u.scales[u.axes[axisIdx].scale ?? "y"];
      if (f <= 0 || sc?.min == null || sc.max == null) return splits;
      const lo = sc.min + (sc.max - sc.min) * f;
      return splits.map((v) => (v < lo ? null : v));
    };
    const yAxis: uPlot.Axis = onlyStates
      ? { ...axis, size: 12, values: () => [], ticks: { show: false }, grid: { show: false } }
      : axisLabels && axisCodes.length <= 40
        ? { ...axis, size: Math.min(150, 18 + longest * 7.2),
            splits: (_u, _i, mn, mx) => axisCodes.filter((c) => c >= mn && c <= mx),
            values: (_u, splits) => splits.map((v) => axisLabels[String(v)] ?? String(v)) }
        // FR1: short tick marks close to their numbers - 8 px of every plot's width back (the numbers' room is unchanged)
        : { ...axis, size: commonUnit ? 56 : 48, gap: 3, ticks: { ...axis.ticks, size: 4 }, values: tickValues, space: valueSpace, filter: clearOfLanes, ...(commonUnit ? { label: commonUnit, labelSize: 14, labelGap: 0 } : {}) };
    // F24: the column's plots share the room left and right of the plot area, so their time axes line up
    // (uPlot puts an axis label's labelSize next to the axis size: both count)
    const rightSize = hasRight ? (rightUnit ? 56 : 48) : 0, rightLabel = hasRight && rightUnit ? 14 : 0;
    const leftLabel = yAxis.label ? (yAxis.labelSize ?? 0) : 0;
    const natL = 4 + (yAxis.size as number) + leftLabel, natR = 12 + rightSize + rightLabel;
    if (!previewOnly) reportGutter(plot.id, natL, natR);
    const useL = previewOnly ? natL : Math.max(natL, gutter[0]), useR = previewOnly ? natR : Math.max(natR, gutter[1]);
    yAxis.size = useL - 4 - leftLabel;
    const opts: uPlot.Options = {
      width: size.w,
      height: size.h,
      padding: [6, useR - rightSize - rightLabel, 0, 4],
      legend: { show: false },
      // a legend entry under the pointer: its line in front, the others faint (setSeries below)
      focus: { alpha: 0.18 },
      // 26.U2: the hover points as rings in each line's colour on the plot's background (a dot hid the line's own value)
      cursor: { y: false, points: { size: 8, width: 2, fill: () => PLOT_THEME[theme].bg }, focus: { prox: -1 },
        // zoom by dragging, chosen by the drag's direction (the owner, 2026-11-16: no zoom-mode button): sideways =
        // time, up / down = values, diagonal = a box (uni is set during the drag - see dragUni)
        drag: { x: true, y: true, uni: DRAG_UNI_MIN, setScale: false } },
      scales: {
        // the time window is read when drawing (the plot is no longer rebuilt for each new window)
        x: { time: false, auto: () => !rangeRef.current,
          range: (_u, mn, mx): uPlot.Range.MinMax => (rangeRef.current ? [rangeRef.current[0], rangeRef.current[1]] : padFlat(mn, mx)) },
        y: {
          // a value zoom or fixed limits keep the axis still while the time window changes
          auto: () => !yZoomRef.current && !yFixed,
          range: (_u, mn, mx): uPlot.Range.MinMax => {
            const z = yZoomRef.current;
            if (z) return (left = [z[0], z[1]]);
            if (yFixed) {
              const pad = (yFixed[1] - yFixed[0]) * (plot.ylim ? 0 : 0.04);
              return (left = [yFixed[0] - pad, yFixed[1] + pad]);
            }
            if (!Number.isFinite(mn) || !Number.isFinite(mx)) return [0, 1];
            if (axisLabels && axisCodes.length) { mn = Math.min(mn, axisCodes[0]); mx = Math.max(mx, axisCodes[axisCodes.length - 1]); }
            const r = withAnswer(mn, mx);
            const f = laneFrac();
            if (f > 0) r[0] -= ((r[1] - r[0]) * f) / (1 - f);      // room for the state lanes at the bottom
            return (left = r);
          },
        },
        ...(hasRight ? {
          y2: {
            auto: true,
            range: (_u: uPlot, mn: number, mx: number): uPlot.Range.MinMax => {
              if (!Number.isFinite(mn) || !Number.isFinite(mx)) return [0, 1];
              const r = uPlot.rangeNum(mn, mx, 0.1, true) as [number, number];
              const f = laneFrac();
              if (f > 0) r[0] -= ((r[1] - r[0]) * f) / (1 - f);
              return zeroWith(left, r);
            },
          },
        } : {}),
      },
      // FR1: the time axis is as low as its numbers (was 34 px) and says its unit after the last of them
      axes: [{ ...axis, size: xAxisSize(), gap: 2, ticks: { ...axis.ticks, size: 4 }, values: (_u, splits) => timeTicks(splits, xUnit) }, yAxis,
        ...(hasRight ? [{ ...axis, scale: "y2", side: 1, size: rightSize, gap: 3, ticks: { ...axis.ticks, size: 4 }, values: tickValues, space: valueSpace, filter: clearOfLanes, grid: { show: false },
          ...(rightUnit ? { label: rightUnit, labelSize: 14, labelGap: 0 } : {}) } as uPlot.Axis] : [])],
      series: [
        {},
        ...sigs.map((s, k) => ({
          // U4: a setpoint beside its measured value dashed and faded (unless styled by hand)
          ...(() => { const lk = lineLook(s, setpoints), stroke = lk.faded ? fade(s.color, 0.72) : s.color;
            const dash = lk.dashed ? DASH[lk.style].map((d) => d * dpr()) : null;
            const stepped = s.state || labelsOf(runsRef.current, s.sig);
            return { stroke, ...(dash ? { dash } : {}),
              ...(aligned.dense[k] && !stepped ? { paths: densePaths(stroke, lineWidth(aligned, k) * dpr(), dash) } : {}) }; })(),
          scale: onRight(s) ? "y2" : "y",
          width: lineWidth(aligned, k),
          spanGaps: false,
          // RB-1: a sample with a gap on both sides (a one-row file, one value in a dropout) has no line - a marker
          points: { show: false, size: Math.max(5, lineWidth(aligned, k) * 2 + 3), fill: s.color, stroke: s.color,
            filter: (u: uPlot, si: number) => { const [i0, i1] = u.series[0].idxs ?? [0, u.data[0].length - 1];
              const lone = lonePoints(u.data[si] as ArrayLike<Cell>, i0, i1); return lone.length ? lone : null; } },
          show: !s.state,                       // a state signal is drawn as a lane (no line)
          // states and text values hold until the next change: draw them as steps
          ...(s.state || labelsOf(runsRef.current, s.sig) ? { paths: uPlot.paths.stepped!({ align: 1 }) } : {}),
        })),
        // preview lines: one neutral colour, told apart by their dash (axis 1, 2, 3 of a frame conversion)
        ...aligned.previewLabels.map((label, k) => ({ stroke: PLOT_THEME[theme].axis, width: 1.5, dash: PREVIEW_DASH[k % PREVIEW_DASH.length],
          spanGaps: false, points: { show: false }, label })),
      ],
      hooks: {
        drawSeries: [drawDenseRects],       // FINB: a dense opaque line's columns (densePaths)
        setCursor: [
          (u) => {
            const idx = u.cursor.idx;
            if (idx === null || idx === undefined) {
              const st = useApp.getState();
              if (st.hover?.plotId === plot.id || st.pointer?.plotId === plot.id) useApp.setState({ hover: null, pointer: null });
              hoverIdx = -1;
              return;
            }
            if (cursorRef.current.on) {
              // U6: the cursors keep the legend's values; the pointer's time still goes to the map / 3D
              if (useApp.getState().hover?.plotId === plot.id) useApp.setState({ hover: null });
              const tp = (u.data[0] as number[])[idx];
              if (useApp.getState().pointer?.t !== tp) useApp.setState({ pointer: { plotId: plot.id, t: tp } });
              hoverIdx = -1;
              return;
            }
            if (hoverIdx === idx) return;
            hoverIdx = idx;
            if (hoverRaf) return;
            const turnOf = (s: (typeof sigs)[number], ys: (number | null | undefined)[]) => (s.scale !== 1 || s.offset ? 0 : turnSeen(ys, turnIn(signalUnit(useApp.getState().runs, s.sig))));
            hoverRaf = requestAnimationFrame(() => {
              hoverRaf = 0;
              const i = hoverIdx;
              if (i < 0) return;
              const xs = u.data[0] as number[];
              const vals: Record<string, number | null> = {};
              sigs.forEach((s, k) => {
                const ys = u.data[k + 1] as (number | null | undefined)[];
                vals[s.sig] = valueAt(xs, ys, i, !!s.state || !!labelsOf(useApp.getState().runs, s.sig), turnOf(s, ys));
              });
              useApp.setState({ hover: { plotId: plot.id, t: xs[i], vals }, pointer: { plotId: plot.id, t: xs[i] } });
            });
          },
        ],
        drawAxes: [answerUnder, clipStart],
        draw: [clipEnd, drawConds, drawStates, drawLimits, drawLogMarks, answerOver, (u) => drawOverlay(u), (u) => publishXView(plot.id, u)],
        setSize: [(u) => syncOverlay(u)],
        setSelect: [
          (u) => {
            const sel = { ...u.select };           // a copy: setSelect below resets u.select itself
            const W = u.over.clientWidth, H = u.over.clientHeight;
            const g = gestRef.current;                 // this drag: by its direction, or Shift = values only
            const useX = g !== "y" && sel.width >= 4 && sel.width < W - 1;
            const useY = g !== "x" && sel.height >= 4 && sel.height < H - 1;
            u.setSelect({ left: 0, top: 0, width: 0, height: 0 }, false);
            if (!useX && !useY) return;
            const xr: Range | undefined = useX ? [u.posToVal(sel.left, "x"), u.posToVal(sel.left + sel.width, "x")] : undefined;
            const yr: Range | undefined = useY ? [u.posToVal(sel.top + sel.height, "y"), u.posToVal(sel.top, "y")] : undefined;
            actions.setView(key, xr, yKey, yr);
          },
        ],
      },
    };
    const u = new uPlot(opts, aligned.data, host);
    uRef.current = u;
    u.ctx.canvas.after(overlay);
    drawOverlay(u);
    u.over.addEventListener("mouseleave", () => { if (useApp.getState().hover?.plotId === plot.id) useApp.setState({ hover: null }); });

    /* wheel: over the value axis -> values only; over the time axis -> time only; inside the plot ->
       time; for one gesture Shift = values only, Ctrl / Cmd = both, Alt = time only (T19) */
    let lastWheel = 0;
    const onWheel = (e: WheelEvent) => {
      const rect = u.over.getBoundingClientRect();
      const onYAxis = e.clientX < rect.left || e.clientX > rect.right;
      const onXAxis = e.clientY > rect.bottom;
      if (!onYAxis && !onXAxis && (e.clientY < rect.top)) return;
      e.preventDefault();
      // F27: one gesture (a trackpad sends dozens of events) is one step back with Backspace
      const now = performance.now(), history = now - lastWheel > WHEEL_GESTURE_MS;
      lastWheel = now;
      const f = wheelZoom(e);
      if (f === null) {
        // a sideways swipe / tilt wheel moves along the time axis (it zoomed out before)
        const { dx } = wheelPixels(e);
        if (!dx || onYAxis) return;
        const min = u.scales.x.min!, max = u.scales.x.max!;
        const dv = (dx / Math.max(1, rect.width)) * (max - min);
        actions.setView(key, [min + dv, max + dv], yKey, undefined, { history });
        return;
      }
      let doX = true, doY = false;                // inside the plot the wheel zooms time
      if (onYAxis || e.shiftKey) { doX = false; doY = true; }
      else if (onXAxis || e.altKey) { doX = true; doY = false; }
      else if (e.ctrlKey || e.metaKey) { doX = true; doY = true; }
      let xr: Range | undefined, yr: Range | undefined;
      if (doX) {
        const xv = u.posToVal(Math.min(rect.width, Math.max(0, e.clientX - rect.left)), "x");
        const min = u.scales.x.min!, max = u.scales.x.max!;
        xr = [xv - (xv - min) * f, xv + (max - xv) * f];
      }
      if (doY && !onlyStates) {
        const yv = u.posToVal(Math.min(rect.height, Math.max(0, e.clientY - rect.top)), "y");
        const min = u.scales.y.min!, max = u.scales.y.max!;
        yr = [yv - (yv - min) * f, yv + (max - yv) * f];
      }
      if (xr || yr) actions.setView(key, xr, yKey, yr, { history });
    };
    const onDbl = () => actions.setView(key, null, yKey, null);
    // T49 item 12: a right-click hands the moment under the pointer to the plot's menu (PlotView)
    const onCtx = (e: MouseEvent) => {
      const rect = u.over.getBoundingClientRect();
      (e as MouseEvent & { svTime?: number }).svTime = u.posToVal(e.clientX - rect.left, "x");
      (e as MouseEvent & { svView?: number }).svView = u.posToVal(rect.width, "x") - u.posToVal(0, "x");
      const lane = laneAt(e);                          // a lane's own menu: where it is shown (PlotView)
      if (lane) (e as MouseEvent & { svLane?: string }).svLane = laneFrom.get(lane.sig) ?? lane.sig;
      // the line under the pointer (within 10 px at this moment): "Where else…" asks about it
      const i = u.posToIdx(e.clientX - rect.left), y = e.clientY - rect.top;
      let near = 10;
      alignedRef.current?.sigs.forEach((s, k) => {
        const v = u.data[k + 1]?.[i];
        if (s.state || v === null || v === undefined) return;
        const d = Math.abs(u.valToPos(v as number, u.series[k + 1].scale!) - y);
        if (d < near) { near = d; (e as MouseEvent & { svSig?: string }).svSig = s.sig; }
      });
      // none so near a sample: on the upright of a jump, which is drawn between two of them
      if (near === 10) alignedRef.current?.sigs.forEach((s, k) => {
        const at = s.state ? [] : [i - 1, i, i + 1].map((j) => u.data[k + 1]?.[j]).filter((v) => v !== null && v !== undefined)
          .map((v) => u.valToPos(v as number, u.series[k + 1].scale!));
        if (near === 10 && at.length > 1 && y > Math.min(...at) - 10 && y < Math.max(...at) + 10) { near = 0; (e as MouseEvent & { svSig?: string }).svSig = s.sig; }
      });
    };
    u.over.addEventListener("contextmenu", onCtx);
    host.addEventListener("wheel", onWheel, { passive: false });
    // hovering a lane: its name, the state there and its stretch, and where the lane is shown
    const laneAt = (e: MouseEvent): { sig: string; k: number } | null => {
      if (!stateSigs.length) return null;
      const rect = u.over.getBoundingClientRect();
      const yc = (e.clientY - rect.top) * dpr() + u.bbox.top;
      const k = laneLayout(u).findIndex((l) => yc >= l.y && yc <= l.y + l.h);
      return k < 0 ? null : { sig: stateSigs[k].sig, k };
    };
    const laneTip = (e: MouseEvent): string => {
      const lane = laneAt(e);
      if (!lane) return "";
      const s = stateSigs[lane.k];
      const st = useApp.getState();
      const nm = s.label || s.sig.slice(s.sig.indexOf("/") + 1);
      const from = laneFrom.get(s.sig) ?? s.sig;
      const scope = (st.ws.globalStates ?? []).includes(from) ? translate(st.lang, "laneTipAll")
        : (tab.sharedStates ?? []).includes(from) ? translate(st.lang, "laneTipTab") : "";
      const m = statesRef.current[s.sig];
      const tv = u.posToVal(e.clientX - u.over.getBoundingClientRect().left, "x");
      let what = "";
      if (m) for (let i = m.points.length - 1; i >= 0; i--) {
        if (m.points[i][0] <= tv) {
          const v = m.points[i][1], b = i + 1 < m.points.length ? m.points[i + 1][0] : (m.end ?? m.points[i][0]);
          if (v !== null) what = `${labelText(labelsOf(runsRef.current, s.sig), v) ?? fmtNum(v, "en", 6)} · ${stretchText(m.points[i][0], b, "en")}`;
          break;
        }
      }
      return [nm + (what ? `: ${what}` : ""), scope].filter(Boolean).join(" · ");
    };
    // hovering a log marker shows its full text
    const onMoveTip = (e: MouseEvent) => {
      const lt = drawn(laneTip(e));
      if (lt) { if (u.over.title !== lt) u.over.title = lt; return; }
      if (!markRef.current.length) { if (u.over.title) u.over.title = ""; return; }
      const x = e.clientX - u.over.getBoundingClientRect().left;
      let best: { t: number; text: string } | null = null, bd = 6;
      for (const m of markRef.current) {
        const dd = Math.abs(u.valToPos(m.t, "x") - x);
        if (dd < bd) { bd = dd; best = m; }
      }
      const tip = best ? drawn(`${momentFull(best.t, "en", 7)} · ${best.text}`) : "";
      if (u.over.title !== tip) u.over.title = tip;
    };
    u.over.addEventListener("mousemove", onMoveTip);
    u.over.addEventListener("dblclick", onDbl);

    /* cursor: click to place, drag the line to move (capture phase beats uPlot's drag-zoom) */
    let downX = 0;
    const posOf = (e: MouseEvent) => e.clientX - u.over.getBoundingClientRect().left;
    /* a click on a state lane picks that stretch of the state: both cursors on its edges (the
       statistics then cover exactly it); Shift+click also zooms to it */
    let laneClick = false;
    const laneHit = (e: MouseEvent): { a: number; b: number } | null => {
      if (!stateSigs.length || e.button !== 0) return null;
      const rect = u.over.getBoundingClientRect();
      const d = dpr();
      const yc = (e.clientY - rect.top) * d + u.bbox.top, xc = (e.clientX - rect.left) * d + u.bbox.left;
      if (e.clientX < rect.left || e.clientX > rect.right) return null;
      const lanes = laneLayout(u);
      const k = lanes.findIndex((l) => yc >= l.y && yc <= l.y + l.h);
      if (k < 0) return null;
      const m = statesRef.current[stateSigs[k].sig];
      if (!m || !m.points.length) return null;
      const tv = u.posToVal((xc - u.bbox.left) / d, "x");
      for (let i = m.points.length - 1; i >= 0; i--) {
        if (m.points[i][0] <= tv) {
          const b = i + 1 < m.points.length ? m.points[i + 1][0] : (m.end ?? m.points[i][0]);
          return m.points[i][1] === null ? null : { a: m.points[i][0], b };
        }
      }
      return null;
    };
    const onDown = (e: MouseEvent) => {
      if (index >= 0) actions.setActivePlot(index);
      downX = e.clientX;
      const seg = laneHit(e);
      if (seg && seg.b > seg.a) {
        e.stopPropagation(); e.preventDefault();
        laneClick = true;                          // the mouseup that follows must not move the cursor
        if (e.shiftKey) actions.showSpan(seg.a, seg.b);
        else {
          const c = useApp.getState().cursor;
          useApp.setState({ cursor: { ...c, on: true, dual: true, t1: seg.a, t2: seg.b, active: 1 } });
        }
        return;
      }
      // a drag zooms by its direction (dragUni); for this one gesture Shift = values only, Ctrl / Cmd =
      // always a box. uPlot reads these drag settings live, the selection rectangle follows
      const g: "x" | "y" | "xy" = e.shiftKey ? "y" : "xy";
      gestRef.current = g;
      const box = e.ctrlKey || e.metaKey;
      u.cursor.drag!.x = g !== "y"; u.cursor.drag!.y = true; u.cursor.drag!.uni = g === "xy" && !box ? DRAG_UNI_MIN : undefined;
      if (g === "xy" && !box && e.button === 0) {
        const x0 = e.clientX, y0 = e.clientY;
        const move = (ev: MouseEvent) => { u.cursor.drag!.uni = dragUni(Math.abs(ev.clientX - x0), Math.abs(ev.clientY - y0)); };
        const up = () => { window.removeEventListener("mousemove", move, true); window.removeEventListener("mouseup", up, true); };
        window.addEventListener("mousemove", move, true); window.addEventListener("mouseup", up, true);
      }
      if (e.altKey && !cursorRef.current.on || e.button === 1) {       // pan (Alt + drag, or the middle button)
        e.stopPropagation(); e.preventDefault();
        // pan moves time; the values too once they are zoomed (a value window to move)
        const panX = true, panY = !onlyStates && !!useApp.getState().yRanges[yKey];
        const x0 = e.clientX, y0 = e.clientY, min0 = u.scales.x.min!, max0 = u.scales.x.max!;
        const ymin0 = u.scales.y.min!, ymax0 = u.scales.y.max!;
        const rect0 = u.over.getBoundingClientRect();
        const w = rect0.width || 1, h = rect0.height || 1;
        const st0 = useApp.getState();
        const before = st0.ranges[key] ?? null, beforeY = st0.yRanges[yKey] ?? null;
        let moved = false;
        const move = (ev: MouseEvent) => {
          const dx = ((x0 - ev.clientX) / w) * (max0 - min0);
          const dy = ((ev.clientY - y0) / h) * (ymax0 - ymin0);
          moved = true;
          actions.setView(key, panX ? [min0 + dx, max0 + dx] : undefined, yKey, panY ? [ymin0 + dy, ymax0 + dy] : undefined, { history: false });
        };
        const up = () => {
          window.removeEventListener("mousemove", move); window.removeEventListener("mouseup", up);
          if (moved) actions.pushZoomStep(key, { x: before, ...(panY ? { y: { key: yKey, r: beforeY } } : {}) });   // one step per gesture
        };
        window.addEventListener("mousemove", move); window.addEventListener("mouseup", up);
        return;
      }
      const c = cursorRef.current;
      if (!c.on || e.button !== 0) return;
      const px = posOf(e);
      const near = (tv: number | null) => tv !== null && Math.abs(u.valToPos(tv, "x") - px) < 7;
      const dragging: "t1" | "t2" | null = near(c.t1) ? "t1" : c.dual && near(c.t2) ? "t2" : null;
      if (!dragging) return;
      e.stopPropagation();
      e.preventDefault();
      useApp.setState({ cursor: { ...useApp.getState().cursor, active: dragging === "t2" ? 2 : 1 } });
      const move = (ev: MouseEvent) =>
        useApp.setState({ cursor: { ...useApp.getState().cursor, [dragging]: u.posToVal(posOf(ev), "x") } });
      const up = () => { window.removeEventListener("mousemove", move); window.removeEventListener("mouseup", up); };
      window.addEventListener("mousemove", move);
      window.addEventListener("mouseup", up);
    };
    const onUp = (e: MouseEvent) => {
      if (laneClick) { laneClick = false; return; }
      const c = cursorRef.current;
      if (Math.abs(e.clientX - downX) > 3 || e.button !== 0) return;
      const v = u.posToVal(posOf(e), "x");
      // W5: with "Click places the cursor" on, the first click on a plot puts the cursor there
      if (!c.on) { if (useApp.getState().clickPlacesCursor) useApp.setState({ cursor: { ...c, on: true, t1: v, active: 1 } }); return; }
      if (e.shiftKey || (c.dual && c.t2 !== null && c.t1 !== null && Math.abs(v - c.t2) < Math.abs(v - c.t1))) {
        useApp.setState({ cursor: { ...c, dual: true, t2: v, active: 2 } });
      } else useApp.setState({ cursor: { ...c, t1: v, active: 1 } });
    };
    host.addEventListener("mousedown", onDown, true);
    u.over.addEventListener("mouseup", onUp);
    return () => {
      host.removeEventListener("mousedown", onDown, true);
      host.removeEventListener("wheel", onWheel);
      u.destroy();
      uRef.current = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [structKey, unitsKey, theme, scale, size.w > 0 && size.h > 0, plot.ylim?.[0], plot.ylim?.[1], linkY, yUnion, stateKey, labelsKey, gutter[0], gutter[1]]);

  /* new data for the same series: into the existing plot (no rebuild) */
  useEffect(() => {
    const u = uRef.current;
    if (!u || !aligned || builtWith.current === aligned) return;
    builtWith.current = aligned;
    aligned.sigs.forEach((_s, k) => { if (u.series[k + 1]) u.series[k + 1].width = lineWidth(aligned, k); });
    u.setData(aligned.data);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [aligned]);

  useEffect(() => { uRef.current?.setSize({ width: size.w, height: size.h }); }, [size]);
  const focusSig = useApp((s) => (s.legendFocus?.plotId === plot.id ? s.legendFocus.sig : null));
  useEffect(() => {
    const u = uRef.current, a = alignedRef.current;
    if (!u || !a) return;
    const k = focusSig ? a.sigs.findIndex((x) => x.sig === focusSig) : -1;
    // only with several lines: one line faint against nothing tells nothing
    u.setSeries(k >= 0 && a.sigs.length > 1 ? k + 1 : null, { focus: k >= 0 && a.sigs.length > 1 });
  }, [focusSig]);
  useEffect(() => {
    const u = uRef.current;
    if (u && range) u.setScale("x", { min: range[0], max: range[1] });
  }, [range?.[0], range?.[1]]);
  // cursor / values: only the overlay - except in draw-mode playback, where the series are cut at the cursor
  useEffect(() => {
    const u = uRef.current;
    if (!u) return;
    if (playMode !== "cursor" && cursor.on) u.redraw(false);
    else overlayRef.current?.(u);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cursor, cvals, valuesOnPlot]);
  useEffect(() => { uRef.current?.redraw(false); }, [states, playMode, windowSec]);
  useEffect(() => {
    const rids = runsBehind(runs, sigIds);
    const shown = (conditions ?? []).filter((c) => c.visible);
    condRef.current = shown.map((c) => ({ color: c.color, focus: c.id === condFocus,
      iv: Object.entries(condResults[c.id] ?? {}).filter(([rid]) => rids.has(rid)).flatMap(([, r]) => r.intervals ?? []) }))
      .sort((p, q) => Number(p.focus) - Number(q.focus));
    // a selection made on the overview strip: shaded like the condition in focus, in its run's plots
    if (stripSel && rids.has(stripSel.rid)) condRef.current = [...condRef.current.map((c) => ({ ...c, focus: false })), { color: "#E5534B", focus: true, iv: stripSel.iv }];
    // N6: a command and its response both here - where it does not follow (amber, over the whole height) and where its
    // loop is not in control (a grey strip along the top); worked out once per file (autoEvents.ts)
    if (autoShade && !plot.answer) {                    // (a drawn answer is the plot's subject: at most its two marks)
      const here = new Set(sigIds);
      const pairs = [...rids].flatMap((rid) => autoMarks[rid] ?? []).filter((m) => here.has(m.sp) && here.has(m.ms));
      const err = pairs.flatMap((m) => m.error), off = pairs.flatMap((m) => m.inactive);
      if (off.length) condRef.current = [...condRef.current, { color: PLOT_THEME[theme].axis, focus: false, iv: off }];
      if (err.length && !condRef.current.some((c) => c.focus)) condRef.current = [...condRef.current, { color: PLOT_THEME[theme].amber, focus: true, iv: err }];
      else if (err.length) condRef.current = [...condRef.current, { color: PLOT_THEME[theme].amber, focus: false, iv: err }];
      if (!pairs.length && setpointPairs(sigIds).length) for (const rid of rids) if (!autoMarks[rid]) void import("../autoEvents").then((m) => m.autoEventsOf(rid));
    }
    // Where else: every place shaded, the one stepped to more
    if (whereElse?.places) {
      const places = shownPlaces(whereElse).filter((p) => rids.has(p.rid));
      const now = shownPlaces(whereElse)[whereElse.at];
      condRef.current = [...condRef.current, { color: PLOT_THEME[theme].amber, focus: false, wash: true, iv: places.filter((p) => p !== now).map((p) => [p.a, p.b] as [number, number]) },
        ...(now && rids.has(now.rid) ? [{ color: PLOT_THEME[theme].amber, focus: true, iv: [[now.a, now.b] as [number, number]] }] : [])];
    }
    uRef.current?.redraw(false);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [plot.answer, conditions, condResults, condFocus, stripSel, sigIds.join("|"), autoMarks, autoShade, theme, runs, whereElse]);
  useEffect(() => {
    changeRef.current = changeMarks ? plot.signals.filter((s) => changeMarks[s.sig] !== undefined).map((s) => ({ t: changeMarks[s.sig], color: s.color })) : [];
    uRef.current?.redraw(false);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [changeMarks, sigIds.join("|")]);
  useEffect(() => {
    const out: { t: number; t2?: number; text: string; level: string }[] = [];
    if (logMarkers !== "off") {
      for (const rid of new Set(sigIds.map((id) => id.slice(0, id.indexOf("/"))))) {
        const L = logs[rid];
        if (!L) continue;
        for (const e of L.events) {
          if (e.kind === "mode") continue;                // modes already have their lane
          if (logMarkers === "important" && e.level === "info") continue;
          out.push({ t: e.t + (L.timeOffset || 0), text: e.text, level: e.level });
        }
      }
    }
    for (const n of notes ?? []) out.push({ t: n.t, t2: n.t2, text: "✎ " + n.text, level: "note" });   // the user's notes (T23: t2 = a range)
    out.sort((a, b) => a.t - b.t);
    markRef.current = out;
    uRef.current?.redraw(false);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [logs, logMarkers, sigIds.join("|"), notes]);
  useEffect(() => {
    const u = uRef.current;
    if (u) u.setScale("x", { min: u.scales.x.min!, max: u.scales.x.max! });     // the value range makes room for it, or takes it back
  }, [answer]);
  /* value zoom changed (wheel, drag, Backspace, R): move the value axis without rebuilding the plot */
  useEffect(() => {
    const u = uRef.current;
    if (!u) return;
    if (yZoom) u.setScale("y", { min: yZoom[0], max: yZoom[1] });
    else if (plot.ylim) u.setScale("y", { min: plot.ylim[0], max: plot.ylim[1] });
    else u.setScale("x", { min: u.scales.x.min!, max: u.scales.x.max! });   // re-runs the automatic value range
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [yZoom?.[0], yZoom?.[1]]);

  return (
    <div className="plot-canvas" ref={wrapRef}>
      {aligned && aligned.infinite > 0 && (
        <div data-testid="plot-infinite" dir="auto" style={{ position: "absolute", insetInlineEnd: 8, bottom: 2, zIndex: 2, pointerEvents: "none",
          color: "var(--faint)", fontSize: "var(--fs-s)" }}>
          {translate(lang, "plotInfinite", { n: aligned.infinite })}
        </div>
      )}
    </div>
  );
}
