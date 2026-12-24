import { describe, expect, it } from "vitest";
import { translate, type TFn } from "../i18n";
import { bestOfNew, noneNew, onWhat, roundsText, sentenceText, stem } from "./stripText";
import type { Chip, ComputedOn } from "./stripApi";

const t: TFn = (k, v) => translate("en", k, v);
const plain = (s: string) => s.replace(/[\u2066-\u2069]/g, "");
const on = (x: Partial<ComputedOn>): ComputedOn => ({ rounds: [], not_counted: [], cut: [], runs: 0, ...x });

describe("the strip's sentence", () => {
  it("shows rounds as the server does", () => {
    expect(roundsText([1, 2, 3, 4, 5, 9, 10])).toBe("1-5, 9, 10");
    expect(roundsText([2, 1])).toBe("1, 2");
  });
  it("says back, failed, what is not counted and every cut", () => {
    const x = on({ rounds: [2, 3], not_counted: [1], sent: 44, back: 40, failed: 3, not_run: 1, runs: 38, cut: [{ code: "again", n: 1 }, { code: "where", n: 1, expr: "az < 85" }] });
    expect(plain(sentenceText(t, x, false))).toBe("Computed on rounds 2, 3. 40 of 44 runs came back, 3 failed, 1 did not run. Round 1 is not counted. In the calculation: 38; out of it: "
      + "1 run replaced by a newer result; 1 out by: keep runs where az < 85.");
  });
  it("shortens itself with many rounds, and names the tables", () => {
    expect(plain(onWhat(t, on({ rounds: [1, 2, 3, 4, 5, 9, 10], not_counted: [6, 7, 8, 11, 12] }), true))).toBe("7 of 12 rounds (1-5, 9, 10)");
    expect(plain(onWhat(t, on({ rounds: [1, 2], tables: [{ id: "a", name: "old_runs", rows: 3 }] }), false))).toBe("rounds 1, 2 and old_runs");
    expect(plain(sentenceText(t, on({ rows: 600, no_result: 0, tables: [{ id: "a", name: "A.csv", rows: 300 }, { id: "b", name: "B.csv", rows: 300 }] }), false)))
      .toBe("Computed on A and B. 600 rows read.");
  });
  it("a table is called without its extension", () => expect(stem("design_A.csv")).toBe("design_A"));
});

describe("a joined table's best", () => {
  const t: TFn = (k, v) => translate("en", k, v), chip = (p: Partial<Chip>) => ({ table: "old", runs: 4, best: { values: {}, goal: 15.4 }, ...p }) as Chip;
  it("is of its new rows; with none, it is said why instead (it was: best of its 0 new rows)", () => {
    expect([bestOfNew(t, chip({ new: 2 })), noneNew(t, chip({ new: 2 }))]).toEqual(["best of its 2 new rows", ""]);
    expect([bestOfNew(t, chip({ new: 0, all_ran: true })), noneNew(t, chip({ new: 0, all_ran: true }))]).toEqual(["", "all its rows ran in the rounds too"]);
    expect(noneNew(t, chip({ new: 0, all_ran: false }))).toBe("none of its rows is in the calculation");
    expect(noneNew(t, chip({}))).toBe("");
  });
});
