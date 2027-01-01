import { describe, expect, it } from "vitest";
import { partFor, tileOf, tilesNear, toTile, uncleared, wayOf, type Way } from "./scenery";

const M = 1 / 111_320, N = 2 ** 15;
const track = (lat: number[], lon: number[], h: number[] = lat.map(() => 100)) => ({ tr: { t: lat.map((_, i) => i), lat, lon }, height: (i: number) => h[i] });
const metres = (a: number, o: number, b: number, q: number) => Math.hypot(a - b, ((((o - q + 540) % 360) + 360) % 360 - 180) * Math.cos((a * Math.PI) / 180)) / M;
/** How far a place is from the lines between the places that follow each other. */
const toWay = (w: Way, a: number, o: number) => Math.min(...w.lat.map((b, i) => {
  if (!i || Number.isNaN(w.lat[i - 1]) || Number.isNaN(b)) return Number.isNaN(b) ? Infinity : metres(a, o, b, w.lon[i]);
  const k = Math.cos((a * Math.PI) / 180), e = [(w.lon[i] - w.lon[i - 1]) * k, b - w.lat[i - 1]], q = [(o - w.lon[i - 1]) * k, a - w.lat[i - 1]];
  const f = Math.max(0, Math.min(1, (e[0] * q[0] + e[1] * q[1]) / (e[0] ** 2 + e[1] ** 2 || 1)));
  return Math.hypot(q[0] - f * e[0], q[1] - f * e[1]) / M;
}));

describe("the places of the tracks that the landscape keeps clear of", () => {
  it("leaves no place of a track further than it says from the ones sent, however it turns, and keeps the lowest height", () => {
    const lat: number[] = [], lon: number[] = [], h: number[] = [];
    for (let i = 0; i < 3000; i++) { lat.push(32 + 150 * M * Math.sin(i / 370)); lon.push(34 + 150 * M * Math.cos(i / 230)); h.push(i === 1234 ? 3 : 100); }
    const w = wayOf([track(lat, lon, h)]);
    expect(w.lat.length).toBeLessThan(lat.length);
    for (let i = 0; i < lat.length; i += 7) expect(toWay(w, lat[i], lon[i])).toBeLessThanOrEqual(w.apart + 0.01);
    expect(Math.min(...w.alt)).toBe(3);
  });
  it("keeps a hole as a hole, one between two tracks, and a height that is not known as not known", () => {
    const w = wayOf([track([32, 32.001, NaN, NaN, 32.01], [34, 34, NaN, NaN, 34]), track([33], [35], [NaN])]);
    expect(w.lat).toEqual([32, 32.001, NaN, 32.01, NaN, 33]);
    expect(w.alt.at(-1)).toBeNaN();
    expect(wayOf([]).lat).toEqual([]);
    expect(wayOf([track([NaN], [NaN])], [{ lat: 1, lon: 1 }]).lat).toEqual([]);          // no track: nothing to stand round
  });
  it("puts places between two that are far apart, the short way over the 180th meridian", () => {
    const w = wayOf([track([-16.8, -16.8], [179.995, -179.995])]);
    expect(w.lat.length).toBeGreaterThan(5);
    for (let i = 1; i < w.lat.length; i++) expect(metres(w.lat[i - 1], w.lon[i - 1], w.lat[i], w.lon[i])).toBeLessThan(201);
  });
  it("sends a track of 5000 km with some 40,000 places", () => {
    const lat = Array.from({ length: 50_000 }, (_, i) => i * 100 * M - 20);
    expect(wayOf([track(lat, lat.map(() => 0))]).lat.length).toBeLessThan(41_000);
  });
});

describe("the tiles asked for", () => {
  const way = wayOf([track(Array.from({ length: 1001 }, (_, i) => 35 + i * 100 * M), Array.from({ length: 1001 }, () => 139))]);          // 100 km north
  it("are those near the track and the camera, the nearest first, and none from far above", () => {
    const at = { lat: 35.4, lon: 139.01, up: 800 }, got = tilesNear(way, at, 2000, 4500);
    expect(got.length).toBeGreaterThan(8);
    expect(got.length).toBeLessThan(90);
    for (const t of got) { expect(toTile(t, at.lat, at.lon)).toBeLessThanOrEqual(4500); expect(toTile(t, t.lat, 139)).toBeLessThanOrEqual(2000 + t.half); }
    expect(toTile(got[0], at.lat, at.lon)).toBe(0);
    expect(tilesNear(way, { ...at, up: 5000 }, 2000, 4500)).toEqual([]);
    expect(tilesNear(way, { lat: 35.4, lon: 140, up: 100 }, 2000, 4500)).toEqual([]);     // nowhere near the track
    expect(tilesNear(wayOf([]), at, 2000, 4500)).toEqual([]);
  });
  it("go on over the 180th meridian, each once, and stop at the poles", () => {
    const w = wayOf([track([-16.8, -16.8], [179.995, -179.995])]), got = tilesNear(w, { lat: -16.8, lon: 179.999, up: 100 }, 800, 2500);
    expect(new Set(got.map((t) => `${t.x},${t.y}`)).size).toBe(got.length);
    expect(got.some((t) => t.x === 0) && got.some((t) => t.x === N - 1)).toBe(true);
    const pole = wayOf([track([89, 89.001], [0, 90])]);
    expect(tilesNear(pole, { lat: 89, lon: 0, up: 100 }, 2000, 4500)).toEqual([]);
  });
  it("are told of every part of the track near them, with the lines that come in from outside", () => {
    const t = tileOf(Math.floor(((139 + 180) / 360) * N), tilesNear(way, { lat: 35.4, lon: 139, up: 10 }, 100, 300)[0].y), p = partFor(way, t, 900);
    expect(p.lat.length).toBeLessThan(60);
    for (let i = 0; i < way.lat.length; i++) if (toTile(t, way.lat[i], way.lon[i]) <= 900) expect(p.lat).toContain(Math.round(way.lat[i] * 1e7) / 1e7);
    expect(toTile(t, p.lat[0]!, p.lon[0]!)).toBeGreaterThan(900);
    expect(JSON.stringify(p)).not.toContain("NaN");
  });
});

describe("a live track", () => {
  const a = wayOf([track([35, 35.001], [139, 139])]);
  it("is clear where the answer knew it, or where the vehicle was given room", () => {
    const b = wayOf([track([35, 35.001, 35.0015], [139, 139, 139])]);
    expect(uncleared(a, [], a)).toEqual([]);
    expect(uncleared(a, [], b)).toHaveLength(1);
    expect(uncleared(a, [{ lat: 35.001, lon: 139, alt: 50 }], b)).toEqual([]);
    expect(uncleared(a, [{ lat: 35.001, lon: 139, alt: 120 }], b)).toHaveLength(1);      // lower than the room was made for
    expect(uncleared(a, [{ lat: 35.001, lon: 139, alt: NaN }], b)).toHaveLength(1);
    expect(uncleared(a, [], wayOf([track([35, 35.001], [139, 139], [100, 20])]))).toHaveLength(1);      // the same places, lower
  });
});
