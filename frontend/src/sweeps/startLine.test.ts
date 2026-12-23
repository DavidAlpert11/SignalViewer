import { describe, expect, it } from "vitest";
import { openOf, wireAnswers } from "./startLine";

/* D5: the way on waits for each input of a pasted line until it is said what it is; the app never picks. */
describe("what is open about an input", () => {
  it("in a pasted line every input is asked, until it is chosen, must hold, or stays", () => {
    expect(openOf("wind", undefined, true)).toBe("kind");
    expect(openOf("wind", { kind: "stays" }, true)).toBe("");
    expect(openOf("wind", { kind: "hold" }, true)).toBe("");
    expect(openOf("wind", { kind: "param", values: "20-80", count: null }, true)).toBe("values");
  });
  it("while a command is built only an input of several values is asked", () => {
    expect(openOf("wind", undefined, false)).toBe("");
    expect(openOf("wind", { values: "5", count: 1 }, false)).toBe("");
    expect(openOf("wind", { values: "0, 5", count: 2 }, false)).toBe("kind");
  });
  it("one that stays is sent with no answer, so its one value of the line is kept", () => {
    expect(wireAnswers(["a", "b", "c"], { a: { kind: "stays" }, b: { kind: "hold", values: " 0, 5 ", count: 2 } }))
      .toEqual({ a: {}, b: { role: "hold", values: "0, 5" }, c: {} });
  });
});
