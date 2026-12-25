// W9 / OR-D1: the 3D view's labels placed by priority - a mode before the events, clear of the objects' markers
import { describe, expect, it, test } from "vitest";
import { joinNames, placeLabels } from "./declutter";

const one: [number, number][] = [[0, 0]];
describe("placeLabels: one place each (W9)", () => {
  test("the higher priority wins an overlap, whatever the order", () => {
    const ev = { x: 10, y: 10, w: 60, h: 14, prio: 2, places: one };
    const mode = { x: 30, y: 12, w: 50, h: 14, prio: 1, places: one };
    const far = { x: 300, y: 300, w: 40, h: 14, prio: 2, places: one };
    expect(placeLabels([ev, mode, far])).toEqual([-1, 0, 0]);
  });
  test("off-screen (not finite) is never shown", () => {
    expect(placeLabels([{ x: NaN, y: 0, w: 1, h: 1, prio: 0, places: one }])).toEqual([-1]);
  });
});

describe("placeLabels (OR-D1)", () => {
  const P: [number, number][] = [[8, 2], [8, -18], [-75, 2], [-75, -18]];
  test("a label on an object's marker moves to its next place; one with no place left is hidden", () => {
    const marker = { x: 0, y: 0, w: 40, h: 40 };                    // the vehicle drawn at 0..40
    const a = { x: 20, y: 20, w: 50, h: 14, prio: 1, places: P };   // right-below of its point: on the marker
    expect(placeLabels([a], [marker])).toEqual([2]);                // left-below is free
    const b = { ...a, prio: 2 };
    expect(placeLabels([a, b], [marker])).toEqual([2, 3]);          // the second takes left-above
    const c = { ...a, prio: 3 };
    expect(placeLabels([a, b, c], [marker])).toEqual([2, 3, -1]);  // nothing left: hidden
  });
});

describe("names of objects at one place", () => {
  const at = (x: number, y: number, name: string) => ({ x, y, name });
  it("are one label on the first of them, in order, each name once", () => {
    expect(joinNames([at(100, 100, "sixdof"), at(104, 98, "ekf"), at(300, 100, "target"), at(110, 110, "wp"), at(101, 100, "ekf")])).toEqual(["sixdof · ekf · wp", null, "target", null, null]);
  });
  it("a crowd says how many more; objects apart keep their own", () => {
    expect(joinNames(["a", "b", "c", "d", "e", "f"].map((n) => at(5, 5, n)))[0]).toBe("a · b · c · d +2");
    expect(joinNames([at(0, 0, "a"), at(60, 0, "b")])).toEqual(["a", "b"]);
    expect(joinNames([at(0, 0, "GPS · one"), at(1, 0, "GPS · two")])[0]).toBe("GPS · one, GPS · two");
  });
});
