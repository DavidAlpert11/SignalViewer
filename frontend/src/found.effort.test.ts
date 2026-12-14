import { describe, expect, it } from "vitest";
import { effortWorthSaying } from "./found";

// C4 (student review): "Found in …: Actuators (1 signal)" for a homework file's plain u
describe("effortWorthSaying", () => {
  it("a lone generic input is not announced", () => {
    expect(effortWorthSaying(["u"])).toBe(false);
    expect(effortWorthSaying(["ctrl.out"])).toBe(false);
    expect(effortWorthSaying([])).toBe(false);
  });
  it("a named actuator, or several outputs, are", () => {
    expect(effortWorthSaying(["RCOU.C1 motor"])).toBe(true);
    expect(effortWorthSaying(["servo1"])).toBe(true);
    expect(effortWorthSaying(["u1", "u2"])).toBe(true);
  });
});
