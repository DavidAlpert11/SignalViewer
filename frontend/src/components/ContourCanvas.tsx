import { drawn } from "../i18n/drawn";
import { useEffect, useRef, useState } from "react";
import type { ContourGrid } from "../api";
import { fmtNum, useT, type Lang } from "../i18n";
import { VIRIDIS } from "../colormap";
import { PLOT_THEME, useSize, type ThemeName } from "./chartUtil";

/* TB4 (owner, 2026-12-02: "plots like contourf with x-y-z - in Recordings and in Sweeps"): Z over X and Y as filled
   contours - the grid the server made from every point (svcore/plotgrid.py xyz_grid) drawn as `levels` colour bands
   (viridis) with a thin line between bands, axes, a colour scale and the value under the mouse. One drawing for both
   areas: Recordings' ContourChart and the Sweeps pane give it the grid and the three names. Empty cells (outside the
   points' hull) stay the background. Sweeps adds what only it knows (WP-D2): a line said at the top (the other
   parameters held), the best set marked, and the conditions' boundary - where a grid of "holds" (1) / "fails" (0)
   crosses one half. ContourLevels is the one Bands control of both areas. */

interface Props { grid: ContourGrid; labels: [string, string, string]; levels: number; theme: ThemeName; lang: Lang; className?: string;
  /** a line drawn above the plot (Sweeps: the other parameters held) */
  note?: string;
  /** points marked with a star and a word (Sweeps: the best set) */
  marks?: { x: number; y: number; label: string }[];
  /** a grid of 0 / 1 over its own extent: its 0.5 crossing drawn as a dashed line, `edgeLabel` in the key */
  edge?: ContourGrid | null; edgeLabel?: string }

const M = { l: 58, r: 74, t: 10, b: 38 };
/** the top margin with a note above the plot */
const NOTE_T = 26;
const LEVELS = [5, 8, 10, 15, 20, 30];

/** The Bands control: how many colour bands - Recordings' contour plot and Sweeps' contour chart. */
export function ContourLevels({ value, onChange, className }: { value: number; onChange: (n: number) => void; className?: string }) {
  const t = useT();
  return (
    <select className={`contour-levels${className ? " " + className : ""}`} value={value} onChange={(e) => onChange(Number(e.target.value))}
      aria-label={t("contourLevels")} title={t("contourLevelsHint")}>
      {(LEVELS.includes(value) ? LEVELS : [...LEVELS, value].sort((a, b) => a - b)).map((n) => <option key={n} value={n}>{t("contourLevelsN", { n })}</option>)}
    </select>
  );
}

function ticks(lo: number, hi: number, n: number): number[] {
  const span = hi - lo;
  if (!(span > 0) || !Number.isFinite(span)) return [lo];
  const raw = span / n, mag = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= raw) ?? raw;
  const out: number[] = [];
  for (let v = Math.ceil(lo / step - 1e-6) * step; v <= hi + step * 1e-6; v += step)   // a float32 0.1 (0.10000000149) keeps its tick
    out.push(Math.abs(v) < step * 1e-9 ? 0 : v);
  return out;
}

/** A tick's text with as many decimals as its step needs (a latitude's ticks 0.0025 apart are not all "32.78"). */
function tickText(v: number, all: number[]): string {
  const step = all.length > 1 ? Math.abs(all[1] - all[0]) : Math.abs(v) || 1;
  let d = 0;
  while (d < 10 && Math.abs(Math.round(step * 10 ** d) - step * 10 ** d) > 1e-6 * 10 ** d) d++;
  const a = Math.abs(v);
  if (a !== 0 && (a >= 1e6 || step < 1e-6)) return (+v.toPrecision(4)).toExponential().replace("e+", "e");
  return v.toFixed(d);
}

/** A text cut to a width (an ellipsis at its end). */
function fitWidth(ctx: CanvasRenderingContext2D, text: string, width: number): string {
  if (ctx.measureText(text).width <= width) return text;
  let lo = 0, hi = text.length;
  while (lo < hi) { const m = (lo + hi + 1) >> 1; if (ctx.measureText(text.slice(0, m) + "…").width <= width) lo = m; else hi = m - 1; }
  return text.slice(0, lo) + "…";
}

/** Z at (gx, gy) in grid units, bilinear between the four nodes; NaN when one of them is empty. */
function at(g: ContourGrid, gx: number, gy: number): number {
  const i = Math.min(g.nx - 2, Math.max(0, Math.floor(gx))), j = Math.min(g.ny - 2, Math.max(0, Math.floor(gy)));
  const fx = gx - i, fy = gy - j, z = g.z, n = g.nx;
  const a = z[j * n + i], b = z[j * n + i + 1], c = z[(j + 1) * n + i], d = z[(j + 1) * n + i + 1];
  return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy;
}

/** Z of a grid at data coordinates (x, y); NaN outside it. */
function atData(g: ContourGrid, x: number, y: number): number {
  const fx = (x - g.x0) / (g.x1 - g.x0), fy = (y - g.y0) / (g.y1 - g.y0);
  if (!(fx >= 0 && fx <= 1 && fy >= 0 && fy <= 1)) return NaN;
  return at(g, fx * (g.nx - 1), fy * (g.ny - 1));
}

export default function ContourCanvas({ grid, labels, levels, theme, lang, className, note, marks, edge, edgeLabel }: Props) {
  const wrap = useRef<HTMLDivElement>(null);
  const cvs = useRef<HTMLCanvasElement>(null);
  const size = useSize(wrap);
  const [hover, setHover] = useState<{ x: number; y: number; z: number } | null>(null);
  const top = note || (edge && edgeLabel) ? NOTE_T : M.t;
  const left = useRef(M.l);                         // the left margin the last drawing took (its Y ticks' width)
  const [hoverLeft, setHoverLeft] = useState(M.l);  // ... for the value box, as state (not read from the ref in render)
  const nLv = Math.max(2, Math.min(40, Math.round(levels)));
  const [lx, ly, lz] = labels;

  useEffect(() => {
    const c = cvs.current;
    if (!c || size.w < 120 || size.h < 90) return;
    const th = PLOT_THEME[theme];
    const zlo = grid.zlo, zhi = grid.zhi > grid.zlo ? grid.zhi : grid.zlo + 1;
    const r = window.devicePixelRatio || 1;
    c.width = Math.round(size.w * r); c.height = Math.round(size.h * r);
    const ctx = c.getContext("2d");
    if (!ctx) return;
    ctx.setTransform(r, 0, 0, r, 0, 0);
    ctx.clearRect(0, 0, size.w, size.h);
    // the left margin as wide as the Y ticks' longest text (a latitude's 32.78425 is not under the axis name)
    ctx.font = "11px system-ui, sans-serif";
    const h = Math.max(10, Math.floor(size.h - top - M.b));
    const ty = ticks(grid.y0, grid.y1, Math.max(2, Math.floor(h / 50)));
    const L = Math.max(M.l, Math.ceil(Math.max(...ty.map((v) => ctx.measureText(tickText(v, ty)).width))) + 30);
    left.current = L;
    setHoverLeft(L);
    const w = Math.max(10, Math.floor(size.w - L - M.r));
    // the bands, pixel by pixel (in CSS pixels: enough for a smooth edge, quick on any grid)
    const img = ctx.createImageData(w, h), px = img.data;
    const band = new Int16Array(w * h).fill(-1);
    for (let y = 0; y < h; y++) {
      const gy = (1 - y / Math.max(1, h - 1)) * (grid.ny - 1);
      for (let x = 0; x < w; x++) {
        const v = at(grid, (x / Math.max(1, w - 1)) * (grid.nx - 1), gy);
        if (!Number.isFinite(v)) continue;
        const k = Math.min(nLv - 1, Math.max(0, Math.floor(((v - zlo) / (zhi - zlo)) * nLv)));
        band[y * w + x] = k;
        const li = Math.round(((k + 0.5) / nLv) * 255) * 3, o = (y * w + x) * 4;
        px[o] = VIRIDIS[li]; px[o + 1] = VIRIDIS[li + 1]; px[o + 2] = VIRIDIS[li + 2]; px[o + 3] = 255;
      }
    }
    // a thin line where the band changes (the contour lines)
    const ink = theme === "dark" ? 0 : 255;
    for (let y = 0; y < h - 1; y++) for (let x = 0; x < w - 1; x++) {
      const k = band[y * w + x];
      if (k < 0) continue;
      const kr = band[y * w + x + 1], kd = band[(y + 1) * w + x];
      if ((kr >= 0 && kr !== k) || (kd >= 0 && kd !== k)) {
        const o = (y * w + x) * 4;
        px[o] = (px[o] + ink) >> 1; px[o + 1] = (px[o + 1] + ink) >> 1; px[o + 2] = (px[o + 2] + ink) >> 1;
      }
    }
    // putImageData ignores the transform: placed in device pixels, then scaled by drawImage
    const tmp = document.createElement("canvas");
    tmp.width = w; tmp.height = h;
    tmp.getContext("2d")!.putImageData(img, 0, 0);
    ctx.imageSmoothingEnabled = true;
    ctx.drawImage(tmp, L, top, w, h);
    // axes
    ctx.strokeStyle = th.axis; ctx.fillStyle = th.axis; ctx.lineWidth = 1;
    ctx.font = "11px system-ui, sans-serif";
    ctx.strokeRect(L + 0.5, top + 0.5, w - 1, h - 1);
    ctx.textAlign = "center"; ctx.textBaseline = "top";
    const tx = ticks(grid.x0, grid.x1, Math.max(2, Math.floor(w / 90)));
    for (const v of tx) {
      const x = L + ((v - grid.x0) / (grid.x1 - grid.x0)) * w;
      ctx.beginPath(); ctx.moveTo(x, top + h); ctx.lineTo(x, top + h + 4); ctx.stroke();
      ctx.fillText(tickText(v, tx), x, top + h + 6);
    }
    ctx.textAlign = "right"; ctx.textBaseline = "middle";
    for (const v of ty) {
      const y = top + h - ((v - grid.y0) / (grid.y1 - grid.y0)) * h;
      ctx.beginPath(); ctx.moveTo(L - 4, y); ctx.lineTo(L, y); ctx.stroke();
      ctx.fillText(tickText(v, ty), L - 6, y);
    }
    ctx.fillStyle = th.label;
    ctx.textAlign = "center"; ctx.textBaseline = "bottom";
    ctx.fillText(drawn(lx), L + w / 2, size.h - 2);
    ctx.save(); ctx.translate(12, top + h / 2); ctx.rotate(-Math.PI / 2); ctx.textBaseline = "middle"; ctx.fillText(drawn(ly), 0, 0); ctx.restore();
    // the colour scale: one block per band, its edges labelled
    const bx = L + w + 14, bw = 12;
    for (let k = 0; k < nLv; k++) {
      const li = Math.round(((k + 0.5) / nLv) * 255) * 3;
      ctx.fillStyle = `rgb(${VIRIDIS[li]},${VIRIDIS[li + 1]},${VIRIDIS[li + 2]})`;
      ctx.fillRect(bx, top + h - ((k + 1) / nLv) * h, bw, h / nLv + 0.5);
    }
    ctx.strokeStyle = th.axis; ctx.strokeRect(bx + 0.5, top + 0.5, bw - 1, h - 1);
    ctx.fillStyle = th.axis; ctx.textAlign = "left"; ctx.textBaseline = "middle";
    const every = Math.max(1, Math.ceil(nLv / Math.max(2, Math.floor(h / 22))));
    for (let k = 0; k <= nLv; k += every) ctx.fillText(fmtNum(zlo + ((zhi - zlo) * k) / nLv, lang, 3), bx + bw + 4, top + h - (k / nLv) * h);
    ctx.save(); ctx.translate(size.w - 6, top + h / 2); ctx.rotate(-Math.PI / 2); ctx.textAlign = "center"; ctx.textBaseline = "bottom";
    ctx.fillStyle = th.label; ctx.fillText(drawn(lz), 0, 0); ctx.restore();
    // Sweeps: the conditions' boundary (dashed), the marked points, the note above the plot
    const X = (v: number) => L + ((v - grid.x0) / (grid.x1 - grid.x0)) * w, Y = (v: number) => top + h - ((v - grid.y0) / (grid.y1 - grid.y0)) * h;
    if (edge) {
      ctx.save();
      ctx.beginPath(); ctx.rect(L, top, w, h); ctx.clip();
      // over the bands (the same colours in both themes): a light dash on a dark edge, seen on every band
      const step = 2, side: number[] = [], on: [number, number][] = [];
      const cols = Math.ceil(w / step), rows = Math.ceil(h / step);
      for (let j = 0; j < rows; j++) for (let i = 0; i < cols; i++) {
        const v = atData(edge, grid.x0 + ((i * step) / w) * (grid.x1 - grid.x0), grid.y1 - ((j * step) / h) * (grid.y1 - grid.y0));
        side.push(Number.isFinite(v) ? (v >= 0.5 ? 1 : 0) : -1);
      }
      for (let j = 0; j < rows - 1; j++) for (let i = 0; i < cols - 1; i++) {
        const k = side[j * cols + i], r = side[j * cols + i + 1], d = side[(j + 1) * cols + i];
        if (k < 0) continue;
        if ((r >= 0 && r !== k) || (d >= 0 && d !== k)) on.push([i, j]);
      }
      ctx.fillStyle = PLOT_THEME.light.label;
      for (const [i, j] of on) ctx.fillRect(L + i * step - 1, top + j * step - 1, step + 2, step + 2);
      ctx.fillStyle = PLOT_THEME.dark.label;
      for (const [i, j] of on) if (((i + j) >> 2) % 2 === 0) ctx.fillRect(L + i * step, top + j * step, step, step);   // dashed
      ctx.restore();
    }
    for (const m of marks ?? []) {
      const px = X(m.x), py = Y(m.y);
      if (!(px >= L - 1 && px <= L + w + 1 && py >= top - 1 && py <= top + h + 1)) continue;
      ctx.font = "16px system-ui, sans-serif"; ctx.textAlign = "center"; ctx.textBaseline = "middle";
      ctx.lineWidth = 3; ctx.strokeStyle = th.bg; ctx.strokeText("★", px, py);
      ctx.fillStyle = th.amber; ctx.fillText("★", px, py);
      ctx.font = "11px system-ui, sans-serif"; ctx.textAlign = px > L + w - 60 ? "right" : "left";
      ctx.lineWidth = 3; ctx.strokeText(drawn(m.label), px + (ctx.textAlign === "right" ? -9 : 9), py);
      ctx.fillStyle = th.label; ctx.fillText(drawn(m.label), px + (ctx.textAlign === "right" ? -9 : 9), py);
    }
    if (note || (edge && edgeLabel)) {
      ctx.font = "11px system-ui, sans-serif"; ctx.textBaseline = "middle"; ctx.fillStyle = th.label;
      ctx.direction = lang === "he" ? "rtl" : "ltr";
      const he = lang === "he";
      if (note) { ctx.textAlign = he ? "right" : "left"; ctx.fillText(drawn(fitWidth(ctx, note, w - (edge && edgeLabel ? 150 : 0))), he ? L + w : L, top / 2); }
      if (edge && edgeLabel) { ctx.textAlign = he ? "left" : "right"; ctx.fillText(drawn(`┄ ${edgeLabel}`), he ? L : L + w, top / 2); }
      ctx.direction = "ltr";
    }
  }, [grid, size.w, size.h, nLv, theme, lang, lx, ly, lz, top, note, marks, edge, edgeLabel]);

  const onMove = (e: React.MouseEvent) => {
    const r = (e.currentTarget as HTMLElement).getBoundingClientRect();
    const w = size.w - left.current - M.r, h = size.h - top - M.b;
    const fx = (e.clientX - r.left - left.current) / w, fy = 1 - (e.clientY - r.top - top) / h;
    if (fx < 0 || fx > 1 || fy < 0 || fy > 1) { setHover(null); return; }
    const z = at(grid, fx * (grid.nx - 1), fy * (grid.ny - 1));
    setHover({ x: grid.x0 + fx * (grid.x1 - grid.x0), y: grid.y0 + fy * (grid.y1 - grid.y0), z });
  };
  return (
    <div className={`contour-wrap${className ? " " + className : ""}`} ref={wrap} onMouseMove={onMove} onMouseLeave={() => setHover(null)}>
      <canvas ref={cvs} style={{ width: size.w, height: size.h, display: "block" }} role="img"
        aria-label={`${labels[2]} (${labels[0]}, ${labels[1]})`} />
      {hover && <span className="contour-hover" role="status" style={{ left: hoverLeft + 8 }}>
        {labels[0]} {fmtNum(hover.x, lang, 5)} · {labels[1]} {fmtNum(hover.y, lang, 5)} · {labels[2]} {Number.isFinite(hover.z) ? fmtNum(hover.z, lang, 5) : "-"}
      </span>}
    </div>
  );
}
