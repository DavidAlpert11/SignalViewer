/* SWP-5: the words of a running round's state, said the same on the Runs page and in the run bar. */
import type { TFn, TKey } from "../i18n";
import type { Begins, Job } from "../running";
import { atTime } from "./roundNow";

/** "2", or "2 of 5" when the press has a number of rounds. */
export function roundOf(t: TFn, j: Job): string {
  const k = j.round ?? 0, of = j.limit?.rounds;
  return of && j.first_round ? t((j.limit as { most?: boolean }).most ? "rnwRoundMost" : "rnwRoundOf", { k, of: j.first_round - 1 + of }) : k ? String(k) : "";
}
/** "waits until Sunday 20:00", "waits for aim to end" */
export const waitsWords = (t: TFn, b: Begins, lang: string): string =>
  b.at ? t("rnwWaitsUntil", { at: atTime(b.at, lang) }) : t("rnwWaitsFor", { name: `\u2068${b.name ?? ""}\u2069` });
/** Whether another round may follow the one that runs (the press says how many). */
export const moreFollow = (j: Job): boolean => !!j.limit && !(j.limit.rounds && j.first_round && (j.round ?? 0) >= j.first_round - 1 + j.limit.rounds);
export const stateWord = (t: TFn, j: Job): string => t(`rnwSt_${j.state ?? "running"}` as TKey);
/** *Stop after this round* was asked and has not come yet. */
export const stoppingWords = (t: TFn, j: Job): string => (j.stopping ? t(j.state === "paused" ? "rnwStoppingPaused" : "rnwStopping") : "");
/** The user's command at a study's end went wrong, in a line. */
export function commandSaid(t: TFn, c: NonNullable<Job["command_said"]>): string {
  const path = c.no_path ? t("rnwCommandNoPath") : "";
  if (c.late) return `${t("rnwCommandLate", { n: c.late })} ${path}`.trim();
  if (c.code === undefined && c.text === undefined) return path;
  return `${c.code === undefined ? t("rnwCommandNot") : t("rnwCommandCode", { n: c.code })}${c.text ? ` \u2068${c.text}\u2069` : ""} ${path}`.trim();
}
