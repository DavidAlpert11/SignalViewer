/* SF-1 (C4): what an answer may say when it does not cover everything - a ready table whose parameter sets did not each
   run in every scenario (nothing "holds in every scenario" there, and nothing failed), a question with no scenario
   (no "worst case"), and an input that was left out. One place: the counts and the words on every screen come from here. */
import { marked as withMarks } from "../i18n/drawn";
import type { TFn, TKey } from "../i18n";
import type { Judge, MissedBest } from "./model";
import { fmtValue } from "./scales";
import type { Study } from "./studyState";

/** What was measured, when no set ran in every scenario - for a ready table; a study run from the app is judged
 *  strictly (its missing runs are still to come). */
export const partOf = (s: Study) => (!s.studyTable && s.answer?.missed && s.answer.missed.whole === 0 ? s.answer.missed : null);

/** A ready table where some sets did not run in every scenario: counted where each was measured (evaluate.py `_held`). */
export const whereMeasured = (s: Study) => (!s.studyTable && s.question.combine !== "or" ? s.answer?.missed ?? null : null);

/** How many sets hold - the one count of every screen: in every scenario, or (`whereMeasured`) in those each one ran. */
export const heldOf = (s: Study): number => s.answer?.counts.held ?? partOf(s)?.holding ?? s.answer?.counts.holding ?? 0;

/** How many meet the goal's limit `i`, by the same rule. */
export function metOf(s: Study, i: number): { n: number; where: boolean } | undefined {
  const n = s.answer?.conditions[i]?.met;
  return n === undefined ? undefined : { n, where: !!whereMeasured(s) };
}

/** No best may be called the best yet (svcore/whole.no_star): runs of a counted round did not come back, or none of them matched,
 *  and nobody went on without them (C1); or a scenario value was never sent to a combination that may be better (V4); or a round runs now. */
export const unproven = (ws: { code: string; star?: boolean }[] | undefined): boolean =>
  !!ws?.some((w) => w.code === "runs_missing" || w.code === "so_far" || w.code === "round_not_matched" || (w.code === "never_sent" && !w.star));
export const noStar = (s: Study): boolean => unproven(s.answer?.warnings);

/** No scenario in the question (or a single one): no "in every scenario", no "worst case". */
export const noScenario = (s: Study): boolean => (s.answer ? s.answer.counts.combos <= 1 : !s.columns.some((c) => c.role === "hold" && !s.question.removed.includes(c.name)));

/** Each set is one run: its value is its value, not judged over anything. */
export const oneRun = (s: Study): boolean => !!s.answer && s.answer.counts.rows <= s.answer.counts.sets;

/** What "all" of a limit means here: in every scenario, where each was measured, or nothing to say. */
export const inAllText = (t: TFn, s: Study): string => (noScenario(s) ? "" : t(whereMeasured(s) ? "swInMeasured" : "swInAll"));

/** By what the goal judges a set, in words - "" when there is nothing to judge over. */
export function judgeText(t: TFn, s: Study, j: Judge | undefined): string {
  if (oneRun(s)) return "";
  return t(`${noScenario(s) ? "swJudgeRuns" : "swJudgeIn"}_${j ?? "worst"}` as TKey);
}

const value = (v: unknown): string => (typeof v === "number" ? fmtValue(v) : String(v ?? "–"));

/** "720 of 720 Kp + Ki were not measured at every wind…" - "" when every set ran everywhere. */
export function missedText(t: TFn, s: Study, marked = false): string {
  const own = (v: string) => (marked ? withMarks`\u2068${v}\u2069` : v);          // on the page: a name keeps its order in a Hebrew line
  const m = partOf(s);
  if (!m) return "";
  return t(s.question.conditions.length ? "swMissedHold" : "swMissedRan",
    { m: m.missed.toLocaleString(), n: m.sets.toLocaleString(), k: m.holding.toLocaleString(), p: own(m.params.join(" + ")), h: own(m.holds.join(" + ")) });
}

/** The inputs left out, and where the best was measured: "wind was left out; the best was measured at wind 0". */
export const leftOutText = (t: TFn, s: Study): string[] => (s.answer?.leftOut ?? []).filter((x) => s.columns.find((c) => c.name === x.column)?.why?.code !== "source").map((x) =>
  (x.at.length ? t("swLeftOutAt", { c: x.column, v: x.at.map(value).join(", ") }) : t("swLeftOut", { c: x.column })));

export const scenarioText = (at: Record<string, unknown>): string => Object.entries(at).map(([k, v]) => `${k} ${value(v)}`).join(", ");
/** ... and the table it is from, of several put together: the source column is no input of anybody's. */
export function withTable(p: Record<string, unknown>, s: Study): string {
  const { [s.columns.find((c) => c.why?.code === "source")?.name ?? ""]: from, ...rest } = p;
  return setText(rest) + (from ? ` (${String(from).replace(/\.[a-z0-9]{2,8}$/i, "")})` : "");
}
export const setText = (p: Record<string, unknown>): string => Object.entries(p).filter(([, v]) => v !== null && v !== undefined).map(([k, v]) => `${k} = ${value(v)}`).join(", ");

/** What the best of one scenario (or of one table) gives: its value; of several goals, each by its name. */
export const goalsText = (b: MissedBest | null | undefined): string => (!b ? "–" : (b.goals?.length ?? 0) > 1 ? b.goals!.map((g) => `${g.column} ${value(g.value)}`).join(", ") : typeof b.goal === "number" ? fmtValue(b.goal) : "–");

/** What the headline of a state tells by itself: the strip does not say it again, nor offer the same buttons. */
export const TOLD: Record<string, string[] | undefined> = { missing: ["runs_missing"], incomplete: ["runs_missing", "lacking"], unmatched: ["runs_missing", "round_not_matched"], never_sent: ["lacking"] };
