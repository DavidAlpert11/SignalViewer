import { describe, expect, it } from "vitest";
import type { Study } from "./studyTypes";
import { writtenRound } from "./writtenRound";

const round = (n: number, ...states: string[]) => ({ round: n, date: "", folder: "", proposals: states.map((state, i) => ({ run_id: `${n}${i}`, table: "T1", values: {}, reason: "start", state })) });
const of = (...history: unknown[]) => writtenRound({ version: 1, tables: [], history } as unknown as Study)?.round;

describe("the round *Run the written files* runs (L1)", () => {
  it("is the one that was written and not sent, whatever ran after it", () => {
    expect(of(round(1, "done"), round(2, "pending", "pending"), round(3, "done", "failed"))).toBe(2);
    expect(of(round(1, "done"), round(2, "pending"), round(3, "pending"))).toBe(3);
  });
  it("is none when every round was sent, a stopped one too", () => {
    expect(of(round(1, "done"), round(2, "done", "pending"))).toBeUndefined();
    expect(of({ ...round(1, "pending"), sent: "2026-12-25" })).toBeUndefined();
  });
});
