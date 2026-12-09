import { describe, expect, it } from "vitest";
import { AUTO_DEFAULTS, AUTO_GROUPS, AUTO_ROWS, chainOpts, validAuto, withAutoDefaults, type AutoSettings } from "./autoSettings";

describe("the automatic checks' thresholds in Settings", () => {
  it("settings saved by an earlier version are still valid, the new thresholds at their defaults", () => {
    const first = { trkFrac: 12, trkMin: 0.5, trkDelay: 1, inactive: true, shade: false, states: true, cmdStep: 25, navErr: 10, posvel: 2, velimu: 2, gyroatt: 5 };
    expect(validAuto(first)).toBe(true);
    const full = withAutoDefaults(first as AutoSettings);
    expect(full.trkFrac).toBe(12);
    expect(full.biasHeading).toBe(5);
    expect(full.modelSigns).toBe(true);
    expect(validAuto({ ...first, rollMax: 80 })).toBe(true);                 // 1.49's
    expect(validAuto({ ...first, rollMax: "80" })).toBe(false);
    expect(validAuto({ ...first, trkFrac: undefined })).toBe(false);
  });
  it("every number has one row, in a part, with a range its default is inside", () => {
    const nums = Object.entries(AUTO_DEFAULTS).filter(([, v]) => typeof v === "number").map(([k]) => k).sort();
    expect(AUTO_ROWS.map((r) => r.k as string).sort()).toEqual(nums);
    for (const r of AUTO_ROWS) {
      expect(AUTO_GROUPS).toContain(r.grp);
      expect(AUTO_DEFAULTS[r.k]).toBeGreaterThanOrEqual(r.min);
      expect(AUTO_DEFAULTS[r.k]).toBeLessThanOrEqual(r.max);
    }
  });
  it("a request carries the numbers and the model's switch as a number", () => {
    const o = chainOpts({ ...AUTO_DEFAULTS, magDecl: -4.5, modelSigns: false });
    expect(o.magDecl).toBe(-4.5);
    expect(o.modelSigns).toBe(0);
    expect("shade" in o).toBe(false);
  });
});
