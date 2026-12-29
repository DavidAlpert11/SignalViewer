/* FIN-1 C5, B5, B3, B6: what the search's estimates know of the study's runs (svcore/what_matters.py), asked once for an answer and
   never while a round runs; its words, and which rows of the answer the combinations it names are. */
import { useEffect, useRef, useState } from "react";
import { fmtInt, fmtNum, type TFn } from "../i18n";
import { marked } from "../i18n/drawn";
import type { Answer } from "./model";
import { labelOf } from "./scales";
import { studyApi } from "./studyApi";
import { reqOf, useStudyPanel } from "./studyStore";
import type { Knows, Study } from "./studyTypes";

type Lang = "en" | "he";
type Values = Record<string, unknown>;

/** What is known of the study in hand; null: not asked, or nothing to know. at: the answer on screen (a new one asks again). */
export function useKnows(on: boolean, at: unknown): Knows | null {
  const study = useStudyPanel((s) => (on ? s.study : null)), running = useStudyPanel((s) => s.loopProgress?.running ?? false), asked = useRef(0);
  const [got, setGot] = useState<{ key: string; k: Knows | null }>({ key: "", k: null });
  // what it is worked out from: the rounds counted, the goal, the limits and the values typed (a note or a name asks nothing)
  const key = !study?.history?.length || running ? "" : JSON.stringify([study.name, study.history.map((r) => [r.round, r.proposals.length]), study.tables, study.search, study.start, study.shared, study.next, study.combine]);
  useEffect(() => {
    if (!key || !at) return;
    const my = ++asked.current;
    const h = window.setTimeout(() => {
      studyApi.knows(reqOf()).then((k) => { if (my === asked.current) setGot({ key, k }); }).catch(() => { if (my === asked.current) setGot({ key, k: null }); });
    }, 250);
    return () => window.clearTimeout(h);
  }, [key, at]);
  return key && got.key === key ? got.k : null;
}

const HARDLY = 0.02, MOST = 8;
/** The bars: those that do something, and the names of the others. */
export function barsOf(by: Knows["matters"][number]["by"]): { bars: { name: string; part: number }[]; rest: string[] } {
  const bars = by.filter((x) => x.part >= HARDLY).slice(0, MOST);
  return { bars, rest: by.filter((x) => !bars.includes(x)).map((x) => x.name) };
}

/** An entry that is of the goal itself: one result, or the score several are weighed into (`isScore`). */
export const ofGoal = (of: string): boolean => of === "#goal" || of === "#score";
export const isScore = (k: Knows): boolean => k.matters.some((m) => m.of === "#score");

const iso = (v: string) => marked`\u2068${v}\u2069`;
export const whyNoBars = (t: TFn, why: Knows["matters"][number]["why"]): string => t(why === "few" ? "kwFew" : why === "same" ? "kwSame" : "kwWeak");

/** "power matters only together with gear." */
export function togetherSaid(t: TFn, k: Knows, goal: string): string {
  const x = k.together;
  return !x ? "" : t(x.only ? "kwOnly" : "kwBoth", { a: iso(x.a), b: iso(x.b), goal: iso(goal) });
}

/** "4.05, and 6 others cannot be told from it." - of a score: "The score 0.87, and ..." */
export function alikeSaid(t: TFn, lang: Lang, k: Knows): string {
  const x = k.alike, score = t("cc_score"), said = isScore(k) ? `${score[0].toUpperCase()}${score.slice(1)} ` : "";
  return !x ? "" : t(x.count === 0 ? "kwAlike0" : x.count === 1 ? "kwAlike1" : "kwAlike", { best: said + iso(fmtNum(x.goal, lang, 4)), n: fmtInt(x.count, lang) });
}

/** "Loosening temp from 150 to 155 is expected to give cost 3.1 instead of 3.4 (an estimate; 6 combinations to check)." */
export function costSaid(t: TFn, lang: Lang, k: Knows, goal: string): string {
  const x = k.costs;
  if (!x) return "";
  // as many digits as it takes to see the gain, and no more: it is an estimate
  const digits = Math.min(6, Math.max(3, Math.ceil(Math.log10(Math.max(Math.abs(x.now), Math.abs(x.then)) / Math.max(x.gain, 1e-12))) + 1));
  return t(x.measured ? "kwCostRan" : "kwCost", { name: iso(x.column), from: fmtNum(x.from, lang), to: fmtNum(x.to, lang), goal: iso(goal), then: iso(fmtNum(x.then, lang, digits)), now: iso(fmtNum(x.now, lang, digits)), n: fmtInt(x.sets.length, lang) });
}

/** The rows of the answer these combinations are (the study's names are the table's own ones renamed). */
export function rowsOf(a: Answer, file: Study | null, table: string | null | undefined, sets: Values[]): number[] {
  const own = Object.fromEntries(Object.entries(file?.tables.find((x) => x.id === table)?.rename ?? {}).map(([raw, shared]) => [shared, raw]));
  const names = Object.keys(sets[0] ?? {}), cols = names.map((n) => a.sets.find((c) => c.name === n) ?? a.sets.find((c) => c.name === own[n]));
  if (!names.length || cols.some((c) => !c)) return [];
  const word = (v: unknown) => (typeof v === "number" ? Number(v.toPrecision(6)) : String(v)), want = new Set(sets.map((s) => JSON.stringify(names.map((n) => word(s[n])))));
  // (the answer holds 32-bit floats: equal to six digits)
  return Array.from({ length: cols[0]!.values.length }, (_, i) => i).filter((i) => want.has(JSON.stringify(cols.map((c) => word(c!.kind === "cat" ? labelOf(c!, c!.values[i]) : c!.values[i])))));
}
