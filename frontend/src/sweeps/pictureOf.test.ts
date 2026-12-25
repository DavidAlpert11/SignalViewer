import { describe, expect, it } from "vitest";
import { translate, type TFn } from "../i18n";
import { goalsSaid, type Conclusion } from "./conclusion";
import type { Col, ConclusionPreferred } from "./model";
import { pictureOf } from "./pictureOf";
import type { Study } from "./state";
import { bestNumber } from "./stripText";

const t = ((k, a) => translate("en", k, a)) as TFn;
const col = (name: string, values: number[], group = "goal") => ({ name, kind: "num", group, values: Float32Array.from(values) }) as unknown as Col;
const goal = (column: string) => ({ column, direction: "min" as const, weight: 1 });
const question = (...cols: string[]) => ({ goal: goal(cols[0]), objectives: cols.length > 1 ? cols.map(goal) : [], conditions: [] });
/** the answer to `asked`, while the question on the study is already `now` (an Undo, before its answer) */
const study = (now: string[], asked: string[]) => ({
  question: question(...now), columns: [],
  answer: { asked: question(...asked), sets: [col("gain", [1, 2, 3], "param"), col("#goal", [5, 4, 6]), col("#holds", [1, 1, 1]), ...asked.slice(1).map((_, i) => col(`#obj${i + 1}`, [9, 8, 7]))] },
}) as unknown as Study;
const conclusion = (kind: string) => ({ state: "ok", places: [{ n: 1, set: 1 }], chosen: null, picture: { kind }, head: { picture_title: [] }, judged_on: { scenarios: [], judge: "worst" }, assumptions: [], preferred: [] }) as unknown as Conclusion;

describe("the one picture after an Undo", () => {
  it("is of the question the answer answers, not of the one asked a moment ago", () => {
    const p = pictureOf(t, study(["energy"], ["energy", "error"]), conclusion("two"), { k: "main" })!.picture;
    expect(p.kind === "xy" && [p.x, p.y]).toEqual(["error", "energy"]);
  });
  it("is never a crash when the conclusion is of another question", () => {
    for (const [now, asked, kind] of [[["a", "b"], ["a"], "two"], [["a"], ["a"], "two"], [["a", "b", "c"], ["a", "b"], "many"], [["a"], ["a", "b", "c"], "two"], [["a"], ["a", "b"], "one"]] as [string[], string[], string][])
      expect(() => pictureOf(t, study(now, asked), conclusion(kind), { k: "main" })).not.toThrow();
  });
});

describe("one numbering, one star (the fourth and the third checker)", () => {
  const c = (over: object) => ({ ...conclusion("one"), picture: { kind: "one", input: "gain" }, places: [{ n: 1, set: 1, rank: 1, goals: {} }, { n: 2, set: 2, rank: 5, goals: {} }], ...over }) as unknown as Conclusion;
  const marks = (x: Conclusion, view: Parameters<typeof pictureOf>[3] = { k: "main" }) => { const p = pictureOf(t, study(["miss"], ["miss"]), x, view)!.picture; return p.kind === "xy" ? p.marks.map((m) => m.n ?? m.kind) : []; };
  it("gives a place its number only where the list beside it has the same one", () => {
    const some = { places: [{ n: 1, set: 1, rank: 1, stands: "edge", goals: {} }, { n: 2, set: 2, rank: 5, stands: "solid", goals: {} }] };
    expect(marks(c(some))).toEqual(["star", "2"]);                       // the list is the places
    expect(marks(c({ ...some, state: "missing" }))).toEqual(["star"]);   // ... the first few of the ranking: its second is another one
    expect(marks(c({ places: [{ n: 1, set: 1, rank: 1, goals: {} }, { n: 2, set: 2, rank: 2, goals: {} }] }))).toEqual(["star", "2"]);
  });
  it("draws what was asked about with no second star", () => {
    const p = { column: "gain", value: 1, set: 0, goal: 5 } as unknown as ConclusionPreferred;
    expect(marks(c({}), { k: "prefer", p })).toEqual(["star", "?"]);
  });
});

describe("a result has its name, of several goals each one's", () => {
  it("in a sentence and on a chip", () => {
    const bare = (x: string) => x.replace(/[\u2066-\u2069]/g, "");
    expect(bare(goalsSaid(t, "time", 9.62, { time: 9.62 }))).toBe("time 9.62");
    expect(bare(goalsSaid(t, "time", 9.62, { time: 9.62, fuel: 3.718 }))).toBe("time 9.62, fuel 3.718");
    expect(bare(bestNumber({ values: {}, goal: 6, score: 0.6889, goals: [{ column: "fuel", value: 6 }, { column: "time", value: 4.722 }] }))).toBe("fuel 6, time 4.722");
    expect(bare(bestNumber({ values: {}, goal: 6 }))).toBe("6");
  });
});
