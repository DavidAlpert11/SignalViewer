/* MAP-1 (owner, 2026-12-27: "the movement in the map is not smooth enough"): where a vehicle is DRAWN between two samples, and where the camera on it
   looks - on a smooth curve through every sample. On the straight line between them its speed and direction jumped at each one: a 5 Hz receiver
   with 0.3 m of noise turned by up to 26 degrees from one picture to the next. Only the picture: every number stays as recorded (mapObjects.ts
   objectAt). Never over a hole, and never past a sample: something that stood still, or held its place until the next fix, does so here too. */
import type { ObjTrack } from "./mapObjects";

const usual = new WeakMap<object, number>();
/** The usual time between two samples (the median). */
function usualStep(t: ArrayLike<number>): number {
  let m = usual.get(t as object);
  if (m === undefined) {
    const d = Array.from({ length: Math.max(0, t.length - 1) }, (_, i) => t[i + 1] - t[i]).filter((x) => x > 0).sort((a, b) => a - b);
    usual.set(t as object, m = d[d.length >> 1] ?? 1);
  }
  return m;
}

type V = [number, number, number];
const slope = (a: V, b: V, dt: number): V => [(b[0] - a[0]) / dt, (b[1] - a[1]) / dt, (b[2] - a[2]) / dt];

/** Latitude, longitude and height at `t`, between the samples `lo` and `hi` (`height`: of a sample). null: the straight line is right here - a
 *  sample itself, a hole, a long gap, a sample without a place. */
export function smoothAt(tr: Pick<ObjTrack, "t" | "lat" | "lon">, height: (i: number) => number, lo: number, hi: number, t: number): V | null {
  const h = tr.t[hi] - tr.t[lo], most = Math.max(2, 4 * usualStep(tr.t));
  if (hi !== lo + 1 || !(h > 0) || h > most || t <= tr.t[lo] || t >= tr.t[hi]) return null;
  const north = 111320, east = 111320 * Math.cos((tr.lat[lo] * Math.PI) / 180);
  const at = (i: number): V | null => {                    // metres from the sample before
    if (i < 0 || i >= tr.t.length) return null;
    const p: V = [(tr.lat[i] - tr.lat[lo]) * north, (tr.lon[i] - tr.lon[lo]) * east, height(i)];
    return p.every(Number.isFinite) && Math.abs(tr.lon[i] - tr.lon[lo]) < 180 ? p : null;
  };
  const a = at(lo), b = at(hi);
  if (!a || !b) return null;
  const d = slope(a, b, h);
  /** the velocity at a sample: of the parabola through it and its two neighbours - no more than three times the slower side's */
  const tangent = (other: V | null, dt: number, back: boolean): V => {
    if (!other || !(dt > 0) || dt > most) return d;
    const q = back ? slope(other, a, dt) : slope(b, other, dt), m = d.map((x, k) => (x * dt + q[k] * h) / (h + dt)) as V;
    const cap = 3 * Math.min(Math.hypot(...d), Math.hypot(...q)), len = Math.hypot(...m);
    return len > cap ? (m.map((x) => (x * cap) / len) as V) : m;
  };
  const m0 = tangent(at(lo - 1), tr.t[lo] - (tr.t[lo - 1] ?? NaN), true), m1 = tangent(at(hi + 1), (tr.t[hi + 1] ?? NaN) - tr.t[hi], false);
  const u = (t - tr.t[lo]) / h, u2 = u * u, u3 = u2 * u;
  const [n, e, z] = a.map((_, k) => (2 * u3 - 3 * u2 + 1) * a[k] + (u3 - 2 * u2 + u) * h * m0[k] + (3 * u2 - 2 * u3) * b[k] + (u3 - u2) * h * m1[k]);
  return [tr.lat[lo] + n / north, tr.lon[lo] + e / east, z];
}
