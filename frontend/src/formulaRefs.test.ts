// A formula's error says what to type: names with a unit go in braces; and / or / not are conditions, not signals
import { beforeEach, describe, expect, test } from "vitest";
import { useApp } from "./store";
import { translate } from "./i18n";
import type { RunInfo } from "./api";
import { reset, run } from "./test/fixtures";
import { dividedInteg, perTime, resolveFormula } from "./formulaRefs";

const lang = (k: string, v?: Record<string, string | number>) => translate("en", k as never, v);

describe("resolveFormula errors", () => {
  beforeEach(() => reset([run("a", ["GroundSpeed [m/s]", "Battery"])]));
  const go = (t: string) => resolveFormula(t, useApp.getState().runs, lang);

  test("the suggestion is written the way it can be typed (braces for a space / unit)", () => {
    const r = go("GrndSpeed * 2");
    expect(r.error).toContain("Unknown signal: GrndSpeed");
    expect(r.error).toContain("{GroundSpeed [m/s]}");
    expect(go("{GroundSpeed [m/s]} * 2").error).toBeUndefined();
    expect(go("GroundSpeed * 2").error).toBeUndefined();                  // NC2-F: its unit need not be typed
  });
  test("a report's value reads a name without its unit, as the command line does (F31)", () => {
    const r = resolveFormula("mean(GroundSpeed) * 2", useApp.getState().runs, lang, { funcs: ["mean"], unitless: true });
    expect(r.error).toBeUndefined();
    expect(r.expr).toBe("mean(v0) * 2");
    expect(r.sources).toEqual([useApp.getState().runs[0].signals[0].id]);
    expect(resolveFormula("groundspeed", useApp.getState().runs, lang, { unitless: true }).error).toBeUndefined();
    expect(resolveFormula("Speed", useApp.getState().runs, lang, { unitless: true }).error).toContain("Unknown signal");
  });
  test("and / or / not between signals are not read as signal names", () => {
    const r = go("{GroundSpeed [m/s]} > 3 and Battery < 9");
    expect(r.error).toBeUndefined();
    expect(r.expr).toBe("v0 > 3 and v1 < 9");
  });
  test("if / else: says to use where()", () => {
    expect(go("Battery if Battery else 1").error).toContain("where(condition, a, b)");
  });
});

test("NC2-F: a name is read without its unit, as it is shown, and refused only when two signals answer to it", () => {
  const sig = (name: string, more = {}) => ({ id: `r/${name}`, name, ...more });
  const runs = [{ id: "r", name: "r.csv", path: "r.csv", format: "csv", signals: [sig("Speed setpoint [rpm]"), sig("Flow [kg/h]"), sig("Flow [L/min]"),
    sig("shaft_radps", { stem: "shaft", unit: "rad/s", transform: { scale: 9.549, unit: "rpm" } })] }] as unknown as RunInfo[];
  const go = (t: string) => resolveFormula(t, runs, (k) => k);
  expect(go("{Speed setpoint} * 2").sources).toEqual(["r/Speed setpoint [rpm]"]);
  expect(go("{shaft [rpm]} + shaft").sources).toEqual(["r/shaft_radps"]);
  expect(go("Flow").error).toBe("fxAmbiguousNames");
  expect(perTime("lb/h")).toEqual({ by: 3600, unit: "lb" }); expect(perTime("m/s")).toBeNull();
  expect(dividedInteg("2*integ(abs(Flow)) + 1", 3600)).toBe("2*integ(abs(Flow))/3600 + 1");
  expect(dividedInteg("integ(Flow)/3600", 3600)).toBe("integ(Flow)/3600");
});
