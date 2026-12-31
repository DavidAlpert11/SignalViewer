import { describe, expect, it } from "vitest";
import { crossText, curtainByItself, peakText, saidHeights } from "./heights";
import { endUp } from "./outcomes";

const plain = (s: string) => s.replace(/[\u2066-\u2069\u200e\u200f]/g, "");

describe("M1: heights at a glance", () => {
  it("the curtain by itself: free of what left the ground, and from the side; never of a car or a boat, from above, or on the object", () => {
    expect(curtainByItself("drone", true, "angle", false)).toBe(true);
    expect(curtainByItself("aircraft", false, "angle", false)).toBe(false);
    expect(curtainByItself("aircraft", false, "side", false)).toBe(true);
    for (const seen of ["angle", "above", "side"] as const) for (const k of ["vehicle", "ship"]) expect(curtainByItself(k, true, seen, false)).toBe(false);
    expect(curtainByItself("drone", true, "above", false)).toBe(false);
    expect(curtainByItself("drone", true, "angle", true)).toBe(false);
  });
  it("the highest point says above what; over heights kilometres apart it is about", () => {
    const p = { id: "a", t: 0, lat: 0, lon: 0, h: -157.2, over: 41.7, step: 139 };
    expect(plain(peakText(p, false, "en"))).toBe("Highest: 42 m above the ground");
    expect(plain(peakText({ ...p, step: 3700 }, false, "en"))).toBe("Highest: \u2248 42 m above the ground");
    expect(plain(peakText({ ...p, step: null }, true, "en"))).toBe("Highest: 42 m above level 0");
    expect(plain(peakText(p, false, "he"))).toContain("מעל הקרקע");
  });
  it("where two cross: the upper over the lower, and how many crossings have no words", () => {
    const c = { lat: 0, lon: 0, of: [{ id: "a", h: 300, over: 500 }, { id: "b", h: 200, over: 400 }], step: 139 }, name = (id: string) => ({ a: "truth", b: "other" })[id]!;
    expect(plain(crossText(c, name, false, 0, "en"))).toBe("truth · 500 m\nother · 400 m above the ground");
    expect(plain(crossText(c, name, false, 3, "en")).split("\n")[2]).toBe("+3 more crossings");
    expect(plain(crossText({ ...c, of: c.of.map((q) => ({ ...q, over: null })) }, name, false, 0, "en"))).toBe("truth · 300 m\nother · 200 m above the sea");
    expect(plain(crossText({ ...c, of: [{ id: "a", h: 300, over: 23 }, { id: "b", h: 200, over: -77 }] }, name, false, 0, "en"))).toBe("truth · 300 m\nother · 200 m above the sea");      // never "-77 m above the ground"
  });
  it("the end in the air says how high over the ground it was, where the ground is known", () => {
    const said = (...a: Parameters<typeof endUp>) => plain(endUp(...a)).replace("The recording ends here, ", "");
    expect(said(500, -213, 139, -120, "en")).toBe("713 m above the ground"); expect(said(-174.5, -215.9, 139, 41, "en")).toBe("41 m above the ground");
    expect(said(500, 100, 3700, 5, "en")).toBe("≈ 400 m above the ground");
    for (const g of [undefined, NaN, 90]) expect(said(50, g, null, 41, "en")).toBe("41 m up");
  });
  it("in Hebrew the name stands on the right and the number beside its unit", () => {
    const c = { lat: 0, lon: 0, of: [{ id: "a", h: 300, over: 500 }, { id: "b", h: 200, over: 400 }], step: 139 };
    const [up, low] = crossText(c, (id) => ({ a: "truth", b: "other" })[id]!, false, 0, "he").split("\n"), back = (x: string) => [...x].reverse().join("");
    expect(up).toBe(`${back("מ׳")} 500 · truth`);
    expect(low).toBe(`${back("מ׳ מעל הקרקע")} 400 · other`);
  });
  it("the number of the plot, and above what - two of them above one thing (the GNC example: 41 m above the start, not -174.5)", () => {
    const six = { alt: -174.5, rec: 41.45, ref: "home" as const }, ins = { alt: -174.9, rec: 41.1, ref: "home" as const };
    expect(saidHeights(six)).toEqual([{ v: 41.45, ref: "home" }]);
    expect(saidHeights(six, ins)).toEqual([{ v: 41.45, ref: "home" }, { v: 41.1, ref: "home" }]);
    const sea = { alt: 300, rec: 300, ref: "msl" as const };
    expect(saidHeights(six, sea)).toEqual([{ v: -174.5, ref: "msl" }, { v: 300, ref: "msl" }]);               // not above one thing: the sea for both
    expect(saidHeights(six, { alt: -100, rec: 41.45, ref: "home" as const }).map((x) => x.ref)).toEqual(["msl", "msl"]);      // two starts 75 m apart
    expect(saidHeights({ alt: 60, rec: 10, ref: "agl" as const }, { alt: 90, rec: 10, ref: "agl" as const }).map((x) => x.v)).toEqual([60, 90]);
    expect(saidHeights({ alt: -213, rec: null, ref: "msl" as const })).toEqual([{ v: -213, ref: "msl" }]);      // no height recorded: where it is drawn
  });
});
