/* W4, *Look closer around ★*: the study's `next.around` (svcore/around.py reads it) and what its answer says. */
import type { TFn } from "../i18n";
import type { Around, Study } from "./studyTypes";

const put = (s: Study, around: NonNullable<Study["next"]>["around"]): Study => {
  const next = { ...s.next };
  if (around && (around.of || around.not?.length)) next.around = around; else delete next.around;
  return { ...s, next };
};
/** The next round goes around the best (true), around one combination, or is chosen as always; the inputs unticked stay so. */
export function aroundBest(s: Study, on: boolean | "best" | Record<string, string | number>): Study {
  const not = s.next?.around?.not;
  return put(on ? { ...s, next: { ...s.next, strategy: "near" } } : s, { ...(on ? { of: on === true ? "best" as const : on } : {}), ...(not?.length ? { not } : {}) });
}
/** An input tried, or left as it is. */
export function tickInput(s: Study, column: string, on: boolean): Study {
  const { not = [], ...rest } = s.next?.around ?? {}, left = not.filter((c) => c !== column);
  return put(s, { ...rest, not: on ? left : [...left, column] });
}
/** "azimuth 60, distance 1750" */
export const setWords = (v: Record<string, unknown>): string => Object.entries(v).map(([k, x]) => `${k} ${x}`).join(", ");
export const isAround = (s: Study | null | undefined): boolean => !!s?.next?.around?.of && (s.next.strategy ?? "near") === "near";
/** Why a round around it would send nothing ("": it would). */
export function aroundSaid(t: TFn, a: Around | null | undefined): string {
  if (a?.mode !== "one" || !a.error) return "";
  return a.error.code === "no_best" ? t("rvAroundNoBest") : a.error.code === "all_unticked" ? t("rvAroundOff") : a.error.code === "nothing" && a.values ? t("rvAroundNone", { values: `\u2066${setWords(a.values)}\u2069` }) : a.error.text;
}
