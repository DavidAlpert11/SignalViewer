import { describe, expect, it } from "vitest";
import { drawnPx, gapOf, isLarger, poleOf, reachOf, ringSize, sceneOf, standsStill } from "./sceneSize";
import DOC from "../../tests/data/scene_size_cases.json";

describe("INS-L: sizes that follow the scene (the same cases as backend/tests/test_scenesize.py)", () => {
  for (const c of DOC.cases) it(c.name, () => {
    const { size } = sceneOf(c.tracks, c.places as never);
    expect(size).toBeCloseTo(c.expect.size, 1);
    expect(poleOf(size)).toBeCloseTo(c.expect.pole, 2);
    expect(reachOf(c.own, size, (c as { stated?: number }).stated)).toBeCloseTo(c.expect.reach, 2);
  });
  it("a place far from the tracks keeps its own pole", () => {
    const s = sceneOf([{ lat: [32.6, 32.6001], lon: [35.3, 35.3003] }], []);
    expect([s.near({ lat: 32.6001, lon: 35.301 }), s.near({ lat: 32.61, lon: 35.3 })]).toEqual([true, false]);
  });
});

describe("what stands still, and the ring around what is chosen", () => {
  it("a track on one point is a structure; a parked vehicle's receiver that wanders metres is not", () => {
    for (const c of DOC.still) expect(standsStill(c), c.name).toBe(c.expect);
    expect(standsStill({ lat: [32.7993, 32.7993, NaN], lon: [35.6011, 35.6011, NaN], alt: [-215.9, -215.9, NaN] })).toBe(true);
    expect(standsStill({ lat: [32.7993, 32.79935], lon: [35.6011, 35.6011] })).toBe(false);
  });
  it("the ring is clear of the model as it is drawn, and goes when the model fills the view", () => {
    expect(ringSize(2, 60, 0.1, 700)).toBeGreaterThan(60);
    expect(ringSize(10, 60, 10, 700)).toBeGreaterThan(200);
    expect(ringSize(10, 60, 40, 700)).toBeNull();
  });
});

describe("a vehicle drawn large never covers what is beside it", () => {
  it("shrinks with the gap, never under its true size, and stays seen", () => {
    expect(drawnPx(109, 3, Infinity)).toBe(109);
    expect(drawnPx(109, 3, 400)).toBe(109);
    expect(drawnPx(109, 3, 100)).toBeCloseTo(70);
    expect(drawnPx(109, 3, 5)).toBe(14);
    expect(drawnPx(109, 3, 1)).toBe(109);
    expect(drawnPx(109, 150, 20)).toBe(150);
  });
  it("has one size for all the sources of one vehicle", () => {
    const at = new Map([["truth", { x: 0, y: 0 }], ["ins", { x: 15, y: 0 }], ["wp", { x: 40, y: 0 }]]), one = new Set(["truth|ins", "ins|truth"]);
    expect([gapOf("truth", at, one), gapOf("ins", at, one)]).toEqual([25, 25]);
    expect(gapOf("truth", new Map([["truth", { x: 0, y: 0 }]]), one)).toBe(Infinity);
  });
  it("is said to be out of scale only when it is", () => {
    expect([isLarger(109, 3), isLarger(150, 150), isLarger(7, 6.5)]).toEqual([true, false, false]);
  });
});
