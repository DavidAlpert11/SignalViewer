import { describe, expect, it, vi } from "vitest";
vi.mock("./api", async (real) => ({ ...(await real<object>()), api: {} }));
import type { Outcomes } from "./api";
import { spread, tagText } from "./components/globe/outcomes";

type P = Outcomes["points"][number];
const p = (more: Partial<P>): P => ({ id: "w", k: 3, lat: 32, lon: 35, state: "reached", pass: 4, t: 80, ...more });

describe("PT-1: what a point on the map says", () => {
  it("is its number until it is behind, then what became of it", () => {
    expect(tagText(3, true, p({}), 40, "en")).toEqual({ text: "3", missed: false });
    expect(tagText(3, true, p({}), 80, "en").text).toBe("3 ✓");
    expect(tagText(3, true, p({ last: true }), null, "en").text).toBe("⚑ 3 ✓");
  });
  it("a missed one has its distance, one still on the way has no verdict", () => {
    const m = tagText(3, true, p({ state: "missed", pass: 150 }), null, "en");
    expect(m.missed).toBe(true); expect(m.text).toMatch(/^3 · 150\sm$/);
    expect(tagText(3, true, p({ state: "open", pass: 900 }), null, "en")).toEqual({ text: "3", missed: false });
    expect(tagText(3, true, null, null, "en").text).toBe("3");
  });
  it("a target says how near", () => {
    expect(tagText(1, false, p({ target: true, pass: 12 }), null, "en").text).toMatch(/^12\sm$/);
    expect(tagText(1, false, p({ target: true, pass: 12 }), 10, "en").text).toBe("");
  });
});

describe("PT-1: the tags keep off each other", () => {
  it("a tag at the same place takes another side, one alone stands under its point", () => {
    const one = { x: 100, y: 100, w: 40 }, got = spread([one, one, one, { x: 400, y: 100, w: 40 }, null]);
    expect(got[0]).toEqual({ dx: 0, dy: 14 }); expect(got[3]).toEqual({ dx: 0, dy: 14 });
    for (const [a, b] of [[0, 1], [0, 2], [1, 2]]) expect(Math.abs(got[a].dx - got[b].dx) > 40 || Math.abs(got[a].dy - got[b].dy) > 17).toBe(true);
  });
});
