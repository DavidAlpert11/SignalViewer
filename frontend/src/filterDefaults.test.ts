import { expect, test } from "vitest";
import { defaultCutoff } from "./filterDefaults";

test("10 Hz stays when the rate allows it; slow data gets a tenth of its rate; an unknown rate keeps 10", () => {
  expect(defaultCutoff(1000)).toBe(10);
  expect(defaultCutoff(20.5)).toBe(10);
  expect(defaultCutoff(10)).toBe(1);        // uav_flight.csv: 10 Hz data, Nyquist 5 Hz
  expect(defaultCutoff(2)).toBe(0.2);
  expect(defaultCutoff(0)).toBe(10);
});
