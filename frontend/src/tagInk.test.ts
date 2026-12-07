import { describe, expect, it } from "vitest";
import { TRACE_COLORS } from "./store";
import { contrast, tagInk } from "./tagInk";

describe("tagInk (R48-F2)", () => {
  it("every palette colour gets a letter with at least 4.5:1", () => {
    for (const c of TRACE_COLORS) expect(contrast(c, tagInk(c))).toBeGreaterThanOrEqual(4.5);
  });
  it("any colour at all gets one (a sweep through the cube)", () => {
    for (let r = 0; r < 256; r += 51) for (let g = 0; g < 256; g += 51) for (let b = 0; b < 256; b += 51) {
      const c = `#${[r, g, b].map((v) => v.toString(16).padStart(2, "0")).join("")}`;
      expect(contrast(c, tagInk(c))).toBeGreaterThanOrEqual(4.5);
    }
  });
  it("dark letters on light badges, white on dark ones, white when the colour is not a hex", () => {
    expect(tagInk("#F0E442")).not.toBe("#ffffff");
    expect(tagInk("#004C7A")).toBe("#ffffff");
    expect(tagInk("var(--x)")).toBe("#ffffff");
  });
});
