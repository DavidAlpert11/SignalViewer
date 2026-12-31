/* The answer on the signal, painted on a plot's canvas: what lies under the lines (the band, the corridor, the part beyond the limit),
   then what is over them (the limit, the measures, the words). Where each goes: answerPlaces.ts. Knows no page and no library: the app
   (components/answerDraw.ts) and the report's page (report_assets/viewer.js) both paint with it. */
import { BIG, SMALL, type Placed, type PlotGeom } from "./answerPlaces";

export interface PaintColors { bad: string; ok: string; ink: string; bg: string; dark: boolean }
/** A line's samples on the canvas, null where it breaks: the signal's in px, the command's as [px, the check's value]. */
export type Points = ([number, number] | null)[];
export interface PaintLines { signal: Points; ref: Points }

export const answerFont = (big: boolean, d: number) => `${big ? 600 : 500} ${Math.round((big ? BIG : SMALL) * d)}px "IBM Plex Sans", "IBM Plex Sans Hebrew", sans-serif`;

/** What a line covers, by columns of `step` px: every sample the plot has of it, and the way from each to the next. */
export function columnsOf(points: Points, left: number, width: number, step: number): ([number, number] | null)[] {
  const out: ([number, number] | null)[] = new Array(Math.ceil(width / step)).fill(null);
  const add = (k: number, a: number, b: number) => {
    if (k < 0 || k >= out.length) return;
    const lo = Math.min(a, b), hi = Math.max(a, b), c = out[k];
    out[k] = c ? [Math.min(c[0], lo), Math.max(c[1], hi)] : [lo, hi];
  };
  let last: [number, number] | null = null;
  for (const p of points) {
    if (p) {
      const [x, y] = p, k1 = Math.floor((x - left) / step);
      if (last) {
        const [px, py] = last, k0 = Math.floor((px - left) / step);
        const at = (c: number) => (x === px ? y : py + ((y - py) * (Math.max(px, Math.min(x, left + c * step)) - px)) / (x - px));
        for (let k = Math.max(0, k0); k <= Math.min(out.length - 1, k1); k++) add(k, k === k0 ? py : at(k), k === k1 ? y : at(k + 1));
      } else add(k1, y, y);
    }
    last = p;
  }
  return out;
}

/** Runs of samples with no break in them, only those that reach into [x0, x1]. */
function runs(points: Points, x0: number, x1: number): [number, number][][] {
  const out: [number, number][][] = [];
  let run: [number, number][] = [];
  const end = () => { if (run.length && run[run.length - 1][0] >= x0 && run[0][0] <= x1) out.push(run); run = []; };
  for (const p of points) if (p) run.push(p); else end();
  end();
  return out;
}

/** Under the lines. `px`: device px of one CSS px. */
export function paintUnder(ctx: CanvasRenderingContext2D, at: Placed, g: PlotGeom, lines: PaintLines, c: PaintColors, px: number): void {
  const { left, top, width, height } = g.box, { d } = g;
  const color = (ok: boolean) => (ok ? c.ok : c.bad);
  const rect = (x: number, y: number, w: number, h: number) => { ctx.beginPath(); ctx.rect(x, y, w, h); };
  // told apart by more than its colour: lines across it
  const filled = (ok: boolean, how: CanvasFillRule) => {
    ctx.fillStyle = color(ok); ctx.globalAlpha = c.dark ? 0.22 : 0.15; ctx.fill(how);
    ctx.clip(how); ctx.globalAlpha = 0.45; ctx.strokeStyle = color(ok); ctx.lineWidth = Math.max(1, px);
    ctx.beginPath();
    for (let x = left - height; x < left + width; x += 7 * d) { ctx.moveTo(x, top + height); ctx.lineTo(x + height, top); }
    ctx.stroke();
  };
  /** the corridor's outline round the command: along its upper edge and back along the lower */
  const corridor = (abs: number, pct: number, x0: number, x1: number) => {
    ctx.beginPath();
    for (const run of runs(lines.ref, x0, x1)) {
      const edge = (v: number, s: number) => g.y(v + s * Math.max(abs, (Math.abs(v) * pct) / 100));
      run.forEach(([x, v], i) => (i ? ctx.lineTo(x, edge(v, 1)) : ctx.moveTo(x, edge(v, 1))));
      for (let i = run.length - 1; i >= 0; i--) ctx.lineTo(run[i][0], edge(run[i][1], -1));
      ctx.closePath();
    }
  };
  /** an angle: from the signal to what is allowed of its command, the short way round - nothing across where a line itself goes round */
  const shortWay = (period: number, abs: number, pct: number, x0: number, x1: number) => {
    const perPx = (g.y(1) - g.y(0)), ref = runs(lines.ref, x0, x1).flat();
    ctx.beginPath();
    let k = 0, run: [number, number, number][] = [];
    const end = () => {
      if (run.length > 1) { run.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y))); for (let i = run.length - 1; i >= 0; i--) ctx.lineTo(run[i][0], run[i][2]); ctx.closePath(); }
      run = [];
    };
    for (const p of lines.signal) {
      if (!p || p[0] < x0 || p[0] > x1) { end(); continue; }
      while (k + 1 < ref.length && ref[k + 1][0] <= p[0]) k++;
      const a = ref[k], b = ref[k + 1] ?? a;
      if (!a) continue;
      const turn = (v: number) => v - period * Math.round(v / period), f = b[0] > a[0] ? Math.max(0, Math.min(1, (p[0] - a[0]) / (b[0] - a[0]))) : 0;
      const r = a[1] + f * turn(b[1] - a[1]), v = (p[1] - g.y(0)) / perPx, off = turn(v - r), tol = Math.max(abs, (Math.abs(r) * pct) / 100);
      const y = Math.abs(off) > tol ? g.y(v - off + Math.sign(off) * tol) : p[1], last = run[run.length - 1];
      if (last && Math.abs(last[1] - p[1]) > Math.abs(perPx * period) / 2) end();
      run.push([p[0], p[1], y]);
    }
    end();
  };
  ctx.save();
  rect(left, top, width, height); ctx.clip();
  for (const s of at.shapes) {
    ctx.save();
    if (s.type === "band") {
      const h = Math.max(2 * d, s.y1 - s.y0), hair = Math.max(1, px);
      ctx.fillStyle = c.ok; ctx.globalAlpha = c.dark ? 0.16 : 0.11; ctx.fillRect(s.x0, s.y0, s.x1 - s.x0, h);
      ctx.globalAlpha = 0.55; ctx.fillRect(s.x0, s.y0, s.x1 - s.x0, hair); ctx.fillRect(s.x0, s.y0 + h - hair, s.x1 - s.x0, hair);
    } else if (s.type === "corridor") {
      rect(s.x0, top, s.x1 - s.x0, height); ctx.clip();
      corridor(s.abs, s.pct, s.x0, s.x1);
      ctx.fillStyle = c.ok; ctx.globalAlpha = c.dark ? 0.16 : 0.11; ctx.fill();
      ctx.strokeStyle = c.ok; ctx.globalAlpha = 0.55; ctx.lineWidth = Math.max(1, px); ctx.stroke();
    } else if (s.type === "over") {
      if (s.side > 0) rect(s.x0, top, s.x1 - s.x0, s.y - top); else rect(s.x0, s.y, s.x1 - s.x0, top + height - s.y);
      ctx.clip();
      ctx.beginPath();
      for (const run of runs(lines.signal, s.x0, s.x1)) {
        ctx.moveTo(run[0][0], s.y);
        for (const [x, y] of run) ctx.lineTo(x, y);
        ctx.lineTo(run[run.length - 1][0], s.y); ctx.closePath();
      }
      filled(s.ok, "nonzero");
    } else if (s.type === "apart" && s.period) {
      rect(s.x0, top, s.x1 - s.x0, height); ctx.clip();
      const track = at.shapes.find((q) => q.type === "corridor");
      if (track) { shortWay(s.period, track.abs, track.pct, s.x0, s.x1); filled(s.ok, "nonzero"); }
    } else if (s.type === "apart") {
      rect(s.x0, top, s.x1 - s.x0, height); ctx.clip();
      const track = at.shapes.find((q) => q.type === "corridor");
      if (track) {                                       // everything but the corridor
        corridor(track.abs, track.pct, s.x0, s.x1);
        ctx.rect(left - width, top - height, 3 * width, 3 * height); ctx.clip("evenodd");
      }
      ctx.beginPath();
      const near = (r: [number, number][]) => r.filter((_p, i) => (r[i + 1] ?? r[i])[0] >= s.x0 && (r[i - 1] ?? r[i])[0] <= s.x1);
      const a = runs(lines.signal, s.x0, s.x1).flatMap(near), b = runs(lines.ref, s.x0, s.x1).flatMap(near);
      a.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
      for (let i = b.length - 1; i >= 0; i--) ctx.lineTo(b[i][0], g.y(b[i][1]));
      ctx.closePath();
      filled(s.ok, "evenodd");
    }
    ctx.restore();
  }
  ctx.restore();
}

/** Over the lines. `shown`: a text as it is drawn (the isolates of a Hebrew line). */
export function paintOver(ctx: CanvasRenderingContext2D, at: Placed, g: PlotGeom, c: PaintColors, rtl: boolean, shown: (s: string) => string): void {
  const { left, top, width, height } = g.box, { d } = g;
  const line = (x0: number, y0: number, x1: number, y1: number) => { ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(x1, y1); ctx.stroke(); };
  ctx.save();
  ctx.beginPath(); ctx.rect(left, top, width, height); ctx.clip();
  ctx.lineCap = "butt";
  for (const s of at.shapes) {
    ctx.strokeStyle = ctx.fillStyle = s.ok ? c.ok : c.bad; ctx.lineWidth = 1.5 * d; ctx.setLineDash([]);
    if (s.type === "level") { ctx.setLineDash([6 * d, 4 * d]); line(s.x0, s.y, s.x1, s.y); }
    else if (s.type === "peak") {
      line(s.x, s.y0, s.x, s.y1); line(s.x - 4 * d, s.y0, s.x + 4 * d, s.y0);
      ctx.beginPath(); ctx.arc(s.x, s.y1, 4 * d, 0, 7); ctx.fill(); ctx.strokeStyle = c.bg; ctx.stroke();
    } else if (s.type === "span") {
      line(s.x0, s.y, s.x1, s.y); line(s.x0, s.y - 5 * d, s.x0, s.y + 5 * d); line(s.x1, s.y + (s.drop <= s.y ? 5 : -5) * d, s.x1, s.drop);
      if (s.tick !== null) { ctx.strokeStyle = c.ink; ctx.lineWidth = 2 * d; line(s.tick, s.y - 7 * d, s.tick, s.y + 7 * d); }
    }
  }
  ctx.setLineDash([]);
  ctx.textBaseline = "middle"; ctx.textAlign = "left"; ctx.direction = rtl ? "rtl" : "ltr"; ctx.lineJoin = "round";
  for (const l of at.labels) {
    ctx.font = answerFont(l.big, d);
    // its own ground, where it stands on a grid line or a band
    ctx.strokeStyle = c.bg; ctx.lineWidth = 4 * d; ctx.globalAlpha = 0.85; ctx.strokeText(shown(l.text), l.x, l.y + l.h / 2); ctx.globalAlpha = 1;
    ctx.fillStyle = l.tone === "bad" ? c.bad : l.tone === "ok" ? c.ok : c.ink;
    ctx.fillText(shown(l.text), l.x, l.y + l.h / 2);
  }
  ctx.restore();
}
