/* SWP-1: why a combination of the round was chosen, in words - for the Why cell of the table of runs
   (the numbers: svcore/next_sets.py `_said`). */
import { fmtNum, type Lang, type TFn } from "../i18n";
import { marked } from "../i18n/drawn";
import type { RowWhy } from "./studyTypes";

/** "5.8 over" / "2 inside" / "met": how far a limit is, in its own units (+ broken). */
export function byHow(t: TFn, v: number, lang: Lang): string {
  return v > 0 ? t("plOver", { v: fmtNum(v, lang, 3) }) : v < 0 ? t("plInsideBy", { v: fmtNum(-v, lang, 3) }) : t("plMet");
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
