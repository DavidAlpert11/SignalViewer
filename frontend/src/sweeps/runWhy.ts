import { marked } from "../i18n/drawn";
import { useT, type TKey } from "../i18n";
import type { RoundRun } from "./studyTypes";

/** A name or a value inside a sentence: it must not flip the sentence; a number to six digits. */
export const iso = (v: unknown): string => marked`\u2068${typeof v === "number" ? Number(v.toPrecision(6)) : v ?? ""}\u2069`;

/** Every code the server gives (svcore/launcher.RUN_WHY; backend/tests/test_run_words.py holds the two together). Another one: its own English. */
const KNOWN = new Set(["bad_file", "exit", "far", "marker", "no_file", "not_back", "not_started", "start_denied", "start_interpreter", "start_missing", "start_other", "stopped", "time_limit", "unmatched"]);

/** C3: why a run has no result, in the page's language (what the program itself said stays as it said it). */
export function useRunWhy(): (r: Pick<RoundRun, "why" | "reason">) => string {
  const t = useT();
  return (r) => (r.why && KNOWN.has(r.why.code) ? t(`rxWhy_${r.why.code}` as TKey, { program: iso(r.why.program), name: iso(r.why.name), exit: r.why.exit ?? "", said: iso(r.why.said), column: iso(r.why.column), sent: iso(r.why.sent), back: iso(r.why.back), s: r.why.limit_s ?? "" }) : r.reason ?? "");
}
