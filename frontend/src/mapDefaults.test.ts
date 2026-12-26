import { beforeEach, describe, expect, test } from "vitest";
import { useApp, type Plot } from "./store";
import { setPref } from "./prefs";
import { unheld } from "./i18n/held";
import { fmtCoord, fmtDistance, fmtHud, MAP_DEFAULTS, mgrs, newMapFields, newObjectLook, readMapPrefs, resetMapPrefs, setIconFor, setMapPref, loadMapPrefs, scaleOf, withLineTracks } from "./mapDefaults";

/* P8: Settings > Map and objects - read through one module; a bad value falls back; new things only */

beforeEach(() => { resetMapPrefs(); });

describe("mapDefaults", () => {
  test("no prefs: the defaults (aircraft for every class, General, 2.5 px, metres)", () => {
    expect(readMapPrefs()).toEqual(MAP_DEFAULTS);
    expect(newObjectLook("navigation")).toEqual({ kind: "aircraft" });
    expect(newMapFields("o1")).toEqual({});
  });
  test("each pref is read", () => {
    setIconFor("navigation", "drone");
    setMapPref("camera", "centre"); setMapPref("relation", "hidden"); setMapPref("modelSize", 18); setMapPref("units", "imperial");
    setMapPref("trackWidth", 4); setMapPref("coords", "dms"); setMapPref("rate", 2); setMapPref("names", "hidden"); setMapPref("storyLength", 45);
    const m = readMapPrefs();
    expect(m.icon).toEqual({ truth: "aircraft", navigation: "drone", receiver: "aircraft", other: "aircraft" });
    expect([m.camera, m.relation, m.modelSize, m.units, m.trackWidth, m.coords, m.rate, m.names, m.storyLength]).toEqual(["centre", "hidden", 18, "imperial", 4, "dms", 2, "hidden", 45]);
    expect(useApp.getState().mapPrefs).toEqual(m);                         // the store's copy follows
    expect(newObjectLook("navigation")).toEqual({ kind: "drone", size: 18 });
    expect(newObjectLook(undefined)).toEqual({ kind: "aircraft", size: 18 });   // unknown class: "other"
    expect(newMapFields("o1")).toEqual({ followObject: "o1", relHidden: true });
  });
  test("a bad value falls back to the default", () => {
    setPref("sv3.map.camera", "sideways"); setPref("sv3.map.trackWidth", 7); setPref("sv3.map.icon.truth", "rocket");
    const m = readMapPrefs();
    expect([m.camera, m.trackWidth, m.icon.truth]).toEqual(["free", 2.5, "aircraft"]);
  });
  test("a camera an older version kept: Behind it is On the object, From above is Free", () => {
    setPref("sv3.map.camera", "chase");
    expect(readMapPrefs().camera).toBe("centre");
    setPref("sv3.map.camera", "top");
    expect(readMapPrefs().camera).toBe("free");
  });
  test("Always flat, kept by a version until 1.62, is ignored", () => {
    setPref("sv3.map.drawing", "flat");
    expect(readMapPrefs()).toEqual(MAP_DEFAULTS);
    loadMapPrefs();
    expect(useApp.getState().mapPrefs).toEqual(MAP_DEFAULTS);
    setPref("sv3.map.drawing", null);
  });
  test("a map of a longitude and a latitude signal is drawn as tracks, the saved plot as it was", () => {
    const line = (sig: string) => ({ sig, color: "#123456", width: 2, scale: 1, offset: 0 });
    const p: Plot = { id: "p", title: "", mode: "geo", xSignal: "r/Lon", signals: [line("r/Lat"), line("r/Nav.Lat")] };
    const was = structuredClone(p), got = withLineTracks(p);
    expect(got.objects!.map((o) => [o.name, o.lat, o.lon, o.color])).toEqual([["Lat", "r/Lat", "r/Lon", "#123456"], ["Nav.Lat", "r/Nav.Lat", "r/Lon", "#123456"]]);
    expect(p).toEqual(was);
    const obj = { id: "o", name: "Car", kind: "vehicle" as const, color: "#000", lat: "r/Lat", lon: "r/Lon" };
    expect(withLineTracks({ ...p, objects: [obj] }).objects!.map((o) => o.name)).toEqual(["Car", "Nav.Lat"]);      // the same position once
    const three: Plot = { ...p, mode: "3d" };
    expect(withLineTracks(three)).toBe(three);
  });
});

describe("formatters", () => {
  test("distances in metres / km or feet / nautical miles", () => {
    expect(fmtDistance(950, "en", "metric")).toBe("950 m");
    expect(fmtDistance(1240, "en", "metric")).toBe("1.24 km");
    expect(fmtDistance(100, "en", "imperial")).toBe("328 ft");
    expect(fmtDistance(-0.0003, "en", "metric")).toBe("0 m");                       // never "-0 m"
    expect(fmtDistance(-0.01, "en", "imperial")).toBe("0 ft");
    expect(fmtDistance(3704, "en", "imperial")).toBe("2.00 NM");
  });
  test("positions: decimal, degrees-minutes-seconds", () => {
    expect(fmtCoord(32.6869444, 35.39, 4, "dd")).toBe("32.6869°, 35.3900°");
    expect(fmtCoord(32.6869444, -35.39, 6, "dms")).toBe("32°41′13.00″N 35°23′24.00″W");
    expect(fmtCoord(-33.5, 151.25, 4, "dms")).toBe("33°30′00″S 151°15′00″E");
  });
  test.each([
    [0, 0, "31N AA 66021 00000"],
    // reference values from GeoTrans (NGA's library, through the Python package "mgrs"), checked once
    [38.889467, -77.035239, "18S UJ 23483 06479"],               // the Washington Monument
    [32.5973, 35.2286, "36S YB 09149 08837"],                    // Megiddo
    [-33.8568, 151.2153, "56H LH 34900 52288"],                  // Sydney Opera House
    [60, 5, "32V KM 76979 58157"],                               // Norway: zone 32, not 31
    [78, 15, "33X WG 00000 58369"],                              // Svalbard: zone 33
  ])("MGRS %f, %f", (lat, lon, want) => {
    expect(mgrs(lat, lon)).toBe(want);
  });
  test("MGRS: shorter, and none at the poles", () => {
    expect(mgrs(38.889467, -77.035239, 3)).toBe("18S UJ 234 064");
    expect(mgrs(85, 0)).toBeNull();
  });
});

describe("the data box's numbers (R48-E3)", () => {
  test("one precision per kind, whatever the file's values", () => {
    expect(fmtHud(-198.07, "height", "en", "metric")).toBe("-198.1 m");
    expect(fmtHud(0.012283, "height", "en", "metric")).toBe("0.0 m");
    expect(fmtHud(-200, "height", "en", "metric")).toBe("-200.0 m");
    expect(fmtHud(0.2425, "speed", "en", "metric")).toBe("0.2 m/s");
    expect(fmtHud(-0.18, "speed", "en", "metric")).toBe("-0.2 m/s");
    expect(fmtHud(199.6, "angle", "en", "metric")).toBe("199.6°");
  });
  test("no negative zero, units follow the setting, Hebrew digits stay plain", () => {
    expect(fmtHud(-0.004, "height", "en", "metric")).toBe("0.0 m");
    expect(fmtHud(100, "height", "en", "imperial")).toBe("328 ft");
    expect(fmtHud(10, "speed", "en", "imperial")).toBe("32.8 ft/s");
    expect(fmtHud(90, "angle", "en", "imperial")).toBe("90.0°");
    expect(fmtHud(NaN, "height", "en")).toBe("—");
    expect(unheld(fmtHud(1234.56, "height", "he", "metric"))).toBe("1,234.6 מ׳");
  });
});

test("the scale bar is a round length of at most 110 px, in the units of Settings", () => {
  expect(scaleOf(1, false)).toEqual({ w: 100, text: "100 m" });
  expect(scaleOf(0.5, false)).toEqual({ w: 100, text: "50 m" });
  expect(scaleOf(25, false)).toEqual({ w: 80, text: "2 km" });
  expect(scaleOf(1, true).text).toBe("200 ft");
  expect(scaleOf(100, true)).toEqual({ w: 93, text: "5 NM" });
  for (const m of [0.013, 0.4, 7, 333, 9000]) { const s = scaleOf(m, false); expect(s.w).toBeLessThanOrEqual(110); expect(s.w).toBeGreaterThan(40); }
});
