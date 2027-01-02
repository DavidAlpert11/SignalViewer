/* The picture of one jump: which rows and in what order, over what time, and the line of each - read off the answer, nothing worked out. */
import { describe, expect, it } from "vitest";
import type { JumpCandidate, JumpChange, JumpGroup, JumpHere } from "./api";
import { behindOf, cutOf, laidBy, levelDigits, levelsOf, pathOf, rangeOf, spreadRows, spreadTicks, spreadWindow, type SpreadCurves } from "./spread";

const change = (o: Partial<JumpChange> = {}): JumpChange => ({ t: 30, lo: 29.99, hi: 30, kind: "step", size: 5, before: 0, after: 5, rise: 0, why: "sample", samples: 0, ...o });
const cand = (name: string, group: JumpGroup, line: number, c: Partial<JumpChange>, lead = true) => ({ id: `r/${name}`, name, group, line, lead, change: change(c) }) as JumpCandidate;
const answer = (o: Partial<JumpHere> = {}) => ({ about: { id: "r/S", name: "S" }, stretch: [29, 31], looked: { from: 29, to: 31, seconds: 1, begins: 0, cut: false }, jump: change(), none: null, before: [], with: [], after: [], cannotTell: [], others: null, short: null, ...o }) as unknown as JumpHere;
const piece = (t: number[], y: (number | null)[], level: number | null = y[0]) => ({ t, y, level });

describe("the picture of one jump", () => {
  it("has a row a line, in the order of time, the one asked about among them", () => {
    const r = answer({ after: [cand("late", "after", 1, { t: 30.5 })], before: [cand("b", "before", 2, { t: 29.5 }), cand("b2", "before", 2, { t: 29.5 }, false), cand("folded", "before", 0, { t: 29 })], cannotTell: [cand("near", "cannotTell", 3, { t: 29.95 })] });
    expect(spreadRows(r).map((x) => [x.name, x.more.map((m) => m.name)])).toEqual([["b", ["b2"]], ["near", []], ["S", []], ["late", []]]);
    expect(spreadRows(answer({ jump: null }))).toEqual([]);
  });
  it("goes by the bands, and not by a rise of a minute", () => {
    const r = answer({ jump: { ...change({ kind: "ramp", rise: 60 }) } as JumpHere["jump"], before: [cand("b", "before", 1, { t: 29.5, lo: 29.4, hi: 29.5 })] });
    const [a, b] = spreadWindow(r, spreadRows(r));
    expect(a).toBeLessThan(-0.6); expect(b).toBeGreaterThan(0.3); expect(b - a).toBeLessThan(2);
    // all in one moment: still a window; no jump: the stretch, with as much again about it
    const one = answer({ jump: change({ lo: 30 }) as JumpHere["jump"] }), [c, d] = spreadWindow(one, spreadRows(one));
    expect(c < 0 && d > 0).toBe(true);
    expect(spreadWindow(answer({ jump: null }), [])).toEqual([-2, 2]);
  });
  it("tells two levels apart in their digits", () => {
    for (const [a, b] of [[32.4012, 32.4019], [1234567, 1234569], [-0.0001, 0.0001], [0, 5], [1e-9, 2e-9]]) expect(a.toPrecision(levelDigits(a, b))).not.toBe(b.toPrecision(levelDigits(a, b)));
    expect(levelDigits(3, 3)).toBe(4);
  });
  it("shows an angle's levels as they were recorded there, not with the turns since the recording began", () => {
    const c = { own: piece([-1, 0], [170, 190], 170), behind: [], turn: 360 };
    expect(levelsOf(change({ before: 890, after: 910 }), c)).toEqual([170, 190]);
    expect(levelsOf(change({ kind: "spike", before: 1, size: 9, after: 1 }), undefined)).toEqual([1, 10]);
  });
  it("lays behind a state only its changes between the same two values", () => {
    const jumps = [{ ...change({ t: 10, before: 2, after: 3 }), asked: false }, { ...change({ t: 20, before: 0, after: 1 }), asked: false }, { ...change({ before: 2, after: 3 }), asked: true }];
    const others = { n: 3, against: 0, steady: false, byChance: 0, jumps };
    expect(behindOf(answer({ jump: change({ kind: "state", before: 2, after: 3 }) as JumpHere["jump"], others }))).toEqual({ at: [10], state: true });
    expect(behindOf(answer({ others }))).toEqual({ at: [10, 20], state: false });
  });
  it("draws the largest of a row at its top, breaks where nothing was measured, and holds a state", () => {
    const row = { own: piece([-1, 0, 0.5, 1], [0, 1, 50, 2]), behind: [piece([-1, 1], [0, 3])], turn: null } as SpreadCurves["rows"][string];
    const range = rangeOf(row, -1, 1, false);
    expect(range).toEqual([0, 50]);
    expect(pathOf(row.own, -1, 1, range, false)).toBe("M0.00 92.00L500.00 90.32L750.00 8.00L1000.00 88.64");
    expect(pathOf(piece([-1, -0.5, null as unknown as number, 0.5], [0, 0, null, 1]), -1, 1, [0, 1], false)).toBe("M0.00 92.00L250.00 92.00M750.00 8.00h0");                     // (alone between two gaps: a dot, painted by its round ends)
    expect(pathOf(piece([-1, 0], [0, 1]), -1, 1, [0, 1], true)).toBe("M0.00 92.00H500.00V8.00H1000");
    expect(rangeOf({ own: piece([], []), behind: [], turn: null }, -1, 1, false)).toEqual([0, 1]);
  });
  it("scales a row by its own curve, lays the others on its start, and knows when one is cut", () => {
    const at = (y: number[], start: number | null) => ({ ...piece([-1, 0, 1], y), start });
    const row = { own: at([10, 10, 12], 10), behind: [at([5000, 5000, 5002], 5000)], turn: null };
    expect([rangeOf(row, -1, 1, false), laidBy(row, row.behind[0])]).toEqual([[10, 12], -4990]);
    expect(pathOf(row.behind[0], -1, 1, [10, 12], false, laidBy(row, row.behind[0]))).toBe(pathOf(row.own, -1, 1, [10, 12], false));
    expect(cutOf(row, -1, 1, [10, 12])).toBe(false);
    const far = { ...row, behind: [at([0, 0, 900], 0)] };
    expect([rangeOf(far, -1, 1, false), cutOf(far, -1, 1, [10, 12])]).toEqual([[10, 12], true]);
    // a state and an angle: each level is a value, and all of them are in sight where they are
    const state = { ...row, own: at([1, 1, 2], null), behind: [at([5, 5, 6], null)] };
    expect([rangeOf(state, -1, 1, true), laidBy(state, state.behind[0]), rangeOf({ ...state, turn: 360 }, -1, 1, false)]).toEqual([[1, 6], 0, [1, 6]]);
  });
  it("has round moments under it", () => {
    expect(spreadTicks(37.8, 38.7)).toEqual([37.8, 38, 38.2, 38.4, 38.6]);
    expect(spreadTicks(-1e-4, 1e-4).length).toBeGreaterThan(2);
  });
});
