import { describe, expect, it } from "vitest";
import { smoothAt } from "./smoothPath";

const N = 111320;
/** a path in metres north / east as a track at latitude 0 */
const track = (t: number[], n: number[], e: number[]) => ({ t: new Float64Array(t), lat: new Float64Array(n.map((v) => v / N)), lon: new Float64Array(e.map((v) => v / N)) });
/** drawn at 60 pictures a second: [metres north, east] - on the curve, or on the straight line */
function drawn(tr: ReturnType<typeof track>, curve: boolean, from: number, to: number): [number, number][] {
  const out: [number, number][] = [];
  for (let t = from, i = 0; t < to; t += 1 / 60) {
    while (tr.t[i + 1] <= t) i++;
    const f = (t - tr.t[i]) / (tr.t[i + 1] - tr.t[i]), s = curve ? smoothAt(tr, () => 0, i, i + 1, t) : null;
    out.push(s ? [s[0] * N, s[1] * N] : [(tr.lat[i] + (tr.lat[i + 1] - tr.lat[i]) * f) * N, (tr.lon[i] + (tr.lon[i + 1] - tr.lon[i]) * f) * N]);
  }
  return out;
}
/** the largest change of velocity (m/s) and of direction (degrees) from one picture to the next; 99.9 % */
function jumps(p: [number, number][]) {
  const v = p.slice(1).map((q, i) => [(q[0] - p[i][0]) * 60, (q[1] - p[i][1]) * 60]), dv: number[] = [], da: number[] = [];
  for (let i = 1; i < v.length; i++) { dv.push(Math.hypot(v[i][0] - v[i - 1][0], v[i][1] - v[i - 1][1])); const a = Math.atan2(v[i][1], v[i][0]) - Math.atan2(v[i - 1][1], v[i - 1][0]); da.push(Math.abs(Math.atan2(Math.sin(a), Math.cos(a))) * 180 / Math.PI); }
  const top = (x: number[]) => x.sort((a, b) => a - b)[Math.floor(x.length * 0.999)];
  return { speed: top(dv), turn: top(da) };
}

describe("MAP-1: a vehicle is drawn on a smooth curve through every sample", () => {
  it("a 5 Hz receiver with 0.3 m of noise, 20 m/s on a circle: a fifth of the jumps", () => {
    let s = 7;                                                       // (a fixed sequence)
    const rnd = () => { s = (s * 16807) % 2147483647; return s / 2147483647; }, noise = () => 0.3 * Math.sqrt(-2 * Math.log(rnd())) * Math.cos(2 * Math.PI * rnd());
    const t = Array.from({ length: 1000 }, (_, i) => i * 0.2), tr = track(t, t.map((x) => 150 * Math.cos(x * 2 / 15) + noise()), t.map((x) => 150 * Math.sin(x * 2 / 15) + noise()));
    const line = jumps(drawn(tr, false, 1, 190)), curve = jumps(drawn(tr, true, 1, 190));
    expect(line.turn).toBeGreaterThan(20); expect(curve.turn).toBeLessThan(8);
    expect(line.speed).toBeGreaterThan(7); expect(curve.speed).toBeLessThan(line.speed / 3);
    for (const i of [5, 77, 400]) expect(smoothAt(tr, () => 0, i, i + 1, t[i] + 1e-7)![0]).toBeCloseTo(tr.lat[i], 9);       // through the sample
  });
  it("what stands, stands: no swing before a jump, and a place held until the next fix is held", () => {
    const t = [0, 1, 2, 3, 4, 5], tr = track(t, [0, 0, 0, 100, 100, 100], [0, 0, 0, 0, 0, 0]);
    for (const x of [1.2, 1.9]) expect(smoothAt(tr, () => 0, 1, 2, x)![0]).toBeCloseTo(0, 9);
    for (let x = 2.02; x < 3; x += 0.02) { const n = smoothAt(tr, () => 0, 2, 3, x)![0] * N; expect(n).toBeGreaterThanOrEqual(-1e-6); expect(n).toBeLessThanOrEqual(100 + 1e-6); }
  });
  it("never over a hole or a long gap; beside one it knows only its own side", () => {
    const tr = track([0, 1, 2, 3, 13, 14, 15], [0, 10, 20, NaN, 40, 50, 60], [0, 0, 0, NaN, 0, 0, 0]);
    expect(smoothAt(tr, () => 0, 2, 3, 2.5)).toBeNull();
    expect(smoothAt(track([0, 1, 2, 12, 13], [0, 10, 20, 90, 100], [0, 0, 0, 0, 0]), () => 0, 2, 3, 6)).toBeNull();
    expect(smoothAt(tr, () => 0, 1, 2, 1.5)![0] * N).toBeCloseTo(15, 6);
    expect(smoothAt(tr, () => 0, 0, 1, 0)).toBeNull();                // the sample itself: as it is
  });
  it("a height too, and samples that are not evenly spaced", () => {
    const t = [0, 1, 1.5, 3], h = [0, 1, 2.25, 9];                    // h = t^2: a parabola through three is exact at the inner samples
    const v = smoothAt(track(t, t.map((x) => x * x), [0, 0, 0, 0]), (i) => h[i], 1, 2, 1.25)!;
    expect(v[2]).toBeCloseTo(1.5625, 6); expect(v[0] * N).toBeCloseTo(1.5625, 6);
  });
});
