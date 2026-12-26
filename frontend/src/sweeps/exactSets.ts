/* The exact values of combinations by their numbers in the answer: the page has them as 32-bit numbers, the server as sent. */
import { translate } from "../i18n";
import { useApp } from "../store";
import { sweepApi } from "./api";
import type { SetValues } from "./conclusion";
import { wireQuestion, type Study } from "./state";

/** Refused when the server has another combination at that number - a round came back since this answer: never another one's values. */
export const setsExact = (s: Study, sets: number[]): Promise<SetValues[]> =>
  Promise.all(sets.map((i) => sweepApi.set(s.tableId, wireQuestion(s), i).then((d) => {
    const v = d.params as SetValues, own = (s.answer?.sets ?? []).filter((c) => c.group === "param");
    if (own.some((c) => c.name in v && (c.kind === "cat" ? (c.labels?.[c.values[i]] ?? null) !== (v[c.name] === null ? null : String(v[c.name])) : typeof v[c.name] === "number" && Math.fround(v[c.name] as number) !== c.values[i])))
      throw new Error(translate(useApp.getState().lang, "swSetsMoved"));
    return v;
  })));
