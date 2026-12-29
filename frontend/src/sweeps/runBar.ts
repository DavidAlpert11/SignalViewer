/* SWP-5: the words of the run bar (components/sweeps/RunBar.tsx). */
import { fmtInt, type Lang, type TFn } from "../i18n";

/** What the round button does, with its numbers (its tooltip and label; on screen it says *Run*, or what is left to go on
 *  with). `idle`: there is nothing to run from the bar; `until`: rounds go
 *  on by themselves; `left`: what a stop left of the last round; runs null: not counted yet. */
export function playWord(t: TFn, p: { idle: boolean; until: boolean; left: boolean; runs: number | null; k: number; rounds?: number; inAll?: number }, lang: Lang): string {
  if (p.idle) return t("rbRun");
  if (p.until) return p.rounds ? t("rbRunRounds", { n: fmtInt(p.rounds, lang) }) : p.inAll ? t("rbRunInAll", { n: fmtInt(p.inAll, lang) }) : t("plRunUntil");
  if (!p.runs) return t("rcRun", { k: p.k });
  const n = fmtInt(p.runs, lang);
  if (p.left) return p.runs === 1 ? t("rvGoOnOne") : t("rvGoOn", { n });
  return p.runs === 1 ? t("rnRunOne") : t("rnRunN", { n });
}

/** The one thing missing for the round, of what `readiness` lists, in the order of the steps: what Columns still lacks
 *  (`values`: the columns that have none), and then the command. */
export function missingWord(t: TFn, miss: string[], values: string[]): string {
  const first = miss.find((m) => m !== "command") ?? miss[0];
  if (!first) return "";
  return t("rbMissing", { what: first === "command" ? t("rcMissCommand") : first === "params" ? t("rcMissParams") : t("rcMissRange", { list: values.join(", ") }) });
}
