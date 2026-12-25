import { describe, expect, it } from "vitest";
import { depthOf, reliefLines, sideOf, sideRange } from "./relief";
import type { Track3 } from "./components/globe3dParts";
import type { MapObject } from "./store/model";

const o = { id: "o", kind: "uav", name: "o", color: "#000", lat: "r/a", lon: "r/b" } as MapObject;
const track = (n: number, over: Partial<Track3> = {}) => ({ t: Float64Array.from({ length: n }, (_, i) => i), lat: Float64Array.from({ length: n }, (_, i) => 32 + i * 1e-3),
  lon: new Float64Array(n).fill(35), course: new Float32Array(n), yaw: new Float32Array(n), pitch: new Float32Array(n), roll: new Float32Array(n),
  alt: new Float32Array(n).fill(150), ground: new Float32Array(n).fill(20), units: {}, ...over }) as unknown as Track3;
const of = (tr: Track3, kind: string) => reliefLines(o, tr).filter((l) => l.kind === kind);
const nose = (tr: Track3) => { const c = of(tr, "craft")[0].points; return { nose: c[0], right: c[1], left: c[3] }; };

describe("WA-7: the reference's track in space", () => {
  it("verticals from the track to the ground, the ground's line under the whole way", () => {
    const d = of(track(100), "drop");
    expect(d.length).toBeGreaterThan(40);
    for (const l of d) expect([l.points[0][2], l.points[1][2]]).toEqual([150, 21]);
    const g = of(track(100), "ground")[0].points;
    expect(g[0][1]).toBeCloseTo(32, 2); expect(g.at(-1)![1]).toBeCloseTo(32.099, 2);
  });
  it("the craft points where it heads: north, east; the nose up, the right wing down in a right roll", () => {
    const n = nose(track(100));
    expect(n.nose[1]).toBeGreaterThan(n.right[1]); expect(n.right[0]).toBeGreaterThan(n.left[0]);
    const e = nose(track(100, { yaw: new Float32Array(100).fill(90) }));
    expect(e.nose[0]).toBeGreaterThan(e.right[0]); expect(e.right[1]).toBeLessThan(e.left[1]);
    const up = nose(track(100, { pitch: new Float32Array(100).fill(10) }));
    expect(up.nose[2]).toBeGreaterThan(150);
    const r = nose(track(100, { roll: new Float32Array(100).fill(30) }));
    expect(r.right[2]).toBeLessThan(150); expect(r.left[2]).toBeGreaterThan(150);
  });
  it("no outline from the course: only where a heading was recorded", () => {
    expect(of(track(100, { yaw: null }), "craft")).toEqual([]);
    expect(of(track(100, { yaw: new Float32Array(100).fill(NaN) }), "craft")).toEqual([]);
    expect(of(track(100, { yaw: null }), "drop").length).toBeGreaterThan(40);
  });
  it("seen from its side: a track to the north-east from the south-east, looking north-west", () => {
    const k = Float64Array.from({ length: 50 }, (_, i) => i * 1e-3), bearing = (lat: Float64Array, lon: Float64Array) => ((sideOf({ lat, lon })! * 180) / Math.PI + 360) % 360;
    expect(bearing(k, k)).toBeCloseTo(315, 1);
    expect(bearing(new Float64Array(50), k)).toBeCloseTo(0, 1);                  // a track to the east: from the south, north up
    expect(sideOf({ lat: new Float64Array(5), lon: new Float64Array(5) })).toBeNull();
  });
  it("angles in radians are read as such; samples with no place are left out; nothing to draw: nothing", () => {
    const deg = nose(track(100, { roll: new Float32Array(100).fill(30) })), rad = nose(track(100, { roll: new Float32Array(100).fill(Math.PI / 6), units: { roll: "rad" } } as Partial<Track3>));
    expect(rad.right[2]).toBeCloseTo(deg.right[2], 2);
    const lat = Float64Array.from({ length: 100 }, (_, i) => (i % 3 ? NaN : 32 + i * 1e-3));
    expect(reliefLines(o, track(100, { lat } as Partial<Track3>)).every((l) => l.points.every((p) => p.every(Number.isFinite)))).toBe(true);
    expect(reliefLines(o, track(5, { lat: new Float64Array(5).fill(32) } as Partial<Track3>))).toEqual([]);
  });
  it("the camera is nearer to a line than to a loop, whose near side must be in the picture", () => {
    const a = Float64Array.from({ length: 100 }, (_, i) => (i / 100) * 2 * Math.PI), loop = { lat: a.map((v) => 32 + 1e-3 * Math.sin(v)), lon: a.map((v) => 35 + (1e-3 * Math.cos(v)) / Math.cos((32 * Math.PI) / 180)) };
    const line = { lat: new Float64Array(100).fill(32), lon: a.map((v) => 35 + v * 1e-3) };
    expect(depthOf(line, 0)).toBeCloseTo(0, 6);
    expect(depthOf(loop, 0.7)).toBeGreaterThan(0.98);
    const near = sideRange(1000, 1080, 510, 0), far = sideRange(1000, 1080, 510, 1);
    expect(far).toBeGreaterThan(near * 1.2);
    // seen from 24 degrees above: the near edge under the middle by less than half the view's height
    const half = (510 / 1080) * Math.tan(Math.PI / 6);
    expect((1000 * 0.41) / (far - 1000 * 0.91)).toBeLessThan(half);
  });
});
