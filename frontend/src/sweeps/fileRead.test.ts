import { describe, expect, it } from "vitest";
import { translate } from "../i18n";
import type { SweepOpened } from "./api";
import { rowsOf, rowsSaid } from "./fileRead";
import { onlyInSaid } from "./onlyIn";
import { refusedText } from "./refused";
import { savedNow } from "./renamed";
import type { SavedStudy } from "./state";

const t = ((k: Parameters<typeof translate>[1], p?: Record<string, string | number>) => translate("en", k, p)) as Parameters<typeof onlyInSaid>[0];

describe("how a file is read, by hand", () => {
  it("rows are typed as people write them", () => {
    expect(rowsOf("21, 30-32; 7 x")).toEqual([7, 21, 30, 31, 32]);
    expect(rowsSaid([7, 21, 30, 31, 32])).toBe("7, 21, 30-32");
    expect(rowsOf(rowsSaid([1, 2, 5]))).toEqual([1, 2, 5]);
    expect(rowsOf("")).toEqual([]);
  });
  it("many columns that only one table has are one line with their count", () => {
    const xs = Array.from({ length: 54 }, (_, i) => ({ column: `T${i}`, tables: ["b.csv"] }));
    expect(onlyInSaid(t, xs)).toBe("54 columns are only in b: T0, T1, T2…");
    expect(onlyInSaid(t, xs.slice(0, 2))).toBe("T0 is only in b \u00b7 T1 is only in b");
  });
  it("a refusal keeps what it says, in the page's words", () => {
    expect(refusedText("en", "This file is not a table: it is a web page. Open a CSV or an Excel file with the names of the columns in one row and a run in each row under it.")).toContain("it is a web page.");
    expect(refusedText("en", "line 3 has 4 values")).toBe("line 3 has 4 values");
  });
  it("a study saved when the second column was force.1 opens under the names of now", () => {
    const names = ["Kp", "force", "force.1"];
    const saved = { columns: names.map((name) => ({ name, role: "output" })), view: { axes: ["Kp", "force.1"] }, question: { goals: [], active: 0, goal: { column: "force.1", direction: "min" }, conditions: [{ column: "force", op: "<=", value: 3 }], derived: [{ name: "d", expr: 'col("force.1") * 2' }] } } as unknown as SavedStudy;
    const r = { columns: ["Kp", "force (column 2)", "force (column 3)"].map((name) => ({ name })), was: { force: "force (column 2)", "force.1": "force (column 3)" } } as unknown as SweepOpened;
    const now = savedNow(saved, r);
    expect(now.question.goal?.column).toBe("force (column 3)");
    expect(now.question.conditions[0].column).toBe("force (column 2)");
    expect(now.columns.map((c) => c.name)).toEqual(["Kp", "force (column 2)", "force (column 3)"]);
    expect(JSON.stringify(now.question.derived)).toContain("force (column 3)");
    expect(savedNow(saved, { ...r, was: undefined })).toBe(saved);
  });
});
