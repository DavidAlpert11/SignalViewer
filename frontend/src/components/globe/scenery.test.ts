import { describe, expect, it } from "vitest";
import { trackPoints } from "../../thin";
import { TRACK_POINTS } from "../globe3dParts";
import { answered, follow, partFor, tell, tileOf, tilesNear, toTile, uncleared, wayOf, type Lead, type Told, type Way } from "./sceneryWay";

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
  it("keeps a height that is not known the lowest, whatever is known after it at the same place", () => {
    expect(wayOf([track([32, 32, 32], [34, 34, 34], [NaN, 100, 50])]).alt).toEqual([NaN]);
    expect(wayOf([track([32, 32, 32], [34, 34, 34], [100, NaN, 50])]).alt).toEqual([NaN]);
  });
  it("is told by the same places when it grows by a little, also a long one", () => {
    const lat = Array.from({ length: 50_000 }, (_, i) => i * 10 * M - 2), lon = lat.map(() => 0);          // 500 km, and 1 km more
    const a = wayOf([track(lat.slice(0, 49_900), lon)]), b = wayOf([track(lat, lon)]);
    expect(b.apart).toBe(a.apart);
    expect(uncleared(a, [], b).length).toBeLessThan(110);
    expect(b.lat.slice(0, a.lat.length - 1)).toEqual(a.lat.slice(0, -1));
  });
  it("has the line that is drawn of a very long track too: it goes straight where the track went round", () => {
    const lat = [32], lon = [34];                       // 4 hours to and fro round blocks
    for (let i = 1; i < 14_400; i++) { const d = Math.floor(i / 13) % 8; lat.push(lat[i - 1] + [0, 15, 0, -15, 0, 15, 0, 15][d] * M); lon.push(lon[i - 1] + [15, 0, -15, 0, 15, 0, 15, 0][d] * M); }
    const one = track(lat, lon), w = wayOf([one]), { keep } = trackPoints([lat, lon, lat.map(() => 100)], lat.length, TRACK_POINTS), only = wayOf([track(lat.slice(0, 3000), lon.slice(0, 3000))]);
    expect(keep.length).toBeLessThan(lat.length / 2);
    // (each asked only of the lines beside it, by their row of 20 m: a line left out can only make the answer larger, never hide a fault)
    const rows = new Map<number, Way>(), row = (a: number) => Math.floor((a - 32) / (20 * M));
    for (let i = 1; i < w.lat.length; i++) for (let r = row(Math.min(w.lat[i - 1], w.lat[i])) - 1; r <= row(Math.max(w.lat[i - 1], w.lat[i])) + 1; r++) {
      const at = rows.get(r) ?? { lat: [], lon: [], alt: [], apart: 0 };
      at.lat.push(NaN, w.lat[i - 1], w.lat[i]); at.lon.push(NaN, w.lon[i - 1], w.lon[i]);
      rows.set(r, at);
    }
    let worst = 0;
    for (let j = 1; j < keep.length; j += 3) for (const f of [0.25, 0.5, 0.75]) worst = Math.max(worst, toWay(rows.get(row(lat[keep[j - 1]] + f * (lat[keep[j]] - lat[keep[j - 1]])))!, lat[keep[j - 1]] + f * (lat[keep[j]] - lat[keep[j - 1]]), lon[keep[j - 1]] + f * (lon[keep[j]] - lon[keep[j - 1]])));
    expect(worst).toBeLessThanOrEqual(w.apart + 0.01);
    expect(only.apart).toBe(2);                         // (a track that is drawn whole: nothing more than before)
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
  it("is not clear along a new line between two places it knew", () => {
    const was = wayOf([track([35, 35.001, 35.001, 35], [139, 139, 139.001, 139.001])]), now = wayOf([track([35, 35.001, 35], [139, 139, 139.001])]);
    expect(uncleared(was, [], now).length).toBeGreaterThan(0);
  });
});

describe("what is asked for again", () => {
  const A = [35.68, 139.75], k = Math.cos((A[0] * Math.PI) / 180), REACH = 2000;
  const round = (n: number, r = 400) => Array.from({ length: n }, (_, i) => [A[0] + r * M * Math.sin(i / 60), A[1] + (r * M * (Math.cos(i / 60) - 1)) / k, 60]);
  const made = (p: number[][], marks: { lat: number; lon: number }[] = []) => wayOf([track(p.map((q) => q[0]), p.map((q) => q[1]), p.map((q) => q[2]))], marks);
  const map = (way: Way, lead: Lead[] = []) => tilesNear(way, { lat: A[0], lon: A[1], up: 300 }, REACH, 4500).map((t) => tell(way, t, lead, REACH).told);

  it("a place put on the map, moved or taken away: the tiles round it, and no others", () => {
    const way = made(round(300)), put = { lat: A[0] + 900 * M, lon: A[1] }, more = made(round(300), [put]), moved = made(round(300), [{ ...put, lon: A[1] + (600 * M) / k }]);
    for (const [was, now, at] of [[way, more, [put]], [more, moved, [put, { ...put, lon: A[1] + (600 * M) / k }]]] as [Way, Way, { lat: number; lon: number }[]][]) {
      const all = map(was);
      for (const t of all) answered(t, []);
      follow(all, was, now, [], REACH);
      for (const t of all) if (at.some((p) => toTile(t.tile, p.lat, p.lon) <= 30)) expect(t.stale).toBe(true);
      expect(all.filter((t) => t.open).length).toBeLessThan(7);
      expect(all.filter((t) => t.open && !at.some((p) => toTile(t.tile, p.lat, p.lon) < 250))).toEqual([]);
    }
    const all = map(more);
    follow(all, more, way, [], REACH);                  // gone: what was there comes back
    expect(all.filter((t) => toTile(t.tile, put.lat, put.lon) <= 30 && !t.stale)).toEqual([]);
    expect(all.some((t) => t.open)).toBe(false);
    const still = map(way);
    follow(still, way, made(round(300)), [], REACH);    // the same track read again: nothing
    expect(still.some((t) => t.stale || t.open)).toBe(false);
  });

  it("a place beside the far end of a bridge, out of the tile that draws it: hidden at once, in whatever order the answer and the place come", () => {
    const way = made(round(300)), tile = tileOf(Math.floor(((A[1] + 180) / 360) * N), tilesNear(way, { lat: A[0], lon: A[1], up: 10 }, REACH, 300)[0].y);
    // a bridge from this tile 300 m out to the north of it, 20 m wide
    const edge = tile.lat + tile.half * M, span: [number, number, number, number] = [edge + 100 * M, tile.lon, 200, 10], beside = { lat: edge + 290 * M, lon: tile.lon + (40 * M) / k };
    const off = { lat: edge + 290 * M, lon: tile.lon + (450 * M) / k };                // (as far from the tile, and not beside the bridge)
    for (const order of ["answer first", "place first"]) for (const [at, hidden] of [[beside, true], [off, false]] as const) for (const spans of [[span], []]) {
      const now = made(round(300), [at]), { told } = tell(way, tile, [], REACH);
      if (order === "answer first") { answered(told, spans); follow([told], way, now, [], REACH); } else { follow([told], way, now, [], REACH); answered(told, spans); }
      expect([order, hidden, spans.length, told.open]).toEqual([order, hidden, spans.length, hidden && spans.length > 0]);
      if (told.open) expect(told.stale).toBe(true);     // (hidden only until the next answer)
      const again = tell(now, tile, [], REACH).told;    // ... which knows of it: one more asking, and it rests
      answered(again, [[span[0] - 1000 * M, span[1], 20, 20]]);
      follow([again], now, made(round(300), [at]), [], REACH);
      expect([again.open, again.stale]).toEqual([false, false]);
    }
  });

  it("the room given to a live vehicle is told so that what stands keeps 30 m from any place in it, and from a line between two", () => {
    // THE KNOWN ANSWER, before the code. Places inside LEAD_M count as clear (`given`), and so the line between any two of them, which is inside too: all that
    // is within 30 m of any of it is within 30 m of a place that is told, or of a line that is (the server fills a line every 8 m and allows for the
    // steps: scenery.around, `off`). The same with 150 m, where a thing is at most half as high as the room's height
    const l = { lat: A[0] + 100 * M, lon: A[1], alt: 40 }, t = tileOf(Math.floor(((A[1] + 180) / 360) * N), tilesNear(made(round(2)), { lat: A[0], lon: A[1], up: 10 }, REACH, 300)[0].y), { part } = tell(wayOf([]), t, [l], REACH);
    const pts = part.lat.map((a, i) => (a === null ? null : [((part.lon[i]! - l.lon) * k) / M, (a - l.lat) / M]));
    const away = (x: number, y: number) => Math.min(...pts.map((q, i) => {
      if (!q) return Infinity;
      const p = (i && pts[i - 1]) || q, e = [q[0] - p[0], q[1] - p[1]], f = Math.max(0, Math.min(1, ((x - p[0]) * e[0] + (y - p[1]) * e[1]) / (e[0] ** 2 + e[1] ** 2 || 1)));
      return Math.hypot(x - p[0] - f * e[0], y - p[1] - f * e[1]);
    }));
    for (const near of [30, 150]) {
      let worst = 0;
      for (let b = 0; b < 360; b += 0.5) for (let r = 0; r <= 100 + near; r += 2) worst = Math.max(worst, away(r * Math.cos((b * Math.PI) / 180), r * Math.sin((b * Math.PI) / 180)));
      expect(worst, `a thing ${near} m from a place in the room`).toBeLessThanOrEqual(near + 1e-3);
    }
    expect(part.alt.filter((h) => h !== null).every((h) => h === 40)).toBe(true);
  });

  const east = (t: { lat: number; lon: number; half: number }, d: number) => ({ lat: t.lat, lon: t.lon + ((t.half + d) * M) / Math.cos((t.lat * Math.PI) / 180) });      // so many m out of a tile
  const LIGHT = 700, OUT = 690;                         // (the light mode's reach, where these matter; a bridge that goes as far out of its tile as one may)
  const one = tileOf(Math.floor(((A[1] + 180) / 360) * N), tilesNear(made(round(2)), { lat: A[0], lon: A[1], up: 10 }, REACH, 300)[0].y);

  it("a tile is told of the track beside the far end of its bridge: that end stands or not by it", () => {
    const p = east(one, OUT + LIGHT), { part } = tell(wayOf([track([p.lat], [p.lon])]), one, [], LIGHT);
    expect(part.lat.filter((v) => v !== null)).toHaveLength(1);
  });
  it("... and of the room of a vehicle there, which is counted as clear", () => {
    const p = east(one, OUT + 200 + 90), from = east(one, 1500), put = (q: { lat: number; lon: number }[]) => wayOf([track(q.map((v) => v.lat), q.map((v) => v.lon))]);
    const { told, part } = tell(put([from]), one, [{ ...p, alt: 40 }], 2000);
    answered(told, [[one.lat, east(one, OUT / 2).lon, 10, OUT / 2]]);
    follow([told], put([from]), wayOf([track([from.lat], [from.lon]), track([p.lat], [p.lon])]), [], 2000);
    expect(told.open).toBe(false);                      // (the vehicle is where it was given room)
    expect(part.lat.some((a, i) => a !== null && metres(a, part.lon[i]!, p.lat, p.lon) < 1)).toBe(true);
  });
  it("... and is asked again when a place beside that end is gone", () => {
    const was = made(round(2), [east(one, OUT + 190)]), now = made(round(2));
    const { told } = tell(was, one, [], LIGHT);
    answered(told, []);
    follow([told], was, now, [], LIGHT);
    expect([told.stale, told.open]).toEqual([true, false]);
  });

  it("a bridge that is away is asked for once more when the live vehicle is well past, and no tile without one is", () => {
    const way = made(round(2)), here: Lead = { lat: one.lat, lon: one.lon, alt: 5, h: 10 }, past = east(one, 1010), near = east(one, 900);
    for (const [end, away, again] of [[past, true, true], [past, false, false], [near, true, false]] as const) {
      const { told } = tell(way, one, [here], REACH);
      answered(told, []);
      told.away = away;
      follow([told], way, made(round(2), []), [{ ...end, alt: 5, h: 10 }], REACH);
      expect([away, told.stale, told.open]).toEqual([away, again, false]);
      if (!again) continue;
      const next = tell(way, one, [{ ...end, alt: 5, h: 10 }], REACH).told;            // still away (the track itself is too near): it rests
      answered(next, []);
      next.away = true;
      follow([next], way, made(round(2)), [{ ...east(one, 1100), alt: 5, h: 10 }], REACH);
      expect(next.stale).toBe(false);
    }
  });

  it("a live flight: few tiles at a time, and never one that shows what its answer did not keep clear", () => {
    // straight on over the town at 20 m a step, down from 120 m to 20 and up again; each answer comes two steps after it was asked for
    const path = round(200), step = (i: number) => [A[0], A[1] + (20 * i * M) / k, 70 + 50 * Math.cos(i / 20)];
    let way = made(path), asks = 0, most = 0, seen = 0;
    const end = (p: number[]): Lead => ({ lat: p[0], lon: p[1], alt: p[2] / 2, h: p[2] });
    const shown = new Map(map(way).map((t) => [`${t.tile.x},${t.tile.y}`, { told: t, way, lead: [] as Lead[] }])), held: { at: number; key: string; one: { told: Told; way: Way; lead: Lead[] } }[] = [];
    const size = shown.size;
    for (const s of shown.values()) answered(s.told, []);
    for (let i = 1; i <= 120; i++) {
      for (const h of held.filter((q) => q.at <= i)) { answered(h.one.told, []); shown.set(h.key, h.one); }
      held.splice(0, held.length, ...held.filter((q) => q.at > i));
      path.push(step(i));
      const now = made(path), lead = [end(step(i))];
      follow([...[...shown.values()].map((s) => s.told), ...held.map((h) => h.one.told)], way, now, lead, REACH);
      way = now;
      let n = 0;
      for (const [key, s] of shown) if (s.told.stale && !held.some((h) => h.key === key)) { n++; held.push({ at: i + 2, key, one: { told: tell(way, s.told.tile, lead, REACH).told, way, lead } }); }
      asks += n; most = Math.max(most, n);
      for (const s of shown.values()) if (!s.told.open) {
        seen++;
        for (let j = Math.max(0, way.lat.length - 130); j < way.lat.length; j++) if (toTile(s.told.tile, way.lat[j], way.lon[j]) < 160)
          expect(s.way.lat.some((a, q) => a === way.lat[j] && s.way.lon[q] === way.lon[j] && s.way.alt[q] <= way.alt[j] + 0.5)
            || s.lead.some((l) => metres(way.lat[j], way.lon[j], l.lat, l.lon) <= 100 && way.alt[j] >= l.alt)).toBe(true);
      }
    }
    expect(size).toBeGreaterThan(20);
    expect(asks / 120).toBeLessThan(3);                 // (all of them at every step, before)
    expect(most).toBeLessThan(12);
    expect(seen / 120).toBeGreaterThan(0.95 * size);    // (and next to nothing is hidden on the way)
  });

  it("a long flight that goes on is compared once, not for each tile: 68 tiles look through 30,000 places once", () => {
    // counted, not timed (a busy machine took 23 ms of the 20 allowed): each look at a place of the long way is counted. 
    // One tile: the two comparisons, and the runs found once - 4 looks a place at most. The same tiles twice over: not ONE look more (what is found out of
    // the ways is found once, whoever asks); compared for each tile it was 156 a place. (A first limit here, a fifth of a look for 67 tiles more, was a
    // guess and wrong: a place that is gone is looked for when the first tile near it asks, 0.36 in all.)
    const at = (i: number) => [A[0] + (900 + i / 100) * M * Math.sin(i / 300), A[1] + ((900 + i / 100) * M * Math.cos(i / 300)) / k, 100];
    const path = Array.from({ length: 30_000 }, (_, i) => at(i)), first = made(path), last = made([...path, at(30_000), at(30_001)]);
    const tiles = [...map(first), ...map(first), ...map(first)].slice(0, 68), places = first.lat.length;
    expect(places).toBeGreaterThan(29_000);
    expect(tiles.length).toBe(68);
    const looks = (of: Told[]) => {
      let count = 0;
      const counted = (w: Way): Way => ({ ...w, lat: new Proxy(w.lat, { get: (a, i) => { if (i !== "length") count++; return Reflect.get(a, i); } }) });
      follow(of.map((t) => ({ ...t })), counted(first), counted(last), [], REACH);
      return count / 2 / places;                        // (of each of the two)
    };
    const one = looks(tiles.slice(0, 1)), all = looks(tiles), twice = looks([...tiles, ...tiles]);
    console.info(`follow: ${one.toFixed(2)} looks a place for one tile, ${all.toFixed(2)} for 68, ${twice.toFixed(2)} for them twice`);
    expect(one).toBeGreaterThan(1);                     // (it does count)
    expect(one).toBeLessThan(4);
    expect(all - one).toBeLessThan(1);                  // (less than one comparison)
    expect(twice).toBe(all);
  });
});
