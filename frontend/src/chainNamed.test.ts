import { expect, test } from "vitest";
import { proof } from "./chainTabs";
import type { ChainResult } from "./api";

/* A response that went against its command beside a fin that ran away stood under the sound one of its stage: what the list names, also beside
   another, is the first plot of its page. */
test("a signal that is off beside another comes before the sound ones of its stage", () => {
  const plot = (n: string) => ({ title: n, ids: [`r/${n}`, `r/${n}_cmd`] });
  const ch = { answer: { front: { list: { n: 1, flags: [], named: ["acc_z", "acc_z_cmd", "fin2"], items: [{ stage: "actuators", signals: ["fin2_cmd", "fin2"], also: ["acc_z"] }] }, cards: { guidance: { rows: [{ ids: ["r/acc_y"] }] } } } } } as unknown as ChainResult;
  expect(proof(ch, "guidance", [plot("acc_y"), plot("acc_z")]).plots.map((p) => p.title)).toEqual(["acc_z", "acc_y"]);
});
