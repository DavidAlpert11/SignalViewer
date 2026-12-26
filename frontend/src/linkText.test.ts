import { describe, expect, it } from "vitest";
import { pieceOf } from "./i18n/drawn";
import { fmtBytes, linkQuiet, ltr } from "./linkText";

describe("a live link's numbers", () => {
  it("bytes read as B, kB, MB", () => {
    expect(fmtBytes(0, "en")).toBe("0 B");
    expect(fmtBytes(999, "en")).toBe("999 B");
    expect(fmtBytes(19_400, "en")).toBe("19.4 kB");
    expect(fmtBytes(2_500_000, "he")).toBe("2.5 MB");
  });
  it("a value with its unit is isolated left to right", () => {
    expect(ltr("19 kB")).toBe("19 kB");
    expect(pieceOf("19 kB")).toBe("\u206619 kB\u2069");
  });
  it("a link is quiet before its first data and after three seconds without", () => {
    expect(linkQuiet({ sinceData: null })).toBe(true);
    expect(linkQuiet({})).toBe(true);
    expect(linkQuiet({ sinceData: 0.4 })).toBe(false);
    expect(linkQuiet({ sinceData: 5 })).toBe(true);
  });
});
