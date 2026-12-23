import { describe, expect, it } from "vitest";
import { studyTableRoles } from "./tableRoles";
import type { Study } from "./studyTypes";

const col = (name: string, role = "param", kind = "number") => ({ name, kind, role }) as never;
const study = (p: Partial<Study> = {}): Study => ({ version: 1, tables: [{ id: "T1", paths: [], roles: {} }], shared: [{ name: "Kp" }], launcher: { submit: ["a.exe"] }, ...p }) as Study;

describe("what a column of a study's table is (A3)", () => {
  it("in a study that runs: the study's inputs, numbers are outputs, text and the app's own columns are nothing", () => {
    const s = study({ start: { scenarios: { T1: { wind: [0, 5] } } } });
    const got = studyTableRoles(s, s.tables[0], [col("run_id"), col("round"), col("Kp"), col("wind"), col("err"), col("status", "param", "text"),
      col("Kp_returned"), col("matched", "param", "text"), col("state", "hold", "text")]);
    expect(got).toEqual({ run_id: "id", round: "id", Kp: "param", wind: "hold", err: "output", status: "ignore", Kp_returned: "ignore", matched: "ignore", state: "ignore" });
  });

  it("an input added later is a parameter whatever it was guessed; one no longer varied is not an output", () => {
    const s = study({ shared: [{ name: "Kp" }, { name: "Kd" }], tables: [{ id: "T1", paths: [], roles: { Kd: "output", err: "output" } }],
      history: [{ round: 1, date: "", folder: "", proposals: [{ run_id: "a", table: "T1", values: { Kp: 1, Ki: 2 }, reason: "start", state: "done" }] }] });
    const got = studyTableRoles(s, s.tables[0], [col("Kp"), col("Kd", "output"), col("Ki"), col("err", "output")]);
    expect(got).toEqual({ Kp: "param", Kd: "param", Ki: "ignore", err: "output" });
  });

  it("a study made of ready tables keeps what the table says of a column it does not name", () => {
    const s = study({ launcher: undefined, tables: [{ id: "T1", paths: [], roles: { err: "output" }, rename: { kp: "Kp" } }] });
    expect(studyTableRoles(s, s.tables[0], [col("kp", "output"), col("err"), col("wind", "hold"), col("case", "hold", "text")])).toEqual({ kp: "param", err: "output", wind: "hold", case: "hold" });
  });

  it("K: a renamed input is found under the study's name (the final table) and under the program's (a round's file, a table of before)", () => {
    const s = study({ shared: [{ name: "gain" }], tables: [{ id: "T1", paths: [], roles: { err: "output" }, rename: { Kp: "gain" } }],
      history: [{ round: 1, date: "", folder: "", proposals: [{ run_id: "a", table: "T1", values: { Kp: 1, Ki: 2 }, reason: "start", state: "done" }] }] });
    for (const n of ["gain", "Kp"])
      expect(studyTableRoles(s, s.tables[0], [col("run_index"), col(n, "output"), col("Ki"), col("err")])).toEqual({ run_index: "id", [n]: "param", Ki: "ignore", err: "output" });
  });
});
