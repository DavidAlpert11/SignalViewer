/* MS-1: the small pieces of the page's side of a change in the middle of a study. */
import { describe, expect, it } from "vitest";
import { emptyColumns, namesShort } from "./api";
import { roundsText, typed } from "./midStudy";

describe("MS-1", () => {
  it("names the empty columns of a table (no value in any run)", () => {
    const cols = [{ name: "Kp", distinct: 3, missing: 0 }, { name: "notes", distinct: 0, missing: 27 }, { name: "column 5", distinct: 0, missing: 27 },
      { name: "late", distinct: 2, missing: 25 }];
    expect(emptyColumns(cols)).toEqual(["notes", "column 5"]);
    expect(emptyColumns([{ name: "x", distinct: 0, missing: 0 }])).toEqual([]);          // a table of no rows: nothing to say
    expect(namesShort(["a", "b", "c"], 2)).toBe("a, b, +1");
  });
  it("says rounds as ranges", () => {
    expect(roundsText([1, 2, 3, 5])).toBe("1-3, 5");
    expect(roundsText([4])).toBe("4");
    expect(roundsText([])).toBe("");
    expect([typed(" 0 "), typed("calm"), typed("")]).toEqual([0, "calm", null]);
  });
});
