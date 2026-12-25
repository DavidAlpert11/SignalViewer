// T1: ink() - every trace colour is drawn at >= 3:1 against the plot in both themes (26.U2)
import { describe, expect, it, test } from "vitest";
import { ink, PLOT_THEME, tickValues } from "./chartUtil";
import { TRACE_COLORS } from "../store";

const lum = (hex: string) => {
  const c = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255).map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
  return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
};
const contrast = (a: string, b: string) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };

describe("ink", () => {
  for (const theme of ["light", "dark"] as const) {
    test(`every trace colour reads at 3:1 on the ${theme} plot`, () => {
      for (const c of TRACE_COLORS) expect(contrast(ink(c, theme), PLOT_THEME[theme].bg)).toBeGreaterThanOrEqual(3);
    });
  }
  test("a colour that already reads is unchanged; a named or rgba one is as given", () => {
    expect(ink("#0072B2", "light")).toBe("#0072b2");
    expect(ink("rgba(1,2,3,0.5)", "dark")).toBe("rgba(1,2,3,0.5)");
    expect(ink("red", "light")).toBe("red");
  });
  test("a yellow on the light plot is darkened, not replaced", () => {
    const out = ink("#F0E442", "light");
    expect(out).not.toBe("#f0e442");
    expect(lum(out)).toBeLessThan(lum("#F0E442"));
  });
});

describe("a drag zooms by its direction", () => {
  test("sideways = time, up / down = values, diagonal = a box", async () => {
    const { dragAxes } = await import("./chartUtil");
    expect(dragAxes(300, 0)).toBe("x");
    expect(dragAxes(300, 60)).toBe("x");        // a wobbly sideways drag stays on time
    expect(dragAxes(10, 200)).toBe("y");
    expect(dragAxes(70, 250)).toBe("y");
    expect(dragAxes(300, 200)).toBe("xy");
    expect(dragAxes(50, 130)).toBe("xy");       // a box as a person drew it (NC-7): it zoomed the values alone
    expect(dragAxes(150, 150)).toBe("xy");
    expect(dragAxes(8, 5)).toBe("x");           // tiny: the longer side
  });
});

// a user saw values near zero read as 0: the small ticks were rounded to one digit (2.5e-4 -> "3e-4")
describe("tickValues", () => {
  const f = (xs: number[]) => tickValues(null as never, xs);
  test("small and large ticks keep their digits, neighbours stay distinct", () => {
    expect(f([0, 2.5e-4, 5e-4, 7.5e-4])).toEqual(["0", "2.5e-4", "5e-4", "7.5e-4"]);
    expect(f([1e-4, 1.5e-4, 2e-4])).toEqual(["1e-4", "1.5e-4", "2e-4"]);
    expect(f([-2.5e-7, 0.1 * 0.003, 1.25e6])).toEqual(["-2.5e-7", "3e-4", "1.25e6"]);   // 0.1 * 0.003: 3e-4 with float noise
    expect(f([0.5, 1, 2.5])).toEqual(["0.5", "1", "2.5"]);
  });
});

describe("FR1: the time axis says its unit", () => {
  it("the last number carries the unit, the others stay bare", async () => {
    const { timeTicks } = await import("./chartUtil");
    expect(timeTicks([0, 20, 40], "s")).toEqual(["0", "20", "40 s"]);
    expect(timeTicks([0, 0.5], "")).toEqual(["0", "0.5"]);
    expect(timeTicks([], "s")).toEqual([]);
    // OR-S2b: a clock's time reads as the time of day (UTC), the date where it starts and where it changes
    const t0 = Date.UTC(2026, 2, 1, 23, 59, 40) / 1000;
    expect(timeTicks([t0, t0 + 10, t0 + 20, t0 + 30], "s")).toEqual(["2026-03-01 23:59:40", "", "2026-03-02 00:00:00", ""]);     // WA-1: the date reaches over the next tick
    expect(timeTicks([t0 - 30, t0 - 20, t0 - 10, t0], "s")).toEqual(["2026-03-01 23:59:10", "", "23:59:30", "23:59:40"]);
    expect(timeTicks([t0, t0 + 0.5], "s")).toEqual(["2026-03-01 23:59:40.0", ""]);
    const { clockTicks } = await import("./chartUtil");
    expect(clockTicks([1e6, 2e6], "s")).toBeNull();                    // a time from the start: numbers
    expect(clockTicks([t0, t0 + 10], "ms")).toBeNull();
  });
  it("the unit comes from the files' time axis", async () => {
    const { timeUnitOf } = await import("../timeAxis");
    const run = (id: string, columnUnit: string | null, scale: number, format = "csv") =>
      ({ id, format, timeAxis: { columnUnit, scale } }) as unknown as import("../api").RunInfo;
    expect(timeUnitOf([run("a", null, 1)], ["a/x"])).toBe("s");
    expect(timeUnitOf([run("a", "ms", 1)], ["a/x"])).toBe("ms");              // a t_ms column shown as it is
    expect(timeUnitOf([run("a", "ms", 0.001)], ["a/x"])).toBe("s");           // ... converted to seconds
    expect(timeUnitOf([run("a", null, 1 / 60)], ["a/x"])).toBe("min");
    expect(timeUnitOf([run("a", null, 0.37)], ["a/x"])).toBe("");             // a scale that names no unit
    expect(timeUnitOf([run("a", null, 1), run("b", "ms", 1)], ["a/x", "b/y"])).toBe("");   // two units: none written
    expect(timeUnitOf([run("a", null, 1), run("b", "ms", 1)], ["a/x"])).toBe("s");
  });
});

describe("a report's time axis is the app's", () => {
  it("the page's clockTicks and the app's say the same for a clock's time", async () => {
    const { clockTicks } = await import("./chartUtil");
    const js = (await import("../../../backend/app/report_assets/viewer.js?raw")).default as string;
    const body = js.slice(js.indexOf("function isClock"), js.indexOf("// end of clockTicks"));
    const page = new Function(`${body}; return clockTicks;`)() as (s: number[]) => string[] | null;
    const t = 1793698260;
    for (const s of [[t, t + 5, t + 10], [t, t + 0.2, t + 0.4], [t + 0.01, t + 0.02], [t - 40000, t, t + 40000], [0, 20, 40], [], [t]]) expect(page(s)).toEqual(clockTicks(s, "s"));
  });
});
