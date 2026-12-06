import { useEffect, useRef, useState } from "react";
import type { ContourGrid } from "../api";
import { fmtNum, type Lang } from "../i18n";
import { VIRIDIS } from "../colormap";
import { PLOT_THEME, useSize, type ThemeName } from "./chartUtil";

/* TB4 (owner, 2026-12-02: "plots like contourf with x-y-z - in Recordings and in Sweeps"): Z over X and Y as filled
   contours - the grid the server made from every point (svcore/plotgrid.py xyz_grid) drawn as `levels` colour bands
   (viridis) with a thin line between bands, axes, a colour scale and the value under the mouse. One drawing for both
   areas: Recordings' ContourChart and the Sweeps pane give it the grid and the three names. Empty cells (outside the
   points' hull) stay the background. */

interface Props { grid: ContourGrid; labels: [string, string, string]; levels: number; theme: ThemeName; lang: Lang; className?: string }

const M = { l: 58, r: 74, t: 10, b: 38 };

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

/** Z at (gx, gy) in grid units, bilinear between the four nodes; NaN when one of them is empty. */
function at(g: ContourGrid, gx: number, gy: number): number {
  const i = Math.min(g.nx - 2, Math.max(0, Math.floor(gx))), j = Math.min(g.ny - 2, Math.max(0, Math.floor(gy)));
  const fx = gx - i, fy = gy - j, z = g.z, n = g.nx;
  const a = z[j * n + i], b = z[j * n + i + 1], c = z[(j + 1) * n + i], d = z[(j + 1) * n + i + 1];
  return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy;
}

export default function ContourCanvas({ grid, labels, levels, theme, lang, className }: Props) {
  const wrap = useRef<HTMLDivElement>(null);
  const cvs = useRef<HTMLCanvasElement>(null);
  const size = useSize(wrap);
  const [hover, setHover] = useState<{ x: number; y: number; z: number } | null>(null);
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
    const h = Math.max(10, Math.floor(size.h - M.t - M.b));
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
    ctx.drawImage(tmp, L, M.t, w, h);
    // axes
    ctx.strokeStyle = th.axis; ctx.fillStyle = th.axis; ctx.lineWidth = 1;
    ctx.font = "11px system-ui, sans-serif";
    ctx.strokeRect(L + 0.5, M.t + 0.5, w - 1, h - 1);
    ctx.textAlign = "center"; ctx.textBaseline = "top";
    const tx = ticks(grid.x0, grid.x1, Math.max(2, Math.floor(w / 90)));
    for (const v of tx) {
      const x = L + ((v - grid.x0) / (grid.x1 - grid.x0)) * w;
      ctx.beginPath(); ctx.moveTo(x, M.t + h); ctx.lineTo(x, M.t + h + 4); ctx.stroke();
      ctx.fillText(tickText(v, tx), x, M.t + h + 6);
    }
    ctx.textAlign = "right"; ctx.textBaseline = "middle";
    for (const v of ty) {
      const y = M.t + h - ((v - grid.y0) / (grid.y1 - grid.y0)) * h;
      ctx.beginPath(); ctx.moveTo(L - 4, y); ctx.lineTo(L, y); ctx.stroke();
      ctx.fillText(tickText(v, ty), L - 6, y);
    }
    ctx.fillStyle = th.label;
    ctx.textAlign = "center"; ctx.textBaseline = "bottom";
    ctx.fillText(lx, L + w / 2, size.h - 2);
    ctx.save(); ctx.translate(12, M.t + h / 2); ctx.rotate(-Math.PI / 2); ctx.textBaseline = "middle"; ctx.fillText(ly, 0, 0); ctx.restore();
    // the colour scale: one block per band, its edges labelled
    const bx = L + w + 14, bw = 12;
    for (let k = 0; k < nLv; k++) {
      const li = Math.round(((k + 0.5) / nLv) * 255) * 3;
      ctx.fillStyle = `rgb(${VIRIDIS[li]},${VIRIDIS[li + 1]},${VIRIDIS[li + 2]})`;
      ctx.fillRect(bx, M.t + h - ((k + 1) / nLv) * h, bw, h / nLv + 0.5);
    }
    ctx.strokeStyle = th.axis; ctx.strokeRect(bx + 0.5, M.t + 0.5, bw - 1, h - 1);
    ctx.fillStyle = th.axis; ctx.textAlign = "left"; ctx.textBaseline = "middle";
    const every = Math.max(1, Math.ceil(nLv / Math.max(2, Math.floor(h / 22))));
    for (let k = 0; k <= nLv; k += every) ctx.fillText(fmtNum(zlo + ((zhi - zlo) * k) / nLv, lang, 3), bx + bw + 4, M.t + h - (k / nLv) * h);
    ctx.save(); ctx.translate(size.w - 6, M.t + h / 2); ctx.rotate(-Math.PI / 2); ctx.textAlign = "center"; ctx.textBaseline = "bottom";
    ctx.fillStyle = th.label; ctx.fillText(lz, 0, 0); ctx.restore();
  }, [grid, size.w, size.h, nLv, theme, lang, lx, ly, lz]);

  const onMove = (e: React.MouseEvent) => {
    const r = (e.currentTarget as HTMLElement).getBoundingClientRect();
    const w = size.w - left.current - M.r, h = size.h - M.t - M.b;
    const fx = (e.clientX - r.left - left.current) / w, fy = 1 - (e.clientY - r.top - M.t) / h;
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
