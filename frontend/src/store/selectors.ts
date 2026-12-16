/* Reading the store: pure helpers over the workspace and the open files, and small helpers that
   put plots into a tab. No state of their own. */
import type { RunInfo } from "../api";
import { translate } from "../i18n";
import { dataRuns, runLabels } from "../names";
import { labelsOf } from "../values";
import { withoutUnit } from "../units";
import { MAX_PLOTS, TRACE_COLORS, type Plot, type PlotSignal, type Tab, type Workspace } from "./model";
import { useApp } from "./state";
import type { CursorState, PickerRequest, PlayMode, Range } from "./types";

export const activeTab = (ws: Workspace) => ws.tabs.find((t) => t.id === ws.activeTab) ?? ws.tabs[0];
/** A plot emptied: its signals, X signal, map / 3D objects and what refers to them. */
export function emptyPlot(p: Plot) {
  p.signals = []; p.xSignal = null; p.objects = [];
  p.followObject = null; p.primaryObject = null; p.relatedObjects = []; p.ownTime = null;
}
/** A plot's references to objects it no longer has are dropped (follow, primary, related). */
export function forgetObjects(p: Plot) {
  const has = (id?: string | null) => !!id && (p.objects ?? []).some((o) => o.id === id);
  if (p.followObject && !has(p.followObject)) p.followObject = null;
  if (p.primaryObject && !has(p.primaryObject)) p.primaryObject = null;
  if (p.relatedObjects) p.relatedObjects = p.relatedObjects.filter(has);
}
export const findPlot = (ws: Workspace, id: string): Plot | undefined => {
  for (const t of ws.tabs) for (const p of t.plots) if (p.id === id) return p;
  return undefined;
};
/** A plot that shows something: signals, or objects on a map / in 3D. */
export const plotHasContent = (p: Plot) => p.signals.length > 0 || (p.objects?.length ?? 0) > 0;
export const tabHasContent = (t: Tab) => t.plots.some(plotHasContent);
export const rangeKey = (tab: Tab, plot: Plot) => (tab.linkX ? tab.id : plot.id);

/** The whole recording: earliest start to latest end of the open data files (time offsets included). */
export function recordingExtent(runs: RunInfo[]): Range | null {
  let lo = Infinity, hi = -Infinity;
  for (const r of runs) {
    if (r.format === "derived" || !Number.isFinite(r.start) || !Number.isFinite(r.end) || r.end <= r.start) continue;
    lo = Math.min(lo, r.start); hi = Math.max(hi, r.end);
  }
  return hi > lo ? [lo, hi] : null;
}

/** The part of time the plots show in the timeline's mode, or null for everything. */
export function shownSpan(s: { playMode: PlayMode; windowSec: number; cursor: CursorState }): Range | null {
  if (s.playMode === "cursor" || !s.cursor.on || s.cursor.t1 === null) return null;
  return s.playMode === "draw" ? [-Infinity, s.cursor.t1] : [s.cursor.t1 - Math.max(0.001, s.windowSec), s.cursor.t1];
}
/** MT1: the part of an object's track a map / 3D view draws - its own trail (`tail`) when set, always ending at the
 *  time; else the timeline's mode. No time yet: the trail ends at `end` (the recording's end, where the objects stand
 *  then) - owner, 2026-12-08: the trail holds at once, not only after Play or the first move of the time. */
export function mapSpan(plot: Pick<Plot, "tail">, s: { playMode: PlayMode; windowSec: number; cursor: CursorState; end?: number | null }): Range | null {
  if (plot.tail === undefined || plot.tail === null) return shownSpan(s);
  const now = s.cursor.on && s.cursor.t1 !== null ? s.cursor.t1 : s.end ?? null;
  if (plot.tail < 0) return now === null ? [Infinity, Infinity] : [now, now];      // N5: no trail - the object alone
  if (now === null) return null;
  return plot.tail > 0 ? [now - plot.tail, now] : [-Infinity, now];
}
/** N5: the plot as drawn - its trail while the timeline's Trail slider is dragged (tailPreview), else its own */
export const withTailPreview = <P extends Pick<Plot, "id" | "tail">>(plot: P, preview: { plotIds: string[]; tail: number } | null): P =>
  preview && preview.plotIds.includes(plot.id) ? { ...plot, tail: preview.tail } : plot;
/** N5: the trail slider (0..1000) - 0 no trail, 1000 the whole way, between the last 1 s .. the recording's length, on a
 *  log scale (a few seconds and a few minutes both easy to set) */
export const TAIL_STEPS = 1000;
export function tailToPos(tail: number, len: number): number {
  if (tail < 0) return 0;
  if (tail === 0) return TAIL_STEPS;
  const L = Math.log(Math.max(2, len));
  return Math.max(1, Math.min(TAIL_STEPS - 1, Math.round(1 + ((TAIL_STEPS - 2) * Math.log(Math.max(1, tail))) / L)));
}
export function posToTail(pos: number, len: number): number {
  if (pos <= 0) return -1;
  if (pos >= TAIL_STEPS) return 0;
  const s = Math.exp(((pos - 1) / (TAIL_STEPS - 2)) * Math.log(Math.max(2, len)));
  return s < 10 ? Math.round(s * 10) / 10 : s < 120 ? Math.round(s) : Math.round(s / 5) * 5;
}
/** MT1: the whole track drawn faint behind the part shown - always with the timeline's mode, with a trail of the
 *  map's own only when asked (tailGhost) */
export const mapGhost = (plot: Pick<Plot, "tail" | "tailGhost">) => plot.tail === undefined || plot.tail === null || !!plot.tailGhost;
export const yRangeKey = (tab: Tab, plot: Plot) => (tab.linkY ? `${tab.id}:y` : plot.id);

let _labelCache: { key: string; map: Map<string, string> } = { key: "", map: new Map() };
export function fileLabel(runs: RunInfo[], runId: string): string {
  const key = runs.map((r) => `${r.id}|${r.path}|${r.name}`).join(";");
  if (_labelCache.key !== key) _labelCache = { key, map: runLabels(runs) };
  return _labelCache.map.get(runId) ?? runs.find((r) => r.id === runId)?.name ?? runId;
}

/** Legend label: the file is named only when more than one DATA file is open
 *  (derived signals do not count), with as many parent folders as needed. */
export function signalName(runs: RunInfo[], sig: string, withFile = true): string {
  const [rid, ...rest] = sig.split("/");
  const name = rest.join("/");
  const run = runs.find((r) => r.id === rid);
  if (!run || run.format === "derived") return name;
  return withFile && dataRuns(runs).length > 1 ? `${name} · ${fileLabel(runs, rid)}` : name;
}

/** A signal as added to a plot. Text signals (states, flight modes) start as a state lane. */

/* ------------------------------------------------------------ file identity (T46) */
/** The colour and tag of the file a signal (or run id) belongs to; null for derived signals. */
export function fileMark(runs: RunInfo[], sigOrRun: string): { tag: string; color: string } | null {
  const rid = sigOrRun.split("/")[0];
  const r = runs.find((x) => x.id === rid);
  if (!r || r.format === "derived" || !r.color) return null;
  return { tag: r.tag ?? "", color: r.color };
}

/** FR4: what makes two files' signals "the same signal" for the colour rule - the name without the file
 *  and without a unit one file writes after it (a model's "ATT.Roll" and its log's "ATT.Roll [deg]"). */
export const sameSignalKey = (sig: string) => withoutUnit(sig.slice(sig.indexOf("/") + 1));

/** Tags are shown only when they tell files apart: two or more data files open. */
export const showFileTags = (runs: RunInfo[]) => dataRuns(runs).length > 1;

/** A shade of a colour: k = 0 the colour, then darker / lighter in turn - several signals of one
 *  file in a plot coloured by file stay apart. */
function shade(hex: string, k: number): string {
  if (!k) return hex;
  const n = parseInt(hex.slice(1), 16), step = 0.24 * Math.ceil(k / 2), to = k % 2 ? 0 : 255;
  const ch = (v: number) => Math.round(v + (to - v) * Math.min(0.75, step)).toString(16).padStart(2, "0");
  return `#${ch(n >> 16)}${ch((n >> 8) & 255)}${ch(n & 255)}`.toUpperCase();
}

/** T46: colour signals by their file - all of the plot's file signals (`all`), or only the groups
 *  where the same signal name comes from two or more files (a comparison). Several names from one
 *  file get shades of its colour. Mutates the plot (call inside commit). */
export function colorByFile(plot: Plot, runs: RunInfo[], all = false, keep: (s: PlotSignal) => boolean = () => false) {
  const nameOf = sameSignalKey;
  const files = new Map<string, Set<string>>();
  plot.signals.forEach((s) => { if (fileMark(runs, s.sig)) files.set(nameOf(s.sig), (files.get(nameOf(s.sig)) ?? new Set()).add(s.sig.split("/")[0])); });
  const chosen = plot.signals.filter((s) => !keep(s) && fileMark(runs, s.sig) && (all || (files.get(nameOf(s.sig))?.size ?? 0) >= 2));
  const names = [...new Set(chosen.map((s) => nameOf(s.sig)))];      // the same shade for a name in every file
  chosen.forEach((s) => { s.color = shade(fileMark(runs, s.sig)!.color, names.indexOf(nameOf(s.sig))); });
  return chosen.length;
}

/** MR1/MR2 (docs/dev/contracts_up_mr.md §2): THE colour rule for a plot's lines - call inside commit after adding or
 *  removing lines. Stage-0 stub (today's rule); W4 replaces the body, never the signature. */
export function colorLines(plot: Plot, runs: RunInfo[], _ws: Workspace): boolean {
  const auto = new Set(TRACE_COLORS.map((c) => c.toUpperCase()));
  colorByFile(plot, runs, false, (s) => !!s.colorSet || (!auto.has(s.color.toUpperCase()) && s.color.toUpperCase() !== fileMark(runs, s.sig)?.color.toUpperCase()));
  return false;
}

/** the width a new line gets; a dense line at this width is drawn on the canvas fast path (TimeChart) */
export const DEFAULT_LINE_WIDTH = 1.5;
/** N3: a new line as the Settings say (default width and style) - the one place a PlotSignal is made. */
export function styledSignal(sig: string, color: string, extra: Partial<PlotSignal> = {}): PlotSignal {
  const st = useApp.getState();
  const w = Number.isFinite(st.lineWidth) ? st.lineWidth : DEFAULT_LINE_WIDTH;
  return { sig, color, width: w, scale: 1, offset: 0, ...(st.lineStyle && st.lineStyle !== "solid" ? { lineStyle: st.lineStyle } : {}), ...extra };
}

export function newPlotSignal(sig: string, ws: Workspace): PlotSignal {
  const ps: PlotSignal = styledSignal(sig, nextColor(ws));
  if (alwaysState(ws, sig)) ps.state = true;
  return ps;
}

const sigName = (sig: string) => sig.slice(sig.indexOf("/") + 1);
/** Is this signal a state wherever it is added? The user's choice for its name, else: it has texts. */
export function alwaysState(ws: Workspace, sig: string): boolean {
  return ws.stateNames?.[sigName(sig)] ?? !!labelsOf(useApp.getState().runs, sig);
}
export type LaneScope = "plot" | "tab" | "all";
/** Where a state lane in this plot comes from: everywhere, the tab, or the plot itself. */
export function laneScope(ws: Workspace, tab: Tab, plot: Plot, sig: string): LaneScope | null {
  if ((ws.globalStates ?? []).includes(sig)) return "all";
  if ((tab.sharedStates ?? []).includes(sig)) return "tab";
  return plot.signals.some((s) => s.sig === sig && s.state) ? "plot" : null;
}

/** U3: a time plot on the tab's shared time axis (the band above the plots lines up with it). */
export const onTimeAxis = (p: Plot) => (p.mode ?? "time") === "time" && !p.xSignal && !p.occ;

/** U3: the lanes the tab shows ONCE above its plots instead of in each plot (the flight mode on an
 *  ArduPilot tab): its own and every tab's lanes, when two or more time plots share the time axis
 *  (X linked, one column - so one band lines up with all of them). [] = each plot keeps its lanes. */
export function tabBandLanes(globalStates: string[] | undefined, tab: Tab): string[] {
  const lanes = [...new Set([...(globalStates ?? []), ...(tab.sharedStates ?? [])])];
  if (!lanes.length || tab.linkX === false || tab.cols !== 1) return [];
  return tab.plots.filter(onTimeAxis).length >= 2 ? lanes : [];
}

export function nextColor(ws: Workspace): string {
  return colorAllocator(ws)();
}

/** Colours for several signals made in one go, before they are in the workspace (F13: a template's
 *  plots are built first and added after - nextColor alone saw the same counts every time and gave
 *  every signal the same colour). Each call returns the least used colour, counting what it gave. */
export function colorAllocator(ws: Workspace): () => string {
  const used = new Map<string, number>();
  ws.tabs.forEach((t) => t.plots.forEach((p) => p.signals.forEach((s) => used.set(s.color, (used.get(s.color) ?? 0) + 1))));
  return () => {
    let best = TRACE_COLORS[0], bestN = Infinity;
    for (const c of TRACE_COLORS) {
      const n = used.get(c) ?? 0;
      if (n < bestN) { best = c; bestN = n; }
    }
    used.set(best, bestN + 1);
    return best;
  };
}

/** Put a new plot in the tab: reuse an empty one, else add one (up to MAX_PLOTS).
 *  Returns the index, or -1 when the tab is full (the caller shows a message). */
export function placePlot(tab: Tab, p: Plot): number {
  const empty = tab.plots.findIndex((x) => x.signals.length === 0 && !x.xSignal && !x.objects?.length);   // a map with only objects is in use
  if (empty >= 0) { tab.plots[empty] = { ...p, id: tab.plots[empty].id }; return empty; }
  if (tab.plots.length >= MAX_PLOTS) return -1;
  tab.plots.push(p); fitLayout(tab);
  return tab.plots.length - 1;
}

export function tabFullMessage() {
  const L = useApp.getState().lang;
  useApp.getState().toast({ kind: "error", text: translate(L, "tabFull", { n: MAX_PLOTS }) });
}

export function fitLayout(tab: Tab) {
  if (tab.plots.length > MAX_PLOTS) tab.plots = tab.plots.slice(0, MAX_PLOTS);
  const n = tab.plots.length;
  if (n <= tab.rows * tab.cols) return;
  if (tab.cols === 1 && n <= 4) { tab.rows = n; return; }
  tab.cols = Math.max(tab.cols, Math.ceil(Math.sqrt(n)));
  tab.rows = Math.ceil(n / tab.cols);
}

/** Ask the user for a file path with the built-in browser (open or save). */
export function pickPath(req: Omit<PickerRequest, "resolve">): Promise<string | null> {
  return new Promise((resolve) => useApp.setState({ picker: { ...req, resolve } }));
}

/** Compare's Similarity tab: marked by its kind, or (made before the mark) named so in either language. */
export function isSimilarityTab(tab: Tab): boolean {
  return tab.kind === "similarity" || tab.name === translate("en", "simTabName") || tab.name === translate("he", "simTabName");
}

/** A tab's name as shown: the user's, or for a tab with a role and its default name, that name in today's language. */
export function shownTabName(tab: Tab, i: number, lang: "en" | "he"): string {
  if (tab.kind === "similarity" && [translate("en", "simTabName"), translate("he", "simTabName")].includes(tab.name)) return translate(lang, "simTabName");
  return tab.name || `${translate(lang, "tab")} ${i + 1}`;
}
