// A formula's error says what to type: names with a unit go in braces; and / or / not are conditions, not signals
import { beforeEach, describe, expect, test } from "vitest";
import { useApp } from "./store";
import { translate } from "./i18n";
import { reset, run } from "./test/fixtures";
import { resolveFormula } from "./formulaRefs";

const lang = (k: string, v?: Record<string, string | number>) => translate("en", k as never, v);

describe("resolveFormula errors", () => {
  beforeEach(() => reset([run("a", ["GroundSpeed [m/s]", "Battery"])]));
  const go = (t: string) => resolveFormula(t, useApp.getState().runs, lang);

  test("the suggestion is written the way it can be typed (braces for a space / unit)", () => {
    const r = go("GroundSpeed * 2");
    expect(r.error).toContain("Unknown signal: GroundSpeed");
    expect(r.error).toContain("{GroundSpeed [m/s]}");
    expect(go("{GroundSpeed [m/s]} * 2").error).toBeUndefined();
  });
  test("a report's value reads a name without its unit, as the command line does (F31) - a formula does not", () => {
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
