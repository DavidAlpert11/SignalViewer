import { expect, it } from "vitest";
import { setWords } from "./around";
import { statuses } from "./groups";
import type { Answer } from "./model";
import { firstFew, inPart } from "./view";

it("a combination is said by the inputs it has: a design choice's empty ones are not 'null'", () => {
  expect(setWords({ controller: "LQR", filter_type: null, q: 30, kp: undefined, r: 0 })).toBe("controller LQR, q 30, r 0");
});

it("a combination that never ran is not an error", () => {
  const col = (name: string, values: number[]) => ({ name, kind: "num", group: "result", values });
  const a = { sets: [col("#set", [0, 1, 2, 3]), col("#holds", [1, 0, 0, 0]), col("#complete", [1, 1, 0, 0]), col("#neverRan", [0, 0, 0, 1])] } as unknown as Answer;
  expect(statuses(a)).toEqual(["holds", "fails", "error", "not_run"]);
});

it("a combination measured in part is listed after the ranked ones; one that gave nothing is not", () => {
  const col = (name: string, values: (number | null)[]) => ({ name, kind: "num", group: "result", values });
  const s = { view: {}, tables: [], question: { conditions: [], objectives: [] },
    answer: { counts: {}, sets: [col("a", [40, 60, 80, 100]), col("#rank", [NaN, 1, NaN, NaN]), col("#unknown", [1, 0, 0, 1]), col("#holds", [0, 1, 0, 0])] } } as never;
  const partly = { 0: { code: "h_only_at" }, 2: { code: "h_only_at" }, 3: { code: "h_only_none" } };
  expect(firstFew(s, false, 5)).toEqual([1]);
  expect(inPart(s, partly, [1], 3)).toEqual([{ set: 0, over: false }, { set: 2, over: true }]);
  expect(inPart(s, partly, [], 3)).toEqual([]);
});
