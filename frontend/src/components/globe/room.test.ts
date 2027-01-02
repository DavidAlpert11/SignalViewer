import { describe, expect, it } from "vitest";
import { placeLabels } from "../../declutter";
import { chipPlaces, fitPlaces, roomFit, trackSteps, type Seen3 } from "./room";

const W = 1000, H = 600, view = { w: W, h: H, f: 866, range: 1000 };
/** where the camera after the fit draws each place */
const drawn = (pts: Seen3[], got: { range: number; a: number; b: number }) => pts.map(([x, y, z]) => ({ x: W / 2 + (view.f * (x - got.a)) / (got.range + z), y: H / 2 - (view.f * (y - got.b)) / (got.range + z) }));
const line: Seen3[] = Array.from({ length: 41 }, (_, i) => [-500 + 25 * i, -250 + 12.5 * i, 0]);

describe("M5: the fit into what the panels leave free", () => {
  it("leaves the picture alone where nothing is over the track", () => {
    expect(roomFit(line, view, [{ x: 0, y: 0, w: 200, h: 40 }])).toBeNull();
  });
  it("moves and draws back so that no place is under a panel or at the edge, and no nearer than before", () => {
    const panels = [{ x: 680, y: 60, w: 310, h: 260 }, { x: 0, y: 0, w: 500, h: 60 }, { x: 200, y: 570, w: 600, h: 30 }];
    const got = roomFit(line, view, panels)!;
    expect(got.range).toBeGreaterThanOrEqual(view.range);
    expect(got.range).toBeLessThan(2 * view.range);
    for (const p of drawn(line, got)) {
      expect(p.x >= 0 && p.x <= W && p.y >= 0 && p.y <= H).toBe(true);
      expect(panels.filter((q) => p.x > q.x && p.x < q.x + q.w && p.y > q.y && p.y < q.y + q.h)).toEqual([]);
    }
  });
  it("never makes the track much smaller: where it cannot be clear it keeps its size and covers less", () => {
    const panels = [{ x: 0, y: 0, w: W, h: 250 }, { x: 0, y: 330, w: W, h: 270 }];
    const got = roomFit(line, view, panels)!;
    const size = (pts: { x: number }[]) => Math.max(...pts.map((p) => p.x)) - Math.min(...pts.map((p) => p.x));
    expect(size(drawn(line, got))).toBeGreaterThanOrEqual(0.8 * size(drawn(line, { range: view.range, a: 0, b: 0 })) - 1);
  });
  it("keeps an end free rather than the middle", () => {
    const flat: Seen3[] = Array.from({ length: 41 }, (_, i) => [-500 + 25 * i, 0, 0, i < 3 ? 10 : 1]);
    const got = roomFit(flat, view, [{ x: 0, y: 0, w: 200, h: H }, { x: 800, y: 0, w: 200, h: H }])!;
    expect(drawn(flat, got)[0].x).toBeGreaterThan(200);
  });
  it("never covers more places than the picture it started from, for an end's sake", () => {
    const flat: Seen3[] = Array.from({ length: 41 }, (_, i) => [-450 + 22.5 * i, 0, 0, i < 2 ? 60 : 1]);
    const panels = [{ x: 0, y: 0, w: 120, h: H }, { x: 700, y: 0, w: 300, h: H }];
    const inside = (pts: { x: number }[]) => pts.filter((p) => p.x < 120 || p.x > 700).length;
    const got = roomFit(flat, view, panels);
    expect(inside(drawn(flat, got ?? { range: view.range, a: 0, b: 0 }))).toBeLessThanOrEqual(inside(drawn(flat, { range: view.range, a: 0, b: 0 })));
  });
  it("moves the chip to the corner that covers least, the picture as it was", () => {
    const chips = chipPlaces(W, H, { w: 200, h: 100 }, [], false);
    const low: Seen3[] = Array.from({ length: 21 }, (_, i) => [200 + 15 * i, -270, 0]);      // along the bottom right
    expect(chips[0]).toEqual({ x: 792, y: 471, w: 200, h: 100 });
    expect(roomFit(low, view, [], chips)).toEqual({ range: view.range, a: 0, b: 0, chip: 1 });
    expect(roomFit(line.slice(15, 25), view, [], chips)).toBeNull();
  });
});

describe("M5: the fit holds the page for no longer with more objects", () => {
  // twenty vehicles of 400 places each, on a low map whose bar and words leave them no room
  const many: Seen3[] = Array.from({ length: 8000 }, (_, i) => [-900 + (i % 400) * 4.5 + (i % 7), -200 + Math.floor(i / 400) * 20, (i % 13) * 3, i % 400 < 5 || i % 400 > 394 ? 60 : 1]);
  const low = { w: 900, h: 180, f: 780, range: 1200 }, panels = [{ x: 8, y: 8, w: 330, h: 34 }, { x: 200, y: 150, w: 400, h: 24 }];
  it("looks at 400 places at most, the outermost and the ends among them", () => {
    const some = fitPlaces(many);
    expect(some.length).toBeLessThanOrEqual(400);
    for (const i of [0, 1]) expect([Math.min(...some.map((p) => p[i]!)), Math.max(...some.map((p) => p[i]!))]).toEqual([Math.min(...many.map((p) => p[i]!)), Math.max(...many.map((p) => p[i]!))]);
    expect(some.filter((p) => p[3] === 60).length).toBeGreaterThan(100);
    const work = { places: 0 };
    roomFit(many, low, panels, [], work);
    expect(work.places).toBeGreaterThan(0);
    expect(work.places).toBeLessThanOrEqual(400 * (1 + 7 * 357 + 81));
  });
});

describe("M5: asking where the tracks are drawn costs no more with more of them", () => {
  it("looks at about 400 points over all of them", () => {
    for (const n of [1, 5, 20]) {
      const lengths = Array.from({ length: n }, () => 4000), looked = trackSteps(lengths).reduce((sum, step, i) => sum + Math.ceil(lengths[i] / step), 0);
      expect(looked).toBeLessThanOrEqual(400);
    }
    expect(trackSteps([30, 30])).toEqual([1, 1]);
  });
});

describe("M5: labels keep off each other and off the window's edge", () => {
  const at = (x: number, y: number, prio: number, was?: number) => ({ x, y, w: 80, h: 20, prio, was, places: [[10, -10], [-90, -10], [-40, -34]] as [number, number][] });
  const frame = { w: 400, h: 300 };
  it("at the edge takes the side that is inside", () => {
    expect(placeLabels([at(390, 100, 0)], [], 2, frame)).toEqual([1]);
  });
  it("the less important one goes when there is no room, and comes back when there is", () => {
    const wall = [{ x: 0, y: 0, w: 400, h: 85 }, { x: 0, y: 115, w: 400, h: 200 }, { x: 0, y: 0, w: 105, h: 300 }];
    const got = placeLabels([at(150, 100, 3), at(150, 100, 0)], wall, 2, frame);
    expect(got[1]).toBe(0);
    expect(got[0]).toBe(-1);
    expect(placeLabels([at(150, 200, 3, -1), at(150, 100, 0)], [], 2, frame)[0]).toBe(0);
  });
  it("keeps the place it has while it is free, and does not come back for a pixel", () => {
    expect(placeLabels([at(200, 100, 0, 2)], [], 2, frame)).toEqual([2]);
    const near = [{ x: 0, y: 115, w: 400, h: 20 }];      // 5 px under the first place
    const only = { ...at(200, 100, 0, -1), places: [[10, -10]] as [number, number][] };
    expect(placeLabels([only], near, 2, frame)).toEqual([-1]);
    expect(placeLabels([{ ...only, was: 0 }], near, 2, frame)).toEqual([0]);
  });
  it("takes a place off the track, on it only where there is no other", () => {
    const l = { ...at(200, 100, 0, 0), over: [true, false, true] };
    expect(placeLabels([l], [], 2, frame)).toEqual([1]);
    expect(placeLabels([l], [{ x: 100, y: 80, w: 50, h: 40 }], 2, frame)).toEqual([0]);
  });
});
