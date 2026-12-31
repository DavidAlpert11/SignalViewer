/* The answer on the signal, painted on a time plot's canvas (TimeChart.tsx): what lies under the lines (the band, the part beyond the
   limit), then what is over them (the limit, the measures, the words). Where each goes: answerPlaces.ts. */
import type uPlot from "uplot";
import { drawn } from "../i18n/drawn";
import type { AnswerPage } from "../api";
import { BIG, place, SMALL, type Placed, type PlotGeom } from "../answerPlaces";
import { dpr, PLOT_THEME, uiScale, type ThemeName } from "./chartUtil";

/** What one plot draws: the picture, the column of its signal in the plot's data, and the check's values as this plot shows them. */
export interface AnswerHere { page: AnswerPage; series: number; axis: "y" | "y2"; y: (v: number) => number; dt: number }

const OK = { dark: "#4cc38a", light: "#1a7a43" } as const;              // --ok
const font = (big: boolean, d: number) => `${big ? 600 : 500} ${Math.round((big ? BIG : SMALL) * d)}px "IBM Plex Sans", "IBM Plex Sans Hebrew", sans-serif`;
const STEP = 4;

/** What a line covers, by columns of STEP css px: every sample the plot has of it, and the way from each to the next. */
function columns(u: uPlot, s: number, step: number): ([number, number] | null)[] {
  const { left, width } = u.bbox, out: ([number, number] | null)[] = new Array(Math.ceil(width / step)).fill(null);
  const xs = u.data[0] as ArrayLike<number>, ys = u.data[s] as ArrayLike<number | null | undefined>, scale = u.series[s].scale ?? "y";
  const add = (k: number, a: number, b: number) => {
    if (k < 0 || k >= out.length) return;
    const lo = Math.min(a, b), hi = Math.max(a, b), c = out[k];
    out[k] = c ? [Math.min(c[0], lo), Math.max(c[1], hi)] : [lo, hi];
  };
  let px: number | null = null, py = 0;
  for (let i = 0; i < xs.length; i++) {
    const v = ys[i];
    if (v === undefined) continue;
    if (v === null) { px = null; continue; }
    const x = u.valToPos(xs[i], "x", true), y = u.valToPos(v, scale, true);
    if (px !== null) {
      const k0 = Math.floor((px - left) / step), k1 = Math.floor((x - left) / step);
      for (let k = Math.max(0, k0); k <= Math.min(out.length - 1, k1); k++) {
        const at = (c: number) => (x === px ? y : py + ((y - py) * (Math.max(px!, Math.min(x, left + c * step)) - px!)) / (x - px!));
        add(k, k === k0 ? py : at(k), k === k1 ? y : at(k + 1));
      }
    } else add(Math.floor((x - left) / step), y, y);
    px = x; py = y;
  }
  return out;
}

export function geomOf(u: uPlot, a: AnswerHere): PlotGeom {
  const d = dpr() * uiScale(), step = STEP * dpr();
  return { box: { ...u.bbox }, d, step, lines: u.series.flatMap((s, k) => (k && s.show !== false ? [columns(u, k, step)] : [])), x: (t) => u.valToPos(t + a.dt, "x", true), y: (v) => u.valToPos(a.y(v), a.axis, true),
    measure: (text, big) => { u.ctx.font = font(big, d); return u.ctx.measureText(text).width; } };
}

/** Under the lines. */
export function drawAnswerUnder(u: uPlot, a: AnswerHere, at: Placed, theme: ThemeName): void {
  const { ctx } = u, { left, top, width, height } = u.bbox, d = dpr() * uiScale(), bad = PLOT_THEME[theme].danger;
  ctx.save();
  ctx.beginPath(); ctx.rect(left, top, width, height); ctx.clip();
  for (const s of at.shapes) {
    if (s.type === "band") {
      const h = Math.max(2 * d, s.y1 - s.y0);
      ctx.fillStyle = OK[theme]; ctx.globalAlpha = theme === "dark" ? 0.16 : 0.11; ctx.fillRect(s.x0, s.y0, s.x1 - s.x0, h);
      ctx.globalAlpha = 0.55; ctx.fillRect(s.x0, s.y0, s.x1 - s.x0, Math.max(1, dpr())); ctx.fillRect(s.x0, s.y0 + h - Math.max(1, dpr()), s.x1 - s.x0, Math.max(1, dpr()));
      ctx.globalAlpha = 1;
    } else if (s.type === "over") {
      const xs = u.data[0] as ArrayLike<number>, ys = u.data[a.series] as ArrayLike<number | null | undefined>;
      ctx.save();
      const edge = s.side > 0 === (u.scales[a.axis].dir ?? 1) > 0;             // above the level on the screen
      ctx.beginPath(); ctx.rect(s.x0, edge ? top : s.y, s.x1 - s.x0, edge ? s.y - top : top + height - s.y); ctx.clip();
      ctx.beginPath();
      let from: number | null = null, last = 0;
      for (let i = 0; i <= xs.length; i++) {
        const v = i < xs.length ? ys[i] : null;
        if (v === undefined) continue;
        const x = v === null ? 0 : u.valToPos(xs[i], "x", true);
        if (v === null) { if (from !== null) { ctx.lineTo(last, s.y); ctx.closePath(); } from = null; continue; }
        if (from === null) { ctx.moveTo(x, s.y); from = x; }
        ctx.lineTo(x, u.valToPos(v, a.axis, true)); last = x;
      }
      ctx.fillStyle = bad; ctx.globalAlpha = theme === "dark" ? 0.22 : 0.15; ctx.fill();
      // told apart by more than its colour: lines across it
      ctx.clip(); ctx.globalAlpha = 0.45; ctx.strokeStyle = bad; ctx.lineWidth = Math.max(1, dpr());
      ctx.beginPath();
      for (let x = s.x0 - height; x < s.x1; x += 7 * d) { ctx.moveTo(x, top + height); ctx.lineTo(x + height, top); }
      ctx.stroke();
      ctx.restore();
    }
  }
  ctx.restore();
}

/** Over the lines. */
export function drawAnswerOver(u: uPlot, at: Placed, theme: ThemeName, rtl: boolean): void {
  const { ctx } = u, { left, top, width, height } = u.bbox, d = dpr() * uiScale(), pt = PLOT_THEME[theme], bad = pt.danger;
  const line = (x0: number, y0: number, x1: number, y1: number) => { ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(x1, y1); ctx.stroke(); };
  ctx.save();
  ctx.beginPath(); ctx.rect(left, top, width, height); ctx.clip();
  ctx.lineCap = "butt";
  for (const s of at.shapes) {
    ctx.strokeStyle = bad; ctx.fillStyle = bad; ctx.lineWidth = 1.5 * d; ctx.setLineDash([]);
    if (s.type === "level") { ctx.setLineDash([6 * d, 4 * d]); line(s.x0, s.y, s.x1, s.y); }
    else if (s.type === "peak") {
      line(s.x, s.y0, s.x, s.y1); line(s.x - 4 * d, s.y0, s.x + 4 * d, s.y0);
      ctx.beginPath(); ctx.arc(s.x, s.y1, 4 * d, 0, 7); ctx.fill(); ctx.lineWidth = 1.5 * d; ctx.strokeStyle = pt.bg; ctx.stroke();
    } else if (s.type === "span") {
      line(s.x0, s.y, s.x1, s.y); line(s.x0, s.y - 5 * d, s.x0, s.y + 5 * d); line(s.x1, s.y + (s.drop <= s.y ? 5 : -5) * d, s.x1, s.drop);
      if (s.tick !== null) { ctx.strokeStyle = pt.text; ctx.lineWidth = 2 * d; line(s.tick, s.y - 7 * d, s.tick, s.y + 7 * d); }
    }
  }
  ctx.textBaseline = "middle"; ctx.textAlign = "left"; ctx.direction = rtl ? "rtl" : "ltr"; ctx.lineJoin = "round";
  for (const l of at.labels) {
    ctx.font = font(l.big, d);
    // its own ground, where it stands on a grid line or a band
    ctx.strokeStyle = pt.bg; ctx.lineWidth = 4 * d; ctx.globalAlpha = 0.85; ctx.strokeText(drawn(l.text), l.x, l.y + l.h / 2); ctx.globalAlpha = 1;
    ctx.fillStyle = l.tone === "bad" ? bad : l.tone === "ok" ? OK[theme] : pt.text;
    ctx.fillText(drawn(l.text), l.x, l.y + l.h / 2);
  }
  ctx.restore();
  // where everything is, in CSS px of the canvas (the tests read it)
  const css = (o: object) => Object.fromEntries(Object.entries(o).map(([k, v]) => [k, typeof v === "number" && k !== "side" ? Math.round((v / dpr()) * 10) / 10 : v]));
  const { x, y } = u.scales;
  ctx.canvas.dataset.answer = JSON.stringify({ box: css({ left, top, width, height }), x: [x.min, x.max], y: [y.min, y.max], shapes: at.shapes.map(css), labels: at.labels.map(css) });
}

/** The answer worked out for this drawing. */
export const placedOn = (u: uPlot, a: AnswerHere): Placed => place(a.page, geomOf(u, a));
