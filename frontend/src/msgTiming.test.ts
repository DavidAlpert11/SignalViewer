import { describe, expect, it } from "vitest";
import { countWords, fmtDt, roleWords, timingWords } from "./msgTiming";
import { ltr, translate } from "./i18n";
import { pieceOf } from "./i18n/drawn";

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

describe("a marked counter and device clock in words (MS6)", () => {
  it("says the messages missing and the clock's delay and drift", () => {
    const w = roleWords({ field: "seq", lost: 4, jumps: 2, repeats: 1 }, { field: "time", tick: 1e-3, delayMax: 0.0042, delaySpread: 1e-3, driftPpm: 20 }, tr);
    expect(w).toContain("seq: 4 missing, 1 repeated");
    expect(w).toContain("4.2 ms");
    expect(w).toContain("20 ppm");
    expect(roleWords(undefined, undefined, tr)).toBe("");
  });
});

describe("one count, one wording (MSG-1)", () => {
  const he = (k: string, v: Record<string, string | number> = {}) => translate("he", k as never, v);
  it("says found, good, bad checksum and broken - the list, step 2 and step 4 alike", () => {
    expect(countWords({ found: 1830, good: 1827, bad: 2, broken: 1 }, tr)).toBe("1830 found: 1827 good, 2 bad checksum, 1 broken");
    expect(countWords({ found: 1830, good: 1827, bad: 2, broken: 1 }, tr, (n) => n.toLocaleString("en"))).toContain("1,830 found");
    expect(countWords({ found: 40, good: 40, bad: 0, broken: 0 }, tr)).toBe("40 messages, all good");
    expect(countWords({ found: 1, good: 1, bad: 0, broken: 0 }, tr)).toBe("1 message, good");
    expect(countWords({ found: 40, good: 40, bad: 0, broken: 0 }, tr, String, 3)).toBe("40 found: 40 good · 3 of types not described");
  });
  it("uses the singular in Hebrew", () => {
    const w = countWords({ found: 12, good: 10, bad: 1, broken: 1 }, he);
    expect(w).toContain("אחת עם checksum שגוי");
    expect(w).toContain("אחת שבורה");
    expect(w).not.toMatch(/1 שבורות|1 עם/);
  });
});

describe("Hebrew: singular forms and left-to-right runs (MSG-1)", () => {
  const he = (k: string, v: Record<string, string | number> = {}) => translate("he", k as never, v);
  it("one gap, one message missing, one repeated", () => {
    const w = timingWords({ n: 1000, kind: "one", period: 0.02, jitter: 0, lost: { gaps: 1, messages: 1 } }, he);
    expect(w).toContain("פער אחד: הודעה אחת חסרה");
    expect(roleWords({ field: "seq", lost: 0, jumps: 0, repeats: 1 }, undefined, he)).toContain("0 חסרות, אחת חוזרת");
    expect(timingWords({ n: 1000, kind: "one", period: 0.02, jitter: 0, lost: { gaps: 4, messages: 4 } }, tr)).toContain("4 gaps: 4 messages missing");
  });
  it("holds hex and names left-to-right inside Hebrew text only", () => {
    expect(ltr("00 04", "he")).toBe("00 04");
    expect(pieceOf("00 04")).toBe("\u206600 04\u2069");
    expect(ltr("00 04", "en")).toBe("00 04");
  });
});
