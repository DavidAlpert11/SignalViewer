/* RB-1: a sample with no drawn neighbour - a one-row file, one valid value between two gaps, a finite value beside
   infinite ones - has no line segment, so the line alone leaves it out of the picture. These are the samples to
   draw as markers (uPlot's points.filter). In a joined table `null` is a gap of this signal and `undefined` a row
   where only another signal has a sample (spanned by the line), so undefined rows are skipped, not gaps. */
export type Cell = number | null | undefined;

/** Indices in [i0, i1] of the finite samples whose nearest samples on both sides are gaps (or the data's ends). */
export function lonePoints(y: ArrayLike<Cell>, i0 = 0, i1 = y.length - 1): number[] {
  const out: number[] = [];
  const n = y.length;
  let j = i0 - 1;
  while (j >= 0 && y[j] === undefined) j--;
  let prevGap = j < 0 || y[j] === null;                 // is the last sample before i a gap (or nothing)?
  for (let i = Math.max(0, i0); i <= i1 && i < n; i++) {
    const v = y[i];
    if (v === undefined) continue;
    if (v === null) { prevGap = true; continue; }
    if (prevGap) {
      let k = i + 1;
      while (k < n && y[k] === undefined) k++;
      if (k >= n || y[k] === null) out.push(i);
    }
    prevGap = false;
  }
  return out;
}

/** How many values are +/- infinity (they are not drawn and do not stretch the value axis; the plot says so). */
export function countInfinite(y: ArrayLike<number>): number {
  let c = 0;
  for (let i = 0; i < y.length; i++) if (y[i] === Infinity || y[i] === -Infinity) c++;
  return c;
}

/** A time axis for one sample (or samples all at one time): a window around it, never a zero-width range. */
export function padFlat(mn: number, mx: number): [number, number] {
  if (!Number.isFinite(mn) || !Number.isFinite(mx)) return [0, 1];
  if (mx > mn) return [mn, mx];
  const pad = Math.abs(mn) > 1 ? Math.abs(mn) * 1e-3 : 0.5;
  return [mn - pad, mx + pad];
}
