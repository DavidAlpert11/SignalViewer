import { describe, expect, it } from "vitest";
import { inputNames } from "./commandPresets";
import { addColumns, autoTemplate, columnNames, dropColumn, moveColumn, newSetupStudy, planColumns, readiness, renameColumn, setEnvelope, setMonteCarlo, setPlanRole, type PlanRole } from "./setup";
import type { Study } from "./studyTypes";

const put = (s: Study, name: string, role: PlanRole, text = "") => { s = setPlanRole(s, name, "param"); s = setPlanRole(s, name, role); return text ? setEnvelope(s, name, text) : s; };
const three = () => put(put(put(newSetupStudy("x"), "wind", "hold", "0, 5"), "miss", "output"), "az", "param", "1, 2");

describe("CO-1: the columns are in the user's order", () => {
  it("a new column goes to the end and stays there whatever its role becomes", () => {
    let s = three();
    expect(columnNames(s)).toEqual(["wind", "miss", "az"]);
    for (const r of ["hold", "output", "assume", "option", "ignore", "param"] as PlanRole[]) {
      s = setPlanRole(s, "az", r);
      expect(columnNames(s)).toEqual(["wind", "miss", "az"]);
    }
    expect(inputNames(s)).toEqual(["wind", "az"]);
  });
  it("a study without the field is as it was, and its first edit keeps the order on screen", () => {
    const s = three();
    delete s.column_order;
    expect(planColumns(s).map((c) => c.name)).toEqual(["az", "wind", "miss"]);       // parameters, scenarios, the rest
    expect(setEnvelope(structuredClone(s), "az", "1:3").column_order).toBeUndefined();   // its values are no reason to write it
    expect(columnNames(setPlanRole(structuredClone(s), "az", "output"))).toEqual(["az", "wind", "miss"]);
    expect(columnNames(put(structuredClone(s), "new", "param"))).toEqual(["az", "wind", "miss", "new"]);
  });
  it("names the order does not know come after; one with no column is passed over", () => {
    const s = { ...three(), column_order: ["miss", "gone"] };
    expect(columnNames(s)).toEqual(["miss", "az", "wind"]);
  });
  it("moves one place, renames in place, drops for good, adds a header in its order", () => {
    let s = moveColumn(three(), "az", -1);
    expect(columnNames(s)).toEqual(["wind", "az", "miss"]);
    expect(columnNames(moveColumn(structuredClone(s), "wind", -1))).toEqual(["wind", "az", "miss"]);
    s = renameColumn(s, "az", "azimuth");
    expect(columnNames(s)).toEqual(["wind", "azimuth", "miss"]);
    s = put(dropColumn(s, "wind"), "wind", "param");
    expect(columnNames(s)).toEqual(["azimuth", "miss", "wind"]);                       // added again: a new one
    s = addColumns(s, { out2: "output", kp: "param", miss: "param", gust: "hold" });
    expect(columnNames(s)).toEqual(["azimuth", "miss", "wind", "out2", "kp", "gust"]);
  });
  it("the Monte Carlo seed's row keeps its place too", () => {
    let s = setMonteCarlo(three(), { on: true });
    expect(columnNames(s)).toEqual(["wind", "miss", "az", "seed"]);
    s = put(s, "last", "param");
    expect(columnNames(s)).toEqual(["wind", "miss", "az", "seed", "last"]);
    expect(columnNames(setPlanRole(put(three(), "s2", "param"), "miss", "mc_seed"))).toEqual(["wind", "miss", "az", "s2"]);
  });
});

describe("CO-1: a column with no values is named", () => {
  it("parameters and scenarios", () => {
    const s = put(put(three(), "gust", "hold"), "el", "param");
    expect(readiness(s).noValues).toEqual({ params: ["el"], scenarios: ["gust"] });
    expect(readiness(s).missing).toContain("range");
    expect(readiness(setPlanRole(s, "el", "output")).missing).not.toContain("range");      // a scenario does not stop the round
  });
  it("not a scenario whose values are in the results", () => {
    const s = put(three(), "gust", "hold");
    expect(readiness(s, { scenarios: [{ name: "gust", kind: "number", distinct: 2, values: [0, 1] }] }).noValues.scenarios).toEqual([]);
    const ran = { ...s, history: [{ round: 1, date: "", folder: "", proposals: [{ run_id: "a", table: "T1", values: { az: 1, gust: 3 }, reason: "start", state: "done" }] }] } as Study;
    expect(readiness(ran).noValues.scenarios).toEqual([]);
    expect(readiness({ ...s, tables: [{ ...s.tables[0], paths: ["runs.csv"] }] }).noValues.scenarios).toEqual([]);
  });

  it("K: the parameters file gives a renamed input by the name the program knows", () => {
    const s = { ...three(), tables: three().tables.map((x) => ({ ...x, rename: { azimuth: "az" } })) };
    expect(autoTemplate(s)).toContain(`"azimuth": {{azimuth}}`);
    expect(autoTemplate(s)).not.toContain("{{az}}");
  });
});
