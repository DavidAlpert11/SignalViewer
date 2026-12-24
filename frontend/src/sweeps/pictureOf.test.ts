import { describe, expect, it } from "vitest";
import { translate, type TFn } from "../i18n";
import type { Conclusion } from "./conclusion";
import type { Col } from "./model";
import { pictureOf } from "./pictureOf";
import type { Study } from "./state";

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
