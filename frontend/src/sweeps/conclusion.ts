/* Rules T - T3: the answer's whole conclusion as the server gives it (backend svcore/sweep/conclusion.py) - asked after every
   new answer, never worked out here. What is said of it is the server's sentence by its code (i18n sweepsConclude.ts). */
import { changed, joined, marked } from "../i18n/drawn";
import { calledInOrder, inOrder, nameValue, setInOrder } from "./naming";
import { onStudy } from "./keptStudies";
import { useEffect, useRef, useState } from "react";
import { dictionaries, type TFn, type TKey } from "../i18n";
import { sweepApi, type ConclusionQuestion, type WhatIf } from "./api";
import type { ConclusionHead, Chosen, Condition, Conclusion, Concluded, ConclusionPlace } from "./model";
import { fmtValue } from "./scales";
import { answerOnItsWay, assumptionsOf, useSweeps, wireQuestion, type Study } from "./state";
import { runsFromApp } from "./missing";
import { editStudy, useStudyPanel } from "./studyStore";

export type { Chosen, Conclusion, Concluded, ConclusionPlace, WhatIf };
export type SetValues = Record<string, string | number>;

/** The study whose rounds the open table is, or null: then the table keeps its own decision. */
/** The study file a table on screen is of: the study in hand, while the table is its own (J1); null: a table by itself. */
export const fileOf = (s: Study) => { const c = useStudyPanel.getState(); return !c.demo && s.studyTable && onStudy(useSweeps.getState()) ? c.study : null; };
/** Whether the study can send runs: a ready table has no button that runs (T3.8). */
export const canRun = (s: Study): boolean => !!fileOf(s) && runsFromApp();

export function conclusionQuestion(s: Study): ConclusionQuestion {
  const f = fileOf(s) as { prefer?: SetValues; chosen?: Chosen } | null, q = s.question;
  return { ...wireQuestion(s), assume: assumptionsOf(s), prefer: (f ? f.prefer : q.prefer) ?? {}, chosen: (f ? f.chosen : q.chosen) ?? null };
}

/** *My conclusion* (K6): one text of the study - its file's, or a ready table's own - for the page for the boss and the report. */
export const ownWords = (s: Study): string => fileOf(s)?.my_conclusion ?? s.view.conclusion ?? "";
export function setOwnWords(s: Study, text: string): void {
  if (text === ownWords(s)) return;
  if (fileOf(s)) editStudy((x) => ({ ...x, my_conclusion: text }));
  else useSweeps.getState().setView({ conclusion: text || undefined });
}

export function useConclusion(study: Study): { c: Conclusion | null; busy: boolean; error: string } {
  const file = useStudyPanel((x) => x.study) as { prefer?: unknown; chosen?: unknown } | null;
  const asked = useRef(0);
  const [got, setGot] = useState<{ of: string; key: string; at: unknown; wire: string; c: Conclusion | null; error: string }>({ of: "", key: "", at: null, wire: "", c: null, error: "" });
  const at = study.answer?.sets;
  // (what the study file keeps of it is read when asked: named here so that a decision asks again)
  // ... and what its next round is made of (the server plans it from the study in hand)
  const plan = file as { search?: unknown; start?: unknown; next?: unknown; options?: unknown } | null;
  const key = at ? JSON.stringify([study.tableId, conclusionQuestion(study), file?.prefer, file?.chosen, plan?.search, plan?.start, plan?.next, plan?.options]) : "";
  // the same question of the same rows numbers its sets the same: a decision written down does not empty the screen
  const wire = at ? JSON.stringify([wireQuestion(study), study.rows, at[0]?.values.length]) : "";
  // the answer on screen is still the one before this question: its conclusion waits for the answer of its own (it names sets by number)
  const waits = answerOnItsWay(study);
  useEffect(() => {
    if (!key || waits) return;
    const my = ++asked.current;
    const h = window.setTimeout(() => {
      sweepApi.conclusion(study.tableId, conclusionQuestion(study)).then((c) => { if (my === asked.current) setGot({ of: study.tableId, key, at, wire, c, error: "" }); })
        .catch((e) => { if (my === asked.current) setGot({ of: study.tableId, key, at, wire, c: null, error: (e as Error).message }); });
    }, 60);
    return () => window.clearTimeout(h);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- the key holds what is asked
  }, [key, at, waits]);
  // (sets are numbers of one answer: the conclusion of another answer is not drawn over this one)
  const mine = !!at && got.of === study.tableId && (got.at === at || got.wire === wire);
  return { c: mine ? got.c : null, busy: !mine || got.key !== key, error: mine ? got.error : "" };
}

/** The decision written down (T, one field): the study's `chosen`, a table's own - one Undo. null: taken back. */
export async function choose(s: Study, set: SetValues | null, why = ""): Promise<void> {
  const block = set ? await sweepApi.choose(s.tableId, conclusionQuestion(s), set, why.trim()) : undefined;
  if (fileOf(s)) editStudy((x) => { const y = x as typeof x & { chosen?: Chosen }; if (block) y.chosen = block; else delete y.chosen; return y; });
  else useSweeps.getState().setQuestion({ chosen: block });
}
export const whatIf = (s: Study, column: string, value: string | number): Promise<WhatIf> => sweepApi.whatIf(s.tableId, conclusionQuestion(s), column, value);

// ------------------------------------------------------------------ the words

const iso = (v: string): string => marked`\u2068${v}\u2069`;
export const val = (v: unknown): string => (typeof v === "number" ? fmtValue(v) : String(v ?? "–"));
/** (an input of another design choice has no value: it is not named) "azimuth 60, distance 1750" - in its own direction inside a Hebrew line */
export const setSaid = (v: Record<string, unknown>, table?: string | null): string => calledInOrder(v, table);

/** A result with its column's name, of several goals each one's: "fuel 6, settle_time 4.72" - one bare number does not say whose it is. */
export const goalsSaid = (t: TFn, name: string, v: number | null | undefined, goals?: Record<string, number | null> | { column: string; value: number | null }[] | null): string => {
  const all = Array.isArray(goals) ? goals.map((x) => [x.column, x.value] as const) : Object.entries(goals ?? {});
  return inOrder(joined((all.length > 1 ? all : [[name, v] as const]).filter(([, x]) => x !== null && x !== undefined).map(([k, x]) => nameValue(k === "#score" ? t("cc_score") : k, val(x))), ", "));
};

/** A sentence with no full stop at its end, or begun with a large letter - what it is drawn as too (i18n/drawn.ts). */
export const noStop = (x: string): string => changed(x, (s) => s.replace(/[.\s]+$/, ""));
const large = (x: string): string => changed(x, (s) => s.charAt(0).toUpperCase() + s.slice(1));

/** "0 and 5" */
const amongSaid = (t: TFn, v: (string | number)[]): string => { const w = v.map((x) => iso(val(x))); return w.length > 1 ? t("cc_and", { a: joined(w.slice(0, -1), ", "), b: w[w.length - 1] }) : w.join(""); };

const stemOf = (v: string): string => v.replace(/\.[a-z0-9]{2,8}$/i, "");
const COUNT_ARGS = new Set(["k", "n", "of", "of2", "all", "run", "hold", "yes", "yes2", "more", "others", "count"]);
const GOAL_ARGS = new Set(["then", "then2", "now", "worst", "limit", "low", "high"]);
/** A sentence of the server's in the page's language; a code with no words here: its English, never nothing. */
export function said(t: TFn, c: Concluded | null | undefined): string {
  if (!c) return "";
  const key = `cc_${c.code}`;
  if (!(key in dictionaries.en)) return c.text;
  const word = (k: string, v: Concluded["args"][string]): string => {
    if (k === "goal" && v === "#score") return t("cc_score");
    if (k === "judge") return t(`cc_judge_${v}` as TKey);
    if (k === "n" && (v === "*" || v === "chosen" || v === "open")) return v === "*" ? "★" : v === "open" ? "○" : "✓";
    if (k === "n" && v === "it") return t("cc_it");
    if (k === "lim") return t(`cc_lim_${v}` as TKey);
    if (k === "how" && `cc_how_${v}` in dictionaries.en) return t(`cc_how_${v}` as TKey);
    if (k === "reasons" && Array.isArray(v)) return joined((v as Concluded[]).map((x) => said(t, x)), "; ");
    if (k === "items" && Array.isArray(v)) return joined((v as Concluded[]).map((x) => said(t, x)), ", ");
    if (k === "among" && Array.isArray(v)) return amongSaid(t, v as (string | number)[]);
    if (Array.isArray(v)) return iso(joined(v.map((x) => (typeof x === "string" ? x : "code" in x ? said(t, x) : "input" in x ? `${x.input} = ${val(x.value)}` : `${stemOf(x.table)} ${x.n}`)), ", "));
    if ((k === "set" || k === "set2") && typeof v === "string") return setInOrder(v);
    if (k === "table") return iso(stemOf(String(v)));
    if (k === "list") return iso(String(v).replace(/\.(csv|tsv|txt|xlsx?|parquet|mat|json|h5)(?= |,|$)/gi, ""));
    // (`digits`: the server's, enough to tell 20.00005 from 20.0001 in one sentence, or in a headline with its lines)
    // (a count is whole: four digits of 12832 are another number)
    if (typeof v === "number" && Number.isInteger(v) && COUNT_ARGS.has(k)) return v.toLocaleString("en-US");
    return typeof v === "number" ? (typeof c.args.digits === "number" && GOAL_ARGS.has(k) ? fmtValue(v, c.args.digits) : val(v)) : iso(String(v));
  };
  const text = t(key as TKey, Object.fromEntries(Object.entries({ lim: "many", ...c.args }).map(([k, v]) => [k, word(k, v)])));
  return c.args.n === "it" ? large(text) : text;
}

/** How a goal's value was judged, in a few words: "at worst" - "" where a combination is one run. */
export const judgeSaid = (t: TFn, c: Conclusion): string => (c.judged_on.scenarios.some((x) => x.n > 1) ? t(`cc_judge_${c.judged_on.judge}` as TKey) : "");

/** The parts of one line of the head: joined, with no full stops; `upper`: it begins the line. */
export function partsSaid(t: TFn, parts: Concluded[], upper = false): string {
  const text = joined(parts.map((x) => noStop(said(t, x))).filter(Boolean), " · ");
  return upper && parts.length && !["h_set", "h_val"].includes(parts[0].code) ? large(text) : text;
}
/** The head as text, each line with its mark: the page for the boss and the study's own card. */
export const headTitle = (t: TFn, h: ConclusionHead): string => marked`${h.title.code !== "h_set" ? "" : h.mark === "none" ? "○ " : h.mark === "star" || h.mark === "luck" ? "★ " : h.mark === "chosen" ? "✓ " : ""}${partsSaid(t, [h.title], true)}`;
export const headLines = (t: TFn, h: ConclusionHead): string[] => h.lines.map((x) => marked`${x.mark === "none" ? "○ " : typeof x.mark === "number" ? `${x.mark} ` : x.mark === "star" && x.parts[0]?.code === "h_set" ? "★ " : ""}${partsSaid(t, x.parts, true)}`);
/** The picture's title of the input it goes along (W9). */
export const pictureSaid = (t: TFn, parts: Concluded[]): string => large(joined(parts.map((p) => noStop(said(t, p))), "; "));

/** A limit in words: "at most 30", "overshoot at least 2"; `own`: the column is already named. */
export function limitSaid(t: TFn, d: Condition | undefined, label: string, own: boolean): string {
  const words = d && !d.in && (d.op === "<=" || d.op === ">=") ? t(d.op === "<=" ? "rvAtMost" : "rvAtLeast", { v: val(d.value) }) : "";
  return words ? (own ? words : `${iso(d!.column)} ${words}`) : marked`\u2066${label}\u2069`;
}

/** W7: what ★ itself does when an assumption turns out otherwise, by its own numbers - over a limit first, else the server's
 *  sentence that it still holds; "" when nothing is known. Never by what another place does there. */
export function starUnder(t: TFn, c: Conclusion): string {
  const own = c.places.findIndex((p) => p.n === 1);
  if (own < 0) return "";
  if (c.places[own].assume) return joined(c.places[own].assume!.map((x) => said(t, x)), " ");
  for (const a of c.assumptions) {
    const at = a.values.filter((v) => v.places[own]?.run && v.places[own].holds === false), v = at.find((x) => x.value === a.hurts) ?? at[0];
    if (v) return t("rvOver", { c: a.column, v: val(v.value) });
  }
  return joined(c.assumptions.map((a) => a.each?.find((x) => (x.args.n === "*" || x.args.n === "open") && x.code.startsWith("assume_worse"))).filter((x) => !!x).map((x) => said(t, x)), " ");
}
/** The chosen one when it is not the star (W1: each has its own mark, line and row). */
export const chosenApart = (c: Conclusion | null) => (c?.chosen?.now && c.best && c.chosen.now.set !== c.best.set ? c.chosen.now : null);
/** ★, or ○ while no best may be called the best yet (runs missing, a round running) - as the head's own mark. */
export const starOf = (c: Conclusion | null): string => (c?.head && (c.head.mark === "none" || ["missing", "unmatched", "incomplete", "never_sent", "so_far"].includes(c.head.state)) ? "○" : "★");
/** What to call a combination: ★ the best (✓ too, once it is chosen), ✓ the chosen one, else its number. */
export const markOf = (c: Conclusion | null, set: number, n: number): string => (c?.chosen?.now?.set === set ? (n === 1 ? `${starOf(c)}✓` : "✓") : n === 1 ? starOf(c) : String(n));

/** The places are the list beside the picture (the best stands, and a limit tells how); else the list is the first few of the ranking. */
export const placesListed = (c: Conclusion | null): boolean => c?.state === "ok" && c.places.some((p) => p.stands);
/** Has a place a number a person can look up? One numbering: the list's - of the ranking, where the places are not the list. */
export const numbered = (c: Conclusion, p: ConclusionPlace): boolean => p.n === 1 || placesListed(c) || p.rank === p.n;

/** The shown place a sentence of the server's is about, by its `n`; undefined: the chosen one apart, or none. */
export const placeOf = (c: Conclusion, x: Concluded): ConclusionPlace | undefined => c.places.find((p) => (p.n === 1 ? x.args.n === "*" || x.args.n === "open" : p.n === x.args.n));

/** The list's title (T3.5): "1 solid place, 1 on a single value" - never "2 good places" of one that stands alone. */
export function placesSaid(t: TFn, places: ConclusionPlace[]): string {
  const n = (s: string) => places.filter((x) => x.stands === s).length;
  const part = (k: number, one: TKey, many: TKey) => (k === 1 ? t(one) : k > 1 ? t(many, { n: k }) : "");
  const solid = n("solid"), single = n("single"), edge = n("edge"), other = places.length - solid - single - edge;
  return [part(solid, "rvPlaceSolid1", "rvPlaceSolid"), part(edge, "rvPlaceEdge1", "rvPlaceEdge"), part(single, "rvPlaceSingle1", "rvPlaceSingle"),
    solid + edge + single ? part(other, "rvPlaceMore1", "rvPlaceMore") : part(other, "rvPlaceOther1", "rvPlaceOther")].filter(Boolean).join(", ");
}

/** How a place stands, short: beside its values in the list (the whole sentence is under the answer). */
export function standsSaid(t: TFn, p: ConclusionPlace): string {
  const b = { hold: p.beside.hold, run: p.beside.run, all: p.beside.all };
  return p.stands === "solid" ? t("rvStSolid", b) : p.stands === "single" ? t("rvStSingle", b) : p.stands === "edge" && b.run === b.all ? t("rvStEdge", b) : p.stands === "unknown" || p.stands === "edge" ? (p.short ? partsSaid(t, [p.short], true) : t("rvStUnknown", b)) : said(t, p.said);
}

/** The combinations one step from the best that were run, by the picture's lines (its own points): to run again with it. */
export function besideRun(c: Conclusion): SetValues[] {
  const best = c.places[0];
  if (!best || !c.picture) return [];
  return Object.entries(c.picture.inputs ?? {}).flatMap(([input, { lines }]) => {
    const pts = lines.find((x) => x.star)?.points.filter((x) => x.run) ?? [], i = pts.findIndex((x) => x.x === best.values[input]);
    return i < 0 ? [] : [pts[i - 1], pts[i + 1]].filter(Boolean).map((x) => ({ ...best.values, [input]: x.x }));
  });
}
