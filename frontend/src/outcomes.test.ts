import { describe, expect, it, vi } from "vitest";
vi.mock("./api", async (real) => ({ ...(await real<object>()), api: {} }));
import type { Outcomes } from "./api";
import { tagText } from "./components/globe/outcomes";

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
