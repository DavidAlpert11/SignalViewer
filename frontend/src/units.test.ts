// FI 12: a plot's scale / offset change the unit drawn on its axis - a known conversion gives its unit
import { expect, test } from "vitest";
import { plotSignalUnit, scaledUnit } from "./units";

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
  expect(plotSignalUnit(runs, { sig: "a/GPS.Spd [kn]", scale: 1 })).toBe("kn");
});
