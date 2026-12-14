import { describe, expect, it } from "vitest";
import { lineFactor, PRESENTER_LINE, shownScale } from "./presenter";

describe("presenter view (RL-I, RC3)", () => {
  it("draws every plot's lines thicker only while it is on", () => {
    expect(lineFactor({ presenter: false })).toBe(1);
    expect(lineFactor({ presenter: true })).toBe(PRESENTER_LINE);
  });
  it("scales the text over the chosen text size", () => {
    expect(shownScale({ uiScale: 1, presenter: false })).toBe(1);
    expect(shownScale({ uiScale: 1.25, presenter: true })).toBeCloseTo(1.6875);
  });
});
