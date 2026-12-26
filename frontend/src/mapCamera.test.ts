import { describe, expect, test } from "vitest";
import { isMapPlot, mapCamera } from "./mapObjects";

/* one Map, drawn in 3D - an older session's 2D map too */
describe("the Map and its camera", () => {
  test("what is the Map", () => {
    expect(isMapPlot({ mode: "3d" })).toBe(true);
    expect(isMapPlot({ mode: "geo" })).toBe(true);
    expect(isMapPlot({ mode: "xyz" })).toBe(false);
  });
  test("saved values unchanged, read as the two cameras", () => {
    // Free unless an object is followed - whatever camera an older version saved with it
    expect(mapCamera({})).toBe("free");
    expect(mapCamera({ followObject: null })).toBe("free");
    expect(mapCamera({ followObject: "a" })).toBe("object");
    for (const camera of ["chase", "cockpit", "lookat", "top", undefined]) expect(mapCamera({ followObject: "a", camera } as { followObject: string })).toBe("object");
  });
});
