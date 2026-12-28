/* IV6: the ONE registry of investigation kinds. A case (store/model.ts `Case`, cases.ts) is one question asked of the
   data; its kind says what the question is: its settings (completed from what a case stored - fields a newer version
   adds are kept as they are), its identity (two answers to the same question are one case), its call and view (`open`:
   the Investigate panel shows it with these settings and asks the backend; the answer comes back through
   cases.ts `caseAnswered`), where it lives on the plots, its report part (the text between [[ ]] -
   app/reportparts_investigate.py) and its template (the settings without the data, to run on new runs).
   A kind added here gets the case, saving, the list, templates and the report part by itself (investigationKinds.test.ts
   adds one). What changed and Where they parted are the first two. */
import { api, type CompareAlign, type FirstChange, type RunInfo } from "./api";
import { momentText } from "./moment";
import { translate, type Lang, type TKey } from "./i18n";
import { activeTab, onTimeAxis, useApp, type Case, type CaseSnapshot, type CaseTop, type Workspace } from "./store";
import { openParted, openWhatChanged } from "./investigation";
import { partedRequest, partedSnapshot, partedSummary, scopeNames, targetOf, type DivergenceSettings, type PartedScope } from "./parted";
import { analysisTargets, inTarget } from "./recordings";

/** What changed's settings (WhatChanged.tsx): the span, what is looked at (a target's run ids: a recording, or one file of
 *  a joined one), which signals, and *Compare with* (another target's run ids) lined up from the start / as aligned / a
 *  state's start. */
export interface WcSettings { a: number; b: number; rec: string[]; scope: "file" | "tab" | "all"; cmp?: string[]; align?: CompareAlign; state?: string;
  /** IV7b: scope "tab" - the signals it named then (by name; opened again it reads these, not what the tab shows now) */
  signals?: string[];
  /** IV7b: the event's signal the answer was asked with (an id of `rec`; absent: none - the server picks the most unusual) */
  ev?: string }

/** How a report part names its recordings: by file name, or by tag. */
export type RefBy = "name" | "tag";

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
  /** the recordings the report part names, in its order (each a target's run ids: A then B, the file then its compare) */
  roles(s: S): string[][];
  /** the report part: the text written between [[ ]] (app/reportparts_investigate.py's syntax) - the recordings by file
   *  name, or by tag (A, B...: the same text runs on any new pair) */
  reportRef(s: S, c: Case, runs: RunInfo[], by?: RefBy): string;
  /** its call without the view (Check every case again): the answer's snapshot on the data as it is now */
  run(s: S, ctx: { runs: RunInfo[]; ws: Workspace }): Promise<CaseSnapshot>;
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
/** a recording as the report part names it: its tag (asked, and it has one) or its name (quoted when it has a space
 *  or a separator) - the run open now, else the name the case kept */
function refName(ids: string[] | undefined, c: Case, runs: RunInfo[], by: RefBy = "name"): string {
  const id = ids?.[0] ?? "";
  const r = runs.find((x) => x.id === id);
  const n = (by === "tag" && r?.tag) || r?.name || c.files.find((f) => f.id === id)?.name || id;
  return /[\s|,;"[\]]/.test(n) ? `"${n.replace(/"/g, "'")}"` : n;
}
const named = (runs: RunInfo[], ids: string[] | undefined, fallback: string) => {
  const x = ids?.length ? targetOf(analysisTargets(runs), ids) : null;
  return x ? x.label : fallback;
};
const strip = <T extends object>(s: T, drop: string[]) => Object.fromEntries(Object.entries(s).filter(([k]) => !drop.includes(k)));
const signalsOpt = (names?: string[]) => (names?.length ? `signals ${names.join("; ")}` : "");

/** What changed's signals named by name in what is looked at: their ids (the target's first run that has each), and
 *  the names it no longer has. */
export function wcSignalIds(runs: RunInfo[], rec: string[], names: string[]): { ids: string[]; missing: string[] } {
  const own = runs.filter((r) => rec.includes(r.id)).sort((p, q) => rec.indexOf(p.id) - rec.indexOf(q.id));
  const ids: string[] = [], missing: string[] = [];
  for (const n of names) {
    const id = own.flatMap((r) => r.signals).find((x) => x.name === n)?.id;
    if (id) ids.push(id); else missing.push(n);
  }
  return { ids, missing };
}

/** What changed's answer as a case keeps it: the signals that changed (every one), the first ten by time with one
 *  sample period as each time's uncertainty, and the names a scope "tab" asked. */
export function wcSnapshot(items: FirstChange[], names?: string[]): CaseSnapshot {
  const moved = items.filter((x) => x.status === "changed" && !x.skip), others = moved.filter((x) => !x.isEvent);
  return { at: Date.now(), n: moved.length,
    top: topOf((others.length ? others : moved).filter((x) => x.t !== undefined).map((x) => ({ name: x.name, t: x.t!, ...(x.rate ? { u: 1 / x.rate } : {}) }))),
    ...(names ? { signals: names } : {}) };
}

/** the first signals of an answer, earliest first */
export const topOf = (xs: CaseTop[], n = 10): CaseTop[] => [...xs].sort((p, q) => p.t - q.t).slice(0, n);

/* ------------------------------------------------------------------ What changed */
export const whatChangedKind: CaseKind<WcSettings> = {
  id: "whatChanged", label: "csKindChanged",
  settings: (x) => ({ scope: "file", rec: [], a: 0, b: 0, ...(x as Partial<WcSettings>) }) as WcSettings,
  key: (s) => stableKey(["whatChanged", s]),
  runIds: (s) => [...s.rec, ...(s.cmp ?? [])],
  title: (s, runs, lang) => translate(lang, "csTitleChanged", { rec: named(runs, s.rec, "?"), a: momentText(s.a, lang), b: momentText(s.b, lang) }),
  where: (s, lang) => translate(lang, "wcSpanShort", { a: momentText(s.a, lang), b: momentText(s.b, lang) }),
  open: (s, caseId) => openWhatChanged({ a: s.a, b: s.b }, { init: s, ...(caseId ? { caseId } : {}) }),
  place: (s) => ({ t1: s.a, t2: s.b }),
  roles: (s) => [s.rec, ...(s.cmp?.length ? [s.cmp] : [])],
  reportRef: (s, c, runs, by) => {
    const o = [`from ${sec(s.a)}`, `to ${sec(s.b)}`];
    if (s.cmp?.length) o.push(`compare ${refName(s.cmp, c, runs, by)}`, ...(s.align === "state" && s.state ? [`state ${s.state}`] : []));
    if (s.scope === "tab" && signalsOpt(s.signals ?? c.snapshot?.signals)) o.push(signalsOpt(s.signals ?? c.snapshot?.signals));
    return `changed ${refName(s.rec, c, runs, by)} | ${o.join(", ")}`;
  },
  // the view's request (WhatChanged.tsx): the target's own signals, the tab's named ones, or every one with the new
  // signals made from it alone
  run: async (s, { runs }) => {
    const rec = targetOf(analysisTargets(runs), s.rec);
    if (!rec) throw new Error(s.rec.join(", "));
    const derived = runs.find((r) => r.format === "derived")?.signals.filter((x) => inTarget(runs, rec, x.id)).map((x) => x.id) ?? [];
    const named = s.scope === "tab" ? wcSignalIds(runs, s.rec, s.signals ?? []).ids : [];
    const sigs = s.scope === "tab" ? named : s.scope === "all" ? derived : [];
    const r = await api.firstChange(s.a, s.b, sigs, s.scope === "tab" ? [] : [rec.id], [], s.ev ?? null, { recording: rec.runIds });
    return wcSnapshot(r.items, s.scope === "tab" ? s.signals ?? [] : undefined);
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
  title: (s, runs, lang) => translate(lang, "csTitleParted", { a: named(runs, s.a, "A"), b: named(runs, s.b, "B") }),
  where: (s, lang) => (s.range === "span" && s.t0 !== undefined && s.t1 !== undefined ? translate(lang, "wcSpanShort", { a: momentText(s.t0, lang), b: momentText(s.t1, lang) })
    : s.range === "event" && s.event !== undefined ? translate(lang, "csWhereEvent", { t: momentText(s.event, lang) }) : translate(lang, RANGE_WORD[s.range] ?? "pvRangeWhole")),
  open: (s, caseId) => openParted({ settings: s }, caseId),
  place: (s, c) => {
    if (s.range === "span" && s.t0 !== undefined && s.t1 !== undefined) return { t1: s.t0, t2: s.t1 };
    // the event, else the first parting (a whole run's place is where it came apart)
    const at = s.range === "event" && s.event !== undefined ? s.event : c.snapshot?.top[0]?.t;
    return at === undefined ? null : { t1: at, t2: null };
  },
  roles: (s) => [s.a, s.b],
  // the view's request (WhereParted.tsx): the scope's names as the plots show them now, a narrow heat map
  run: async (s, { runs, ws }) => {
    const targets = analysisTargets(runs);
    const A = targetOf(targets, s.a), B = targetOf(targets, s.b);
    if (!A || !B) throw new Error([...s.a, ...s.b].join(", "));
    const tabs = s.scope === "tab" ? [activeTab(ws)] : s.scope === "plots" ? ws.tabs : [];
    const plotted = [...new Set(tabs.flatMap((tb) => tb.plots.filter(onTimeAxis).flatMap((p) => p.signals.map((x) => x.sig))))];
    const names = scopeNames(runs, A, B, plotted);
    const req = partedRequest(s, names, 50);
    if ("why" in req) throw new Error(translate(useApp.getState().lang, req.why));
    const r = await api.divergence(req);
    return partedSnapshot(partedSummary(r), s, names, r);
  },
  reportRef: (s, c, runs, by) => {
    const o: string[] = [];
    if (s.align === "aligned") o.push("align aligned");
    else if (s.align === "auto") o.push(`align auto${s.alignSignal ? ` ${s.alignSignal}` : ""}`);
    else if (s.align === "state" && s.state) o.push(`align state ${s.state}`);
    else if (s.align === "shift" && s.shiftBy !== undefined) o.push(`align shift ${sec(s.shiftBy)}`);
    if (s.range === "span" && s.t0 !== undefined && s.t1 !== undefined) o.push(`from ${sec(s.t0)}`, `to ${sec(s.t1)}`);
    else if (s.range === "event" && s.event !== undefined) o.push(`event ${sec(s.event)}`);
    if (s.scope !== "all" && signalsOpt(c.snapshot?.signals)) o.push(signalsOpt(c.snapshot?.signals));
    if (s.floor > 0) o.push(`ignore ${sec(s.floor * 100)}%`);
    return `parted ${refName(s.a, c, runs, by)} ${refName(s.b, c, runs, by)}${o.length ? ` | ${o.join(", ")}` : ""}`;
  },
  template: (s) => strip(s, ["a", "b"]),
  needs: () => 2,
  apply: (tpl, picks) => divergenceKind.settings({ ...tpl, a: picks[0] ?? [], b: picks[1] ?? [] }),
};

registerKind(whatChangedKind);
registerKind(divergenceKind);
