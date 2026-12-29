import { expect, test } from "vitest";
import { translate, type TFn } from "../i18n";
import type { Job } from "../running";
import { roundOf } from "./jobWords";

const t: TFn = (k, v) => translate("en", k, v);
const job = (limit: object): Job => ({ id: "a", study: "s", round: 1, first_round: 1, limit }) as Job;

test("until it converges the number of rounds is a most, not a count (FIN-1 A2)", () => {
  expect(roundOf(t, job({ rounds: 30, most: true }))).toBe("1 of at most 30");
  expect(roundOf(t, job({ rounds: 5 }))).toBe("1 of 5");
});
