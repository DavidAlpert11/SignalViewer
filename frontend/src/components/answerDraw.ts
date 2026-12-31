/* The answer on a time plot of the app (TimeChart.tsx): the plot's own places, lines and colours for answerPlaces.ts and answerPaint.ts. */
import type uPlot from "uplot";
import { drawn } from "../i18n/drawn";
import type { AnswerPage } from "../api";
import { place, type Placed, type PlotGeom } from "../answerPlaces";
import { answerFont, columnsOf, paintOver, paintUnder, type PaintColors, type PaintLines, type Points } from "../answerPaint";
import { dpr, PLOT_THEME, uiScale, type ThemeName } from "./chartUtil";

/** What one plot draws: the picture, the columns of its signal and its command in the plot's data, and the check's values as this plot
 *  shows them (`y`; `refV`: the command's plotted value as the check's). */
export interface AnswerHere { page: AnswerPage; series: number; axis: "y" | "y2"; y: (v: number) => number; dt: number; ref: number; refV: (v: number) => number }

const OK = { dark: "#4cc38a", light: "#1a7a43" } as const;              // --ok
const colors = (theme: ThemeName): PaintColors => ({ bad: PLOT_THEME[theme].danger, ok: OK[theme], ink: PLOT_THEME[theme].text, bg: PLOT_THEME[theme].bg, dark: theme === "dark" });
const STEP = 4;

/** A line's samples on the canvas: x in px, y as `of` gives it. */
function pointsOf(u: uPlot, series: number, of: (v: number) => number): Points {
  const xs = u.data[0] as ArrayLike<number>, ys = u.data[series] as ArrayLike<number | null | undefined>, out: Points = [];
  for (let i = 0; i < xs.length; i++) { const v = ys[i]; if (v !== undefined) out.push(v === null ? null : [u.valToPos(xs[i], "x", true), of(v)]); }
  return out;
}

export interface AnswerDrawing { placed: Placed; geom: PlotGeom; lines: PaintLines; theme: ThemeName }

/** The answer worked out for this drawing of the plot. */
export function answerOn(u: uPlot, a: AnswerHere, theme: ThemeName): AnswerDrawing {
  const d = dpr() * uiScale(), step = STEP * dpr(), { left, width } = u.bbox;
  const px = (s: number) => pointsOf(u, s, (v) => u.valToPos(v, u.series[s].scale ?? "y", true));
  const others = u.series.flatMap((s, k) => (k && s.show !== false && k !== a.series && k !== a.ref ? [k] : []));
  // the command's line first, the signal's last (answerPlaces.ts reads them so)
  const signal = px(a.series), order = [...(a.ref > 0 ? [px(a.ref)] : []), ...others.map(px), signal];
  const geom: PlotGeom = { box: { ...u.bbox }, d, step, lines: order.map((p) => columnsOf(p, left, width, step)), x: (t) => u.valToPos(t + a.dt, "x", true), y: (v) => u.valToPos(a.y(v), a.axis, true),
    measure: (text, big) => { u.ctx.font = answerFont(big, d); return u.ctx.measureText(text).width; } };
  return { placed: place(a.page, geom), geom, lines: { signal, ref: a.ref > 0 ? pointsOf(u, a.ref, a.refV) : [] }, theme };
}

export const drawAnswerUnder = (u: uPlot, a: AnswerDrawing) => paintUnder(u.ctx, a.placed, a.geom, a.lines, colors(a.theme), dpr());

export function drawAnswerOver(u: uPlot, a: AnswerDrawing): void {
  paintOver(u.ctx, a.placed, a.geom, colors(a.theme), document.documentElement.dir === "rtl", drawn);
  // where everything is, in CSS px of the canvas (the tests read it)
  const css = (o: object) => Object.fromEntries(Object.entries(o).map(([k, v]) => [k, typeof v === "number" && !["side", "abs", "pct"].includes(k) ? Math.round((v / dpr()) * 10) / 10 : v]));
  const { x, y } = u.scales;
  u.ctx.canvas.dataset.answer = JSON.stringify({ box: css(u.bbox), x: [x.min, x.max], y: [y.min, y.max], shapes: a.placed.shapes.map(css), labels: a.placed.labels.map(css) });
}
