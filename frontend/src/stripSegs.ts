/* 1.40: the overview strip's stretches made fit for the screen (components/OverviewStrip.tsx). */
export type Seg = { a: number; b: number; label: string; v?: number; many?: number };

/** A row with more stretches than the strip has room for: stretches narrower than this share of the run are drawn
 *  as one block ("N stretches") - a double-click zooms to them. Every stretch still counts (the selection, a
 *  condition); only the buttons on screen are fewer (1.40: thousands of buttons made zoom and the cursor slow). */
const MAX_SEGS = 1500;
export function packSegs(segs: Seg[], start: number, end: number): Seg[] {
  if (segs.length <= MAX_SEGS) return segs;
  const tiny = Math.max(end - start, 1e-9) / MAX_SEGS;
  const out: Seg[] = [];
  const first: Seg[] = [];                       // the stretch each block started with: a block of one stays itself
  for (const p of segs) {
    const last = out[out.length - 1];
    if (p.b - p.a >= tiny) { out.push(p); first.push(p); continue; }
    if (last?.many && p.a - last.b < tiny) { last.b = Math.max(last.b, p.b); last.many += 1; continue; }
    out.push({ a: p.a, b: p.b, label: "", many: 1 });
    first.push(p);
  }
  return out.map((p, i) => (p.many === 1 ? first[i] : p));
}
/** The index of the stretch under each time (segs sorted by start) - the cursor's highlight without a scan. */
export function segIndexAt(segs: Seg[], x: number): number {
  let lo = 0, hi = segs.length - 1;
  while (lo <= hi) {
    const m = (lo + hi) >> 1;
    if (segs[m].a <= x) lo = m + 1; else hi = m - 1;
  }
  return hi >= 0 && x < segs[hi].b ? hi : -1;
}

