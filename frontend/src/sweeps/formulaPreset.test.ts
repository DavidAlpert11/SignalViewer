import { describe, expect, it } from "vitest";
import { leavePreset, ofSeveral, takePreset, transform } from "./formulaPreset";

describe("SX4 formula presets", () => {
  it("makes a new column per transform, never the raw one", () => {
    expect(transform("roll_deg", "deg2rad")).toEqual({ name: "roll_deg_rad", expr: "deg2rad(roll_deg)" });
    expect(transform("roll [deg]", "wrap180")).toEqual({ name: "roll_deg_wrap180", expr: 'wrap180(col("roll [deg]"))' });
    expect(transform("x", "scale").expr).toBe("x * 1");
    expect(ofSeveral("mean", ["a", "b c"])).toEqual({ name: "mean_a_b_c", expr: 'mean(a, col("b c"))' });
  });
  it("is taken once", () => {
    leavePreset({ name: "n", expr: "e" });
    expect(takePreset()).toEqual({ name: "n", expr: "e" });
    expect(takePreset()).toBeNull();
  });
});
