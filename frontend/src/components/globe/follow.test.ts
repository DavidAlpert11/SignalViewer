import { describe, expect, it } from "vitest";
import { looksAt } from "./follow";

const deg = (x: number) => (x * 180) / Math.PI;
describe("the camera on an object keeps its angle", () => {
  it("reads it from where it stands in the object's axes (east, north, up)", () => {
    const south = looksAt({ x: 0, y: -100, z: 100 }, { x: 0, y: 0.7 });           // south of it and above, looking north and down
    expect(deg(south.heading)).toBeCloseTo(0); expect(deg(south.pitch)).toBeCloseTo(-45);
    const east = looksAt({ x: 100, y: 0, z: 0 }, { x: 0, y: 0 });
    expect(deg(east.heading)).toBeCloseTo(-90); expect(deg(east.pitch)).toBeCloseTo(0);
  });
  it("from straight above, by what is up in the picture", () => {
    expect(deg(looksAt({ x: 0, y: 0, z: 500 }, { x: 1, y: 0 }).heading)).toBeCloseTo(90);
    expect(deg(looksAt({ x: 0.1, y: 0.2, z: 500 }, { x: 0, y: 1 }).heading)).toBeCloseTo(0);
  });
});
