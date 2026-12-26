import { describe, expect, it } from "vitest";
import { openOf, wireAnswers, corrected, EMPTY_LINE } from "./startLine";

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
  it("an assumption of several values waits for the one it is planned by, and sends it", () => {
    const a = { kind: "assume" as const, values: "80, 100", count: 2 };
    expect(openOf("payload", a, true)).toBe("assumed");
    expect(openOf("payload", { ...a, assumed: "80" }, true)).toBe("");
    expect(openOf("payload", { kind: "assume" }, true)).toBe("");
    expect(wireAnswers(["payload"], { payload: { ...a, assumed: "80" } })).toEqual({ payload: { role: "assume", values: "80, 100", assumed: "80" } });
  });
  it("one that stays is sent with no answer, so its one value of the line is kept", () => {
    expect(wireAnswers(["a", "b", "c"], { a: { kind: "stays" }, b: { kind: "hold", values: " 0, 5 ", count: 2 } }))
      .toEqual({ a: {}, b: { role: "hold", values: "0, 5" }, c: {} });
  });
});

describe("an input named after its values were typed (L3)", () => {
  it("takes them with it, and a name that has its own keeps its own", () => {
    const st = { ...EMPTY_LINE, answers: { input_1: { values: "20 to 80 step 10", kind: "param" as const, count: 7 }, wind: { kind: "hold" as const } } };
    const out = corrected(st, 3, "input_1", { meaning: "input", name: "azimuth" });
    expect(out.fixes[3]).toEqual({ i: 3, meaning: "input", name: "azimuth" });
    expect(out.answers).toEqual({ azimuth: { values: "20 to 80 step 10", kind: "param", count: 7 }, wind: { kind: "hold" } });
    expect(corrected(st, 3, "input_1", { meaning: "input", name: "wind" }).answers.wind).toEqual({ kind: "hold" });
    expect(corrected(st, 4, "", { meaning: "fixed" }).answers).toEqual(st.answers);
  });
});
