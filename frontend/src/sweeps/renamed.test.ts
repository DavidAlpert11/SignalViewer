import { describe, expect, it } from "vitest";
import { emptyQuestion, emptyView } from "./model";
import { changedNames, renamed } from "./renamed";
import type { SweepOpened } from "./api";
import { renameColumn } from "./setup";
import type { Study } from "./state";
import type { Study as StudyFile } from "./studyTypes";

const col = (name: string, role: string) => ({ name, role, scale: "linear", kind: "number" });
const study = () => ({ columns: [col("mass", "param"), col("angle", "param"), col("miss", "output")], rows: 3, head: [],
  question: { ...emptyQuestion(), derived: [{ name: "x", expr: "mass * 2" }], conditions: [{ column: "miss", op: "<=", value: 15 }] },
  view: { ...emptyView(), axes: ["mass", "miss"], filters: { mass: { kind: "ranges", ranges: [[1, 2]] } }, rerun: [1], rerunIds: ["mass=3|angle=13"] } }) as unknown as Study;
const read = (...names: string[]) => ({ rows: 4, head: [], seconds: 0, columns: names.map((n) => col(n, "output")) }) as unknown as SweepOpened;

describe("a rename reaches the open table at once, and so does its Undo", () => {
  it("names what changed by what the program calls it", () => {
    expect(changedNames({}, { mass: "payload" })).toEqual({ mass: "payload" });
    expect(changedNames({ mass: "payload" }, {})).toEqual({ payload: "mass" });
    expect(changedNames({ mass: "payload" }, { mass: "load" })).toEqual({ payload: "load" });
  });
  it("keeps the roles, the picture, the formulas and the ticks - and Undo gives back the same", () => {
    const n = renamed(study(), read("payload", "angle", "miss"), { mass: "payload" });
    expect(n.columns.map((c) => [c.name, c.role])).toEqual([["payload", "param"], ["angle", "param"], ["miss", "output"]]);
    expect([n.view.axes, Object.keys(n.view.filters), n.view.rerunIds, (n.question.derived[0] as { expr: string }).expr]).toEqual([["payload", "miss"], ["payload"], ["payload=3|angle=13"], "payload * 2"]);
    const back = renamed(n, read("mass", "angle", "miss"), { payload: "mass" });
    expect([back.question, back.view]).toEqual([study().question, study().view]);
  });
  it("leaves a table whose file keeps the program's names as it is", () => {
    expect(renamed(study(), read("mass", "angle", "miss"), { mass: "payload" }).view.axes).toEqual(["mass", "miss"]);
  });
});

describe("what is kept by its values keeps them under a column's new name (a third signer: the choice was dropped)", () => {
  const made = (angle: string) => ({ version: 1, name: "g", shared: [{ name: angle }], search: { params: { [angle]: { text: "1, 2" } } },
    tables: [{ id: "T1", paths: [], roles: { miss: "output" }, constraints: [], objective: { expr: "miss", sense: "min" } }],
    next: { strategy: "near", around: { of: { [angle]: 2 }, not: [angle] }, edited_runs: { round: 2, set: { 9: { [angle]: 42 } }, add: [{ values: { [angle]: 7 } }] }, manual: { envelope: { [angle]: "1:3" } }, not_typed: { round: 1, values: { [angle]: "1" } } },
    chosen: { set: { [angle]: 2 }, why: "angle is calm", when: "x", goal: 1, best: { set: { [angle]: 1 }, goal: 0 } }, recordings: [{ id: "1/1", run: 1, values: { [angle]: 2 }, scenario: { wind: 5 }, before: { miss: 1 }, files: [] }],
    history: [{ round: 1, proposals: [{ run_id: "a", table: "T1", values: { angle: 1 }, state: "done" }] }] }) as unknown as StudyFile;
  it("the choice with its reason, the recordings, the next round as it was changed", () => {
    const { tables, ...rest } = renameColumn(made("angle"), "angle", "tilt [deg]"), { tables: _t, ...want } = made("tilt [deg]");
    expect(rest).toEqual(want);
    expect(tables[0].rename).toEqual({ angle: "tilt [deg]" });
  });
});
