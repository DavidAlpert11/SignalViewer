/* SWP-5: the words of the run bar (components/sweeps/RunBar.tsx). */
import { fmtInt, type Lang, type TFn } from "../i18n";

/** What the round button does, with its numbers (its tooltip and label; on screen it says *Run*, or what is left to go on
 *  with). `idle`: there is nothing to run from the bar; `until`: rounds go
 *  on by themselves; `left`: what a stop left of the last round; runs null: not counted yet. */
export function playWord(t: TFn, p: { idle: boolean; until: boolean; left: boolean; runs: number | null; k: number }, lang: Lang): string {
  if (p.idle) return t("rbRun");
  if (p.until) return t("plRunUntil");
  if (!p.runs) return t("rcRun", { k: p.k });
  const n = fmtInt(p.runs, lang);
  if (p.left) return p.runs === 1 ? t("rvGoOnOne") : t("rvGoOn", { n });
  return p.runs === 1 ? t("rnRunOne") : t("rnRunN", { n });
}

/** The one thing missing for the round: values before the command (`values`: the columns that have none). */
export function missingWord(t: TFn, miss: string[], values: string[]): string {
  if (!miss.length) return "";
  const first = miss.find((m) => m !== "command");
  return t("rbMissing", { what: !first ? t("rcMissCommand") : first === "params" ? t("rcMissParams") : t("rcMissRange", { list: values.join(", ") }) });
}
