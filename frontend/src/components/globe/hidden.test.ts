/* What the ground hides of a track (hidden.ts) */
// @ts-expect-error: Node's own, no types of it here
import { createRequire } from "node:module";
import { describe, expect, it } from "vitest";
import src from "../../../node_modules/@cesium/engine/Source/Scene/PolylineCollection.js?raw";
import type { TrackHeights } from "../../api";
import type { C } from "../globe3dParts";
import { keepUnder, onThisSide, seenStretch, throughLines, underAt } from "./hidden";

const g = globalThis as unknown as { document?: unknown }, stub = g.document;      // (Node's own build of Cesium asks a document for a canvas where there is one)
g.document = undefined;
const Cesium = createRequire(import.meta.url)("cesium") as typeof import("cesium") & { RenderState: unknown };
g.document = stub;
type U = TrackHeights["under"][string];
const u = (...spans: number[][]): U => ({ share: 0.2, by: 50, t: spans[0][0], lat: 32, lon: 35, h: 0, doubt: 20, step: 139, spans });
const place = (lon: number, lat: number, h: number) => Cesium.Cartesian3.fromDegrees(lon, lat, h);

it("Cesium still takes a render state of ours for its lines (what shows a track through the ground)", () => {
  const help = "Cesium changed PolylineCollection: a track hidden by the ground is no longer drawn faint (the map itself still works). In globe/hidden.ts throughLines give its lines "
    + "a depth test of GREATER / ALWAYS and no depth of their own by what the new version offers - else scenery.ts has a Primitive with its own getRenderState that does it.";
  expect(typeof (Cesium.RenderState as { fromCache?: unknown } | undefined)?.fromCache, help).toBe("function");
  expect(throughLines({ ...Cesium, RenderState: { fromCache: (x: object) => x } } as unknown as C, true), help).not.toBeNull();      // (a state is checked against a graphics card: none here)
  // it is made once, only where there is none - and it is what the lines that are not see-through are drawn with
  expect(src, help).toMatch(/!defined\(this\._opaqueRS\)\s*\|\|\s*this\._opaqueRS\.depthTest\.enabled !== useDepthTest/);
  expect(src, help).toMatch(/_translucentRS\s*:\s*polylineCollection\._opaqueRS/);
});

it("without that field there are no such lines, and nothing throws", () => {
  class Lines { destroy() { /* */ } }
  expect(throughLines({ PolylineCollection: Lines, RenderState: Cesium.RenderState } as unknown as C, true)).toBeNull();
  expect(throughLines({ ...Cesium, RenderState: undefined } as unknown as C, false)).toBeNull();
});

it("a point is under the ground where the server's stretches say, both ends included", () => {
  expect(underAt([0, 2, 4, 5], [0, 1, 2, 3, 4, 5], u([2, 4]))).toEqual([false, true, true, false]);
  expect(underAt([0, 1], [0, 1], undefined)).toEqual([false, false]);
});

describe("while a recording comes in", () => {
  const was = { a: u([0, 10]) };
  it("a stretch that was said stays, and grows", () => {
    expect(keepUnder(was, {}, true)).toBe(was);
    expect(keepUnder(was, { a: u([8, 20], [30, 40]) }, true).a.spans).toEqual([[0, 20], [30, 40]]);
    expect(keepUnder(was, { b: u([1, 2]) }, true)).toMatchObject({ a: { spans: [[0, 10]] }, b: { spans: [[1, 2]] } });
  });
  it("at rest the answer is the answer, and the same one is the same object (the tracks are not built again)", () => {
    expect(keepUnder(was, {}, false)).toEqual({});
    expect(keepUnder(was, { a: u([0, 10]) }, false)).toBe(was);
  });
});

it("nothing is seen through the Earth", () => {
  const near = place(35, 32, 2000);
  expect(onThisSide(near, place(35.5, 32, 0))).toBe(true);           // 47 km away, the horizon is at 160
  expect(onThisSide(near, place(38, 32, 0))).toBe(false);            // 280 km away on the ground
  expect(onThisSide(near, place(38, 32, 11_000))).toBe(true);        // an airliner there
  const high = place(35, 32, 2e7);
  expect(onThisSide(high, place(35, 60, 10_000))).toBe(true);
  expect(onThisSide(high, place(-145, -32, 10_000))).toBe(false);    // the other side of the world
  expect(onThisSide(place(35.5, 31.5, 300), place(35.5, 31.6, -430))).toBe(true);     // the Dead Sea
});

it("of what is seen, the longest stretch", () => {
  const on = [true, true, false, true, true, true, false];
  expect(seenStretch(on.length, (i) => on[i])).toEqual([3, 6]);
  expect(seenStretch(3, () => true)).toEqual([0, 3]);
  expect(seenStretch(3, () => false)).toEqual([0, 0]);
});
