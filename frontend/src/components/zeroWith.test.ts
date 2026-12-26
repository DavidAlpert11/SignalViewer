import { expect, test } from "vitest";
import { zeroWith } from "./chartUtil";

const at = ([a, b]: [number, number]) => -a / (b - a);
test("the right axis' zero stands at the left one's, and nothing of its lines is cut", () => {
  const cases: [[number, number], [number, number]][] = [[[-30, 45], [-5, 35]], [[-30, 45], [0, 8]], [[-10, 40], [-1, 1]]];
  for (const [l, r] of cases) {
    const q = zeroWith(l, r);
    expect(at(q)).toBeCloseTo(at(l), 9);
    expect(q[0] <= r[0] + 1e-9 && q[1] >= r[1] - 1e-9).toBe(true);
  }
});
test("an axis with no zero, or one whose lines would be squeezed flat, is as it was", () => {
  expect(zeroWith([20, 60], [-5, 35])).toEqual([-5, 35]);
  expect(zeroWith([-30, 45], [200, 300])).toEqual([200, 300]);
  expect(zeroWith([-1, 40], [-100, 1])).toEqual([-100, 1]);
});
