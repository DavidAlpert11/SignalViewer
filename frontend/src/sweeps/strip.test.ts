import { describe, expect, it } from "vitest";
import { canTick, roundsFilter } from "./strip";
import type { Study } from "./state";
import type { StripAnswer } from "./stripApi";

describe("the strip's ticks", () => {
  it("G6: a condition on the round alone is written again for the rounds ticked; all of them: none", () => {
    expect(roundsFilter([1, 2, 3], [1, 2])).toBe("round == 3");
    expect(roundsFilter([1, 2, 3], [2])).toBe("round in (1, 3)");
    expect(roundsFilter([1, 2, 3], [])).toBeUndefined();
  });
  it("G7: a table alone with rounds can be ticked; a study's only while it is in hand", () => {
    const s = { kind: "study", chips: [{ round: 1 }, { round: 2 }] } as unknown as StripAnswer;
    expect(canTick({} as Study, s)).toBe(true);
    expect(canTick({ studyTable: "T1" } as Study, s)).toBe(false);
  });
});
