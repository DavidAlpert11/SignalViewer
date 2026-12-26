import { describe, expect, it } from "vitest";
import { LOWEST_GROUND, lowGround } from "./components/globe3dParts";

/** A camera low over the Sea of Galilee saw no ground: the coarse tiles said nothing there is under the sea (2026-12-26). */
describe("the ground below the sea", () => {
  const provider = (lowest: number) => ({ requestTileGeometry: (_x: number, _y: number, _level: number) => Promise.resolve({ createMesh: () => Promise.resolve({ minimumHeight: lowest }) }) });
  const heightOf = async (lowest: number, level: number) => {
    const p = provider(lowest); lowGround(p as never);
    return (await (await p.requestTileGeometry(0, 0, level)).createMesh()).minimumHeight;
  };
  it("a coarse tile says it may be as low as it is anywhere, a fine one what it knows", async () => {
    expect(await heightOf(0, 0)).toBe(LOWEST_GROUND);
    expect(await heightOf(12, 12)).toBe(LOWEST_GROUND);
    expect(await heightOf(-205, 13)).toBe(-205);
  });
  it("a tile not asked for now (too many at once) stays so", () => {
    const p = { requestTileGeometry: () => undefined }; lowGround(p as never);
    expect(p.requestTileGeometry()).toBeUndefined();
  });
});
