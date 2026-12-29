import { describe, expect, it } from "vitest";
import { inCommand } from "./midStudy";
import { emptyQuestion, newGoal, type GoalVariant, type Question } from "./model";
import { columnNames, dropAllColumns, setMonteCarlo, typedForColumns, wordsOnly, addInput, answerKind, askedKinds, dropColumn, isOwnValues, newSetupStudy, planColumns, readiness, renameColumn, setAssumedValue, setEnvelope, setPlanLimit, setPlanRole, setPrefer, setSource, setLink, planGoal } from "./setup";
import { kindColumns } from "./columnRoles";
import type { Study } from "./studyTypes";
import type { TFn } from "../i18n";
import { en as words } from "../i18n/sweepsColumns";
import { byColumn, goalSaid, goalWords, goodWords } from "./goodWords";
import { pasteColumns } from "./pasteColumns";
import { goalToStudy, studyToGoal } from "./studyRoles";
import { alsoWritten, ownTable } from "./tableRoles";

describe("SF-3: the columns editor", () => {
  it("an input typed by its name is asked about until its kind is said, under any name, and not when it is gone (D5)", () => {
    let s = addInput(addInput(newSetupStudy("x"), "az"), "wind");
    expect(askedKinds(s)).toEqual(["az", "wind"]);
    s = answerKind(s, "az", "param");                        // stays a parameter: answered all the same
    s = renameColumn(s, "wind", "w");
    expect(askedKinds(s)).toEqual(["w"]);
    expect(planColumns(answerKind(structuredClone(s), "w", "hold")).find((c) => c.name === "w")?.role).toBe("hold");
    expect("unanswered" in dropColumn(s, "w")).toBe(false);
  });
  it("words that are not the app's own syntax are no values, and round 1 waits for them", () => {
    expect(["", "20", "1, 2, 8:0.5:10", "50:70", "log 1:100", "range 0:5", "-1:.5:1e1"].map(isOwnValues)).toEqual(Array(7).fill(true));
    expect(["20-80", "20 to 80", "20 עד 80", "20 m", "20 40"].map(isOwnValues)).toEqual(Array(5).fill(false));
    const s = setEnvelope(addInput(newSetupStudy("x"), "az"), "az", "20-80");
    expect(planColumns(s)[0].text).toBe("20-80");
    expect(readiness(s).noValues.params).toEqual(["az"]);
  });
  it("finds the value an input had written in the command", () => {
    expect([["p.exe", "-gain", "0.8"], ["p.exe", "../m.xml:gain", "0.8"], ["p.exe", "--gain=0.8"], ["p.exe", "gain", "{{gain}}"], ["p.exe", "again", "2"]].map((c) => inCommand(c, "gain"))).toEqual(["0.8", "0.8", "0.8", null, null]);
  });
  it("a goal on the table's new columns, and 'any of them', come back from the study as they went in", () => {
    const q = (g: Partial<ReturnType<typeof newGoal>>): Question => ({ ...emptyQuestion(), derived: [{ name: "both", kind: "row", expr: "a + b" }], goals: [{ ...newGoal("1"), ...g }] });
    const there = (x: Question) => { const { patch } = goalToStudy(x); return studyToGoal({ constraints: patch.constraints, objective: patch.objective, aggregate: patch.aggregate, drop: patch.drop }, x).question; };
    const row = there(q({ conditions: [{ column: "both", op: "<=", value: 5, mode: "all" }], optimize: [{ column: "both", direction: "min", weight: 1 }] }));
    expect(row.goals[0].conditions).toEqual([{ column: "both", op: "<=", value: 5, mode: "all" }]);
    expect(row.goals[0].optimize[0].column).toBe("both");
    expect(row.derived).toHaveLength(1);
    const any = there(q({ combine: "or", conditions: [{ column: "a", op: "<=", value: 5, mode: "all" }, { column: "b", op: ">=", value: 1, mode: "all" }] }));
    expect([any.goals[0].combine, any.goals[0].conditions.length]).toEqual(["or", 2]);
  });
  it("a table is the study's own only for the first system of a study that runs its program; what nobody named is listed", () => {
    const s = addInput(newSetupStudy("x"), "az"), t = { studyTable: "T1", question: { removed: [], derived: [] },
      columns: [{ name: "az", kind: "number", role: "param" as const }, { name: "time", kind: "number", role: "output" as const }, { name: "az_returned", kind: "number", role: "output" as const }] };
    expect(ownTable(s, t)).toBe(null);
    s.launcher = { ...s.launcher, submit: ["p.exe"] };
    expect([ownTable(s, t), ownTable(s, { studyTable: "T2" }), ownTable(s, {})]).toEqual([t, null, null]);
    expect(alsoWritten(s, t, ["az"])).toEqual(["time"]);
  });
});

describe("T2: the lean Columns screen", () => {
  const t = ((k: string, v?: Record<string, string | number>) => Object.entries(v ?? {}).reduce((s, [a, b]) => s.replace(`{${a}}`, String(b)), (words as Record<string, string>)[k] ?? k)) as TFn;
  const bare = (s: string) => s.replace(/[\u2066-\u2069]/g, "");
  it("says what is asked of a column, and the whole goal, in words", () => {
    expect([goodWords(t, { limits: {} }), goodWords(t, { limits: { "<=": 30 }, direction: "min" }), goodWords(t, { limits: { ">=": 1, "<=": 3 } }), goodWords(t, { limits: {}, direction: "max", share: 0.75 })])
      .toEqual(["", "at most 30, as small as possible", "1 to 3", "as large as possible (75%)"]);
    expect(bare(goalWords(t, { miss: { "<=": 30 } }, [{ column: "miss", direction: "min", weight: 1 }], byColumn(t, ["overshoot < 4"], ["miss", "overshoot"]).also))).toBe("miss at most 30, as small as possible; overshoot below 4");
    const by = byColumn(t, ["o < 4", "9 >= o", "o * 2 < 7", "a + o < 5", "z < 1"], ["o", "a"]);
    expect([by.also.o.map((x) => [x.i, bare(x.words)]), by.rest]).toEqual([[[0, "below 4"], [1, "at most 9"], [2, "o * 2 < 7"]], ["a + o < 5", "z < 1"]]);
    const g: GoalVariant = { ...newGoal("1"), conditions: [{ column: "o", op: "<", value: 4, mode: "all" }, { column: "o", op: "<=", value: 9, mode: "share", pct: 90 }] };
    expect(bare(goalSaid(t, g))).toBe("o below 4, at most 9 in some of the scenarios");
    expect(bare(goalWords(t, {}, [], {}, [], "a + b", "max"))).toBe("a + b as large as possible");
  });
  it("the value assumed and the value rather taken follow their column, and go with its kind", () => {
    let s = setEnvelope(setPlanRole(newSetupStudy("x"), "m", "assume"), "m", "80, 100, 120");
    s = setPrefer(setEnvelope(setPlanRole(s, "g", "param"), "g", "0.6, 1"), "g", 1);
    s = renameColumn(renameColumn(setAssumedValue(s, "m", 100), "m", "mass"), "g", "gain");
    expect([s.assumed, s.prefer]).toEqual([{ mass: 100 }, { gain: 1 }]);
    s = dropColumn(setPlanRole(s, "mass", "param"), "gain");
    expect(["assumed" in s, "prefer" in s]).toEqual([false, false]);
  });
  it("a pasted line may name the file", () => {
    const { study } = pasteColumns(newSetupStudy("x"), "gain\t0.6, 1\tparameter\t../model/config.xml");
    expect([planColumns(study)[0].text, study.launcher?.sources]).toEqual(["0.6, 1", { gain: "../model/config.xml" }]);
  });
});


describe("W5: what a column carries survives every change of its kind", () => {
  const KINDS = ["param", "option", "hold", "assume", "output", "ignore", "mc_seed"] as const;
  const made = (kind: (typeof KINDS)[number], values: string) => {
    let s = setPlanLimit(setSource(setEnvelope(setPlanRole(setEnvelope(setPlanRole(newSetupStudy("x"), "other", "param"), "other", "1, 2"), "c", kind), "c", values), "c", "../model/config.xml"), "c", "<=", 9);
    if (kind === "param" || kind === "option") s = setPrefer(setLink(s, ["c", "other"], "A"), "c", 2);
    if (kind === "assume") s = setAssumedValue(s, "c", 3);
    return s;
  };
  const face = (s: Study) => ({ row: planColumns(s).find((x) => x.name === "c"), file: s.launcher?.sources?.c, link: s.search?.params?.c?.link, prefer: s.prefer, assumed: s.assumed, limits: planGoal(s).limits, order: s.column_order, tree: s.options, aside: s.set_aside });
  for (const from of ["param", "option", "hold", "assume"] as const) for (const to of KINDS) for (const by of [null, "output", "hold"] as const) {
    if (from === to) continue;
    it(`${from} -> ${to}${by ? ` -> ${by}` : ""} -> ${from}`, () => {
      const s = made(from, from === "param" ? "1:1:4" : "1, 2, 3, 4"), was = face(s);
      let x = setPlanRole(structuredClone(s), "c", to);
      const now = planColumns(x).find((c) => c.name === "c");
      if (now && ["param", "option", "hold", "assume"].includes(to)) expect([x.launcher?.sources?.c, now.count, planGoal(x).limits]).toEqual(["../model/config.xml", 4, was.limits]);
      if (by) x = setPlanRole(x, "c", by);
      expect(face(setPlanRole(x, "c", from))).toEqual(was);
    });
  }
  it("its place among the design choices comes back while they are as it left them", () => {
    let s = made("option", "1, 2");
    s = setPlanRole(setEnvelope(setPlanRole(s, "k", "param"), "k", "5, 6"), "k", "param");
    s.options = { column: "c", values: { "1": { params: ["k"] }, "2": { params: [] } } };
    const back = setPlanRole(setPlanRole(structuredClone(s), "c", "hold"), "c", "option");
    expect(back.options).toEqual(s.options);
    const under = setPlanRole(setPlanRole(structuredClone(s), "k", "output"), "k", "param");
    expect([under.options, planColumns(under).find((x) => x.name === "k")?.text]).toEqual([s.options, "5, 6"]);
  });
  it("a log range comes back a log range; one column's kind leaves the others' alone; gone with its column", () => {
    const log = setEnvelope(setPlanRole(newSetupStudy("x"), "c", "param"), "c", "log 1:100");
    const held = setPlanRole(structuredClone(log), "c", "hold");
    expect(planColumns(held)[0].text).toBe("range 1:100");
    expect(planColumns(setPlanRole(held, "c", "param"))[0].text).toBe("log 1:100");
    const out = renameColumn(setPlanRole(made("param", "1:1:4"), "c", "output"), "c", "d");
    expect(Object.keys(out.set_aside ?? {})).toEqual(["d"]);
    expect("set_aside" in dropColumn(out, "d")).toBe(false);
  });
  it("words are a parameter like numbers, and a design option only when the user says so (SWP-1)", () => {
    let s = setEnvelope(addInput(newSetupStudy("s"), "mode"), "mode", "soft, mid, hard");
    s = answerKind(s, "mode", "param");
    expect(planColumns(s).find((c) => c.name === "mode")).toMatchObject({ role: "param", text: "soft, mid, hard", count: 3 });
    expect(readiness(s)).toMatchObject({ runs: 3, fullRuns: 3, noValues: { params: [] } });          // counted, and nothing left to type
    const option = setPlanRole(structuredClone(s), "mode", "option");
    expect(planColumns(option).find((c) => c.name === "mode")).toMatchObject({ role: "option", count: 3 });
    expect(planColumns(setPlanRole(option, "mode", "param")).find((c) => c.name === "mode")).toMatchObject({ role: "param", text: "soft, mid, hard", count: 3 });
    expect([wordsOnly("log 1:10"), wordsOnly("1, 2"), wordsOnly("soft"), wordsOnly("רך, קשה")]).toEqual([false, false, false, true]);
  });
});

describe("Delete all columns", () => {
  const named = () => setPlanRole(setPlanRole(setPlanRole(newSetupStudy("s"), "gain", "param"), "wind", "hold"), "err", "output");
  it("asks only when values or limits were typed", () => {
    expect(typedForColumns(named())).toBe(false);
    expect(typedForColumns(setEnvelope(named(), "gain", "1, 2"))).toBe(true);
    expect(typedForColumns(setPlanLimit(named(), "err", "<=", 3))).toBe(true);
  });
  it("leaves no row and nothing said of one", () => {
    let s = setEnvelope(setEnvelope(named(), "gain", "1, 2"), "wind", "0, 5");
    s = setMonteCarlo(setPlanLimit(s, "err", "<=", 3), { on: true });
    s.search = { ...s.search!, constraints: ["gain < 2"] };
    const out = dropAllColumns(s);
    expect(columnNames(out)).toEqual([]);
    expect(planColumns(out)).toEqual([]);
    expect(planGoal(out)).toMatchObject({ limits: {}, terms: [], other: [], expr: "" });
    expect(typedForColumns(out)).toBe(false);
    for (const k of ["set_aside", "unanswered", "column_order"]) expect(k in out).toBe(false);
  });
});

describe("the kinds as columns", () => {
  it("are in the order asked, identifiers only for a ready table, the Monte Carlo seed never", () => {
    expect(kindColumns("plan").map((x) => x.r)).toEqual(["param", "hold", "option", "assume", "output", "ignore"]);
    expect(kindColumns("table").map((x) => x.r)).toEqual(["param", "hold", "option", "assume", "output", "ident", "ignore"]);
  });

  it("one word alone is a value that runs, not a range whose step is missing", () => {
    // `material steel` in a pasted line, left as written
    const s = setEnvelope(addInput(newSetupStudy(), "material"), "material", "steel");
    expect(readiness(s).noValues.params).toEqual([]);
    expect(readiness(s).counts).toEqual([1]);
    expect(readiness(setEnvelope(s, "material", "20-80")).noValues.params).toEqual(["material"]);
  });
});
