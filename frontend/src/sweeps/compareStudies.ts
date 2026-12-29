/* FIN-1 B1: the comparison of studies in words - its table's cells, why two goals cannot be held against each other, which is better,
   and the piece of the report. The numbers are the server's (svcore/study_compare.py). */
import { ltrIn, marked, nameIn } from "../i18n/drawn";
import { translate, type TFn, type TKey } from "../i18n";
import { call } from "../api";
import { useApp } from "../store";
import { addTextToReport, metaOf } from "../reportDoc";
import { pickStudies, type AskedStudy } from "./compareAsk";
import { fmtValue } from "./scales";
import { samePath, useSweeps } from "./state";
import { useStudyPanel } from "./studyStore";
import { onStudy } from "./keptStudies";
import type { Study } from "./studyTypes";

export interface Cell { text: string; code?: string; words?: string[]; marks?: number[] }
export interface DiffRow { group: string; key: string; name: string; cells: (Cell | null)[] }
export interface Judged { limit: string; column: string | null; met: boolean | null; by: number | null; value: number | null; at: Record<string, unknown> | null }
type Values = Record<string, unknown>;
interface Best { meets: boolean; values: Values; goal: number | null; goal_name: string; results: Record<string, { lo: number; hi: number }>; limits: Judged[]; runs: number; incomplete: boolean }
export interface Compared {
  path: string; name: string; dirty: boolean; running: boolean; error: string; why: string; renamed: { was: string; name: string }[];
  rounds: number; runs: number; tried: number; meet: number; best: Best | null;
}
interface LimitPair { name: string; side: string; first: string | null; this: string | null; in_first: boolean; in_this: boolean }
export interface Reason { code: string; first?: string | boolean | null; this?: string | null; name?: string; both?: boolean; limits?: LimitPair[] }
interface Winner { better: number | null; equal: boolean; by: number | null; compared: number[] }
interface ByFirst extends Winner { sides: ({ missing: string[]; why?: string; limits?: Judged[]; meets?: boolean; same?: boolean; best?: { values: Values; goal: number | null } | null; meet?: number } | null)[] }
export type Point = [number, number, boolean];
export interface Comparison {
  studies: Compared[]; differs: DiffRow[]; same: string[]; inputs: string[]; results: string[]; limits: string[];
  verdict: Winner & { first: number | null; why: Record<string, Reason[]> }; by_first: ByFirst | null;
  picture: { params: Record<string, Point[][]>; why: string; goal: string; not_drawn: number[] };
}

export const letter = (i: number): string => "ABC"[i] ?? String(i + 1);
/** A study by its letter and its name. */
export const called = (d: Comparison, i: number): string => ltrIn(`${letter(i)} (${d.studies[i].name})`);
export const num = (v: unknown): string => (typeof v === "number" ? fmtValue(v) : v === null || v === undefined ? "–" : String(v));
/** `temp <= 135` as a reader has it. */
export const nice = (s: string): string => s.replace(/<=/g, "≤").replace(/>=/g, "≥");
const ltr = (s: string) => ltrIn(nice(s));

const WORDS = new Set(["yes", "table", "demo", "between", "no_goal", "scen_all", "scen_sample", "scen_chosen", "judge_worst", "judge_mean", "judge_median", "judge_p90", "judge_best",
  "way_near", "way_genetic", "way_pool", "way_left", "way_external", "way_manual", "worst", "mean", "median", "p90"]);
const word = (t: TFn, code: string): string => (WORDS.has(code) ? t(`stcW_${code}` as TKey) : code);

export function cellText(t: TFn, c: Cell | null): string {
  if (!c) return "–";
  if (c.words) return c.words.join(" ");
  return [nice(c.text), c.code ? word(t, c.code) : ""].filter(Boolean).join(", ");
}
/** What a line of *What differs* is about. */
export function rowText(t: TFn, r: DiffRow): string {
  return r.name ? t(`stcRow_${r.key}` as TKey, { name: nameIn(nice(r.name)) }) : t(`stcRow_${r.key}` as TKey);
}
export const sameText = (t: TFn, d: Comparison): string => (d.same.length ? t("stcSame", { list: d.same.map((g) => t(`stcG_${g}` as TKey)).join(", ") }) : "");

/** Why the goal of study `i` is not held against the first one's: a sentence each. */
export function whyTexts(t: TFn, d: Comparison, i: number): string[] {
  const a = letter(d.verdict.first ?? 0), b = letter(i);
  return (d.verdict.why[String(i)] ?? []).flatMap((r) => {
    if (r.code === "limits") return (r.limits ?? []).map((x) => {
      const name = nameIn(nice(x.name));
      if (!x.in_first) return t("stcLimitOnly", { who: b, name, value: ltr(x.this ?? ""), other: a });
      if (!x.in_this) return t("stcLimitOnly", { who: a, name, value: ltr(x.first as string ?? ""), other: b });
      return t("stcLimits", { a, b, name, first: ltr(String(x.first ?? "")), other: ltr(x.this ?? "") });
    });
    if (r.code === "no_goal") return [r.both ? t("stcNoGoals") : t("stcNoGoal", { who: r.first ? a : b })];
    if (r.code === "scenarios") return [t("stcScenarios", { a, b, name: nameIn(r.name), first: ltr(String(r.first ?? "–")), other: ltr(r.this ?? "–") })];
    if (r.code === "judged") return [t("stcJudged", { a, b, first: word(t, `judge_${String(r.first)}`), other: word(t, `judge_${r.this}`) })];
    if (r.code === "goal" || r.code === "direction") return [t("stcGoals", { a, b, first: ltr(String(r.first)), other: ltr(r.this ?? "") })];
    return [t(`stcWhy_${r.code}` as TKey)];
  });
}

const goals = (of: number[], goal: (i: number) => number | null | undefined): string =>
  of.filter((i) => typeof goal(i) === "number").map((i) => `${letter(i)} ${num(goal(i))}`).join(", ");

/** Which gave the better answer, or that it cannot be said: one line. */
export function verdictText(t: TFn, d: Comparison): string {
  const v = d.verdict;
  if (v.first === null) return t("stcNoneRan");
  if (d.studies.filter((x) => x.tried).length < 2) return t("stcOneRan", { who: called(d, v.first) });
  if (v.compared.length < 2) return t("stcNotAlike");
  const name = nameIn(d.studies[v.first].best?.goal_name || t("stcScore"));
  const off = Object.keys(v.why).map((i) => letter(Number(i))).join(", "), out = (said: string) => (off ? marked`${said}; ${t("stcLeftOut", { list: off })}` : said);
  if (v.equal) return out(t("stcEqual", { list: v.compared.map(letter).join(", "), goal: name, value: num(d.studies[v.compared[0]].best?.goal) }));
  if (v.better === null) return t("stcNoneMeets");
  if (v.by === null) return out(t("stcOnlyOne", { who: called(d, v.better) }));
  return out(t("stcBetter", { who: called(d, v.better), goal: name, list: goals(v.compared, (i) => (d.studies[i].best?.meets ? d.studies[i].best?.goal : null)) }));
}
/** The same by the first study's limits, where the limits differ. */
export function byFirstText(t: TFn, d: Comparison): string {
  const f = d.by_first, a = letter(d.verdict.first ?? 0);
  if (!f || f.compared.length < 2) return "";
  if (f.equal) return t("stcFirstEqual", { a });
  if (f.better === null) return t("stcFirstNone", { a });
  if (f.by === null) return t("stcFirstOnly", { a, who: called(d, f.better) });
  return t("stcFirstBetter", { a, who: called(d, f.better), list: goals(f.compared, (i) => f.sides[i]?.best?.goal) });
}

export const rangeText = (r: { lo: number; hi: number } | undefined): string => (!r ? "–" : r.lo === r.hi ? num(r.lo) : `${num(r.lo)} … ${num(r.hi)}`);
export function limitText(t: TFn, q: Judged | undefined): string {
  if (!q) return t("stcNoLimit");
  if (q.met === null) return t("stcNotKnown");
  const by = q.by === null ? "" : t(q.met ? "stcInside" : "stcOver", { by: num(q.by) });
  return [q.met ? t("stcMet") : t("stcBroken"), q.value === null ? "" : num(q.value), by].filter(Boolean).join(", ");
}
export const valuesText = (v: Values): string => Object.entries(v).map(([k, x]) => `${k} ${num(x)}`).join(", ");
/** By the first study's limits: does what is best above meet them, and what is best by them. */
export function firstLimitText(t: TFn, d: Comparison, i: number): string {
  const s = d.by_first?.sides[i];
  if (!s) return "–";
  if (s.missing.length) return t("stcNoColumn", { list: s.missing.map(nameIn).join(", ") });
  if (s.why) return s.why;
  const off = (s.limits ?? []).filter((q) => q.met === false).map((q) => t("stcOffIs", { limit: ltr(q.limit), said: limitText(t, q) }));
  return off.length ? off.join("; ") : s.meets ? t("stcMeetsThem") : t("stcNotKnown");
}
export function firstBestText(t: TFn, d: Comparison, i: number): string {
  const s = d.by_first?.sides[i];
  if (!s || s.missing.length || s.why) return "–";
  return !s.best ? t("stcNone") : s.same ? t("stcSameBest") : valuesText(s.best.values) + (s.best.goal === null ? "" : ` (${num(s.best.goal)})`);
}

/** What stands beside a study's name: what one must know before reading its numbers. */
export function notes(t: TFn, x: Compared): string[] {
  return [...(x.error ? [x.error] : []), ...(x.why ? [x.why] : []), ...(x.running ? [t("stcRunning")] : []), ...(x.dirty ? [t("stcDirty")] : []),
    ...(x.best?.incomplete ? [t("stcPartly")] : []), ...x.renamed.map((r) => t("stcRenamed", { was: nameIn(r.was), name: nameIn(r.name) }))];
}

/** Asked with the open study as it is in hand, also when it was ticked in the list. */
export function askCompare(of: AskedStudy[]): Promise<Comparison> {
  const { study, path, open } = useStudyPanel.getState();
  const mine = (x: AskedStudy) => open && !!study && (x.open || samePath(x.path, path));
  return call<Comparison>("/api/sweeps/study/compare", { studies: of.map((x): { path: string; study?: Study } => (mine(x) && study ? { path: x.path, study } : { path: x.path })) });
}
/** *Compare with another study…*: the open study is the first; none open: any two of the list. */
export function compareWithAnother(): void {
  const st = useSweeps.getState(), c = st.common;
  const name = c.path.split(/[\\/]/).pop()?.replace(/\.svstudy\.json$/i, "") || c.study?.name || "";
  pickStudies(onStudy(st) && c.study ? { path: c.path, name, open: true } : null);
}

const bar = (s: string) => s.replace(/\|/g, "\\|").replace(/\n/g, " ");
/** The comparison as a piece of the report: the sentence, what differs, the bests - Markdown tables. */
export function reportPiece(t: TFn, d: Comparison): string {
  const line = (cells: string[]) => `| ${cells.map(bar).join(" | ")} |`;
  const table = (first: string, rows: string[][]) => (rows.length ? [line([first, ...d.studies.map((_, i) => called(d, i))]), line(["", ...d.studies.map(() => "")].map(() => "---")), ...rows.map(line)].join("\n") : "");
  const each = (f: (x: Compared, i: number) => string) => d.studies.map(f);
  const v = d.verdict;
  const why = Object.keys(v.why).flatMap((i) => whyTexts(t, d, Number(i)));
  const said = [verdictText(t, d), ...why, byFirstText(t, d)].filter(Boolean).map((x) => (/[.:!?]$/.test(x) ? x : `${x}.`)).join(" ");
  const best = [
    ...d.inputs.map((n) => [n, ...each((x) => num(x.best?.values[n]))]),
    ...(d.studies.some((x) => typeof x.best?.goal === "number") ? [[t("stcGoal"), ...each((x) => (typeof x.best?.goal === "number" ? `${x.best.goal_name || t("stcScore")}: ${num(x.best.goal)}` : "–"))]] : []),
    ...d.results.map((n) => [n, ...each((x) => rangeText(x.best?.results[n]))]),
    ...d.limits.map((n) => [nice(n), ...each((x) => (x.best ? limitText(t, x.best.limits.find((q) => q.limit === n)) : "–"))]),
    [t("stcMeet"), ...each((x) => (x.tried ? t("stcMeetOf", { n: x.meet, of: x.tried }) : "–"))],
  ];
  const errors = d.studies.flatMap((x, i) => notes(t, x).map((n) => `${called(d, i)}: ${n}`));
  return [`## ${t("stcTitle")}`, said, ...errors, `### ${t("stcDiffers")}`, table("", d.differs.map((r) => [rowText(t, r), ...r.cells.map((c) => cellText(t, c))])) || t("stcNothing"), sameText(t, d),
    `### ${t("stcBests")}`, table("", best)].filter(Boolean).map(inOrder).join("\n\n");
}
/** In a Hebrew report "99.75 … 118.4" and "≤ 120" are each one piece, read from left to right (on the screen the page holds them itself). */
const inOrder = (text: string): string => (/[\u0590-\u05ff]/.test(text) ? text.replace(/(?:[-\w.]+ )?[≤≥<>] ?-?\d[\d.,e-]*|-?\d[\d.,e-]* … -?\d[\d.,e-]*/g, "\u2066$&\u2069") : text);
export function putCompareInReport(d: Comparison): void {
  const st = useApp.getState(), lang = metaOf(st.ws, st.lang).lang;
  addTextToReport(reportPiece((k, v) => translate(lang, k, v), d));
}
