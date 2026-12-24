import { describe, expect, it } from "vitest";
import { addRun, cellValue, offOf, removeRun, setCell, tick, writeEdits } from "./runEdits";
import { newSetupStudy } from "./setup";
import type { RoundRow, RoundTable, Study } from "./studyTypes";

const row = (n: number, a: number, more: Partial<RoundRow> = {}): RoundRow => ({ n, table: "T1", values: { a, wind: 0 }, ...more });
/** Round 2, runs 9-11 proposed. */
const table = (more: Partial<RoundTable> = {}): RoundTable => ({ view: "next", kind: "new", round: 2, total: 3, shown: 3, offset: 0, last: 11, rows: [row(9, 1), row(10, 2), row(11, 3)],
  columns: [], tables: [], error: "", proposal: "p1", editable: true, cap: 2000, stale: 0, problems: [], problem_count: 0, counts: { runs: 3, sets: 3, changed: 0, added: 0, off: 0 }, ...more });
const edits = (s: Study) => s.next?.edited_runs;

describe("the user's changes to a round (RN-2)", () => {
  it("a cell as typed", () => {
    expect([cellValue(" 42 "), cellValue("1e-3"), cellValue("calm"), cellValue("  "), cellValue("4 2")]).toEqual([42, 0.001, "calm", null, "4 2"]);
  });

  it("a value, by the run's number; back to what was proposed, no change is left", () => {
    const t = table();
    const s = setCell(newSetupStudy("s"), t, t.rows[1], "a", 42);
    expect(edits(s)).toEqual({ round: 2, proposal: "p1", set: { "10": { a: 42 } } });
    const back = setCell(s, t, row(10, 42, { changed: ["a"], was: { a: 2 } }), "a", 2);
    expect(edits(back)).toBeUndefined();
    expect("edited_runs" in back.next!).toBe(false);
  });

  it("a run that a round not counted ran already is off by itself: its tick is what is kept (K7)", () => {
    const t = table({ rows: [row(9, 1), row(10, 2, { ran: 1 }), row(11, 3)] });
    let s = tick(newSetupStudy("s"), t, 9, false);
    expect([...offOf(s, t)].sort()).toEqual([10, 9]);
    s = tick(s, t, 10, true);
    expect([edits(s)?.on, edits(s)?.off, [...offOf(s, t)]]).toEqual([[10], [9], [9]]);
    s = tick(tick(s, t, 10, false), t, 9, true);
    expect([edits(s), [...offOf(s, t)]]).toEqual([undefined, [10]]);
  });

  it("runs unticked and ticked again", () => {
    const t = table();
    let s = tick(tick(newSetupStudy("s"), t, 11, false), t, 9, false);
    expect(edits(s)?.off).toEqual([9, 11]);
    s = tick(s, t, 9, true);
    expect(edits(s)?.off).toEqual([11]);
  });

  it("runs added after the proposed ones, changed and taken away", () => {
    const t = table();
    let s = addRun(newSetupStudy("s"), t, t.rows[0]);
    s = addRun(s, t);
    s = setCell(s, t, row(13, 0, { added: true, values: {} }), "a", 7);
    expect(edits(s)?.add).toEqual([{ values: { a: 1, wind: 0 } }, { values: { a: 7 } }]);
    s = tick(s, t, 13, false);
    s = removeRun(s, t, 12);
    expect(edits(s)).toEqual({ round: 2, proposal: "p1", off: [12], add: [{ values: { a: 7 } }] });      // 13 is 12 now
  });

  it("a study of several tables: a copy stays in its run's table", () => {
    const s = addRun(newSetupStudy("s"), table({ tables: ["T1", "T2"] }), row(9, 1, { table: "T2" }));
    expect(edits(s)?.add?.[0].table).toBe("T2");
  });

  it("changes of another proposal are not carried into this one", () => {
    const s = setCell(newSetupStudy("s"), table(), row(9, 1), "a", 5);
    expect(edits(tick(s, table({ proposal: "p2" }), 10, false))).toEqual({ round: 2, proposal: "p2", off: [10] });
    expect(edits(writeEdits(s, null))).toBeUndefined();
  });
});
