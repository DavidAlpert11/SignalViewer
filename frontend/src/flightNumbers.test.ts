import { describe, expect, it } from "vitest";
import { valueAt } from "./components/FlightNumbers";

const d = { t: Float64Array.from([0, 1, 2, 3]) };

describe("FD-1: the value at the cursor", () => {
  it("lies between its two samples", () => {
    expect(valueAt(d, Float32Array.from([0, 10, 20, 30]), 1.5)).toBeCloseTo(15);
    expect(valueAt(d, Float32Array.from([0, 10, 20, 30]), 3)).toBe(30);
  });
  it("is none beside a missing one or outside the recording; without a cursor, the last there is", () => {
    const v = Float32Array.from([0, 10, NaN, NaN]);
    expect(valueAt(d, v, 1.5)).toBeNaN();
    expect(valueAt(d, v, 9)).toBeNaN();
    expect(valueAt(d, v, null)).toBe(10);
  });
});
