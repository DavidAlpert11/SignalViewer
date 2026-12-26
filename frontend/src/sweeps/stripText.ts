/* The words of the strip (rules L - O): what the server says as codes, in the page's language. Pure. */
import { joined, marked } from "../i18n/drawn";
import { dictionaries, type TFn, type TKey } from "../i18n";
import { fmtValue } from "./scales";
import type { Said } from "./helpApi";
import type { Chip, ChipBest, ComputedOn, Cut, GoalParts } from "./stripApi";

/** A name, a value or a list inside a sentence: it keeps its own order in a Hebrew line. */
export const iso = (v: unknown): string => marked`\u2068${v ?? ""}\u2069`;
const ltr = (v: string): string => marked`\u2066${v}\u2069`;

/** The one way rounds are shown, as the server says them (rounds_reader.said): `1-5, 9, 10`. */
export function roundsText(rounds: number[]): string {
  const ks = [...new Set(rounds)].sort((a, b) => a - b), out: string[] = [];
  for (let i = 0; i < ks.length;) {
    let j = i;
    while (ks[j + 1] === ks[j] + 1) j++;
    if (j - i > 1) out.push(`${ks[i]}-${ks[j]}`); else for (let k = i; k <= j; k++) out.push(String(ks[k]));
    i = j + 1;
  }
  return out.join(", ");
}
/** ... in a sentence: read in its own direction, each range as it is written ("סבבים 1, 3": 1 first). */
export const roundsIn = (rounds: number[]): string => joined(roundsText(rounds).split(", ").map(ltr), ", ");
/** A ready table's name as a person says it: no extension. */
export const stem = (n: string): string => n.replace(/\.(csv|tsv|txt|xlsx?|parquet|mat|json|h5|hdf5)$/i, "");
export const chipKey = (c: Chip): string => (c.round !== undefined ? `r${c.round}` : `t:${c.table}`);
export const chipName = (t: TFn, c: Chip): string => (c.round !== undefined ? t("tpRound", { k: c.round }) : stem(c.name ?? c.table ?? ""));

export const valueText = (v: unknown): string => (typeof v === "number" ? fmtValue(v) : String(v ?? "–"));
export const setText = (v: Record<string, unknown>): string => ltr(Object.entries(v).filter(([, x]) => x !== null && x !== undefined).map(([k, x]) => `${k} = ${valueText(x)}`).join(", "));
const several = (b: ChipBest): boolean => (b.goals?.length ?? 0) > 1;
/** its number is a weighted score, not a value of the goal (nor each goal's own value) */
export const scored = (b: ChipBest | null | undefined): boolean => !!b && !several(b) && b.score !== null && b.score !== undefined;
/** the number a best is known by; of several goals each one's with its name: a weighted score alone tells nobody anything */
export const bestNumber = (b: ChipBest | null | undefined): string => (!b ? "–" : several(b) ? ltr(b.goals!.map((x) => `${x.column} ${valueText(x.value)}`).join(", ")) : ltr(valueText(b.score ?? b.goal)));

/** ... of a joined table some of whose combinations the rounds ran again: the best of the rest. "" - nothing to say. */
export const bestOfNew = (t: TFn, c: Chip): string => (c.new !== undefined && c.new > 0 && c.new < c.runs ? t("tpBestNew", { n: c.new }) : "");
/** ... with none left there is no best of its own to say: why instead. */
export const noneNew = (t: TFn, c: Chip): string => (c.new !== 0 ? "" : t(c.all_ran ? "tpAllRan" : "tpNoneIn"));

/** The runs of a round that gave no result, each by what became of it - the same words on every screen: failed, or never run (stopped, not started). */
export const noResultSaid = (t: TFn, x: { failed?: number; not_run?: number }): string =>
  [x.failed ? t("tpNFailed", { n: x.failed.toLocaleString() }) : "", x.not_run ? t("tpNNotRun", { n: x.not_run.toLocaleString() }) : ""].filter(Boolean).join(", ") || "0";

/** Why a chip is not in the calculation ("" - it is). */
export function chipState(t: TFn, c: Chip): string {
  if (c.why === "compare" || c.as === "compare") return t("tpToCompare");
  if (c.why === "left_out") return t("tpLeftOut");
  if (c.why && c.why !== "unticked") return t(`tpWhy_${c.why}` as TKey);
  return c.counted ? "" : t(c.table !== undefined ? "tpWhy_unticked" : "tpNotCounted");
}

const has = (key: string): key is TKey => key in dictionaries.en;
/** What the table's check or the double rows say. A code with no words here: the server's English, never nothing. */
export function matchText(t: TFn, s: Said, area: "tpMt" | "tpDb" = "tpMt"): string {
  const key = `${area}_${s.code}`;
  if (!has(key)) return s.text ?? s.code;
  return t(key, Object.fromEntries(Object.entries(s.args ?? {}).map(([k, v]) => [k, typeof v === "number" ? (Number.isInteger(v) ? v : valueText(v)) : iso(k === "name" ? stem(String(v ?? "")) : Array.isArray(v) ? v.join(", ") : v)])));
}

/** Which rounds and tables the calculation is on: "rounds 2, 3 and design_B" (M7: many - "7 of 12 rounds (1-5, 9, 10)"). */
export function onWhat(t: TFn, on: ComputedOn, many: boolean): string {
  const n = on.rounds.length, of = n + on.not_counted.length;
  const rounds = !n ? "" : many && of > n ? t("tpOnMany", { n, of, list: roundsIn(on.rounds) }) : t(n === 1 ? "tpOnRound" : "tpOnRounds", { list: roundsIn(on.rounds) });
  const tables = (on.tables ?? []).map((x) => iso(stem(x.name)));
  const all = [...(rounds ? [rounds] : []), ...tables];
  return all.length < 2 ? all[0] ?? "" : t("tpAnd", { a: joined(all.slice(0, -1), ", "), b: all[all.length - 1] });
}
export const cutText = (t: TFn, c: Cut): string => t(`tpCut_${c.code}` as TKey, { n: c.n.toLocaleString(), expr: ltr(c.expr ?? ""), names: iso(Object.keys(c.columns ?? c.left ?? {}).join(", ")) });

/** How the calculation came to its rows, whole: the sentence of the strip as plain text (the page for the boss). */
export function sentenceText(t: TFn, on: ComputedOn, many: boolean): string {
  const out = [t("tpOn", { what: onWhat(t, on, many) })];
  if (on.sent !== undefined) {
    if (on.rounds.length) out.push([t("tpBack", { back: (on.back ?? 0).toLocaleString(), sent: on.sent.toLocaleString() }), ...lostText(t, on)].join(", ") + ".");
  } else out.push(t(on.no_result ? "tpRead" : "tpReadAll", { n: (on.rows ?? 0).toLocaleString(), e: (on.no_result ?? 0).toLocaleString() }));
  if (on.written) out.push(t("tpWritten", { list: roundsIn(on.written.rounds), n: on.written.runs.toLocaleString() }));
  if (on.not_counted.length) out.push(t(on.not_counted.length === 1 ? "tpOut" : "tpOuts", { list: roundsIn(on.not_counted) }));
  if (on.tables_not_counted?.length) out.push(t("tpTablesOut", { list: joined(on.tables_not_counted.map((x) => iso(stem(x.name))), ", ") }));
  if (on.cut.length) out.push(`${t("tpInCalc", { n: on.runs.toLocaleString() })} ${on.cut.map((c) => cutText(t, c)).join("; ")}.`);
  if (on.fixed) out.push(`${t("tpFixed", { n: on.fixed })}.`);
  return out.join(" ");
}
export const lostText = (t: TFn, on: ComputedOn): string[] => ([["failed", "tpFailed"], ["not_run", "tpNotRun"], ["unmatched", "tpUnmatched"], ["waiting", "tpWaiting"]] as const)
  .filter(([k]) => on[k]).map(([k, key]) => (on[k] === 1 ? t(`${key}1`) : t(key, { n: on[k]!.toLocaleString() })));
/** How a round's sets were chosen (its record; none: near the best). */
export const howText = (t: TFn, how?: string): string => (how === "typed" ? t("rxTyped") : has(`nrBy_${how || "near"}`) ? t(`nrBy_${how || "near"}` as TKey) : how ?? "");

/** What changed in the goal between two rounds: only that, in the page's words (it was the engine's own line, twice). */
export function goalChange(t: TFn, was: GoalParts, now: GoalParts): string {
  const limit = (x: string) => iso(x.replace(/\s*(<=|>=|==|!=|<|>)\s*/, " $1 ")), aim = (g: GoalParts) => t(g.sense === "max" ? "tpGoalMax" : "tpGoalMin", { c: iso(g.expr) });
  const added = now.limits.filter((x) => !was.limits.includes(x)), gone = was.limits.filter((x) => !now.limits.includes(x));
  return [was.sense !== now.sense || was.expr !== now.expr ? (was.expr && now.expr ? t("tpDtGoal", { was: aim(was), now: aim(now) }) : now.expr ? t("tpGoalSet", { now: aim(now) }) : t("tpGoalGone")) : "",
    added.length ? t("tpLimitAdded", { list: joined(added.map(limit), ", ") }) : "", gone.length ? t("tpLimitGone", { list: joined(gone.map(limit), ", ") }) : "",
    was.over && now.over && was.over !== now.over ? t("tpJudged", { how: t(`swJudgeIn_${now.over}` as TKey) }) : ""].filter(Boolean).join("; ") || t("tpGoalOther");
}
