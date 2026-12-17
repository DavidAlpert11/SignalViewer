import { describe, expect, it } from "vitest";
import { fuzzyQuery, fuzzyScore, fuzzyText, tieredSort } from "./fuzzy";

describe("tieredSort (the command palette)", () => {
  const items = ["Open a template or collection…", "ATT.Roll", "ATT.DesRoll", "Speed"];
  it("keeps only the exact matches when there are any", () => {
    expect(tieredSort(items, (x) => x, "roll")).toEqual(["ATT.Roll", "ATT.DesRoll"]);
  });
  it("falls back to approximate matches", () => {
    expect(tieredSort(items, (x) => x, "spd")).toEqual(["Speed"]);
    expect(tieredSort(items, (x) => x, "sepeed")).toEqual(["Speed"]);
  });
  it("an empty query lists everything in order", () => {
    expect(tieredSort(items, (x) => x, " ")).toEqual(items);
  });
});

describe("fuzzyScore on a prepared text (BC2: Ctrl+K prepares each signal once)", () => {
  it("scores the same as on the raw text", () => {
    const texts = ["ATT.Roll", "rec_b.csv / RPM", "Battery voltage", "GPS_Alt (m)", ""];
    for (const raw of texts) for (const q of ["roll", "att r", "bv", "rpm", "x", "", "gps alt"])
      expect(fuzzyScore(fuzzyText(raw), fuzzyQuery(q))).toBe(fuzzyScore(raw, q));
  });
});
