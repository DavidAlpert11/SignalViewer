/* J23: the key of a colour scale never mirrors by itself. A gradient does not flip in a right-to-left page and the numbers beside it do, so every
   key with two ends goes through ColourRamp, which keeps them together. */
import { describe, expect, it } from "vitest";

const SRC = import.meta.glob("./**/*.tsx", { query: "?raw", import: "default", eager: true }) as Record<string, string>;
// a sample of a palette, with no ends to read; and a bar in a legend that is left to right as a whole
const NO_ENDS = ["StyleMenu.tsx"], LTR_LEGEND = ["WhereParted.tsx"];

describe("the colour keys", () => {
  it("are drawn by ColourRamp wherever a gradient is a scale", () => {
    let seen = 0;
    for (const [f, s] of Object.entries(SRC)) {
      const name = f.split("/").pop()!;
      if (!/rampCss|linear-gradient\((to right|90deg)/.test(s) || NO_ENDS.includes(name)) continue;
      seen++;
      if (LTR_LEGEND.includes(name)) expect(s, name).toMatch(/className="pv-legend" dir="ltr"/);
      else expect(s, name).toMatch(/<ColourRamp/);
    }
    expect(seen).toBeGreaterThan(4);
    expect(SRC["./ColourRamp.tsx"]).toMatch(/dir="ltr"/);
  });
});
