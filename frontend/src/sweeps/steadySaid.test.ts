import { describe, expect, it } from "vitest";
import { changeSaid, setSaid } from "./steadySaid";

describe("is it steady, in words", () => {
  it("a change says its side and its share; of 0 there is no share", () => {
    expect(changeSaid(4, 96)).toBe("+4 (4.2%)");
    expect(changeSaid(-0.05, 1)).toBe("−0.05 (5%)");
    expect(changeSaid(0.5, 0)).toBe("+0.5");
  });
  it("a combination is one text, words too", () => { expect(setSaid({ mode: "soft", angle: 28.5 })).toBe("mode soft, angle 28.5"); });
});
