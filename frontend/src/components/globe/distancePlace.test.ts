import { describe, expect, it } from "vitest";
import { distanceBox, distancePlace, type ScreenBox } from "./distancePlace";

const clear = (b: ScreenBox, q: { x: number; y: number }) => b.x > q.x + 10 || b.x + b.w < q.x - 10 || b.y > q.y + 10 || b.y + b.h < q.y - 10;

describe("OPEN-1: the distance on a line keeps off what the line joins", () => {
  it("a long line: on its middle", () => {
    expect(distancePlace({ x: 300, y: 200 }, 214, [{ x: 100, y: 200 }, { x: 500, y: 200 }], [])).toEqual({ dx: 0, dy: 0 });
  });
  it("a line shorter than its words (the crash picture: 68 px, 214 of text): under the line, never on the cross - at any length and slope", () => {
    for (let len = 42; len < 420; len += 7) for (let a = 0; a < 360; a += 15) {
      const h = len / 2, r = (a * Math.PI) / 180, ends = [1, -1].map((s) => ({ x: 400 + s * h * Math.cos(r), y: 300 + s * h * Math.sin(r) }));
      const p = distancePlace({ x: 400, y: 300 }, 214, ends, []);
      expect(p, `${len} px at ${a}°`).not.toBeNull();
      for (const e of ends) expect(clear(distanceBox({ x: 400, y: 300 }, 214, p!.dx, p!.dy), e), `${len} px at ${a}°`).toBe(true);
    }
  });
  it("a name under the line sends it over it; two objects at one point: not drawn", () => {
    const ends = [{ x: 370, y: 300 }, { x: 430, y: 300 }];
    expect(distancePlace({ x: 400, y: 300 }, 214, ends, [])).toEqual({ dx: 0, dy: 29 });
    expect(distancePlace({ x: 400, y: 300 }, 214, ends, [{ x: 380, y: 318, w: 60, h: 15 }])!.dy).toBeLessThan(0);
    expect(distancePlace({ x: 400, y: 300 }, 214, [{ x: 395, y: 300 }, { x: 405, y: 300 }], [])).toBeNull();
  });
});
