import { expect, test } from "vitest";
import { scaleOf } from "./MapScale";

test("the scale bar is a round length of at most 110 px, in the units of Settings", () => {
  expect(scaleOf(1, false)).toEqual({ w: 100, text: "100 m" });
  expect(scaleOf(0.5, false)).toEqual({ w: 100, text: "50 m" });
  expect(scaleOf(25, false)).toEqual({ w: 80, text: "2 km" });
  expect(scaleOf(1, true).text).toBe("200 ft");
  expect(scaleOf(100, true)).toEqual({ w: 93, text: "5 NM" });
  for (const m of [0.013, 0.4, 7, 333, 9000]) { const s = scaleOf(m, false); expect(s.w).toBeLessThanOrEqual(110); expect(s.w).toBeGreaterThan(40); }
});
