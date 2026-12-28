/* Reading the store: pure helpers over the workspace and the open files, and small helpers that
   put plots into a tab. No state of their own. */
import type { RunInfo } from "../api";
import { translate } from "../i18n";
import { dataRuns, runLabels } from "../names";
import { labelsOf } from "../values";
import { nameShown, withoutUnit } from "../units";
import { LEGACY_FILE_COLORS, LEGACY_TRACE_COLORS, MAX_PLOTS, TRACE_COLORS, type LineStyle, type Plot, type PlotSignal, type Tab, type Workspace } from "./model";
import { copyBase, homeRecording, listRecordings, recordingsMadeFrom } from "../recordings";
import { useApp } from "./state";
import { derivedLabel, madeShort } from "../derivedLabel";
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

/** LY4: the plots selected together after a click on plot `id`'s header - Ctrl: added / taken out (the active plot
 *  joins a selection that starts), Shift: the range in reading order from the active plot, plain: none (one plot is
 *  the active one, as before). `order`: the tab's drawn plots in reading order. */
export function nextPlotSel(sel: string[], order: string[], active: string | undefined, id: string, how: "ctrl" | "shift" | "plain"): string[] {
  if (how === "plain") return [];
  if (how === "shift") {
    const a = order.indexOf(active ?? id), b = order.indexOf(id);
    if (a < 0 || b < 0) return sel;
    return order.slice(Math.min(a, b), Math.max(a, b) + 1);
  }
  const base = sel.length ? sel : active && active !== id ? [active] : [];
  const next = base.includes(id) ? base.filter((x) => x !== id) : [...base, id];
  return order.filter((x) => next.includes(x));
}

/** LY4: one drawn cell of a tab's grid - the plot at `i` and the rectangle it takes (row, column, spans). */
export interface GridCell { i: number; r: number; c: number; rs: number; cs: number }
/** LY4: nothing of the plot is shown or saved but its place: no lines, objects, X axis, title or span of its own. */
const blankPlot = (p: Plot | undefined) => !p || (!plotHasContent(p) && !p.xSignal && !p.title && (p.rowSpan ?? 1) <= 1 && (p.colSpan ?? 1) <= 1);
/** LY4: the grid as drawn - every plot's rectangle, in reading order, and which cells are covered by another plot's span
 *  (`by[k]`: the index of the plot drawn over cell k - itself when not covered). A span shows only while the cells it
 *  covers are free (in the grid, not taken by an earlier span, their plots blank); otherwise the plot takes its one cell,
 *  so a span never hides a plot. */
export function gridCells(tab: Pick<Tab, "rows" | "cols" | "plots">): { cells: GridCell[]; by: number[] } {
  const R = Math.max(1, tab.rows), C = Math.max(1, tab.cols), n = Math.min(tab.plots.length, R * C);
  const by: number[] = Array.from({ length: n }, (_, k) => k);
  const taken = new Array<boolean>(n).fill(false);
  const cells: GridCell[] = [];
  for (let i = 0; i < n; i++) {
    if (taken[i]) continue;
    const p = tab.plots[i], r = Math.floor(i / C), c = i % C;
    let rs = Math.max(1, Math.min(Math.round(p.rowSpan ?? 1), R - r)), cs = Math.max(1, Math.min(Math.round(p.colSpan ?? 1), C - c));
    const ok = (rs > 1 || cs > 1) && Array.from({ length: rs * cs }, (_, k) => (r + Math.floor(k / cs)) * C + c + (k % cs))
      .every((k) => k === i || (k < n && !taken[k] && blankPlot(tab.plots[k])));
    if (!ok) { rs = 1; cs = 1; }
    for (let a = 0; a < rs; a++) for (let b = 0; b < cs; b++) { const k = (r + a) * C + c + b; taken[k] = true; by[k] = i; }
    cells.push({ i, r, c, rs, cs });
  }
  return { cells, by };
}
/** LY4: the cells covered by another plot's span (their empty plots are not drawn, nor a place to put a plot). */
export const coveredCells = (tab: Pick<Tab, "rows" | "cols" | "plots">): Set<number> => new Set(gridCells(tab).by.flatMap((b, k) => (b !== k ? [k] : [])));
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
  if (!run) return name;
  // WA: a vector / attitude result is read by its label ("q → Euler 3-2-1 · roll"), its name stays for formulas
  const s = run.signals.find((x) => x.id === sig);
  // (DRV-1: `withFile` false - the file is said beside it, by its badge)
  if (run.format === "derived") return s ? (withFile ? derivedLabel(runs, s, useApp.getState().lang) : null) ?? madeShort(runs, s, useApp.getState().lang) : name;
  const shown = s?.transform?.unit ? nameShown(s) : name;    // NC2-E: rad/s shown as rpm
  return withFile && dataRuns(runs).length > 1 ? `${shown} · ${fileLabel(runs, rid)}` : shown;
}

/** A signal as added to a plot. Text signals (states, flight modes) start as a state lane. */

/* ------------------------------------------------------------ file identity (T46) */
/** The colour and tag of the recording a signal (or run id) belongs to - a file inside a joined recording shows the
 *  joined one's (MR: one recording, one colour and one tag); DRV-1: a made signal's, the one recording it is made from;
 *  null when it is made from several (fileMarks). THE helper for a run's mark. */
export function fileMark(runs: RunInfo[], sigOrRun: string): { tag: string; color: string } | null {
  const rid = homeRecording(runs, sigOrRun) ?? sigOrRun.split("/")[0];
  const r = runs.find((x) => x.id === rid);
  if (!r || r.format === "derived" || !r.color) return null;
  return { tag: r.tag ?? "", color: r.color };
}

/** DRV-1: the marks of a signal, one for each recording it is made from (one of a file: its own). */
export const fileMarks = (runs: RunInfo[], sig: string): { id: string; tag: string; color: string }[] => recordingsMadeFrom(runs, sig)
  .flatMap((id) => { const m = fileMark(runs, id); return m ? [{ id, ...m }] : []; });

/** FR4: what makes two files' signals "the same signal" for the colour rule - the name without the file
 *  and without a unit one file writes after it (a model's "ATT.Roll" and its log's "ATT.Roll [deg]"). */
/** IV3: a made signal and its copies for other files (stored as "name (run_b.csv)") are one name: one colour, one style. */
export const sameSignalKey = (sig: string) => withoutUnit(sig.startsWith("derived/") ? copyBase(useApp.getState().runs, sig.slice(8)) : sig.slice(sig.indexOf("/") + 1));

/** Tags are shown only when they tell files apart: two or more data files open. */
export const showFileTags = (runs: RunInfo[]) => dataRuns(runs).length > 1;

/** A shade of a colour (before MR2, several signals of one file in a plot coloured by file were shades of its colour):
 *  kept only to know such a line in an old session as coloured automatically. */
function shade(hex: string, k: number): string {
  if (!k) return hex;
  const n = parseInt(hex.slice(1), 16), step = 0.24 * Math.ceil(k / 2), to = k % 2 ? 0 : 255;
  const ch = (v: number) => Math.round(v + (to - v) * Math.min(0.75, step)).toString(16).padStart(2, "0");
  return `#${ch(n >> 16)}${ch((n >> 8) & 255)}${ch(n & 255)}`.toUpperCase();
}

/* ------------------------------------------------------------ MR1 / MR2: the colour rule */
/** MR2: the styles of the names in a plot of several recordings, in the order the names came. Never "dash": it is
 *  the setpoint's (desired.ts). */
export const AUTO_STYLES: LineStyle[] = ["solid", "dot", "dashdot", "longdash"];

/** Every colour an automatic rule ever gave (today's palette, the palettes before MR1, the old shades of a file's
 *  colour, the open recordings' colours) - an old line in any other colour was chosen by hand. */
let _autoCache: { key: string; set: Set<string> } = { key: "", set: new Set() };
function autoColours(runs: RunInfo[]): Set<string> {
  const key = runs.map((r) => r.color ?? "").join(",");
  if (_autoCache.key === key && _autoCache.set.size) return _autoCache.set;
  const set = new Set([...TRACE_COLORS, ...LEGACY_TRACE_COLORS, ...LEGACY_FILE_COLORS].map((c) => c.toUpperCase()));
  for (const c of LEGACY_FILE_COLORS) for (let k = 1; k <= 12; k++) set.add(shade(c, k));
  for (const r of runs) if (r.color) set.add(r.color.toUpperCase());
  _autoCache = { key, set };
  return set;
}
/** MR1: the line keeps its colour - chosen by hand or by a feature that gives it a meaning (`colorSet`); a line of an
 *  old session (no `colorSet`) in a colour no automatic palette gives. */
export function keepsColour(s: PlotSignal, runs: RunInfo[]): boolean {
  if (s.colorSet !== undefined) return s.colorSet;
  return !autoColours(runs).has((s.color ?? "").toUpperCase());
}

/** MR1: the name -> colour map as it is, or (an old session without one) built from its plots as they are: each name
 *  the colour it has in the first plot of one recording that shows it - so nothing changes colour on opening. A line
 *  coloured by hand is not its name's colour (as `colorSet` in a new session): it stays, and the name's other lines keep
 *  theirs when their plot is coloured again (BC1). */
export function nameColorMap(ws: Workspace, runs: RunInfo[]): Record<string, string> {
  if (ws.nameColors) return ws.nameColors;
  const map: Record<string, string> = {};
  for (const t of ws.tabs) for (const p of t.plots) {
    const lines = p.signals.filter((s) => !s.state && !keepsColour(s, runs));
    if (new Set(lines.map((s) => homeRecording(runs, s.sig)).filter((r) => r)).size > 1) continue;
    for (const s of lines) { const k = sameSignalKey(s.sig); if (!(k in map) && s.color) map[k] = s.color; }
  }
  return map;
}
/** Two colours hard to tell apart as thin lines: near in hue (and neither grey). */
function alike(a: string, b: string): boolean {
  const hue = (h: string) => { const v = parseInt(h.slice(1), 16), r = v >> 16, g = (v >> 8) & 255, bl = v & 255, mx = Math.max(r, g, bl), d = mx - Math.min(r, g, bl);
    return d < 30 ? null : ((mx === r ? (g - bl) / d + 6 : mx === g ? (bl - r) / d + 2 : (r - g) / d + 4) % 6) * 60; };
  const p = hue(a), q = hue(b);
  if (p === null || q === null) return a.toUpperCase() === b.toUpperCase();
  const d = Math.abs(p - q);
  return Math.min(d, 360 - d) < 20;
}
/** The next colour of the palette for a new name: in the palette's order, skipping colours the plot already shows. */
function nextNameColour(map: Record<string, string>, taken: Set<string>): string {
  const n = Object.keys(map).length;
  // NC2-G: first one that is not only another colour but looks it (two purples beside each other did not)
  for (let k = 0; k < TRACE_COLORS.length; k++) {
    const c = TRACE_COLORS[(n + k) % TRACE_COLORS.length];
    if ([...taken].every((x) => !alike(x, c))) return c;
  }
  for (let k = 0; k < TRACE_COLORS.length; k++) {
    const c = TRACE_COLORS[(n + k) % TRACE_COLORS.length];
    if (!taken.has(c.toUpperCase())) return c;
  }
  return TRACE_COLORS[n % TRACE_COLORS.length];
}
/** MR1: the colour a signal's name has (or would take now) - what a new line starts with. */
export function nameColour(ws: Workspace, sig: string): string {
  const map = nameColorMap(ws, useApp.getState().runs);
  return map[sameSignalKey(sig)] ?? nextNameColour(map, new Set());
}

/** BC1: an old session's plot (no autoStyle) of two or more recordings whose every automatic line is its recording's
 *  colour or a shade of it - coloured by file before MR2, so already by recording: taking the rule is no change of rule
 *  (no notice). */
function wasByFile(old: PlotSignal[], recOf: Map<string, string | null>, recs: { id: string; color: string }[], runs: RunInfo[]): boolean {
  const auto = old.filter((s) => !keepsColour(s, runs));
  if (!auto.length || new Set(old.map((s) => recOf.get(s.sig)).filter((r) => r)).size < 2) return false;
  return auto.every((s) => {
    const c = recs.find((r) => r.id === recOf.get(s.sig))?.color.toUpperCase();
    if (!c) return false;
    const mine = s.color.toUpperCase();
    for (let k = 0; k <= 12; k++) if (shade(c, k).toUpperCase() === mine) return true;
    return false;
  });
}

/* Lines made by styledSignal and not yet through colorLines: a plot whose every line is new (a template's, a new
   plot's) did not change rule - no notice. */
const freshLines = new WeakSet<PlotSignal>();

/** Is one signal there from two or more recordings (runs compared), so the plot is coloured by recording by itself? */
export function comparesRecordings(plot: Plot, runs: RunInfo[]): boolean {
  const from = new Map<string, string>();
  return plot.signals.some((s) => {
    const r = s.state ? null : homeRecording(runs, s.sig), k = sameSignalKey(s.sig);
    if (!r) return false;
    if (!from.has(k)) from.set(k, r);
    return from.get(k) !== r;
  });
}

/** MR1/MR2 (docs/dev/contracts_up_mr.md §2): THE colour rule for a plot's lines - call inside commit after adding or
 *  removing lines. Lines of ONE recording: the colour of their name (ws.nameColors, a new name takes the next palette
 *  colour). A signal there from TWO OR MORE recordings: the recording's colour, and a style by name (AUTO_STYLES). A chosen colour
 *  (keepsColour) and a style by hand stay. Returns true when the plot changed rule (it then says so, with Undo). */
export function colorLines(plot: Plot, runs: RunInfo[], ws: Workspace): boolean {
  const lines = plot.signals.filter((s) => !s.state);
  const old = lines.filter((s) => !freshLines.has(s));
  lines.forEach((s) => freshLines.delete(s));
  const recs = listRecordings(runs);
  // IV1: a made signal goes with the one recording its sources are of (homeRecording)
  const recOf = new Map(lines.map((s) => [s.sig, homeRecording(runs, s.sig)]));
  const inPlot = new Set([...recOf.values()].filter((r): r is string => !!r));
  // `byRecording`: asked for by hand in this plot (⋯ ▸ View ▸ Colour by recording) - the rule as it is for a comparison.
  // NC2-G: else by recording when a name is there from two of them (runs compared). Different signals of one run's loggers are
  // not a comparison: engine speed and shaft speed came out in file colours, one of them dotted - "missing data"
  const shared = comparesRecordings(plot, runs) || !!plot.byRecording;
  // (a plot already coloured so, one line of each: the colours alone tell them apart - it stays)
  const byRec = inPlot.size >= 2 && (shared || lines.length <= inPlot.size && lines.every((s) => s.autoStyle !== undefined));
  const wasByRec = old.some((s) => s.autoStyle !== undefined) || wasByFile(old, recOf, recs, runs);
  // a name seen for the first time takes the next colour, in a plot of several recordings too (MR1: "from any recording")
  const map = { ...nameColorMap(ws, runs) };
  const given = new Set(lines.filter((s) => keepsColour(s, runs)).map((s) => s.color.toUpperCase()));
  for (const s of lines) {
    const k = sameSignalKey(s.sig);
    if (!(k in map)) map[k] = nextNameColour(map, given);
    given.add(map[k].toUpperCase());
  }
  ws.nameColors = map;
  if (byRec) {
    const names: string[] = [];
    for (const s of lines) { const k = sameSignalKey(s.sig); if (!names.includes(k)) names.push(k); }
    const order = recs.filter((r) => inPlot.has(r.id));
    for (const s of lines) {
      s.autoStyle = shared ? AUTO_STYLES[names.indexOf(sameSignalKey(s.sig)) % AUTO_STYLES.length] : "solid";
      const rid = recOf.get(s.sig);
      if (!rid || keepsColour(s, runs)) continue;
      const rec = order.find((r) => r.id === rid);
      s.color = rec?.color || TRACE_COLORS[Math.max(0, order.findIndex((r) => r.id === rid)) % TRACE_COLORS.length];
    }
  } else {
    // (more names in the work than colours: two of them share one - never in one plot)
    const here = new Set(lines.filter((s) => keepsColour(s, runs)).map((s) => s.color.toUpperCase()));
    for (const s of lines) {
      delete s.autoStyle;
      if (keepsColour(s, runs)) continue;
      const own = map[sameSignalKey(s.sig)];
      s.color = here.has(own.toUpperCase()) ? TRACE_COLORS.find((c) => !here.has(c.toUpperCase())) ?? own : own;
      here.add(s.color.toUpperCase());
    }
  }
  const changed = old.length > 0 && byRec !== wasByRec;
  if (changed) setTimeout(() => {          // after the commit: the notice's Undo undoes it
    const st = useApp.getState();
    const key = byRec ? "mrcByRecording" : "mrcByName";
    st.toast({ kind: "info", key: "mrc-rule", text: translate(st.lang, key), words: { key }, undoesWs: true, plots: true, ms: 7000,
      action: { label: translate(st.lang, "undo"), words: { key: "undo" }, run: () => useApp.getState().undo() } });
  }, 0);
  return changed;
}

/** A line copied or moved into another plot: its style by recording was the old plot's - the rule there gives it
 *  again (else a line moved into an empty plot would say the plot changed rule). */
export const carried = (s: PlotSignal): PlotSignal => { const { autoStyle: _a, ...rest } = s; return rest; };

/** The colour rule without its notice - for plots the user did not change (a session opened without one of its files:
 *  the plot of two recordings with lines of one is coloured by signal again, silently). */
export function colorLinesQuietly(plot: Plot, runs: RunInfo[], ws: Workspace): void {
  plot.signals.forEach((s) => freshLines.add(s));
  colorLines(plot, runs, ws);
}

/** MR3: how the plot draws a line beyond its own style (UI only): a recording whose colour an earlier recording in
 *  the plot already has (more recordings than colours) is drawn wider or thinner; with *Highlight one recording*, the
 *  chosen one is drawn wider and the others thin and grey (`grey`). Null: as it is. */
export function recordingLook(plot: Plot, runs: RunInfo[], highlight: string | null | undefined, grey: string): Map<string, { color?: string; widthMul: number }> | null {
  const lines = plot.signals.filter((s) => !s.state);
  const recOf = new Map(lines.map((s) => [s.sig, homeRecording(runs, s.sig)]));        // IV1: made signals too
  const order = listRecordings(runs).filter((r) => lines.some((s) => recOf.get(s.sig) === r.id));
  if (order.length < 2) return null;
  const out = new Map<string, { color?: string; widthMul: number }>();
  const seen = new Map<string, number>();
  const mul = new Map<string, number>();
  for (const r of order) {
    const c = r.color.toUpperCase(), n = seen.get(c) ?? 0;
    seen.set(c, n + 1);
    mul.set(r.id, [1, 1.8, 0.6][n % 3]);
  }
  const hl = highlight && order.some((r) => r.id === highlight) ? highlight : null;
  for (const s of lines) {
    const rid = recOf.get(s.sig);
    if (!rid) continue;
    if (hl) out.set(s.sig, rid === hl ? { widthMul: 1.6 } : { color: grey, widthMul: 0.5 });
    else if ((mul.get(rid) ?? 1) !== 1) out.set(s.sig, { widthMul: mul.get(rid)! });
  }
  return out.size ? out : null;
}

/** LY4: the plot as drawn while recordings are hidden (`hidden`: their ids) - their lines and lanes left out, and an X
 *  axis of theirs too (an X-Y plot of a hidden recording draws nothing). The plot itself when nothing of it is hidden. */
export function shownPlot(plot: Plot, runs: RunInfo[], hidden: string[]): Plot {
  if (!hidden.length) return plot;
  const off = (sig?: string | null) => !!sig && hidden.includes(homeRecording(runs, sig) ?? "");     // IV3: made lines too
  if (!plot.signals.some((s) => off(s.sig)) && !off(plot.xSignal)) return plot;
  return { ...plot, signals: off(plot.xSignal) ? [] : plot.signals.filter((s) => !off(s.sig)) };
}
/** FINB: a plot's number in its tab (1-based) by its id - shownPlot may hand out a copy, which indexOf would not find. */
export const plotNumber = (tab: { plots: { id: string }[] }, plot: { id: string }) => tab.plots.findIndex((p) => p.id === plot.id) + 1;
/** LY4: is the recording of this signal (or run) hidden? */
export const isHiddenRec = (runs: RunInfo[], hidden: string[], sigOrRun: string) => hidden.length > 0 && hidden.includes(homeRecording(runs, sigOrRun) ?? "");

/** the width a new line gets (MR4: 2); a dense line at this width or less is drawn on the canvas fast path (TimeChart) */
export const DEFAULT_LINE_WIDTH = 2;
/** N3: a new line as the Settings say (default width and style) - the one place a PlotSignal is made. */
export function styledSignal(sig: string, color: string, extra: Partial<PlotSignal> = {}): PlotSignal {
  const st = useApp.getState();
  const w = Number.isFinite(st.lineWidth) ? st.lineWidth : DEFAULT_LINE_WIDTH;
  const ps: PlotSignal = { sig, color, width: w, scale: 1, offset: 0, ...(st.lineStyle && st.lineStyle !== "solid" ? { lineStyle: st.lineStyle } : {}), ...extra };
  freshLines.add(ps);
  return ps;
}

/** A new line of a plot: its name's colour (MR1). Call colorLines on the plot after adding it. */
export function newPlotSignal(sig: string, ws: Workspace): PlotSignal {
  const ps: PlotSignal = styledSignal(sig, nameColour(ws, sig));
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

/** The least used palette colour - for map / 3D objects (not lines: their colour is colorLines'). */
export function nextColor(ws: Workspace): string {
  return colorAllocator(ws)();
}

/** (Before MR1, kept for templates.ts until W7 moves it to colorLines.) Colours for several signals made in one go, before they are in the workspace (F13: a template's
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
  const covered = coveredCells(tab);                       // LY4: a cell under another plot's span is not free
  const empty = tab.plots.findIndex((x, k) => !covered.has(k) && x.signals.length === 0 && !x.xSignal && !x.objects?.length);   // a map with only objects is in use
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
/** One dialog, several files: their paths ([]: cancelled). */
export async function pickPaths(req: Omit<PickerRequest, "resolve" | "many">): Promise<string[]> {
  return (await pickPath({ ...req, many: true }))?.split("\n") ?? [];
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
