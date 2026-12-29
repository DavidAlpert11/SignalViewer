import { expect, test } from "vitest";
import { translate, type TFn } from "../i18n";
import type { Job } from "../running";
import { moreFollow, roundOf, stoppingWords } from "./jobWords";

const t: TFn = (k, v) => translate("en", k, v);
const job = (x: Partial<Job>): Job => ({ id: "a", study: "s", ...x });

test("round 2 of 5, and whether more follow", () => {
  const j = job({ round: 3, first_round: 2, limit: { rounds: 5 } });
  expect(roundOf(t, j)).toBe("3 of 6");
  expect(moreFollow(j)).toBe(true);
  expect(moreFollow({ ...j, round: 6 })).toBe(false);
  expect([roundOf(t, job({ round: 2, limit: null })), moreFollow(job({ round: 2, limit: null }))]).toEqual(["2", false]);
  expect(moreFollow(job({ round: 2, limit: { runs: 100 } }))).toBe(true);
});

test("asked to stop while paused says that it cannot end", () => {
  expect(stoppingWords(t, job({}))).toBe("");
  expect(stoppingWords(t, job({ stopping: true, state: "running" }))).toBe("It stops after this round.");
  expect(stoppingWords(t, job({ stopping: true, state: "paused" }))).toContain("paused");
});
