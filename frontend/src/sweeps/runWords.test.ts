import { expect, it } from "vitest";
import { setWords } from "./around";
import { statuses } from "./groups";
import type { Answer } from "./model";

it("a combination is said by the inputs it has: a design choice's empty ones are not 'null'", () => {
  expect(setWords({ controller: "LQR", filter_type: null, q: 30, kp: undefined, r: 0 })).toBe("controller LQR, q 30, r 0");
});

it("a combination that never ran is not an error", () => {
  const col = (name: string, values: number[]) => ({ name, kind: "num", group: "result", values });
  const a = { sets: [col("#set", [0, 1, 2, 3]), col("#holds", [1, 0, 0, 0]), col("#complete", [1, 1, 0, 0]), col("#neverRan", [0, 0, 0, 1])] } as unknown as Answer;
  expect(statuses(a)).toEqual(["holds", "fails", "error", "not_run"]);
});
