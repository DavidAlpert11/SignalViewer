import { describe, expect, it } from "vitest";
import { translate, type TFn } from "../i18n";
import { nextRuns, nextSaid } from "./nextSaid";
import type { Reach, RoundTable, Study } from "./studyTypes";

const t: TFn = (k, v) => translate("en", k, v);
const study = { tables: [{ id: "t", constraints: ["over <= 10"] }] } as unknown as Study;
const table = (over: Partial<RoundTable> = {}) => ({ kind: "new", round: 2, total: 40, way: "near", proposal: "p", rows: [], counts: { runs: 40, sets: 20, changed: 0, added: 0, off: 0 }, ...over }) as unknown as RoundTable;
const reach = (meets: number) => ({ meets }) as unknown as Reach;

describe("the next step, the same words for Results and Run (RES-1 A3)", () => {
  it("says the round, its runs and what they are aimed by", () => {
    expect(nextSaid(t, "en", study, table(), reach(0))).toBe("Next: round 2, 40 runs towards the limit");
    expect(nextSaid(t, "en", study, table(), reach(3))).toBe("Next: round 2, 40 runs near the best");
    expect(nextSaid(t, "en", study, table({ way: "pool" }), reach(3))).toBe("Next: round 2, 40 runs");
  });
  it("says nothing while there is no round to send", () => {
    expect(nextSaid(t, "en", study, table({ kind: "exhausted", total: 0 }), reach(0))).toBe("");
    expect(nextRuns(study, null)).toBeNull();
    expect(nextSaid(t, "en", null, table(), reach(0))).toBe("");
  });
});
