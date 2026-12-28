/* SWP-1: why a combination of the round was chosen, in words - for the Why cell of the table of runs
   (the numbers: svcore/next_sets.py `_said`). */
import { fmtNum, type Lang, type TFn } from "../i18n";
import { marked } from "../i18n/drawn";
import type { LimitReach, RowWhy } from "./studyTypes";

/** "5.8 over" / "2 inside" / "met": how far a limit is, in its own units (+ broken). */
export function byHow(t: TFn, v: number, lang: Lang): string {
  return v > 0 ? t("plOver", { v: fmtNum(v, lang, 3) }) : v < 0 ? t("plInsideBy", { v: fmtNum(-v, lang, 3) }) : t("plMet");
}

/** How far one limit is, in words: a yes / no limit has no number, and next to nothing is not "0 over". */
export function limitSaid(t: TFn, x: LimitReach, lang: Lang): string {
  if (x.by === null) return t("plUnknown");
  if (!x.far) return t("plMet");
  return x.flag ? t("plNotMet") : x.far < 1e-6 ? t("plAtLimit") : byHow(t, x.by, lang);
}

export function whySaid(t: TFn, w: RowWhy, lang: Lang): string {
  const limit = w.limit ? marked`\u2066${w.table ? `${w.table}: ` : ""}${w.limit}\u2069` : "";
  if (w.kind === "explore") return t("plWhyExplore");
  if (w.kind === "best") return w.moves?.length ? t("plWhyBestMoved", { names: marked`\u2066${w.moves.join(", ")}\u2069` }) : t("plWhyBest");
  if (!limit) return t("plWhyLimitsBare");
  // what is expected inside the limit: said as met, not as so much to spare
  const then = w.expected === undefined ? "" : byHow(t, Math.max(0, w.expected), lang);
  if (w.kind === "edge") return then ? t("plWhyEdgeExpected", { limit, expected: then }) : t("plWhyEdge", { limit });
  if (w.now === undefined) return t("plWhyTowards", { limit });
  const now = byHow(t, w.now, lang);
  return then ? t("plWhyLimits", { limit, now, expected: then }) : t("plWhyLimitsNow", { limit, now });
}
