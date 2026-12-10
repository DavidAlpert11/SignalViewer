// FI 2: the map opens with its tracks whole - the camera stands as far as the view's narrower angle needs
import { expect, test } from "vitest";
import { fitRange } from "./globe3dParts";

test("a wide, short view stands back for its 33° height; a small flight is not a speck", () => {
  const r = 900;                                       // the CAN drive: 1.7 km across
  const wide = fitRange(r, 640, 330);
  expect(Math.asin(r / wide)).toBeLessThan((33.6 * Math.PI) / 180 / 2);  // the sphere inside the vertical angle
  expect(wide).toBeGreaterThan(2.6 * r);               // the old 2.6 radii cut its far end
  expect(fitRange(r, 330, 640)).toBeCloseTo(wide, 0);  // tall: the same, across
  expect(fitRange(100, 640, 330)).toBeLessThan(1500);  // a 200 m flight framed close, not from 1.5 km
  expect(fitRange(1, 640, 330)).toBe(800);
  expect(Number.isFinite(fitRange(r, 0, 0))).toBe(true);
});
