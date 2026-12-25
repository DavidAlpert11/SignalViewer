import { describe, expect, it } from "vitest";
import { sunElevation, sunInEast, sunMoment } from "./sun";

describe("the light on the 3D view", () => {
  it("the sun's elevation: noon and midnight at an equinox, a summer noon", () => {
    expect(sunElevation(Date.UTC(2026, 2, 20, 12, 7), 0, 0)).toBeGreaterThan(88);
    expect(sunElevation(Date.UTC(2026, 2, 20, 0, 7), 32, 0)).toBeLessThan(-50);
    expect(sunElevation(Date.UTC(2026, 5, 21, 9, 40), 32, 35)).toBeCloseTo(81.4, 0);
  });
  it("a recording's own day is kept; a night flight and one with no date are lit by an early-afternoon sun, wherever they are", () => {
    const day = Date.UTC(2026, 5, 21, 9, 40) / 1000;
    expect(sunMoment(day, 32, 35)).toBe(day * 1000);
    expect(sunInEast(Date.UTC(2026, 5, 21, 6, 0), 35)).toBe(true);
    for (const [t, lat, lon] of [[12.5, 32, 35], [Date.UTC(2026, 5, 21, 21, 0) / 1000, 32, 35], [0, -33, -70], [100, 60, 179]]) {
      const ms = sunMoment(t, lat, lon);
      expect(ms).not.toBe(t * 1000);
      expect(sunElevation(ms, lat, lon)).toBeGreaterThan(20);
      expect(sunInEast(ms, lon)).toBe(false);                 // from the west, as the ground is shaded
    }
  });
});
