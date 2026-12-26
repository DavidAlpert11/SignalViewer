import { marked } from "../i18n/drawn";
import { useT, type TKey } from "../i18n";
import type { RoundRun } from "./studyTypes";

/** A name or a value inside a sentence: it must not flip the sentence; a number to six digits. */
export const iso = (v: unknown): string => marked`\u2068${typeof v === "number" ? Number(v.toPrecision(6)) : v ?? ""}\u2069`;

/** C3: why a run has no result, in the page's language (what the program itself said stays as it said it). */
export function useRunWhy(): (r: RoundRun) => string {
  const t = useT();
  return (r) => (r.why ? t(`rxWhy_${r.why.code}` as TKey, { exit: r.why.exit ?? "", said: iso(r.why.said), column: iso(r.why.column), sent: iso(r.why.sent), back: iso(r.why.back) }) : r.reason ?? "");
}
