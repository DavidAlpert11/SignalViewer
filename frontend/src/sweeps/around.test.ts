import { describe, expect, it } from "vitest";
import { aroundBest, isAround, tickInput } from "./around";
import type { Study } from "./studyTypes";

const S = { version: 1, tables: [], next: { strategy: "pool" } } as unknown as Study;
describe("around the best (W4)", () => {
  it("is near, around the best; another way takes it away and keeps what was unticked", () => {
    const on = aroundBest(S, true);
    expect(on.next).toEqual({ strategy: "near", around: { of: "best" } });
    expect(isAround(on)).toBe(true);
    const less = tickInput(on, "gain", false);
    expect(less.next?.around).toEqual({ of: "best", not: ["gain"] });
    expect(aroundBest(less, false).next).toEqual({ strategy: "near", around: { not: ["gain"] } });
    expect(tickInput(less, "gain", true).next?.around).toEqual({ of: "best", not: [] });
    expect(aroundBest(on, false).next).toEqual({ strategy: "near" });
    // the first tick keeps what the server left unticked by itself (a typed list)
    expect(tickInput(on, "dist", false, ["gain"]).next?.around).toEqual({ of: "best", not: ["gain", "dist"] });
    expect(aroundBest(tickInput(on, "gain", true, ["gain"]), false).next?.around).toEqual({ not: [] });
  });
});
