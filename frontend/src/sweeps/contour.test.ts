import { describe, expect, it, vi } from "vitest";

// the backend is never reached here
vi.mock("../api", () => ({ call: () => new Promise(() => { /* never */ }) }));

const { emptyQuestion, emptyView } = await import("./model");
const { contourHold, contourReport, heldMask, holdNote, paramValues } = await import("./contour");
type Study = import("./state").Study;
type Col = import("./model").Col;

const num = (name: string, v: number[], group: Col["group"]): Col => ({ name, kind: "num", values: Float32Array.from(v), group });

/* 6 sets: kp x kd on the axes, ki and a text parameter (ctl) held; the best (rank 1) is set 4 */
function study(rank = [3, 2, 5, 4, 1, 6]): Study {
  const col = (name: string, role: string) => ({ name, kind: "number", role, scale: "linear", guessRole: role, guessScale: "linear", distinct: 2, missing: 0 });
  const answer = {
    counts: { sets: 6, holding: 6, complete: 6, combos: 1, rows: 6 }, conditions: [], seconds: 0,
    sets: [num("kp", [1, 2, 1, 2, 1, 2], "param"), num("kd", [1, 1, 2, 2, 1, 1], "param"), num("ki", [0.1, 0.1, 0.1, 0.1, 0.3, 0.3], "param"),
      { name: "ctl", kind: "cat", values: Float32Array.from([0, 0, 0, 0, 1, 1]), labels: ["PID", "LQR"], group: "param" } as Col,
      num("err", [5, 3, 8, 2, 1, 4], "output"), num("#holds", [1, 0, 1, 1, 1, 0], "result"), num("#rank", rank, "result")],
  };
  return {
    tableId: "T", path: "/x/T.csv", name: "T", rows: 6, columns: [col("kp", "param"), col("kd", "param"), col("ki", "param"), col("ctl", "param"), col("err", "output")],
    question: emptyQuestion(), view: emptyView(), answer,
  } as unknown as Study;
}

describe("WP-D2: what a Sweeps contour chart holds", () => {
  it("holds the other parameters at the best set by default, says so, and keeps only that slice", () => {
    const s = study();
    const h = contourHold(s, { x: "kp", y: "kd" });
    expect(h.others).toEqual(["ki", "ctl"]);
    expect(h.best).toBe(4);
    expect(h.held?.map((x) => [x.name, x.wire, x.chosen])).toEqual([["ki", Math.fround(0.3), false], ["ctl", "LQR", false]]);
    const t = (k: string, v?: Record<string, string>) => `${k}${v ? ":" + v.list : ""}`;
    expect(holdNote(t, h)).toBe("swContourHeldBest:ki = 0.3, ctl = LQR");
    const cols = new Map(s.answer!.sets.map((c) => [c.name, c]));
    expect(Array.from(heldMask(cols, 6, h.held)!)).toEqual([0, 0, 0, 0, 1, 1]);
    // the report draws the same slice, the text column by its text
    expect(contourReport(s, { kind: "contour", x: "kp", y: "kd", z: "err" })).toEqual({ x: "kp", y: "kd", z: "err", levels: 10, hold: { ki: Math.fround(0.3), ctl: "LQR" } });
  });

  it("a value chosen for one of them, every set, or no best set yet", () => {
    const s = study();
    const chosen = contourHold(s, { x: "kp", y: "kd", at: { ctl: "PID", ki: 0.7 } });      // 0.7 is not in the column: the best's
    expect(chosen.held?.map((x) => [x.name, x.text, x.chosen])).toEqual([["ki", "0.3", false], ["ctl", "PID", true]]);
    const t = (k: string, v?: Record<string, string>) => `${k}${v ? ":" + v.list : ""}`;
    expect(holdNote(t, chosen)).toBe("swContourHeld:ki = 0.3, ctl = PID (swContourChosen)");
    const every = contourHold(s, { x: "kp", y: "kd", rest: "all" });
    expect(every.held).toBeNull();
    expect(holdNote(t, every)).toBe("swContourAllSets");
    const none = contourHold(study([NaN, NaN, NaN, NaN, NaN, NaN]), { x: "kp", y: "kd" });
    expect(none.held).toBeNull();
    expect(none.noBest).toBe(true);
    expect(holdNote(t, none)).toBe("swContourNoBest");
    // whichever two are on the axes, the others are held (an output on an axis: three held)
    expect(contourHold(s, { x: "ki", y: "kp" }).held?.map((x) => x.name)).toEqual(["kd", "ctl"]);
    expect(contourHold(s, { x: "kp", y: "err" }).others).toEqual(["kd", "ki", "ctl"]);
    expect(paramValues(s, "ctl")).toEqual([{ value: 0, text: "PID" }, { value: 1, text: "LQR" }]);
  });
});
