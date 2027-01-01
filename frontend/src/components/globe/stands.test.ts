import { describe, expect, it } from "vitest";
import { placesOf } from "./stands";

const M = 1 / 111_320;
describe("the places of the tracks that say what stands near them", () => {
  it("leaves no place of a track further than 25 m from one that is sent, however it turns", () => {
    const lat: number[] = [], lon: number[] = [];
    for (let i = 0; i < 4000; i++) { lat.push(32 + 150 * M * Math.sin(i / 37)); lon.push(34 + 150 * M * Math.cos(i / 23)); }
    const p = placesOf({ a: { lat, lon } });
    for (let i = 0; i < lat.length; i++) expect(Math.min(...p.lat.map((a, j) => Math.hypot(a! - lat[i], (p.lon[j]! - lon[i]) * Math.cos(0.5585)) / M))).toBeLessThan(26.5);
  });
  it("keeps a hole as a hole, and one between two tracks", () => {
    const p = placesOf({ a: { lat: [32, 32.01, NaN, NaN, 32.02], lon: [34, 34, NaN, NaN, 34] }, b: { lat: [33], lon: [35] } });
    expect(p.lat).toEqual([32, 32.01, null, 32.02, null, 33]);
    expect(placesOf({}).lat).toEqual([]);
    expect(placesOf({ a: { lat: [NaN], lon: [NaN] } }).lat).toEqual([]);
  });
  it("sends a long track with no more than some 8000 places", () => {
    const lat = Float64Array.from({ length: 50_000 }, (_, i) => i * 50 * M);                         // 2500 km
    expect(placesOf({ a: { lat, lon: new Float64Array(50_000) } }).lat.length).toBeLessThan(8100);
  });
});
