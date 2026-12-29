/* RES-1 A3: the one next step, worked out once - from the round table Run shows (roundTable.ts: what would be sent now), so
   that Results' button and Run's proposal say the same round and the same number of runs. */
import { fmtInt, type TFn } from "../i18n";
import { offOf } from "./runEdits";
import type { Reach, RoundTable, Study } from "./studyTypes";

/** The runs the round would send as the page's ticks stand (null: no round to send). */
export function nextRuns(study: Study | null, nx: RoundTable | null | undefined): number | null {
  if (!study || !nx || !["new", "again", "resend"].includes(nx.kind) || nx.total <= 0) return null;
  const off = offOf(study, nx);
  return nx.counts.runs + nx.rows.filter((r) => r.off).length - nx.rows.filter((r) => off.has(r.n)).length;
}

/** "Next: round 2, 40 runs towards the limit" - "" while there is none. */
export function nextSaid(t: TFn, lang: "en" | "he", study: Study | null, nx: RoundTable | null | undefined, reach: Reach | null | undefined): string {
  const runs = nextRuns(study, nx);
  if (!runs || !study || !nx) return "";
  const limits = study.tables.reduce((k, x) => k + (x.constraints?.length ?? 0), 0);
  // (the words of RoundMath: with limits, what "near" is chosen by - towards them, or near the best inside them)
  const aim = nx.kind !== "new" || nx.way !== "near" ? "" : reach && !reach.meets ? (limits > 1 ? "lpNext_towards" : "lpNext_towards1") : "lpNext_near";
  return t("lpNext", { k: nx.round, runs: runs === 1 ? t("lpNextRun1") : t("lpNextRuns", { n: fmtInt(runs, lang) }), aim: aim ? t(aim) : "" });
}
