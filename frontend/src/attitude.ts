/* N11: the attitude view's geometry - with no screen, so it is tested alone (attitude.test.ts) */
import type { MapObject, ObjectKind } from "./store";
import { angleUnitOf, objectAt, type ObjTrack } from "./mapObjects";

export type V3 = [number, number, number];
export interface AttTrack extends ObjTrack { pitch: Float32Array | null; roll: Float32Array | null }
interface Body { lines: [V3, V3][]; faces: V3[][] }
const ring = (cx: number, cy: number, r: number, n = 8): V3[] => Array.from({ length: n }, (_, i) => [cx + r * Math.cos((i / n) * 2 * Math.PI), cy + r * Math.sin((i / n) * 2 * Math.PI), 0] as V3);
/** Each kind's model in body axes (x forward, y right, z down), about 2.5 long - the attitude view draws the object's
 *  own kind (owner, 2026-12-09: "I changed the icon and it stayed the same one"), as the maps do. */
export const BODIES: Record<ObjectKind, Body> = {
  // a ball: two rings of it, and where its front is
  target: {
    lines: [[[0.9, 0, 0], [1.35, 0, 0]]],
    faces: [0, 1].map((k) => Array.from({ length: 16 }, (_, i): V3 => { const q = (i * Math.PI) / 8; return k ? [0.9 * Math.cos(q), 0.9 * Math.sin(q), 0] : [0.9 * Math.cos(q), 0, 0.9 * Math.sin(q)]; })),
  },
  aircraft: {
    // fuselage, wings, the tail plane, the fin
    lines: [[[1.3, 0, 0], [-1.1, 0, 0]], [[-1.0, 0, 0], [-1.05, 0, -0.5]]],
    faces: [
      [[0.35, 0, 0], [-0.15, 1.15, 0], [-0.35, 1.15, 0], [-0.25, 0, 0], [-0.35, -1.15, 0], [-0.15, -1.15, 0]],
      [[-0.8, 0, 0], [-1.0, 0.45, 0], [-1.1, 0.45, 0], [-1.05, 0, 0], [-1.1, -0.45, 0], [-1.0, -0.45, 0]],
      [[-0.75, 0, 0], [-1.05, 0, -0.5], [-1.15, 0, -0.5], [-1.1, 0, 0]],
    ],
  },
  uav: {      // long straight wings, a slender body, a V tail
    lines: [[[1.0, 0, 0], [-1.1, 0, 0]]],
    faces: [
      [[0.12, 1.6, 0], [-0.14, 1.6, 0], [-0.14, -1.6, 0], [0.12, -1.6, 0]],
      [[-0.8, 0, 0], [-1.05, 0.4, -0.3], [-1.15, 0.4, -0.3], [-1.1, 0, 0]],
      [[-0.8, 0, 0], [-1.05, -0.4, -0.3], [-1.15, -0.4, -0.3], [-1.1, 0, 0]],
    ],
  },
  drone: {    // a quadcopter: X arms, four rotors, a mark at the front
    lines: [[[0.75, 0.75, 0], [-0.75, -0.75, 0]], [[0.75, -0.75, 0], [-0.75, 0.75, 0]], [[0, 0, 0], [0, 0, 0.3]]],
    faces: [ring(0.75, 0.75, 0.42), ring(0.75, -0.75, 0.42), ring(-0.75, 0.75, 0.42), ring(-0.75, -0.75, 0.42),
      [[0.75, 0, 0], [0.3, 0.18, 0], [0.3, -0.18, 0]]],
  },
  missile: {  // a slender body seen in both planes, four fins in a cross at the tail
    lines: [[[1.4, 0, 0], [-1.3, 0, 0]]],
    faces: [
      [[1.4, 0, 0], [1.0, 0.1, 0], [-1.3, 0.1, 0], [-1.3, -0.1, 0], [1.0, -0.1, 0]],
      [[1.4, 0, 0], [1.0, 0, 0.1], [-1.3, 0, 0.1], [-1.3, 0, -0.1], [1.0, 0, -0.1]],
      [[-0.75, 0.1, 0], [-1.2, 0.5, 0], [-1.3, 0.5, 0], [-1.3, 0.1, 0]], [[-0.75, -0.1, 0], [-1.2, -0.5, 0], [-1.3, -0.5, 0], [-1.3, -0.1, 0]],
      [[-0.75, 0, 0.1], [-1.2, 0, 0.5], [-1.3, 0, 0.5], [-1.3, 0, 0.1]], [[-0.75, 0, -0.1], [-1.2, 0, -0.5], [-1.3, 0, -0.5], [-1.3, 0, -0.1]],
    ],
  },
  ship: {     // the deck, the superstructure standing on it, a mast
    lines: [[[-0.1, 0, -0.5], [-0.1, 0, -0.95]]],
    faces: [
      [[1.4, 0, 0], [0.8, 0.38, 0], [-1.2, 0.38, 0], [-1.3, 0, 0], [-1.2, -0.38, 0], [0.8, -0.38, 0]],
      [[0.3, 0, 0], [0.3, 0, -0.5], [-0.6, 0, -0.5], [-0.6, 0, 0]],
      [[0.3, 0.2, -0.5], [-0.6, 0.2, -0.5], [-0.6, -0.2, -0.5], [0.3, -0.2, -0.5]],
    ],
  },
  vehicle: {  // the floor, the roof, the posts between them; the windscreen leans to the front
    lines: [[[0.75, 0.5, 0], [0.3, 0.42, -0.5]], [[0.75, -0.5, 0], [0.3, -0.42, -0.5]], [[-1.0, 0.5, 0], [-0.7, 0.42, -0.5]], [[-1.0, -0.5, 0], [-0.7, -0.42, -0.5]]],
    faces: [
      [[1.1, 0.5, 0], [-1.0, 0.5, 0], [-1.0, -0.5, 0], [1.1, -0.5, 0]],
      [[0.3, 0.42, -0.5], [-0.7, 0.42, -0.5], [-0.7, -0.42, -0.5], [0.3, -0.42, -0.5]],
      [[0.75, 0.5, 0], [0.3, 0.42, -0.5], [0.3, -0.42, -0.5], [0.75, -0.5, 0]],
    ],
  },
};
export const VIEWS: Record<string, { az: number; el: number }> = { behind: { az: 180, el: 12 }, side: { az: 270, el: 5 }, top: { az: 180, el: 89 }, iso: { az: 215, el: 28 } };
export const rad = (d: number) => (d * Math.PI) / 180;
export const wrap = (a: number) => ((((a + 180) % 360) + 360) % 360) - 180;

/** body -> north / east / down, aerospace z-y-x (degrees) */
export function rotate(p: V3, roll: number, pitch: number, yaw: number): V3 {
  const [cr, sr, cp, sp, cy, sy] = [Math.cos(rad(roll)), Math.sin(rad(roll)), Math.cos(rad(pitch)), Math.sin(rad(pitch)), Math.cos(rad(yaw)), Math.sin(rad(yaw))];
  const [x, y, z] = p;
  return [cp * cy * x + (sr * sp * cy - cr * sy) * y + (cr * sp * cy + sr * sy) * z,
    cp * sy * x + (sr * sp * sy + cr * cy) * y + (cr * sp * sy - sr * cy) * z,
    -sp * x + sr * cp * y + cr * cp * z];
}
/** the camera (from azimuth / elevation, degrees, looking at the centre): screen right, screen up, depth */
export function camera(az: number, el: number) {
  const c: V3 = [Math.cos(rad(el)) * Math.cos(rad(az)), Math.cos(rad(el)) * Math.sin(rad(az)), -Math.sin(rad(el))];
  const f: V3 = [-c[0], -c[1], -c[2]], u0: V3 = [0, 0, -1];
  const cross = (a: V3, b: V3): V3 => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
  let r = cross(f, u0);
  const n = Math.hypot(...r) || 1;
  r = [r[0] / n, r[1] / n, r[2] / n];
  if (Math.hypot(...cross(f, u0)) < 1e-6) r = [-Math.sin(rad(az)), Math.cos(rad(az)), 0];
  const up = cross(r, f);
  const dot = (a: V3, b: V3) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  return (p: V3) => ({ x: dot(p, r), y: dot(p, up), d: dot(p, f) });
}

/** an object's roll / pitch / yaw (degrees) at time t - null outside its time */
export function attitudeAt(tr: AttTrack, o: MapObject, all: MapObject[], t: number): { roll: number | null; pitch: number | null; yaw: number | null } | null {
  const p = objectAt(tr, t, angleUnitOf(o, all));
  if (!p) return null;
  const n = tr.t.length;
  let lo = 0, hi = n - 1;
  while (hi - lo > 1) { const m = (lo + hi) >> 1; if (tr.t[m] <= t) lo = m; else hi = m; }
  const f = tr.t[hi] > tr.t[lo] ? (t - tr.t[lo]) / (tr.t[hi] - tr.t[lo]) : 0;
  const ang = (arr: Float32Array | null, key: string) => {
    if (!arr) return null;
    const a = arr[lo], b = arr[hi];
    const v = Number.isFinite(a) && Number.isFinite(b) ? a + (b - a) * f : Number.isFinite(a) ? a : b;
    if (!Number.isFinite(v)) return null;
    const u = angleUnitOf(o, all);
    return u === "rad" || ((u ?? "auto") === "auto" && tr.units[key] === "rad") ? (v * 180) / Math.PI : v;
  };
  return { roll: ang(tr.roll, "roll"), pitch: ang(tr.pitch, "pitch"), yaw: p.heading };
}

