import { describe, expect, it } from "vitest";
import { samePair } from "./whyDifferent";

describe("whose search and answer it is", () => {
  const x = { a: { set: { kt: 1, mode: "pid" } }, b: { set: { kt: 3, mode: "pid" } } };
  it("the two asked about, in either order", () => {
    expect(samePair([{ kt: 1, mode: "pid" }, { kt: 3, mode: "pid" }], x)).toBe(true);
    expect(samePair([{ kt: 3, mode: "pid" }, { kt: 1, mode: "pid" }], x)).toBe(true);
  });
  it("another pair's is not", () => {
    expect(samePair([{ kt: 1, mode: "pid" }, { kt: 9, mode: "pid" }], x)).toBe(false);
    expect(samePair([{ kt: 1, mode: "pid" }, { kt: 1, mode: "pid" }], x)).toBe(false);
    expect(samePair(undefined, x)).toBe(false);
    expect(samePair([{ kt: 1 }, { kt: 3 }], x)).toBe(false);
  });
});
