import { describe, expect, it } from "vitest";
import { markOf, placeOf, standsSaid, starUnder, type Conclusion } from "./conclusion";
import { translate, type TFn } from "../i18n";
import type { Concluded } from "./model";

const t: TFn = (k, v) => translate("en", k, v);
const place = (n: number) => ({ n, set: n }) as never;
const at = (value: number, star: boolean, second: boolean) => ({ value, chosen: null, places: [{ run: true, goal: 15, holds: star }, { run: true, goal: 37, holds: second }] });
const of = (values: unknown[], each: unknown[]) => ({ places: [place(1), place(2)], assumptions: [{ column: "payload", assumed: 100, hurts: 120, damage: [1, 20], values, each }] }) as unknown as Conclusion;
const worse = { code: "assume_worse", args: { column: "payload", value: 120, goal: "miss", then: 15, n: "*" }, text: "" };
const breaks2 = { code: "assume_breaks", args: { column: "payload", value: 120, goal: "miss", then: 37, n: 2 }, text: "" };

describe("what is said under the star (W7)", () => {
  it("another place that breaks there says nothing of the star", () => {
    const text = starUnder(t, of([at(80, true, true), at(120, true, false)], [worse, breaks2]));
    expect(text).not.toContain("Over the limit");
    expect(text.replace(/[\u2066-\u2069]/g, "")).toBe("If payload is 120, ★ gives miss 15, still within the limits.");
  });
  it("the star's own break is said, also at a value that hurts others less", () => {
    expect(starUnder(t, of([at(80, false, true), at(120, true, false)], [worse, breaks2])).replace(/[\u2066-\u2069]/g, "")).toBe("Over the limit if payload is 80.");
  });
});

describe("a best that is not final (the server's `n`: \"open\")", () => {
  const c = { ...of([], []), head: { state: "missing" } } as unknown as Conclusion;
  it("its sentence finds its place, whose mark is an empty circle - never the raw name", () => {
    const x = { code: "assume_breaks", args: { n: "open", then: 37.85 }, text: "" };
    const p = placeOf(c, x)!;
    expect(p.n).toBe(1);
    expect(markOf(c, p.set, p.n)).toBe("○");
    expect(markOf({ ...c, head: { state: "ok" } } as Conclusion, p.set, p.n)).toBe("★");
  });
  it("a neighbour that came back without a result was run: the list says it as the headline does", () => {
    const short = { code: "sure_1", args: { items: [{ code: "nb_blank_1", args: {}, text: "" }] }, text: "" };
    const text = standsSaid(t, { short });
    expect(text).toBe("1 neighbour: 1 without a result");
  });
});

describe("how sure, counted one way (RES-1 A5)", () => {
  const item = (code: string, k?: number): Concluded => ({ code, args: k === undefined ? { lim: "one" } : { k, lim: "one" } as Concluded["args"], text: "" });
  it("says what met, what broke and what was not run", () => {
    const x: Concluded = { code: "sure", args: { all: 4, items: [item("nb_ran_fail_1"), item("nb_unrun", 3)] }, text: "" };
    expect(standsSaid(t, { short: x })).toBe("4 neighbours: 1 ran and breaks the limit, 3 not run yet");
  });
  it("in Hebrew too", () => {
    const he: TFn = (k, v) => translate("he", k, v);
    const x: Concluded = { code: "sure", args: { all: 4, items: [item("nb_all")] }, text: "" };
    expect(standsSaid(he, { short: x }).replace(/[\u2066-\u2069]/g, "")).toBe("4 שכנים: כולם בתוך הגבול");
  });
});
