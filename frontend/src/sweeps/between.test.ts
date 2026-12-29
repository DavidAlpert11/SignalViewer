import { describe, expect, it } from "vitest";
import { searchedAs, shutIn } from "./between";
import type { Study } from "./studyTypes";

describe("how an input's values are searched (RES-1 A1)", () => {
  it("a list at its values only, until between is said", () => {
    expect(searchedAs("0.2, 1")).toMatchObject({ kind: "list", n: 2, between: false, lo: 0.2, hi: 1, whole: false });
    expect(searchedAs("10, 1, 5", true)).toMatchObject({ kind: "list", between: true, whole: true, lo: 1, hi: 10 });
  });
  it("a range between its values, from its first to its last", () => {
    expect(searchedAs("0.5:0.5:2")).toMatchObject({ kind: "range", n: 4, lo: 0.5, hi: 2, between: true, whole: false });
    expect(searchedAs("1:1:9")).toMatchObject({ kind: "range", whole: true });
    expect(searchedAs("log 1:100")).toMatchObject({ kind: "range", n: null, lo: 1, hi: 100 });
  });
  it("says nothing of a single value or of words", () => {
    expect(searchedAs("3")).toBeNull();
    expect(searchedAs("soft, hard")).toBeNull();
  });
  it("names the parameters the search is shut in by", () => {
    const s = { shared: [{ name: "kd" }, { name: "kp" }, { name: "a" }], search: { params: { kd: { text: "0.2, 1" }, kp: { text: "0.5:0.5:2" }, a: { text: "1, 2", between: true } } } } as unknown as Study;
    expect(shutIn(s)).toEqual([{ name: "kd", values: [0.2, 1] }]);
  });
});
