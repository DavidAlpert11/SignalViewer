import { describe, expect, it, vi } from "vitest";
vi.mock("./store", () => ({ actions: {}, useApp: { getState: () => ({ runs: [], lang: "en" }) } }));
vi.mock("./api", () => ({ api: {} }));
import { describeSteps, shortTransform, stepsOf, withoutLastStep } from "./transforms";
import type { SignalTransform } from "./api";

describe("MR9: the steps of a change", () => {
  it("a change saved without steps is one step", () => {
    expect(stepsOf({ scale: 2 })).toEqual([{ scale: 2 }]);
    expect(stepsOf(null)).toEqual([]);
    expect(withoutLastStep({ scale: 2 })).toBeNull();
  });
  it("removing the last step composes the ones before it again", () => {
    const tf = { scale: 2, offset: -1, steps: [{ scale: 2 }, { offset: -1 }] } as SignalTransform;
    expect(withoutLastStep(tf)).toEqual({ expr: undefined, scale: 2, offset: 0, dt: 0 });
    const three = { expr: "abs(2*x)", scale: 1, offset: 3, dt: 0, steps: [{ scale: 2 }, { expr: "abs(x)" }, { offset: 3 }] } as SignalTransform;
    const two = withoutLastStep(three) as SignalTransform & { steps?: unknown[] };
    expect(two.expr).toBe("abs(2*x)");
    expect(two.offset).toBe(0);
    expect(two.steps).toHaveLength(2);
  });
  it("is said short in the menu and one step per line in the tooltip", () => {
    const tf = { scale: 57.3, offset: -3, steps: [{ scale: 57.3 }, { offset: -3 }] } as SignalTransform;
    expect(shortTransform(tf)).toBe("×57.3, −3");
    expect(describeSteps(tf)).toEqual(["1. y = 57.3·x", "2. y = x − 3"]);
    expect(describeSteps({ expr: "abs(x)" })).toEqual(["y = abs(x)"]);
    expect(shortTransform({ expr: "lowpass(x, 10)", steps: [{ expr: "lowpass(x, 10)" }, { scale: 1000 }, { unit: "mm" }] } as SignalTransform, 16)).toBe("lowpass(x, 10),…");
  });
});
