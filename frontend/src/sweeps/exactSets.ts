/* The exact values of combinations by their numbers in the answer: the page has them as 32-bit numbers, the server as sent. */
import { sweepApi } from "./api";
import type { SetValues } from "./conclusion";
import { wireQuestion, type Study } from "./state";

export const setsExact = (s: Study, sets: number[]): Promise<SetValues[]> =>
  Promise.all(sets.map((i) => sweepApi.set(s.tableId, wireQuestion(s), i).then((d) => d.params as SetValues)));
