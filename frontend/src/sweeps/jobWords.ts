/* SWP-5: the words of a running round's state, said the same on the Runs page and in the run bar. */
import type { TFn, TKey } from "../i18n";
import type { Job } from "../running";

/** "2", or "2 of 5" when the press has a number of rounds. */
export function roundOf(t: TFn, j: Job): string {
  const k = j.round ?? 0, of = j.limit?.rounds;
  return of && j.first_round ? t((j.limit as { most?: boolean }).most ? "rnwRoundMost" : "rnwRoundOf", { k, of: j.first_round - 1 + of }) : k ? String(k) : "";
}
/** Whether another round may follow the one that runs (the press says how many). */
export const moreFollow = (j: Job): boolean => !!j.limit && !(j.limit.rounds && j.first_round && (j.round ?? 0) >= j.first_round - 1 + j.limit.rounds);
export const stateWord = (t: TFn, j: Job): string => t(`rnwSt_${j.state ?? "running"}` as TKey);
/** *Stop after this round* was asked and has not come yet. */
export const stoppingWords = (t: TFn, j: Job): string => (j.stopping ? t(j.state === "paused" ? "rnwStoppingPaused" : "rnwStopping") : "");
