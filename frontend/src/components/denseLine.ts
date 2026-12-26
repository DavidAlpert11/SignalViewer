/* MR4 / MRi (owner, 2026-12-16: "the lines were thin"): a dense line (about a point per pixel column or more) drawn at its
   width cheaply. A real canvas stroke 2 px wide over a dense zig-zag costs 25-90x a 1 px one without a GPU (W4), so each
   pixel column's min-max is FILLED as one rect `w` device px wide, extended by w/2 at both ends, all in one Path2D
   (tools/measure_dense_lines.py). No point is left out: every column's min-max (and the step from the previous column)
   is covered. A styled line (dot / dash-dot / long dash) keeps its pattern along x, along y where it climbs or falls steeply
   (a gap of 4 px along x hid 40 px of a step: it read as lost samples) - and a column in a gap that sticks out
   of the drawn columns beside the gap (a spike) is drawn all the same. Pure: no uPlot, no DOM. */

export interface DenseLook {
  /** the line's width in device px */
  w: number;
  /** the dash pattern in device px (on, off, on, off...), null or empty for a solid line */
  pattern?: number[] | null;
  /** where the pattern starts along x (device px) */
  origin?: number;
}

export interface DenseShapes {
  /** x, y, w, h in device px, four numbers per rect */
  rects: number[];
  /** a joining segment between columns more than a pixel apart: four corners (x, y)... eight numbers, oriented like the rects */
  quads: number[];
}

/** Where x falls in the pattern: the dash it is in [start, end) along x, or null in a gap. */
function dashAt(x: number, pat: number[], len: number, origin: number): [number, number] | null {
  const rel = x - origin;
  const base = Math.floor(rel / len) * len;
  let p = base;
  for (let k = 0; k < pat.length; k++) {
    const e = p + pat[k];
    if (rel < e) return k % 2 === 0 ? [origin + p, origin + e] : null;
    p = e;
  }
  return null;
}

/** The shapes that draw points i0..i1 of a line. null / NaN y: a gap in the data, never joined across; undefined: a time of another
 *  signal of the plot (two files, two clocks) - the line goes on, or it reads as lost samples. */
export function denseShapes(xs: ArrayLike<number>, ys: ArrayLike<number | null | undefined>, i0: number, i1: number,
  toX: (v: number) => number, toY: (v: number) => number, look: DenseLook): DenseShapes {
  // 1. the columns: x, lo, hi (the step from the previous column included), and joins across empty columns
  const cx: number[] = [], lo: number[] = [], hi: number[] = [];
  const quads: number[] = [];
  const hw = look.w / 2;
  let col = NaN, last = NaN, lastX = NaN;          // the column being filled, the last y drawn and its x (NaN: not joined)
  for (let i = i0; i <= i1; i++) {
    const v = ys[i];
    if (v === undefined) continue;                 // another signal's time (joinTables): this one has no sample there, and no gap
    if (v === null || !Number.isFinite(v)) { last = NaN; continue; }
    const x = toX(xs[i]), y = toY(v);
    if (!Number.isFinite(x) || !Number.isFinite(y)) { last = NaN; continue; }
    const c = Math.round(x);
    if (c !== col || !cx.length) {
      if (Number.isFinite(last) && c - col > 1) {
        // a join across empty columns: a band `w` thick from the last point to this one
        const dx = x - lastX, dy = y - last, len = Math.hypot(dx, dy) || 1, nx = (-dy / len) * hw, ny = (dx / len) * hw;
        const q = [lastX + nx, last + ny, x + nx, y + ny, x - nx, y - ny, lastX - nx, last - ny];
        // the same winding as the rects (positive area with y down), so nonzero fill never cuts a hole where they overlap
        let a = 0;
        for (let k = 0; k < 8; k += 2) { const k2 = (k + 2) % 8; a += q[k] * q[k2 + 1] - q[k2] * q[k + 1]; }
        if (a < 0) quads.push(q[6], q[7], q[4], q[5], q[2], q[3], q[0], q[1]); else quads.push(...q);
        cx.push(c); lo.push(y); hi.push(y);
      } else if (Number.isFinite(last)) {
        cx.push(c); lo.push(Math.min(last, y)); hi.push(Math.max(last, y));   // the step from the previous column
      } else {
        cx.push(c); lo.push(y); hi.push(y);
      }
      col = c;
    } else {
      const n = cx.length - 1;
      if (y < lo[n]) lo[n] = y;
      if (y > hi[n]) hi[n] = y;
    }
    last = y; lastX = x;
  }
  // 2. the rects: every column of a solid line; a styled line only in its dashes - and a spike in a gap
  const rects: number[] = [];
  const pat = look.pattern && look.pattern.length >= 2 ? look.pattern : null;
  const len = pat ? pat.reduce((a, b) => a + b, 0) : 0;
  const origin = look.origin ?? 0;
  const n = cx.length;
  // steep: a column that goes on from the one before it to the one after it, hardly beside either - not a zig-zag of a dense line
  const mid = (k: number) => (lo[k] + hi[k]) / 2, over = (k: number, j: number) => Math.min(hi[k], hi[j]) - Math.max(lo[k], lo[j]);
  const steep = (k: number) => {
    const h = hi[k] - lo[k];
    if (h <= Math.max(2, look.w) || n < 2) return false;
    const a = k > 0 ? mid(k) - mid(k - 1) : mid(k + 1) - mid(k), b = k + 1 < n ? mid(k + 1) - mid(k) : a;
    return a * b > 0 && (k === 0 || over(k, k - 1) <= 0.35 * h) && (k + 1 >= n || over(k, k + 1) <= 0.35 * h);
  };
  const dash: ([number, number] | null)[] = pat ? cx.map((c) => dashAt(c, pat, len, origin)) : [];
  for (let k = 0; k < n; k++) {
    let x0 = cx[k] - hw, x1 = cx[k] + hw;
    if (pat && steep(k)) {
      for (let p = Math.floor(lo[k] / len) * len; p < hi[k]; p += len) {
        let q = p;
        for (let j = 0; j < pat.length; j++) {
          const y0 = Math.max(q, lo[k]), y1 = Math.min(q + pat[j], hi[k]);
          if (j % 2 === 0 && y1 > y0) rects.push(x0, y0, x1 - x0, y1 - y0);
          q += pat[j];
        }
      }
      continue;
    }
    if (pat) {
      const d = dash[k];
      if (d) { x0 = Math.max(x0, d[0] - 0.5); x1 = Math.min(x1, d[1] - 0.5); }
      else {
        // a gap: the envelope of the nearest drawn columns on both sides; a column that sticks out of it is a spike
        let a = k - 1; while (a >= 0 && !dash[a]) a--;
        let b = k + 1; while (b < n && !dash[b]) b++;
        let eLo = Infinity, eHi = -Infinity;
        if (a >= 0) { eLo = Math.min(eLo, lo[a]); eHi = Math.max(eHi, hi[a]); }
        if (b < n) { eLo = Math.min(eLo, lo[b]); eHi = Math.max(eHi, hi[b]); }
        const tol = Math.max(2, look.w * 2);
        if (!(lo[k] < eLo - tol || hi[k] > eHi + tol)) continue;
        x0 = cx[k] - 0.5; x1 = cx[k] + 0.5;              // a spike in a gap: one column wide, at the line's thickness
      }
    }
    rects.push(x0, lo[k] - hw, Math.max(x1 - x0, 1), hi[k] - lo[k] + look.w);
  }
  return { rects, quads };
}
