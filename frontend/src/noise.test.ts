/* A difference in the app's words: against the signal's own noise, never a share of its range (noise.ts). */
import { describe, expect, it } from "vitest";
import { en as compareEn } from "./i18n/compare";
import { bucketOf, noiseText, rankOf, timesText, type NoiseVerdict } from "./noise";

const en = compareEn as Record<string, string>;
const t = (k: string, p?: Record<string, string | number>) => (en[k] ?? k).replace(/\{(\w+)\}/g, (_, n: string) => String(p?.[n] ?? ""));
const say = (v: NoiseVerdict | null, full = false) => noiseText(t as never, "en", v, full).replace(/[\u2066-\u2069]/g, "");

describe("a difference against its own noise", () => {
  it("how many times its noise, at the digits a noise is known to", () => {
    expect(say({ verdict: "different", why: "noise", times: 12.34, of: "noise" })).toBe("12 × its noise");
    expect(say({ verdict: "different", why: "noise", times: 0.312, of: "noise" })).toBe("0.31 × its noise");
    expect(timesText(6812, "en")).toBe("6,800");
  });
  it("a noise-free pair has no noise to count in", () => expect(say({ verdict: "different", why: "digits", times: 40, of: "digits" })).toBe("beyond its digits"));
  it("cannot tell is short in the row and gives its reason in full", () => {
    expect(say({ verdict: "unknown", why: "short" })).toBe("cannot tell");
    expect(say({ verdict: "unknown", why: "short" }, true)).toContain("too few samples");
    expect(say(null)).toBe("cannot tell");
  });
  it("two runs of nothing but noise are not simply the same", () =>
    expect(say({ verdict: "same", why: "level" })).toBe("only noise, at one level"));
  it("with several runs, how far the others are from each other", () => {
    expect(say({ verdict: "usual", why: "noise", times: 30, of: "noise", repeats: { times: 1.1, limit: 4.6, n: 5 } }, true))
      .toBe("30 × its noise · 1.1 × what the other 5 runs differ by among themselves");
  });
  it("CMP-1: a delay is said by itself, and missing data is never the same", () => {
    const late: NoiseVerdict = { verdict: "different", why: "noise", times: 300, of: "noise", delay: { later: 0.5, uncertainty: 0.0021, left: { verdict: "same", why: "noise" } } };
    expect(say(late)).toBe("0.5 s later");
    expect(say(late, true)).toBe("0.5 s later (± 0.0021) · otherwise the same");
    expect(say({ ...late, delay: { later: -0.5, uncertainty: 0.0021, left: { verdict: "different", why: "noise", times: 8, of: "noise" } } }, true)).toBe("0.5 s earlier (± 0.0021) · lined up: 8 × its noise");
    const gone: NoiseVerdict = { verdict: "unknown", why: "missing", missing: 20.05 };
    expect([say(gone), say(gone, true), bucketOf(gone)]).toEqual(["20% missing", "cannot tell: 20% of the time has no data in one of them", "unsure"]);
  });
  it("differences first, then what cannot be told", () => {
    const vs: NoiseVerdict[] = [{ verdict: "same", why: "noise" }, { verdict: "unknown", why: "short" }, { verdict: "different", why: "noise" }];
    expect([...vs].sort((a, b) => rankOf(a) - rankOf(b)).map(bucketOf)).toEqual(["diff", "unsure", "same"]);
  });
});
