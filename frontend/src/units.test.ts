// FI 12: a plot's scale / offset change the unit drawn on its axis - a known conversion gives its unit
import { expect, test } from "vitest";
import { canonUnit, conversionsFrom, nameDrawn, nameShown, plotSignalUnit, scaledUnit } from "./units";

test("a scaled signal is drawn in its new unit", () => {
  expect(scaledUnit("kn", 1.852, 0)).toBe("km/h");
  expect(scaledUnit("rad", 180 / Math.PI, 0)).toBe("deg");
  expect(scaledUnit("degC", 1.8, 32)).toBe("°F");
  expect(scaledUnit("kn", 1, 0)).toBe("kn");
  expect(scaledUnit("kn", 2, 0)).toBe("kn ×2");
  expect(scaledUnit("V", 1, -0.5)).toBe("V ×1 −0.5");
  expect(scaledUnit(null, 3.6, 0)).toBe(null);
});

test("a label with its own unit is taken as it is", () => {
  const runs = [{ id: "a", signals: [{ id: "a/GPS.Spd [kn]", name: "GPS.Spd [kn]" }] }];
  expect(plotSignalUnit(runs, { sig: "a/GPS.Spd [kn]", scale: 1.852 })).toBe("km/h");
  expect(plotSignalUnit(runs, { sig: "a/GPS.Spd [kn]", scale: 1.852, label: "Speed [km/h]" })).toBe("km/h");
  expect(nameDrawn(runs, { sig: "a/GPS.Spd [kn]", scale: 1.852 }, "GPS.Spd [kn]")).toBe("GPS.Spd [km/h]");
  expect(nameDrawn(runs, { sig: "a/GPS.Spd [kn]", scale: 1 }, "GPS.Spd [kn]")).toBe("GPS.Spd [kn]");
  expect(nameDrawn(runs, { sig: "a/GPS.Spd [kn]", scale: 3 }, "GPS.Spd [kn]")).toBe("GPS.Spd [kn]");
  expect(plotSignalUnit(runs, { sig: "a/GPS.Spd [kn]", scale: 1 })).toBe("kn");
});

test("NC-6: a unit the file gives in a row of its own offers the conversions of its kind only", () => {
  expect(conversionsFrom("F").map((c) => c.to)).toEqual(["°C", "K"]);
  expect(new Set(conversionsFrom("bar").map((c) => c.group))).toEqual(new Set(["pressure"]));
  const runs = [{ id: "a", signals: [{ id: "a/Temp out", name: "Temp out", unit: "F" }] }];
  expect(plotSignalUnit(runs, { sig: "a/Temp out" })).toBe("F");
  expect(plotSignalUnit([{ id: "a", signals: [{ ...runs[0].signals[0], transform: { unit: "°C" } }] }], { sig: "a/Temp out" })).toBe("°C");
});

test("NC2-E: a test engineer's units, from one table", () => {
  const of = (a: string, b: string) => conversionsFrom(a).find((c) => c.to === b)!;
  expect(of("rad/s", "rpm").scale * 335.10).toBeCloseTo(3200, 0);
  expect(of("lb/h", "kg/h").scale).toBeCloseTo(0.45359237, 9);
  expect([of("°F", "°C").scale * 212 + of("°F", "°C").offset!, of("bar", "Pa").scale]).toEqual([expect.closeTo(100, 9), 100000]);
  expect(of("Nm", "lbf·ft").scale).toBeCloseTo(0.73756, 4);
  expect(conversionsFrom("furlong").some((c) => c.from === "rad/s" && c.to === "rpm")).toBe(true);      // not known: the usual ones
  expect(canonUnit("NM")).toBe("NM"); expect(canonUnit("Nm")).toBe("N·m"); expect(canonUnit("mw")).toBeNull();
});
test("NC2-E: the name does not keep the unit it had before", () => {
  expect(nameShown({ name: "fuel_flow_lb_per_h", stem: "fuel_flow", unit: "lb/h", transform: { unit: "kg/h" } })).toBe("fuel_flow [kg/h]");
  expect(nameShown({ name: "Speed [rad/s]", transform: { unit: "rpm" } })).toBe("Speed [rpm]");
  expect(nameShown({ name: "Speed [degrees]", transform: { unit: "deg" } })).toBe("Speed [degrees]");
  expect(nameShown({ name: "raw", transform: { unit: "V" } })).toBe("raw");
});
