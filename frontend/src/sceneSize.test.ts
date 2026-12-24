import { describe, expect, it } from "vitest";
import { poleOf, reachOf, sceneOf } from "./sceneSize";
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
