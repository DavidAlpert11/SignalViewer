import { describe, expect, it } from "vitest";
import { placeLabels } from "../../declutter";
import { freeRects, roomFit, type Seen3 } from "./room";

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
  it("gives nothing where the panels cover all", () => {
    expect(roomFit(line, view, [{ x: 0, y: 0, w: W, h: H }])).toBeNull();
  });
  it("finds the free parts around a box", () => {
    const got = freeRects(100, 100, [{ x: 40, y: 40, w: 20, h: 20 }]);
    expect(got).toHaveLength(4);
    expect(got).toContainEqual({ x: 0, y: 0, w: 40, h: 100 });
    expect(got).toContainEqual({ x: 0, y: 60, w: 100, h: 40 });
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
});
