import { describe, expect, it, vi } from "vitest";

// SF-1: what an answer may say when it does not cover everything, and which table it is of. The backend is never reached.
vi.mock("../api", () => ({ call: () => new Promise(() => { /* never */ }) }));

const { emptyQuestion, emptyView } = await import("./model");
const { useSweeps, onTable, savedOf } = await import("./state");
const { heldOf, inAllText, judgeText, leftOutText, missedText, partOf } = await import("./coverage");
const { withIteration } = await import("./journal");
const { translate } = await import("../i18n");
const { swEn } = await import("./i18n");
type Study = import("./state").Study;
const t = (k: never, p?: never) => translate("en", k, p);

const col = (name: string, role: string, extra = {}) =>
  ({ name, kind: "number", role, scale: "linear", guessRole: role, guessScale: "linear", distinct: 9, missing: 0, constant: false, empty: false, ...extra });
const source = col("_source", "param", { kind: "text", values: ["A.csv", "B.csv"], why: { code: "source", args: {} } });
const table = (id: string, name: string, columns: unknown[], recipe: unknown = { path: `/x/${name}` }) =>
  ({ id, name, recipe, merged: false, opened: { id, name, path: `/x/${name}`, rows: 5, columns, head: [], summary: { holds: ["wind"] }, seconds: 0 } });
const plain = () => [col("Kp", "param"), col("wind", "hold"), col("fuel", "output")];

function study(over: Partial<Study> = {}): Study {
  return { tableId: "A", path: "/x/A.csv", name: "A.csv", rows: 5, seconds: 0, summary: { holds: ["wind"] }, head: [], columns: plain(),
    question: emptyQuestion(), view: emptyView(), answer: null, evaluating: false, evalError: "", changed: false, offer: null, sources: ["A.csv"], merged: [],
    history: { past: [], future: [], kind: "", at: 0 }, log: [], iterations: [], use: 0, shown: 0, picked: [],
    tables: [table("A", "A.csv", plain()), table("B", "B.csv", plain()),
      table("M", "merged", [...plain(), source], { merge: { parts: [{ path: "/x/A.csv" }, { path: "/x/B.csv" }], names: [], how: "concat", keys: [], source: "_source", dedupe: false } })],
    ...over } as unknown as Study;
}
const answer = (combos: number, extra = {}) => ({ counts: { sets: 720, holding: 0, complete: 0, combos, rows: 720 }, conditions: [], sets: [], seconds: 0, ...extra });
const missed = { sets: 720, missed: 720, whole: 0, holding: 43, scenarios: 3, holds: ["wind"], params: ["Kp", "Ki"], goal: "fuel", each: [] };

describe("a ready table where no set ran in every scenario (C4)", () => {
  it("counts what holds where it was measured, never 0 of 720", () => {
    const s = study({ answer: answer(3, { missed }) as never });
    s.question.conditions = [{ column: "fuel", op: "<=", value: 1, mode: "all" }];
    expect(heldOf(s)).toBe(43);
    expect(missedText(t as never, s)).toBe("720 of 720 Kp + Ki were not measured at every wind. 43 of 720 meet the limits where they were measured.");
  });
  it("a limit is said to hold where each was measured, not in every scenario", () => {
    expect(inAllText(t as never, study({ answer: answer(3, { missed }) as never }))).toBe("where it was measured");
    expect(inAllText(t as never, study({ answer: answer(3) as never }))).toBe("in every scenario");
    expect(inAllText(t as never, study({ answer: answer(1) as never }))).toBe("");
  });
  it("a study run from the app stays strict", () => {
    const s = study({ studyTable: "T1", answer: answer(3, { missed }) as never });
    expect(partOf(s)).toBeNull();
    expect(heldOf(s)).toBe(0);
  });
  it("with no scenario there is no worst case, and what was left out is said", () => {
    const s = study({ answer: answer(1, { leftOut: [{ column: "wind", values: 3, at: [0] }] }) as never });
    expect(judgeText(t as never, s, "worst")).toBe("");
    expect(judgeText(t as never, study({ answer: { ...answer(3), counts: { sets: 4, holding: 1, complete: 4, combos: 3, rows: 12 } } as never }), "worst")).toBe("worst case");
    expect(leftOutText(t as never, s)).toEqual(["wind was not taken into account; the best was measured at wind 0."]);
  });
});

describe("the table worked on", () => {
  it("gives the study its name; its own name is kept apart", () => {
    const s = onTable(study({ savedAs: "three" }), 1);
    expect([s.name, s.savedAs, savedOf(s).name, savedOf(s).use]).toEqual(["B.csv", "three", "three", 1]);
  });
  it("a merged table's column of tables is a design choice, gone again with a table that has none", () => {
    const m = onTable(study(), 2);
    expect(m.columns.find((c) => c.name === "_source")!.role).toBe("param");
    expect(m.question.options).toEqual({ column: "_source", values: { "A.csv": { params: [] }, "B.csv": { params: [] } } });
    expect(onTable(m, 0).question.options).toBeUndefined();
  });
  it("a merged answer is credited to all its tables, not to the last one", () => {
    const its = withIteration([{ n: 1, label: "A.csv", at: "", sets: 1, holding: 1, best: 8.5 }], study({ sources: ["A.csv", "B.csv"] }), 2, 2, 7.77);
    expect(its.map((x) => x.label)).toEqual(["A.csv", "A.csv + B.csv"]);
    expect(withIteration(its, study({ sources: ["C.csv"] }), 1, 1, 9).map((x) => x.label)).toEqual(["C.csv"]);
  });
});

it("every reason of the role guess has its words", () => {
  for (const code of ["empty", "constant", "source", "seed", "seed2", "round", "app", "paths", "id", "repeats", "nameHold", "text", "counts", "nameOut",
    "after", "measured", "nameIn", "before", "verdict", "mixed", "filled"]) expect(swEn).toHaveProperty(`swWhy_${code}`);
  expect(useSweeps).toBeTruthy();
});
