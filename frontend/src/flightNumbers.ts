import type { FlightData } from "./api";

/** The value at a moment, between its two samples; none where one of them is missing. `t` null: the last one. */
export function valueAt(d: Pick<FlightData, "t">, v: Float32Array, t: number | null): number {
  const n = d.t.length;
  if (t === null) { let i = n - 1; while (i > 0 && !Number.isFinite(v[i])) i--; return v[i]; }
  if (!n || t < d.t[0] || t > d.t[n - 1]) return NaN;
  let lo = 0, hi = n - 1;
  while (hi - lo > 1) { const k = (lo + hi) >> 1; if (d.t[k] <= t) lo = k; else hi = k; }
  const f = d.t[hi] > d.t[lo] ? (t - d.t[lo]) / (d.t[hi] - d.t[lo]) : 0;
  return f <= 0 ? v[lo] : f >= 1 ? v[hi] : v[lo] + f * (v[hi] - v[lo]);
}
