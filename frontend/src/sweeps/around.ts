/* W4, *Look closer around ★*: the study's `next.around` (svcore/around.py reads it) and what its answer says. */
import { marked } from "../i18n/drawn";
import { fmtInt, type TFn } from "../i18n";
import { howLong } from "./roundNow";
import type { RunLeft } from "./model";
import type { LookCloser, NextWay } from "./model";
import type { Around, Study } from "./studyTypes";

/** *Look closer* among the ways the conclusion offers. */
export const closerWay = (ways: NextWay[] | undefined): LookCloser | null => ways?.find((x): x is LookCloser => x.how === "around") ?? null;

const put = (s: Study, around: NonNullable<Study["next"]>["around"]): Study => {
  const next = { ...s.next };
  if (around && (around.of || around.not)) next.around = around; else delete next.around;
  return { ...s, next };
};
/** The next round goes around the best (true), around one combination, or is chosen as always; the inputs unticked stay so. */
export function aroundBest(s: Study, on: boolean | "best" | Record<string, string | number>): Study {
  const not = s.next?.around?.not;
  return put(on ? { ...s, next: { ...s.next, strategy: "near" } } : s, { ...(on ? { of: on === true ? "best" as const : on } : {}), ...(not ? { not } : {}) });
}
/** An input tried, or left as it is. off: those the server left unticked by itself (an input typed as a list), while the user
 *  ticked nothing - the first tick says all of them. */
export function tickInput(s: Study, column: string, on: boolean, off: string[] = []): Study {
  const { not = off, ...rest } = s.next?.around ?? {}, left = not.filter((c) => c !== column);
  return put(s, { ...rest, not: on ? left : [...left, column] });
}
/** "azimuth 60, distance 1750" */
export const setWords = (v: Record<string, unknown>): string => Object.entries(v).filter(([, x]) => x !== null && x !== undefined).map(([k, x]) => `${k} ${x}`).join(", ");
export const isAround = (s: Study | null | undefined): boolean => !!s?.next?.around?.of && (s.next.strategy ?? "near") === "near";
/** Why a round around it would send nothing ("": it would). */
export function aroundSaid(t: TFn, a: Around | null | undefined): string {
  if (a?.mode !== "one" || !a.error) return "";
  return a.error.code === "no_best" ? t("rvAroundNoBest") : a.error.code === "all_unticked" ? t("rvAroundOff") : a.error.code === "nothing" && a.values ? t("rvAroundNone", { values: marked`\u2066${setWords(a.values)}\u2069` }) : a.error.text;
}

/** "Run the 184 left (1,104 runs, about 2 min)" - or, too many for once, the next spread of them. */
export function leftWords(t: TFn, lang: "en" | "he", x: RunLeft): string {
  const n = (v: number) => fmtInt(v, lang), cost = [t("rvLeftRuns", { n: n(x.runs) }), x.seconds !== null ? howLong(t, x.seconds) : ""].filter(Boolean).join(", ");
  return x.all ? t("rvLeftAll", { n: n(x.sets), cost }) : t("rvRunLeftSome", { n: n(x.sets), rest: n(x.rest.sets), cost });
}
