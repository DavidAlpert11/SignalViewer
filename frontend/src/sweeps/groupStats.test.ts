import { describe, expect, it } from "vitest";
import type { Answer, Col } from "./model";
import { groupStats, indicesOf, statColumns } from "./groups";

const col = (name: string, group: Col["group"], values: number[]): Col => ({ name, kind: "num", group, values: Float32Array.from(values) });

describe("SX7: a group's numbers", () => {
  const a = { sets: [col("p", "param", [1, 2, 3, 4]), col("#goal", "goal", [10, 20, NaN, 40]), col("e", "output", [1, 2, 3, 4])],
    conditions: [], counts: { sets: 4, holding: 0, complete: 4, combos: 1, rows: 4 } } as unknown as Answer;
  it("mean / min / max over the group's sets that have a value; the goal first", () => {
    expect(statColumns(a)).toEqual(["#goal", "e"]);
    const [g, e] = groupStats(a, Uint8Array.from([1, 0, 1, 1]), statColumns(a));
    expect(g).toMatchObject({ n: 2, mean: 25, min: 10, max: 40 });
    expect(e).toMatchObject({ n: 3, min: 1, max: 4 });
    expect(e.mean).toBeCloseTo(8 / 3);
    expect(groupStats(a, new Uint8Array(4), ["e"])[0].n).toBe(0);
    expect(indicesOf(Uint8Array.from([0, 1, 1, 0]))).toEqual([1, 2]);
  });
});
