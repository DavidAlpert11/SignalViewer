import { describe, expect, it } from "vitest";
import { canBePlain, isUnplaced, plainXY, turnedAxes } from "./flatGround";

describe("XY-1: a plain ground in metres", () => {
  it("its own coordinates are metres to the right and up", () => {
    const p = plainXY(100 / 110574.2758, -250 / 111319.4908);
    expect(p.x).toBeCloseTo(-250, 2); expect(p.y).toBeCloseTo(100, 2);
  });
  it("is for what no one placed, on a map with nothing that has a place", () => {
    expect(isUnplaced({ pos: "enu" })).toBe(true);
    expect(isUnplaced({ pos: "lla" })).toBe(false);
    expect(isUnplaced({ pos: "ned", origin: { at: [1, 2, 3], via: "site", rule: "site" } })).toBe(false);
    expect(isUnplaced({ pos: "ned", badUnit: "cm" })).toBe(false);
    expect([canBePlain(undefined), canBePlain({ objects: [] }), canBePlain({ ground: "grid", objects: [{}] as never }), canBePlain({ objects: [{}] as never })]).toEqual([true, true, true, false]);
  });
  it("turned: the ground's up points 30 degrees east of north", () => {
    const at = (pos: "ned" | "enu", v0: number, v1: number) => turnedAxes(pos, 30).map((e) => Number(new Function("v0", "v1", `return ${e}`)(v0, v1)));
    const up = at("enu", 0, 10), right = at("enu", 10, 0), north = at("ned", 10, 0);
    expect(up[0]).toBeCloseTo(5); expect(up[1]).toBeCloseTo(8.660);             // east, north
    expect(right[0]).toBeCloseTo(8.660); expect(right[1]).toBeCloseTo(-5);
    expect(north[0]).toBeCloseTo(8.660); expect(north[1]).toBeCloseTo(5);        // north, east
  });
});
