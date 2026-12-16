import { describe, expect, it, vi } from "vitest";
vi.mock("./store", () => ({ actions: {}, useApp: { getState: () => ({ runs: [], lang: "en" }) } }));
vi.mock("./api", () => ({ api: {} }));
import { opFormula, opToStep } from "./transforms";
import { FUNC_INFO } from "./formulaHelp";

describe("ANC C2: formula functions as One-signal operations", () => {
  it("an edit is a step of the ƒ change, a time shift its dt", () => {
    expect(opToStep("shift", { shift: 0.25 })).toEqual({ dt: 0.25 });
    expect(opToStep("unwrap", { rad: true })).toEqual({ expr: "unwrap(x, 2*pi)" });
    expect(opToStep("bandpass", { f1: 2, f2: 20 })).toEqual({ expr: "bandpass(x, 2, 20)" });
    expect(opToStep("movstd", { seconds: 0.5 })).toEqual({ expr: "movstd(x, 0.5)" });
  });
  it("a new signal is the formula, every function named in the help", () => {
    expect(opFormula("shift", { shift: -0.1 })).toBe("shift(x, -0.1)");
    expect(opFormula("detrend", {})).toBe("detrend(x)");
    expect(opFormula("derivative", {})).toBeNull();
    for (const op of ["shift", "unwrap", "demean", "detrend", "envelope", "bandpass", "movstd"]) {
      const f = opFormula(op, { shift: 1, f1: 1, f2: 2, seconds: 1 })!;
      expect(FUNC_INFO[f.slice(0, f.indexOf("("))]).toBeTruthy();
    }
  });
});
