/* IV5: Where did the runs part - What changed's second mode (components/WhereParted.tsx). Two runs (or two files of
   one joined recording) lined up in time; the backend (/api/divergence, routes/divergence.py) ranks the signals by
   when A − B left its threshold. Earlier is a candidate, not a cause: it shows how a change spread.

   This module is the mode's logic with no screen (parted.test.ts): its settings - ONE plain serialisable object
   (`PartedCase`: the settings and a summary of the last answer) kept in the UI state `parted`, so IV6 can register
   the kind (save it in a case, run it again, compare with the snapshot) without rewriting the screen - the request
   built from them, the ranking's rows grouped as ties, the heat map's colour scale, the route's refusals in words. */
import type { DivergenceRequest, DivergenceResult, PartedAlign, PartedRange, PartedSignal, RunInfo, TimeShift } from "./api";
import type { TKey } from "./i18n";
import type { CaseSnapshot } from "./store/model";
import { analysisTargets, apart, inTarget, type Target } from "./recordings";
import { inLinkSet } from "./linkSet";

/** Which signals are looked at: every signal both runs have (default), the signals of the plots on this tab, or of
 *  the plots on every tab (by name - the two runs' signals are matched by name). */
export type PartedScope = "all" | "tab" | "plots";

/** The mode's settings: what a run of it is, whole. Local - choosing A and B never changes the links or the groups. */
export interface DivergenceSettings {
  /** run ids of each side (a target's runIds: one file, or a joined recording's group and files) */
  a: string[]; b: string[];
  align: PartedAlign;
  /** align "state": the state signal; align "auto": the signal matched (absent: the backend's first that moves) */
  state?: string; alignSignal?: string;
  /** IV10: align "shift" - the shift (s, A's time = B's time + it) the answer found by itself (*Line up by ...*);
   *  `alignBefore`: the lining up it replaced (*Back*) */
  shiftBy?: number; alignBefore?: PartedAlign;
  range: PartedRange;
  /** range "span": the cursors' span when it was asked; range "event": the moment marked in B */
  t0?: number; t1?: number; event?: number;
  scope: PartedScope;
  /** "ignore differences smaller than this share of a signal's range": 0 = off (the default) */
  floor: number;
  /** IV9: the run that is fine (its account says what the other did that it never did); absent = A. *Swap* keeps the
   *  same RUN the reference (so the letter turns with it) */
  reference?: "A" | "B";
}

/** A run's answer in short (the journal line, the earlier list, IV6's snapshot): the first signals and their times. */
export interface DivergenceSummary {
  at: number;
  range: { kind: PartedRange; t0: number; t1: number };
  ranked: { name: string; t: number; tUncertainty: number }[];
  nRanked: number; nSame: number; nAlready: number;
  inputs: { name: string; a: unknown; b: unknown }[];
}

/** The mode as it is open: its settings and the summary of its last answer. */
export interface PartedCase { settings: DivergenceSettings; summary?: DivergenceSummary }

export const SUMMARY_TOP = 10;

const same = (x: string[], y: string[]) => x.length === y.length && x.every((v, i) => v === y[i]);
/** The target a side's run ids name (null: closed since, or never one). */
export const targetOf = (targets: Target[], ids: string[]): Target | null => targets.find((t) => same(t.runIds, ids)) ?? null;

/** The first two choices that share no file, in the list's order: with exactly two recordings the first and the second.
 *  Two files of one joined recording are its parts, not two runs (the sceptical pass: one joined recording of a 6-DOF
 *  file and a control file opened *Where two runs parted* on them and was refused - no common name): siblings pair only
 *  when they share half or more of their names, the Join question's own test (recGroups.ts looksLikeRuns); the selects
 *  still name any. Null when there is no such pair. */
export function firstPair(targets: Target[], runs: RunInfo[] = []): [Target, Target] | null {
  const names = (x: Target) => new Set(x.runIds.flatMap((id) => runs.find((r) => r.id === id)?.signals.map((g) => g.name) ?? []));
  const alike = (x: Target, y: Target) => {
    const nx = names(x), ny = names(y);
    if (!runs.length || !nx.size || !ny.size) return true;
    return [...nx].filter((n) => ny.has(n)).length >= 0.5 * Math.min(nx.size, ny.size);
  };
  const ok = (x: Target, y: Target) => apart(x, y) && (!(x.of && x.of === y.of) || alike(x, y));
  for (let i = 0; i < targets.length; i++)
    for (let j = i + 1; j < targets.length; j++) if (ok(targets[i], targets[j])) return [targets[i], targets[j]];
  return null;
}

/** Can the mode run at all: two runs to compare are open. */
export const canPart = (runs: RunInfo[]): boolean => !!firstPair(analysisTargets(runs), runs);

/** The settings to open the mode with: A and B as given (run ids; IV4's *Two runs of one system* names them), else the
 *  first pair (of the linked files when an explicit link set ticks two); from the start, the whole run, every signal, no sensitivity floor. Null when nothing can be compared. */
export function partedDefaults(runs: RunInfo[], a?: string[], b?: string[], linkSet?: string[]): DivergenceSettings | null {
  const targets = analysisTargets(runs);
  const pick = (ids?: string[]) => (ids?.length ? targetOf(targets, ids) ?? targets.find((t) => t.id === ids[0]) ?? null : null);
  const ta = pick(a), tb = pick(b);
  // owner, 2026-12-17: a selector's default comes from the link set (an explicit one: the ticked files' first pair)
  const linked = linkSet ? targets.filter((t) => t.members.every((m) => inLinkSet(runs, linkSet, m))) : targets;
  const pair: [Target, Target] | null = ta && tb && apart(ta, tb) ? [ta, tb] : firstPair(linked, runs) ?? firstPair(targets, runs);
  if (!pair) return null;
  return { a: pair[0].runIds, b: pair[1].runIds, align: "start", range: "whole", scope: "all", floor: 0 };
}

/** The names a scope looks at: the plotted signals of A or B (by name), or [] for every signal. */
export function scopeNames(runs: RunInfo[], A: Target, B: Target, plotted: string[]): string[] {
  const names = plotted.filter((id) => !id.startsWith("derived/") && (inTarget(runs, A, id) || inTarget(runs, B, id)))
    .map((id) => id.slice(id.indexOf("/") + 1));
  return [...new Set(names)];
}

/** The request for these settings, or what to do first (an i18n key) when it cannot be asked yet. */
export function partedRequest(s: DivergenceSettings, names: string[], cols: number): DivergenceRequest | { why: TKey } {
  if (!s.a.length || !s.b.length) return { why: "pvWhyRuns" };
  if (s.scope !== "all" && !names.length) return { why: "pvWhyNoPlotted" };
  if (s.range === "span" && (s.t0 === undefined || s.t1 === undefined || !(s.t1 > s.t0))) return { why: "pvWhySpan" };
  if (s.range === "event" && s.event === undefined) return { why: "pvWhyEvent" };
  if (s.align === "state" && !s.state) return { why: "pvWhyState" };
  if (s.align === "shift" && !Number.isFinite(s.shiftBy)) return { why: "pvWhyShift" };
  return {
    runsA: s.a, runsB: s.b, align: s.align, range: s.range,
    ...(s.align === "state" ? { state: s.state } : {}),
    ...(s.align === "auto" && s.alignSignal ? { alignSignal: s.alignSignal } : {}),
    ...(s.align === "shift" ? { shiftBy: s.shiftBy } : {}),
    ...(s.range === "span" ? { t0: s.t0, t1: s.t1 } : {}),
    ...(s.event !== undefined && s.range === "event" ? { event: s.event } : {}),
    ...(s.scope !== "all" ? { signals: names } : {}),
    floor: Math.max(0, s.floor), cols: Math.max(1, Math.min(4000, Math.round(cols))),
    ...(s.reference === "B" ? { reference: "B" as const } : {}),
  };
}

/** IV perf: about how many signal-samples (signals x samples of the longer run) the first question of every signal reads
 *  in a second - measured on a 2-core laptop (300 signals x 100 000 samples: 13 s; 60 x 1 000 000: 20 s). Asked
 *  again (another sensitivity, range or reference) it is a few times quicker: each pair is read once. */
export const PARTED_RATE = 2.5e6;
/** ... from about this long (here: 75 signals of a million samples, 750 of 100 000) the screen says so before it
 *  starts and offers the plots' signals first. */
export const PARTED_LONG_S = 30;

/** About how long the first question of `signals` signals of A and B takes, in seconds: by the sizes and the rate. */
export function partedSeconds(runs: RunInfo[], A: Target, B: Target, signals: number, rate = PARTED_RATE): number {
  return (signals * Math.max(targetSamples(runs, A), targetSamples(runs, B))) / rate;
}

/** The samples of a recording (a joined one: of all its files). */
export const targetSamples = (runs: RunInfo[], t: Target) => runs.filter((r) => t.members.includes(r.id)).reduce((n, r) => n + (r.samples || 0), 0);

/** "about 40 s" / "about 3 min" as numbers and a unit (rounded as a reader uses them). */
export function aboutTime(seconds: number): { n: number; unit: "s" | "min" } {
  return seconds < 90 ? { n: Math.max(10, Math.round(seconds / 10) * 10), unit: "s" } : { n: Math.round(seconds / 60), unit: "min" };
}

/** IV perf: the heat map's columns for a drawn width (device pixels): a change of a few pixels keeps the columns asked
 *  (each column is still the largest of its samples - none left out; the answer is not asked again for a jitter). */
export const COL_SLACK = 4;
export function nextCols(prev: number, width: number): number {
  const want = Math.max(1, Math.min(4000, Math.round(width)));
  return prev > 0 && Math.abs(want - prev) <= COL_SLACK ? prev : want;
}

/** IV perf: the screen's last answer, by its question without the heat map's width - the guided example's next step
 *  reads it instead of asking again (null: another question, or none on screen). */
let shown: { key: string; res: DivergenceResult } | null = null;
const askedKey = (q: DivergenceRequest) => JSON.stringify({ ...q, cols: 0 });
export function keepShown(q: DivergenceRequest | null, res?: DivergenceResult) { shown = q && res ? { key: askedKey(q), res } : null; }
export const shownAnswer = (q: DivergenceRequest): DivergenceResult | null => (shown?.key === askedKey(q) ? shown.res : null);

/** The ranking's rows as shown: earliest first, ties (the backend's `group`) together - each tie a block with its
 *  members in the ranking's order; a signal with no group is a block of its own. */
export function rankBlocks(ranked: PartedSignal[]): { group: number | null; rows: PartedSignal[]; t0: number; t1: number }[] {
  const out: { group: number | null; rows: PartedSignal[]; t0: number; t1: number }[] = [];
  for (const x of [...ranked].sort((p, q) => (p.t ?? 0) - (q.t ?? 0))) {
    const g = x.group ?? null, last = out[out.length - 1];
    if (g !== null && last && last.group === g) { last.rows.push(x); last.t1 = Math.max(last.t1, x.t ?? 0); }
    else out.push({ group: g, rows: [x], t0: x.t ?? 0, t1: x.t ?? 0 });
  }
  return out;
}

/** The summary of an answer: IV6's snapshot, the journal's line. */
export function partedSummary(r: DivergenceResult): DivergenceSummary {
  return {
    at: Date.now(), range: { kind: r.range.kind, t0: r.range.t0, t1: r.range.t1 },
    ranked: r.ranked.slice(0, SUMMARY_TOP).map((x) => ({ name: x.name, t: x.t ?? 0, tUncertainty: x.tUncertainty ?? 0 })),
    nRanked: r.ranked.length, nSame: r.same.length, nAlready: r.already.length,
    inputs: inputsOf(r),
  };
}

/** IV6: a case's snapshot of an answer - the first signals and their times with their uncertainty, the summary kept
 *  whole (`detail`), the names a scope looked at. IV7b: with the answer, its brief account (IV9's `story` lines that are
 *  `brief`: kind, time, signals) as `events`, and `lookFirst` in the detail. */
export function partedSnapshot(sum: DivergenceSummary, s: DivergenceSettings, names: string[], r?: DivergenceResult): CaseSnapshot {
  const x = r as unknown as { story?: { t: number; kind: string; signals?: string[]; brief?: boolean; tUncertainty?: number }[]; lookFirst?: unknown } | undefined;
  const events = (x?.story ?? []).filter((e) => e.brief)
    .map((e) => ({ kind: e.kind, t: e.t, signals: e.signals ?? [], ...(e.tUncertainty ? { u: e.tUncertainty } : {}) }));
  return { at: sum.at, n: sum.nRanked, top: sum.ranked.map((y) => ({ name: y.name, t: y.t, ...(y.tUncertainty ? { u: y.tUncertainty } : {}) })),
    ...(s.scope !== "all" ? { signals: names } : {}), ...(events.length ? { events } : {}),
    detail: x?.lookFirst ? { ...sum, lookFirst: x.lookFirst } : sum };
}

/** What differs in the inputs: the constants that differ between the runs - the answer's `inputs` (every common
 *  name's, whatever signals were asked), else (an older server) the left-out ones that are constants that differ. */
export function inputsOf(r: DivergenceResult): { name: string; a: unknown; b: unknown }[] {
  return r.inputs ?? r.skipped.filter((x) => x.skip === "constantDiffers").map((x) => ({ name: x.name, a: x.a, b: x.b }));
}

/* ------------------------------------------------------------------ the heat map's colours */
/** Where a ratio sits on the heat scale (the backend's heatScale: log10, clipped to [lo, hi]): null = background (no
 *  data, or below lo); else 0..1. */
export function heatPos(ratio: number | null | undefined, scale: { lo: number; hi: number }): number | null {
  if (ratio === null || ratio === undefined || !Number.isFinite(ratio) || ratio < scale.lo) return null;
  const lo = Math.log10(scale.lo), hi = Math.log10(scale.hi);
  return Math.max(0, Math.min(1, (Math.log10(ratio) - lo) / (hi - lo || 1)));
}

export type RGB = [number, number, number];
/** A cell's colour: background below lo; under the threshold (ratio < 1) a grey ramp from the background toward the
 *  muted ink (the difference is there, no rule fires); at and above 1 - where a rule fires - the app's sequential
 *  palette (viridis, colormap.ts), its whole length from 1 to hi. So the colour turns exactly at the threshold. */
export function heatRGB(ratio: number | null | undefined, scale: { lo: number; hi: number }, bg: RGB, muted: RGB, seq: Uint8ClampedArray): RGB {
  const p = heatPos(ratio, scale);
  if (p === null) return bg;
  const one = heatPos(1, scale) ?? 0;
  if ((ratio ?? 0) < 1) {
    const f = 0.15 + 0.55 * (one > 0 ? p / one : 0);
    return [0, 1, 2].map((i) => Math.round(bg[i] + (muted[i] - bg[i]) * f)) as RGB;
  }
  const k = Math.round(255 * (one < 1 ? (p - one) / (1 - one) : 1));
  return [seq[k * 3], seq[k * 3 + 1], seq[k * 3 + 2]];
}

/** A CSS colour (#rgb, #rrggbb, rgb(...)) as numbers - the theme's variables read for the canvas. */
export function parseRGB(c: string, fallback: RGB): RGB {
  const s = c.trim();
  let m = /^#([0-9a-f]{3})$/i.exec(s);
  if (m) return [0, 1, 2].map((i) => parseInt(m![1][i] + m![1][i], 16)) as RGB;
  m = /^#([0-9a-f]{6})/i.exec(s);
  if (m) return [0, 2, 4].map((i) => parseInt(m![1].slice(i, i + 2), 16)) as RGB;
  const r = /rgba?\(\s*([\d.]+)[,\s]+([\d.]+)[,\s]+([\d.]+)/i.exec(s);
  return r ? [Number(r[1]), Number(r[2]), Number(r[3])] : fallback;
}

/* ------------------------------------------------------------------ words */
/** The route's refusals (400, English, routes/divergence.py) as what to do, in the app's language; null: an
 *  unknown one, shown as it came. */
export function refusalKey(msg: string): TKey | null {
  const m: [RegExp, TKey][] = [
    // (no signal of the same name: the server's own words say what each side has - shown as they are)
    [/do not overlap in time/i, "pvErrNoOverlap"],
    [/cannot be lined up on/i, "pvErrState"], [/Choose the state signal/i, "pvWhyState"],
    [/Choose a signal both runs have/i, "pvErrAlignSignal"], [/Put both cursors/i, "pvWhySpan"],
    [/Mark the moment/i, "pvWhyEvent"], [/outside the time both runs cover/i, "pvErrOutside"],
    [/no longer open/i, "pvErrGone"], [/has no samples/i, "pvErrEmpty"], [/Choose two runs/i, "pvWhyRuns"],
  ];
  return m.find(([re]) => re.test(msg))?.[1] ?? null;
}

/** An open word of the answer (`by`, `thresholdFrom`, `regime`) through its i18n key, or the word itself. */
export function wordOf(t: (k: TKey) => string, prefix: string, w: string | undefined, dict: Record<string, string>): string {
  if (!w) return "";
  const k = `${prefix}${w}`;
  return k in dict ? t(k as TKey) : w;
}

/** IV10: lined up by the shift the answer found (*Line up by ...*): the settings asked again that way, the lining up
 *  they replace kept for *Back*. */
export const lineUpBy = (s: DivergenceSettings, ts: TimeShift): DivergenceSettings =>
  ({ ...s, align: "shift", shiftBy: ts.shift, alignBefore: s.align === "shift" ? s.alignBefore : s.align });

/** IV10: back to the lining up *Line up by ...* replaced. */
export const lineUpBack = (s: DivergenceSettings): DivergenceSettings =>
  ({ ...s, align: s.alignBefore ?? "start", shiftBy: undefined, alignBefore: undefined });     // undefined: cleared when merged

/** IV10: whether lining up by the shift found is worth offering: fewer signals would part. */
export const shiftHelps = (ts: TimeShift | undefined): ts is TimeShift => !!ts && ts.partedWith < ts.partedWithout;
