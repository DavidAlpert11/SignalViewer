import { expect, test } from "vitest";
import { combosFor, differs, smaller, sizeOf, withLater, withSize } from "./plan";
import type { Study } from "./studyTypes";

const study = (next: Study["next"] = {}, pick?: { how: "first" | "all"; n?: number }): Study =>
  ({ version: 1, name: "s", tables: [], shared: [], search: { params: {} }, start: pick ? { pick } : {}, next });

test("one number for round 1 and the rounds after it, unless round 1 is set apart", () => {
  const s = withSize(study({}, { how: "first", n: 3 }), 152, { first: true, apart: false });
  expect([s.start?.pick?.n, s.next?.batch, sizeOf(s, true), sizeOf(s, false), differs(s)]).toEqual([152, 152, 152, 152, false]);
  const apart = withSize(s, 8, { first: true, apart: true });
  expect([apart.start?.pick?.n, apart.next?.batch, differs(apart)]).toEqual([8, 152, true]);
  expect(withLater(study({ strategy: "pool" }), 9).next?.pick).toEqual({ how: "first", n: 9 });
  expect(sizeOf(study({}, { how: "all" }), true)).toBeNull();                    // no number to type: the count is shown
});

test("runs typed are whole combinations, at least as many runs", () => {
  expect(combosFor(456, "runs", 3)).toBe(152);
  expect(combosFor(500, "runs", 3)).toBe(167);
  expect(combosFor(152, "combos", 3)).toBe(152);
});

test("a big round is advised against only when more than one follows", () => {
  expect(smaller("round", 152, 1)).toBeNull();
  expect(smaller("rounds", 60, 4)).toBeNull();
  expect(smaller("rounds", 152, 1)).toEqual({ rounds: 4, size: 38 });
  expect(smaller("converge", 152, 0)).toEqual({ rounds: null, size: 38 });
});
