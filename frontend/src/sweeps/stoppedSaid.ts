/* RES-1 A4: why the rounds stopped, and that a better one than the choice was found - the words and the one answer, for
   Results and for the run bar. The choice never changes by itself: *Take it* chooses the better one, *Keep mine* writes it
   beside the choice as seen (the field that keeps the best of the day it was made), so that only a still better one is
   told again (svcore/sweep/conclusion.py _chosen). */
import { fmtNum, type TFn, type TKey } from "../i18n";
import { choose, fileOf, type Conclusion } from "./conclusion";
import { promiseSaid } from "./knownSaid";
import type { Chosen } from "./model";
import { useSweeps, type Study } from "./state";
import { editStudy } from "./studyStore";
import type { LoopProgress } from "./studyTypes";

/** How the loop ended, as a person calls it - not "waiting" and not an error: those are said where the buttons are. */
const ENDS = ["converged", "no_solution", "target", "max_rounds", "max_runs", "exhausted", "time"];

/** "Stopped after round 5: 2 rounds with nothing better." - "" while a round runs, or before the loop has ended. */
export function stoppedSaid(t: TFn, p: LoopProgress | null | undefined, lang: "en" | "he" = "en"): string {
  if (!p || p.running || !ENDS.includes(p.state)) return "";
  const best = p.points.filter((x) => x.counted !== false).map((x) => x.best);
  const same = best.length - 1 - best.findIndex((_, i) => best.slice(i).every((v) => v === best.at(-1)));
  const last = p.points.filter((x) => x.counted !== false).at(-1), along = last?.front, since = along ? last.round - along.grew : 0;
  const why = p.state === "converged" ? along ? (along.by >= 0.0005 ? t("frEnd", { n: since, pct: fmtNum(along.by * 100, lang, 1) }) : t("frEndNone", { n: since })) : (same > 1 ? t("lpEnd_converged", { n: same }) : t("lpEnd_convergedPct")) : t(`lpEnd_${p.state}` as TKey);
  const more = p.state === "converged" && !along ? promiseSaid(t, lang, p) : "";      // beside *converged*: what one more round may bring
  return t("lpEndSaid", { k: p.round, why: more ? `${why}; ${more}` : why });
}

/** The better one found since the choice, or null. */
export function betterThanMine(c: Conclusion | null) {
  const d = c?.chosen;
  return d?.said?.code === "chosen_beaten" && d.beaten_by && d.now && typeof d.now.goal === "number" && typeof d.beaten_by.goal === "number"
    ? { now: d.now.goal, then: d.beaten_by.goal, values: d.beaten_by.values } : null;
}

/** "A better one than your choice was found: 5.036 instead of 6.243 (-19 %)" */
export function betterSaid(t: TFn, lang: "en" | "he", c: Conclusion | null): string {
  const b = betterThanMine(c);
  if (!b) return "";
  const pct = b.now ? ((b.then - b.now) / Math.abs(b.now)) * 100 : 0;
  return t("lpBetter", { then: fmtNum(b.then, lang, 4), now: fmtNum(b.now, lang, 4), pct: Math.abs(pct) >= 0.5 ? ` (${pct < 0 ? "−" : "+"}${fmtNum(Math.abs(pct), lang, 2)} %)` : "" });
}

/** *Take it*: the better one is the choice now - no reason is written for the person. */
export async function takeBetter(study: Study, c: Conclusion): Promise<void> {
  const b = betterThanMine(c);
  if (b) await choose(study, b.values);
}

/** *Keep mine*: the choice stays, and this better one is no news any more. One Undo. */
export function keepMine(study: Study, c: Conclusion): void {
  const b = betterThanMine(c);
  if (!b) return;
  const best = { set: b.values, goal: b.then };
  if (fileOf(study)) editStudy((x) => { const y = x as typeof x & { chosen?: Chosen }; if (y.chosen) y.chosen = { ...y.chosen, best }; return y; });
  else if (study.question.chosen) useSweeps.getState().setQuestion({ chosen: { ...study.question.chosen, best } });
}
