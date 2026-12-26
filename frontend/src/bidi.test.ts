import { describe, expect, it } from "vitest";
import { isolateUnits as units } from "./bidi";
import { drawn } from "./i18n/drawn";

const isolateUnits = (s: string) => drawn(units(s));

const L = "\u2066", P = "\u2069";

describe("isolateUnits", () => {
  it("leaves text with no Hebrew as it is", () => {
    expect(isolateUnits("Motor temperature below 85 °C")).toBe("Motor temperature below 85 °C");
  });
  it("isolates a value with its unit inside a Hebrew sentence", () => {
    expect(isolateUnits("טמפרטורת המנוע מתחת ל-85 °C")).toBe(`טמפרטורת המנוע מתחת ל-${L}85 °C${P}`);
    expect(isolateUnits("ספיקה לפחות 115 l/min ולחץ עד 25 bar")).toBe(`ספיקה לפחות ${L}115 l/min${P} ולחץ עד ${L}25 bar${P}`);
    expect(isolateUnits("רעידות עד 2.5 g, 40%")).toBe(`רעידות עד ${L}2.5 g${P}, ${L}40%${P}`);
  });
  it("a bare number and a name with digits are not touched; nothing is isolated twice", () => {
    expect(isolateUnits("חמש דרישות, 3 נכשלו")).toBe("חמש דרישות, 3 נכשלו");
    expect(isolateUnits("הסיגנל Temp2 חריג")).toBe("הסיגנל Temp2 חריג");
    const once = isolateUnits("מתחת ל-85 °C");
    expect(isolateUnits(once)).toBe(once);
  });
});
