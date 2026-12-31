import { describe, expect, it } from "vitest";
import { cleanName, pickLine, shownPlaces, type WhereElse } from "./whereElse";

const place = (r: number, self = false) => ({ rid: "a", sig: "a/x", a: 0, b: 1, r, self });

describe("where else", () => {
  it("filters on the page, the marked place always staying", () => {
    const w: WhereElse = { a: 0, b: 1, r: 0.8, at: 0, places: [place(0.6, true), place(0.9), place(0.7)] };
    expect(shownPlaces(w).map((p) => p.r)).toEqual([0.6, 0.9]);
    expect(shownPlaces({ ...w, r: 0.5 })).toHaveLength(3);
  });
  it("asks about the line under the pointer, else the selected one, else the only one", () => {
    expect(pickLine(["a/x", "a/y"], "a/y", "a/x")).toEqual({ sig: "a/y" });
    expect(pickLine(["a/x", "a/y"], undefined, "a/x")).toEqual({ sig: "a/x" });
    expect(pickLine(["a/x"], "b/z")).toEqual({ sig: "a/x" });
    expect(pickLine(["a/x", "a/y"])).toEqual({ choose: ["a/x", "a/y"] });
  });
  it("keeps a name that can stand inside like()", () => {
    expect(cleanName('  my "knock" {1} ')).toBe("my knock 1");
  });
});
