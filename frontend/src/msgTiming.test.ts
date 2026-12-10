import { describe, expect, it } from "vitest";
import { fmtDt, timingWords } from "./msgTiming";
import { translate } from "./i18n";

const tr = (k: string, v: Record<string, string | number> = {}) => translate("en", k as never, v);

describe("message timing in words (MS-T)", () => {
  it("formats times in the unit an engineer reads", () => {
    expect(fmtDt(0.02)).toBe("20 ms");
    expect(fmtDt(2.5e-5)).toBe("25 µs");
    expect(fmtDt(1.5)).toBe("1.5 s");
  });
  it("says one rate with its jitter and the messages lost", () => {
    const w = timingWords({ n: 1000, kind: "one", period: 0.02, jitter: 0.0003, lost: { gaps: 3, messages: 78 } }, tr);
    expect(w).toContain("20 ms");
    expect(w).toContain("300 µs");
    expect(w).toContain("78");
  });
  it("says bursts and two rates apart", () => {
    expect(timingWords({ n: 1000, kind: "bursts", burst: { size: 5, inside: 0.002, every: 0.108 } }, tr)).toContain("5");
    const two = timingWords({ n: 1000, kind: "two", modes: [{ at: 0.1, share: 0.5, jitter: 0 }, { at: 0.02, share: 0.5, jitter: 0 }] }, tr);
    expect(two.indexOf("20 ms")).toBeLessThan(two.indexOf("100 ms"));
    expect(timingWords(undefined, tr)).toBe("");
  });
});
