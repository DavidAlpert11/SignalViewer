/* IV6: the ONE registry of investigation kinds. A case (store/model.ts `Case`, cases.ts) is one question asked of the
   data; its kind says what the question is: its settings (completed from what a case stored - fields a newer version
   adds are kept as they are), its identity (two answers to the same question are one case), its call and view (`open`:
   the Investigate panel shows it with these settings and asks the backend; the answer comes back through
   cases.ts `caseAnswered`), where it lives on the plots, its report part (the text between [[ ]] -
   app/reportparts_investigate.py) and its template (the settings without the data, to run on new runs).
   A kind added here gets the case, saving, the list, templates and the report part by itself (investigationKinds.test.ts
   adds one). What changed and Where they parted are the first two. */
import type { CompareAlign, RunInfo } from "./api";
import { fmtNum, translate, type Lang, type TKey } from "./i18n";
import type { Case } from "./store";
import { openParted, openWhatChanged } from "./investigation";
import { targetOf, type DivergenceSettings, type PartedScope } from "./parted";
import { analysisTargets, targetShort } from "./recordings";

/** What changed's settings (WhatChanged.tsx): the span, what is looked at (a target's run ids: a recording, or one file of
 *  a joined one), which signals, and *Compare with* (another target's run ids) lined up from the start / as aligned / a
 *  state's start. */
export interface WcSettings { a: number; b: number; rec: string[]; scope: "file" | "tab" | "all"; cmp?: string[]; align?: CompareAlign; state?: string }

/** A template: the settings without the run ids, the kind it is of, and its name. */
export interface CaseTemplate { name: string; kind: string; settings: Record<string, unknown> }

export interface CaseKind<S extends object = Record<string, unknown>> {
  id: string;
  /** its name in the list, in short (i18n) */
  label: TKey;
  /** the settings a case keeps, completed (what was stored wins; unknown fields kept) */
  settings(stored: Record<string, unknown>): S;
  /** the question's identity: two answers with the same key are one case */
  key(s: S): string;
  /** the run ids it reads (named in the case with their files' names) */
  runIds(s: S): string[];
  /** a new case's name */
  title(s: S, runs: RunInfo[], lang: Lang): string;
  /** what it looked at, in words (the list's second line): the span, the range, the event */
  where(s: S, lang: Lang): string;
  /** its call and view: shown in the Investigate panel with these settings, asked of the data as it is now; the answer
   *  comes back through cases.ts caseAnswered (the case's id given: that case is reopened) */
  open(s: S, caseId?: string): void;
  /** *Show in the plots*: where the cursors go (t2 null: one cursor); null: nowhere to show */
  place(s: S, c: Case): { t1: number; t2: number | null } | null;
  /** the report part: the text written between [[ ]] (app/reportparts_investigate.py's syntax) */
  reportRef(s: S, c: Case, runs: RunInfo[]): string;
  /** the settings without the data (run ids), how many recordings a template needs, and its settings for chosen ones
   *  (each pick: a recording's run ids, in the order the template needs them) */
  template(s: S): Record<string, unknown>;
  needs(tpl: Record<string, unknown>): number;
  apply(tpl: Record<string, unknown>, picks: string[][]): S;
}

const registry: CaseKind<object>[] = [];
/** Add a kind (a later one of the same id replaces it). */
export function registerKind<S extends object>(k: CaseKind<S>): void {
  const i = registry.findIndex((x) => x.id === k.id);
  if (i >= 0) registry[i] = k as unknown as CaseKind<object>; else registry.push(k as unknown as CaseKind<object>);
}
export const kinds = (): readonly CaseKind<object>[] => registry;
export const kindOf = (id: string): CaseKind<object> | undefined => registry.find((k) => k.id === id);

/* ------------------------------------------------------------------ helpers */
/** a stable key of a plain object: its fields sorted, at every level */
export function stableKey(v: unknown): string {
  if (Array.isArray(v)) return `[${v.map(stableKey).join(",")}]`;
  if (v && typeof v === "object") return `{${Object.keys(v).sort().filter((k) => (v as Record<string, unknown>)[k] !== undefined)
    .map((k) => `${JSON.stringify(k)}:${stableKey((v as Record<string, unknown>)[k])}`).join(",")}}`;
  return JSON.stringify(v ?? null);
}
/** a time as the report's text writes it: 6 significant digits, no trailing zeros */
const sec = (t: number) => String(Number(t.toPrecision(6)));
/** a recording as the report part names it: its name (quoted when it has a space or a separator) - the run open now,
 *  else the name the case kept */
function refName(ids: string[] | undefined, c: Case, runs: RunInfo[]): string {
  const id = ids?.[0] ?? "";
  const n = runs.find((r) => r.id === id)?.name ?? c.files.find((f) => f.id === id)?.name ?? id;
  return /[\s|,;"[\]]/.test(n) ? `"${n.replace(/"/g, "'")}"` : n;
}
const named = (runs: RunInfo[], ids: string[] | undefined, fallback: string) => {
  const x = ids?.length ? targetOf(analysisTargets(runs), ids) : null;
  return x ? targetShort(x) : fallback;
};
const strip = <T extends object>(s: T, drop: string[]) => Object.fromEntries(Object.entries(s).filter(([k]) => !drop.includes(k)));
const signalsOpt = (c: Case) => (c.snapshot?.signals?.length ? `signals ${c.snapshot.signals.join("; ")}` : "");

/* ------------------------------------------------------------------ What changed */
export const whatChangedKind: CaseKind<WcSettings> = {
  id: "whatChanged", label: "csKindChanged",
  settings: (x) => ({ scope: "file", rec: [], a: 0, b: 0, ...(x as Partial<WcSettings>) }) as WcSettings,
  key: (s) => stableKey(["whatChanged", s]),
  runIds: (s) => [...s.rec, ...(s.cmp ?? [])],
  title: (s, runs, lang) => translate(lang, "csTitleChanged", { rec: named(runs, s.rec, "?"), a: fmtNum(s.a, lang, 6), b: fmtNum(s.b, lang, 6) }),
  where: (s, lang) => translate(lang, "wcSpanShort", { a: fmtNum(s.a, lang, 6), b: fmtNum(s.b, lang, 6) }),
  open: (s, caseId) => openWhatChanged({ a: s.a, b: s.b }, { init: s, ...(caseId ? { caseId } : {}) }),
  place: (s) => ({ t1: s.a, t2: s.b }),
  reportRef: (s, c, runs) => {
    const o = [`from ${sec(s.a)}`, `to ${sec(s.b)}`];
    if (s.cmp?.length) o.push(`compare ${refName(s.cmp, c, runs)}`, ...(s.align === "state" && s.state ? [`state ${s.state}`] : []));
    if (s.scope === "tab" && signalsOpt(c)) o.push(signalsOpt(c));
    return `changed ${refName(s.rec, c, runs)} | ${o.join(", ")}`;
  },
  template: (s) => ({ ...strip(s, ["rec", "cmp"]), ...(s.cmp?.length ? { withCompare: true } : {}) }),
  needs: (tpl) => (tpl.withCompare ? 2 : 1),
  apply: (tpl, picks) => {
    const { withCompare, ...rest } = tpl;
    return whatChangedKind.settings({ ...rest, rec: picks[0] ?? [], ...(withCompare && picks[1] ? { cmp: picks[1] } : {}) });
  },
};

/* ------------------------------------------------------------------ Where they parted */
const RANGE_WORD: Record<string, TKey> = { whole: "pvRangeWhole", span: "pvRangeSpan", event: "pvRangeEvent" };
export const divergenceKind: CaseKind<DivergenceSettings> = {
  id: "divergence", label: "csKindParted",
  settings: (x) => ({ a: [], b: [], align: "start", range: "whole", scope: "all" as PartedScope, floor: 0, ...(x as Partial<DivergenceSettings>) }),
  key: (s) => stableKey(["divergence", s]),
  runIds: (s) => [...s.a, ...s.b],
  title: (s, runs, lang) => translate(lang, "pvEarlier", { a: named(runs, s.a, "A"), b: named(runs, s.b, "B") }),
  where: (s, lang) => (s.range === "span" && s.t0 !== undefined && s.t1 !== undefined ? translate(lang, "wcSpanShort", { a: fmtNum(s.t0, lang, 6), b: fmtNum(s.t1, lang, 6) })
    : s.range === "event" && s.event !== undefined ? translate(lang, "csWhereEvent", { t: fmtNum(s.event, lang, 6) }) : translate(lang, RANGE_WORD[s.range] ?? "pvRangeWhole")),
  open: (s, caseId) => openParted({ settings: s }, caseId),
  place: (s, c) => {
    if (s.range === "span" && s.t0 !== undefined && s.t1 !== undefined) return { t1: s.t0, t2: s.t1 };
    // the event, else the first parting (a whole run's place is where it came apart)
    const at = s.range === "event" && s.event !== undefined ? s.event : c.snapshot?.top[0]?.t;
    return at === undefined ? null : { t1: at, t2: null };
  },
  reportRef: (s, c, runs) => {
    const o: string[] = [];
    if (s.align === "aligned") o.push("align aligned");
    else if (s.align === "auto") o.push(`align auto${s.alignSignal ? ` ${s.alignSignal}` : ""}`);
    else if (s.align === "state" && s.state) o.push(`align state ${s.state}`);
    if (s.range === "span" && s.t0 !== undefined && s.t1 !== undefined) o.push(`from ${sec(s.t0)}`, `to ${sec(s.t1)}`);
    else if (s.range === "event" && s.event !== undefined) o.push(`event ${sec(s.event)}`);
    if (s.scope !== "all" && signalsOpt(c)) o.push(signalsOpt(c));
    if (s.floor > 0) o.push(`ignore ${sec(s.floor * 100)}%`);
    return `parted ${refName(s.a, c, runs)} ${refName(s.b, c, runs)}${o.length ? ` | ${o.join(", ")}` : ""}`;
  },
  template: (s) => strip(s, ["a", "b"]),
  needs: () => 2,
  apply: (tpl, picks) => divergenceKind.settings({ ...tpl, a: picks[0] ?? [], b: picks[1] ?? [] }),
};

registerKind(whatChangedKind);
registerKind(divergenceKind);
