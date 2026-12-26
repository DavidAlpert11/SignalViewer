import { describe, expect, it } from "vitest";
import { joinTables } from "./joinTables";
import { valueAt } from "./components/chartUtil";
import { colorRuns, objectAt, type ObjTrack } from "./mapObjects";
import { trackPoints } from "./thin";

/* A gap in a signal is a gap in every drawing and nothing is read inside it: nothing drawn that was not measured. */
describe("where nothing was measured", () => {
  // a slow signal with a hole (its NaN in the middle) beside a fast one: 200 rows of the other fall in it
  const slow = [0, 1, 2, 3, 13, 23, 24, 25], v = [5, 5, 5, 6, null, 9, 9, 9];
  const fast = Array.from({ length: 251 }, (_, i) => i / 10);

  it("a gap reaches the signal's own two samples, whatever the other lines' times", () => {
    const [xs, a] = joinTables([[slow, v], [fast, fast]] as never) as unknown as [number[], (number | null | undefined)[]];
    xs.forEach((x, i) => { if (x > 3 && x < 23) { expect(a[i]).toBeNull(); expect(valueAt(xs, a, i)).toBeNull(); } });
    expect(valueAt(xs, a, xs.indexOf(1.5))).toBe(5);
    expect(a[xs.indexOf(3)]).toBe(6);
  });
  it("a state is in force until its next sample", () => {
    const [xs, a] = joinTables([[slow, v], [fast, fast]] as never, [true, false]) as unknown as [number[], (number | null | undefined)[]];
    expect(valueAt(xs, a, xs.indexOf(5), true)).toBe(6);
  });
  it("a track: no line and no place in the hole, both samples beside it kept", () => {
    const n = 8001, t = Float64Array.from({ length: n }, (_, i) => i), lat = t.map((x) => 47 + x * 1e-5), lon = t.map((x) => 8 + x * 1e-5);
    lat[4000] = lon[4000] = NaN;
    const { keep, cuts } = trackPoints([lat, lon], n, 300);
    expect(keep.length).toBeLessThan(600);
    expect(cuts.size).toBe(1);
    const c = [...cuts][0];
    expect([keep[c], keep[c + 1]]).toEqual([3999, 4001]);
    const runs = colorRuns(keep.map(() => "#111111"), 0, keep.length, cuts);
    expect(runs.map((r) => [r.a, r.b])).toEqual([[0, c + 1], [c + 1, keep.length]]);
    const tr = { t, lat, lon, yaw: null, course: new Float32Array(n), units: {} } as ObjTrack;
    expect(objectAt(tr, 3999.5)).toBeNull();
    expect(objectAt(tr, 4000)).toBeNull();
    expect(objectAt(tr, 3999)!.lat).toBeCloseTo(lat[3999], 9);
    expect(objectAt(tr, 4001)!.lat).toBeCloseTo(lat[4001], 9);
  });
});
