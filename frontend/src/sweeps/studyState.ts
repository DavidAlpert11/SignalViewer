/* The Sweeps area's store, its parts before the store itself (UX5.5: split out of sweeps/state.ts as they were): the
   study file's state, a study's types (columns, tables, the saved form), Undo's snapshots and the pure helpers the store
   uses. sweeps/state.ts re-exports all of it - import from there. */
import { readsOf, recipeFiles } from "./recipe";
import { asOption } from "./columnRoles";
import { removeOption } from "./options";
import type { Group } from "./groups";
import { landed } from "./heldSets";
import type { KeptStudy } from "./keptStudies";
import { getPrefValue, setPref } from "../prefs";
import { OUTPUT_AGGS } from "./model";
import type { HowRead, CountsBlock, MergeSpec, Role, Scale, SweepColumn, SweepOpened, SweepSummary, SweepTemplate, TableRecipe, WireQuestion } from "./api";
import { axesSpec, colourSpec, runSelection, type RunSelection } from "./selection";
import { useApp } from "../store";
import { namesIn } from "./colRef";
import type { AcrossSpec, Answer, Condition, Derived, Filter, GoalVariant, Iteration, LogEntry, LogKind, Question, Tolerance, View } from "./model";
import type { CommonResult, DemoProgress, LauncherStatusResult, LauncherSubmitResult, LoopProgress, NextRunsResult, Study as StudyFile } from "./studyTypes";
export { recipeFiles };

/** The study file's part of the area (C4: one store) - Set up / Together / the loop / the demo, edited as the
 *  `.svstudy.json` it is saved to (studyStore.ts holds its actions). Its edits share the area's one Undo. */
export interface StudyPanelState {
  open: boolean;
  demo: boolean;
  path: string;
  study: StudyFile | null;
  saved: string;                      // the study as last saved / opened (JSON) - unsaved while different
  past: StudyFile[];
  future: StudyFile[];
  result: CommonResult | null;
  next: NextRunsResult | null;
  submit: LauncherSubmitResult | null;
  status: LauncherStatusResult | null;
  /** a round runs and the app does not answer: nothing on the screen is known to be so now */ away?: boolean;
  demoProgress: DemoProgress | null;
  loopProgress: LoopProgress | null;
  pinned: string | null;              // the ranked row opened, by its values (a new round moves the rows)
  busy: boolean;
  error: string;
  /** keys of the file just opened that look like a typed mistake, until answered */
  typos?: import("./studyTypes").Typo[];
  /** C6 *I have results*: what the backend guessed from the table (the values seen, for Set up) */
  guess?: import("./setup").FromTable | null;
  /** UI only: a round's file written after this (seconds) is marked *new* - set when the study opens or is first
   *  saved, raised when a round is opened (the loop rewrites the study file each round, so its own time cannot say) */
  seenAt?: number | null;
  /** EV7: started from this study template (its path) and not saved yet - its files go beside the study on Save */
  fromTemplate?: string;
  /** when it was last saved from here (Save ▾ says it) */
  savedAt?: number;
  /** ... by itself (a round was sent), not by *Save* */
  savedItself?: boolean;
  /** opened as an example (the rounds it had): put aside only when it was changed */
  example?: { rounds: number };
}
export const emptyCommon = (): StudyPanelState => ({ open: false, demo: false, path: "", study: null, saved: "", past: [], future: [], result: null,
  next: null, submit: null, status: null, demoProgress: null, loopProgress: null, pinned: null, busy: false, error: "", guess: null, seenAt: null });

/** What the middle of the area shows (C6; UI only, not undone): the *New study* choice, the study's problem
 *  definition, a table in its steps, Together (the study of several systems), the Next runs step (run - PLAN
 *  2026-11-16 §7a, flow.ts); "" = as before (the table, or the panel). */
export type Part = "" | "new" | "setup" | "table" | "together" | "about" | "run"   // about: a demo study's explanation (C9)
  | "data" | "results";   // EV0b: a study file's step with no table open (flow.ts PLAN_PARTS)
/** Columns' rarer parts, each a line of its *More* menu. */
export type ColumnsPart = "goal" | "goals" | "links" | "conditions" | "options" | "mc" | "scenarios" | "new" | "tools" | "name";

/** One Undo for the whole area (C4): which part each step was made in, oldest first - `"setup"` (the study
 *  file) or `"t:" + tableId` (a table's question, roles, view). Undo takes the newest and undoes it there. */
export const SETUP_KEY = "setup";
export const tableKey = (s: { tableId: string }) => "t:" + s.tableId;
/** ... and tables a person closed (state.ts closeTabs). */
export const SHUT = "x:";
export const ORDER_DEPTH = 200;
/** The study file's own steps (studyStore.ts registers them: they ask the backend again). */
export const setupHistory = { undo: (): boolean => false, redo: (): boolean => false };
export function registerSetupHistory(h: typeof setupHistory): void { Object.assign(setupHistory, h); }

export interface StudyColumn extends SweepColumn {
  guessRole: Role;
  guessScale: Scale;
}

/** A table of the study (the Data step, owner 2026-11-02): read from a file, or tables merged into
 *  a new one. Each stays apart; the steps after Data work on one of them (`Study.use`). */
export interface StudyTable {
  id: string;
  name: string;
  /** how it was made, to make it again when a saved study opens ({} for rows handed over) */
  recipe: TableRecipe | Record<string, never>;
  /** what the server said when it opened: the columns, the first rows, the shape */
  opened: SweepOpened;
  /** made by merging tables of the study */
  merged: boolean;
}

const baseName = (p: string) => p.replace(/[\\/]+$/, "").split(/[\\/]/).pop() ?? p;

export interface Study {
  /** the table on the server (it may have been dropped: open the path again) */
  tableId: string;
  path: string; name: string; rows: number; seconds: number;
  columns: StudyColumn[];
  head: (number | string | null)[][];
  summary: SweepSummary;
  question: Question;
  view: View;
  answer: Answer | null;
  evaluating: boolean;
  evalError: string;
  /** the file changed on disk since it was read (and the study does not follow it) */
  changed: boolean;
  /** C11: the study file's table this file was opened as (its goal edited here is that table's) - not saved */
  studyTable?: string;
  /** FR5: rows handed over by the recordings side (a folder summed up, the Runs matrix): a row is a recording,
   *  not a run of a sweep - no runs to send, no next runs, "recordings" not "sets". Not saved (neither are the rows). */
  recordings?: boolean;
  /** SF-1: the name of the file the study was saved as or opened from (without its ending); `name` is the table worked on */
  savedAs?: string;
  /** a table's own file: where *Save* writes, when it did, and what was in it then (saveState.ts) */
  file?: { path: string; at?: number; sig: string };
  /** a template whose columns this table has, offered when it opened */
  offer: string | null;
  /** the tables merged into this one, in order (their file names) */
  sources: string[];
  /** what was merged in, to merge it again when a saved study opens */
  merged: { path: string; prefer: "new" | "old" | "both" }[];
  /** undo / redo of this study (never saved) */
  history: History;
  /** what was done, in order (S08): the report's process */
  log: LogEntry[];
  /** the study after each table merged in: sets, holding, best (S08) */
  iterations: Iteration[];
  /** the tables of the study, each apart (the Data step); `tableId` above is tables[use]'s */
  tables: StudyTable[];
  use: number;
  /** the table in the Data step's middle, and those ticked to merge (ids) - not undone, not saved */
  shown: number;
  picked: string[];
  /** columns to check after a template was applied (new to it: their role is a guess) - UI only */
  toCheck?: string[];
  /** new columns already seen in the Goal step's table (the others say "new") - UI only */
  goalSeen?: string[];
  /** FT9: the sets with a run that passes the filters made in All runs, as the server found them for `key`
   *  (sweeps/tabs.ts runsTabAsk) - not saved */
  runsTab?: { key: string; sets: number[]; runs: number };
}

/** What applying a template did (its summary to the user). */
export interface TemplateResult {
  matched: number; of: number; newColumns: string[];
  /** new columns of the template not made, and the column each one misses */
  skippedFormulas: { name: string; missing: string }[];
  /** goal limits / objectives on columns this table lacks */
  skippedLimits: number;
  /** the Split by condition, not a condition of this table */
  splitSkipped?: string;
}

/** The columns a formula reads (names and col("...")), as far as a quick look can tell. */
export function formulaColumns(expr: string): string[] {
  return namesIn(expr);
}

/** What undo brings back: the columns' roles and scales (by name), the question, and the parts of
 *  the view that change what is shown. Not where one is (step, tab, open set, map axes, follow). */
const UNDO_VIEW = ["mode", "axes", "colorBy", "filters", "filterTab", "reversed", "scales", "hideConstant", "hideFlat", "rerun", "rerunIds", "rerunSplit", "onlyMissing", "scope",
  "onlyHolding", "show", "tableColumns", "tableSort", "maps", "scatters", "groups", "desk"] as const;
type UndoView = Pick<View, (typeof UNDO_VIEW)[number]>;
interface Snap { roles: Record<string, { role: Role; scale: Scale }>; question: Question; view: UndoView;
  /** how each table's files were read, by the table's id (a reading changed by hand is a step like any other) */ reads: Reads }
type Reads = Record<string, Record<string, HowRead>>;
const readsIn = (s: Study): Reads => Object.fromEntries((s.tables ?? []).map((tb) => [tb.id, readsOf(tb.recipe)]));
/** What has to be read again to come back to a step: the tables still open whose files were read otherwise then. */
export const readsBack = (s: Study, snap: Snap): { id: string; path: string; read: HowRead }[] => {
  const now = readsIn(s);
  return Object.entries(snap.reads ?? {}).flatMap(([id, was]) => Object.entries(was).filter(([path, read]) => now[id]?.[path] && JSON.stringify(now[id][path]) !== JSON.stringify(read)).map(([path, read]) => ({ id, path, read })));
};
export interface History { past: Snap[]; future: Snap[]; kind: string; at: number }
export const emptyHistory = (): History => ({ past: [], future: [], kind: "", at: 0 });
export const UNDO_DEPTH = 100;
/** how many axes taken off are offered back (S15) */
export const AXES_OFF_KEPT = 8;
/** changes of one kind closer than this make one undo step (a drag on an axis, typing a limit) */
export const UNDO_MERGE_MS = 1000;
/** an action that changes two parts (a goal and its axis, a new column and its axis) is one step */
export const UNDO_SAME_ACTION_MS = 50;

export const snapOf = (s: Study): Snap => ({
  roles: Object.fromEntries(s.columns.map((c) => [c.name, { role: c.role, scale: c.scale }])),
  question: s.question,
  view: Object.fromEntries(UNDO_VIEW.map((k) => [k, s.view[k]])) as UndoView,
  reads: readsIn(s),
});
/** Which undoable parts differ between two states of a study ("" when none): the parts are
 *  immutable, so a changed part is a new object. */
export function changedKind(a: Study, b: Study): string {
  const out: string[] = [];
  if (a.columns !== b.columns && a.columns.some((c, i) => c.role !== b.columns[i]?.role || c.scale !== b.columns[i]?.scale)) out.push("roles");
  if (a.question !== b.question) out.push("q");
  if (a.tables !== b.tables && JSON.stringify(readsIn(a)) !== JSON.stringify(readsIn(b))) out.push("read");
  for (const k of UNDO_VIEW) if (a.view[k] !== b.view[k]) out.push(k);
  return out.join(",");
}
/** The study with tables of its read again (a reading chosen, or taken back): their rows, their columns - each keeps its role where it is the same one. */
export function tablesRead(x: Study, now: Map<string, SweepOpened>): Study {
  const r = now.get(x.tableId), byName = new Map(x.columns.map((c) => [c.name, c]));
  // (other names: other columns - each guessed anew where it is new)
  return { ...x, tables: x.tables.map((tb) => { const y = now.get(tb.id); return y ? { ...tb, recipe: y.recipe ?? tb.recipe, opened: { ...tb.opened, ...y, name: tb.opened.name } } : tb; }),
    ...(r ? { rows: r.rows, head: r.head, columns: r.columns.map((c) => { const old = byName.get(c.name); return { ...c, guessRole: c.role, guessScale: c.scale, ...(old && old.kind === c.kind ? { role: old.role, scale: old.scale } : {}) }; }) } : {}) };
}
/** A study with a snapshot put back. */
export function applySnap(s: Study, snap: Snap): Study {
  return { ...s, columns: s.columns.map((c) => (snap.roles[c.name] ? { ...c, ...snap.roles[c.name] } : c)),
    question: snap.question, view: s.answer ? landed({ ...s.view, ...snap.view }, null, s.answer) : { ...s.view, ...snap.view } };
}

/** A study as saved (.svsweep): which table, the columns' roles and scales, the question and the view. */
export interface SavedStudy {
  kind: "signalviewer-sweep"; version: 1;
  path: string;
  columns: { name: string; role: Role; scale: Scale }[];
  question: Question;
  view: Omit<View, "pinned" | "pinnedId">;
  merged?: { path: string; prefer: "new" | "old" | "both" }[];
  log?: LogEntry[];
  iterations?: Iteration[];
  /** every table of the study (2026-11-02; older studies: `path` and `merged`), and the one the
   *  steps after Data work on */
  tables?: { name: string; recipe: TableRecipe }[];
  use?: number;
  /** SF-1: the study's own name (the file it was saved as); older files have none */
  name?: string;
  /** in the autosave only: the file this table was saved to (Study.file) */
  file?: { path: string; at?: number; sig: string };
  /** which table of the open study file it is (C11) - in the autosave and in a study put aside only (savedHere) */
  studyTable?: string;
}

export interface SweepsState {
  studies: Study[];
  /** the study file's part (Set up, Together, the loop) - C4 */
  common: StudyPanelState;
  /** SF-1b: the studies that wait, put aside when another was opened - the newest first (keptStudies.ts) */
  kept: KeptStudy[];
  /** the tables closed, as they were left (closedTables.ts): a file opened again is its own */
  closed: SavedStudy[];
  /** what the middle shows (C6) */
  part: Part;
  /** the one Undo's order of steps, and Redo's (see SETUP_KEY) */
  undoOrder: string[];
  redoOrder: string[];
  active: number;
  busy: boolean;
  error: string;
  open: (path: string, saved?: SavedStudy, /** the table of the study in hand it is */ studyTable?: string, /** it opens by itself: on the step the person is on */ stay?: boolean) => Promise<void>;
  /** the templates dialog is open */
  templatesOpen: boolean;
  /** *How the file is read* is open (components/sweeps/FileRead.tsx) */
  readAsOpen: boolean;
  /** *Paste a command* over the open study (PasteCommand.tsx) */
  pasteOpen: boolean;
  /** D6: *Try one run* asked for from Columns - the Run screen does it when it shows */
  tryAsked: boolean;
  /** TB5: the Export dialog (File ▾ Export…) */
  exportOpen: boolean;
  /** the goal's "More options" open (for this session) */
  goalMore: boolean;
  /** the part of Columns open on its page (under the table: linked, Monte Carlo, Table tools...), and the column whose *Good when*
   *  is being set */
  columnsPart: ColumnsPart | null;
  goodOpen: string | null;
  /** MS-1: a table's empty columns (no value in any run) are hidden in Data - by table id; this session only */
  emptyHidden: Record<string, boolean>;
  setEmptyHidden: (tableId: string, hidden: boolean) => void;
  /** opening the studies of the last run again (autosave) */
  restoring: boolean;
  /** open the studies the app had open when it last ran; what could not be opened, and why */
  reopenLast: () => Promise<{ name: string; why: string }[]>;
  openRows: (name: string, columns: string[], rows: (string | number | null)[][]) => Promise<void>;
  saved: () => SavedStudy | null;
  merge: (path: string, prefer: "new" | "old" | "both") => Promise<{ added: number; replaced: number }>;
  /** the Data step: another table into the study, apart (not merged) */
  addTable: (path: string) => Promise<void>;
  /** the ticked tables merged into a new one (the tables merged stay) */
  mergeTables: (ids: string[], spec: MergeSpec) => Promise<void>;
  /** a table out of the study (the last one closes the study) */
  closeTable: (i: number) => void;
  /** the table the steps after Data work on */
  useTable: (i: number) => void;
  setShown: (i: number) => void;
  setPicked: (ids: string[]) => void;
  /** new columns touched in the Goal step's table: no longer "new" */
  seeInGoal: (names: string[]) => void;
  /** Split by: the condition whose values are studied apart (null: none), and the value shown */
  setSplit: (column: string | null) => void;
  setSplitValue: (v: string | number | null) => void;
  /** TR1: Across a column's settings (null: none) - kept in the study, one undo step */
  setAcross: (spec: AcrossSpec | null) => void;
  /** several columns' limits and what to optimize at once (the Goal step's bar) */
  setLimits: (cols: string[], p: { atLeast?: number | null; atMost?: number | null; optimize?: "" | "min" | "max" }, outputs: string[]) => void;
  /** the plot of a table with no parameter yet, as it was left (axes, colour), and the run picked in any: UI only. Its
   *  filters are the view's (view.filters), so a range dragged stays once a column is a parameter */
  rawViews: Record<string, RawView>;
  /** FR5: a table's Data view asked to sort by a column and tick the rows with a value (a demo's button shows its
   *  answer so); taken once by the table (UI only) */
  rawAsk: { table: string; sort: { c: string; desc: boolean }; tick?: { col: string; value: string } } | null;
  setRawView: (id: string, v: RawView) => void;
  /** each parallel plot's zoom (a Data table's by its id, the results' as "res:" + id): UI only */
  zooms: Record<string, { k: number; x: number; y: number }>;
  setZoom: (key: string, z: { k: number; x: number; y: number }) => void;
  /** take the i-th merged table out again (1: the first one merged in) */
  unmerge: (i: number) => Promise<void>;
  narrow: (kind: "keep" | "exclude", sets: number[], key: string) => void;
  restore: (all: boolean) => void;
  /** the same table, the study from the start: no goals, nothing removed, the guessed roles */
  resetStudy: () => void;
  /** a step that leaves the study - a file written, a report, suggestions - into its journal */
  journal: (kind: LogKind, args?: Record<string, string | number>) => void;
  /** a journal line (by its time) out of the report, or back in */
  hideJournalLine: (at: string, hidden: boolean) => void;
  // the file
  reload: () => Promise<void>;
  /** how a file of the study is read, chosen by hand; throws what is wrong with the choice */
  readAs: (path: string, read: HowRead, table?: string, add?: boolean) => Promise<void>;
  checkChanged: () => Promise<void>;
  // templates
  templates: SweepTemplate[];
  loadTemplates: () => Promise<void>;
  saveTemplate: (name: string) => Promise<void>;
  applyTemplate: (name: string) => TemplateResult | null;
  deleteTemplate: (name: string) => Promise<void>;
  /** a template from a file (exported here or by a colleague); its name as kept */
  importTemplate: (path: string) => Promise<string>;
  close: (i: number) => void;
  /** A person closes these tables: one step of the one Undo; asked first where what was set on one would be lost. `also`: what is closed and brought back with them.
   *  `quiet`: the caller says it. true: closed */
  closeTabs: (which: number[], quiet?: boolean, also?: { back: () => void; again: () => void }) => Promise<boolean>;
  // undo / redo: the newest step of the area, wherever it was made (a table's or the study file's)
  undo: () => void;
  redo: () => void;
  // columns
  setRole: (column: string, role: Role) => void;
  /** TR9: a column a working assumption (role "hold" too) or no longer one */
  setAssume: (column: string, on: boolean) => void;
  setScale: (column: string, scale: Scale) => void;
  resetRoles: () => void;
  // the question
  setQuestion: (patch: Partial<Question>) => void;
  setHoldValues: (column: string, values: (string | number)[]) => void;
  addCondition: (c: Condition) => void;
  updateGoal: (patch: Partial<GoalVariant>) => void;
  addGoal: (copy: boolean) => void;
  removeGoal: (i: number) => void;
  setActiveGoal: (i: number) => void;
  setRemoved: (columns: string[]) => void;
  /** S2: the table's own edits (display names, units, the runs kept, values fixed) - one Undo each */
  editTable: (patch: Partial<Pick<Question, "labels" | "units" | "rowFilter" | "cells">>) => void;
  /** a parameter's tolerance (null: not robust to it) */
  setRobust: (column: string, tol: Tolerance | null) => void;
  updateCondition: (i: number, patch: Partial<Condition>) => void;
  removeCondition: (i: number) => void;
  addDerived: (d: Derived) => void;
  removeDerived: (i: number) => void;
  /** a new column changed (its name, formula or operation) */
  replaceDerived: (i: number, d: Derived) => void;
  // the view
  setView: (patch: Partial<View>) => void;
  /** MF00: the brush (the axes' filters) as a new group - a live rule, or frozen ids */
  saveGroup: (frozen: boolean, name: string) => void;
  /** a group from a mask (∪ ∩ ∖ of two groups, the marked sets): frozen ids */
  addFrozenGroup: (name: string, mask: Uint8Array, source?: Group["source"]) => void;
  /** a group of these sets (their ids), frozen - one per value of a split condition */
  addIdsGroup: (name: string, ids: string[]) => void;
  /** a set to run again: as All together, or - a split value shown - for that value only */
  toggleRerun: (set: number) => void;
  editGroup: (id: string, patch: Partial<Pick<Group, "name" | "hidden" | "frozen">>) => void;
  removeGroup: (id: string) => void;
  setFilter: (column: string, f: Filter | null) => void;
  moveAxis: (from: number, to: number) => void;
  toggleAxis: (column: string, on: boolean) => void;
  /** the lines' axes, in order; those taken off are remembered to bring back (S15) */
  setAxes: (axes: string[]) => void;
  // the answer
  evaluate: () => void;
  /** All runs above the cap (1.29): the runs drawn again for the brush now (a sample of those it keeps) */
  refreshRuns: () => void;
  /** FT9: ask the server which sets have a run that passes the filters made in All runs (when there are some) */
  refreshRunsTab: () => void;
  /** the active table's summary (its parameters / scenarios / outputs) asked again - after its roles were set from outside */
  refreshSummary: () => void;
  exportRerun: (path: string) => Promise<{ path: string; rows: number }>;
}

/** A table's parallel plot in the Data step, as the user left it. */
export interface RawView {
  axes: string[]; colorBy: string | null;
  scales: Record<string, Scale>; reversed: Record<string, boolean>;
  /** the run picked (a line clicked): marked in the Table too */
  picked?: number | null;
}

/** The roles and scales the user gave a table with these column names, remembered for the next one. */
export const memoryKey = (cols: SweepColumn[]) => {
  let h = 0;
  for (const ch of cols.map((c) => c.name).join("\u241f")) h = (Math.imul(h, 31) + ch.charCodeAt(0)) | 0;
  return `sv3.sweepColumns.${(h >>> 0).toString(36)}`;
};
export const remember = (s: Study) =>
  setPref(memoryKey(s.columns), Object.fromEntries(s.columns.filter((c) => c.role !== c.guessRole || c.scale !== c.guessScale)
    .map((c) => [c.name, { role: c.role, scale: c.scale }])));

let countsOf: (s: Study) => CountsBlock | null = () => null;
/** Rule L: what a table's study counts now (studyStore.ts sets it: it knows the study in hand, saved or not). */
export function registerCounts(f: typeof countsOf): void { countsOf = f; }

export function wireQuestion(s: Study): WireQuestion {
  const removed = new Set(s.question.removed);
  const roles = Object.fromEntries(s.columns.map((c) => [c.name, removed.has(c.name) ? "ignore" : c.role])) as Record<string, Role>;
  const outputs = s.columns.filter((c) => c.role === "output").map((c) => c.name)
    .concat(s.question.derived.filter((d) => d.kind === "row").map((d) => d.name));
  const q = s.question;
  // Split by: one value of the split condition - the question for the runs with that value
  const sv = s.view.splitValue;
  const counts = countsOf(s);
  const split = q.split && roles[q.split] === "hold" && sv !== undefined && sv !== null ? q.split : null;
  const holdValues = split ? { ...q.holdValues, [split]: [sv as string | number] } : q.holdValues;
  return { roles, combine: q.combine, holdValues, goal: q.goal, conditions: q.conditions, derived: q.derived,
    // SX5: one op for the other outputs; a study's old per-column object (studyRoles before SX5) reads as the mean
    outputAgg: Object.fromEntries(outputs.map((o) => [o, OUTPUT_AGGS.includes(q.outputAgg) ? q.outputAgg : "mean"])), objectives: q.objectives, exclude: q.exclude, ...(q.exclude.length && q.excludeRuns ? { excludeRuns: q.excludeRuns, ...(q.excludeOld ? { excludeOld: true } : {}) } : {}),
    // SM-E17: a study's table is scored as the study's loop scores it, so the best here is the best the next round goes by
    ...(s.studyTable && q.objectives.length >= 2 ? { scoreRuns: true } : {}),
    ...(q.robust && Object.keys(q.robust).length ? { robust: q.robust } : {}),
    ...(q.cells?.length ? { cells: q.cells } : {}), ...(q.rowFilter?.trim() ? { rowFilter: q.rowFilter.trim() } : {}),
    ...(q.objectives.length >= 2 && q.rankBy === "pareto" ? { rankBy: "pareto" as const } : {}),
    ...(q.options ? { options: q.options } : {}), ...(q.assumed ? { assumed: q.assumed } : {}),
    ...(counts ? { study: counts } : q.roundsNotCounted?.length && !s.studyTable ? { study: { not_counted: q.roundsNotCounted } } : {}), ...(q.sourcesNotCounted?.length && !counts ? { sources_not_counted: q.sourcesNotCounted } : {}),
    ...(q.monteCarlo && Object.values(roles).includes("mc_seed") ? { monteCarlo: q.monteCarlo } : {}) };
}

/** TR9: the working assumptions in force - those of the question that are still scenarios (role "hold", not taken
 *  out), in the table's order. */
export function assumptionsOf(s: Study): string[] {
  const want = new Set(s.question.assume ?? []), removed = new Set(s.question.removed);
  return s.columns.filter((c) => want.has(c.name) && c.role === "hold" && !removed.has(c.name)).map((c) => c.name);
}

/** TR9: what *Across* studies, as the server takes it - the working assumptions (two or more: their combinations; one:
 *  that column), else the one column chosen in the tab (a study saved before TR9); null: nothing set up. */
export function acrossOf(s: Study): AcrossSpec | null {
  const spec = s.question.across, cols = assumptionsOf(s);
  if (cols.length) {
    const own = spec && spec.columns?.join("\u0000") === cols.join("\u0000");
    // the anchors and the left-out combinations name the assumptions' values: kept only while they are the same
    return { ...(spec ?? {}), column: cols[0], columns: cols, ...(own || cols.length === 1 && spec?.column === cols[0] ? {} : { anchors: undefined, drop: undefined }) };
  }
  if (!spec?.column) return null;
  const one: AcrossSpec = { ...spec };
  delete one.columns; delete one.pairing; delete one.drop;
  return one;
}

/** A column's values from the most likely to the least: those in `order` first, in its order, then the rest as they
 *  were (svcore/sweep/transfer.py likely_order). */
export function inLikelyOrder<T extends string | number>(values: T[], order?: (string | number)[]): T[] {
  if (!order?.length) return values;
  const at = new Map(order.map((v, i) => [String(v), i]));
  return values.map((v, i) => [v, at.get(String(v)) ?? order.length + i / values.length] as const)
    .sort((a, b) => a[1] - b[1]).map((x) => x[0]);
}

/** Combinations (each the assumptions' values in the columns' order), the most likely first: by the sum of their
 *  values' places in `order`, then place by place - the server's order (transfer.likely_order). */
export function combosInLikelyOrder(combos: (string | number)[][], cols: string[], order?: Record<string, (string | number)[]>) {
  if (!order || !cols.some((c) => order[c]?.length)) return combos;
  const places = cols.map((c) => new Map((order[c] ?? []).map((v, i) => [String(v), i])));
  const rank = (c: (string | number)[]) => { const p = c.map((v, j) => places[j].get(String(v)) ?? places[j].size); return [p.reduce((a, b) => a + b, 0), ...p]; };
  return combos.map((c, i) => ({ c, i, k: rank(c) })).sort((a, b) => {
    for (let j = 0; j < a.k.length; j++) if (a.k[j] !== b.k[j]) return a.k[j] - b.k[j];
    return a.i - b.i;
  }).map((x) => x.c);
}

/** A template fits a table that has every column it gives a role to (other columns may be there too). */
export const fits = (t: SweepTemplate, cols: { name: string }[]) => {
  const have = new Set(cols.map((c) => c.name));
  const used = t.columns.filter((c) => c.role === "param" || c.role === "hold" || c.role === "output");
  return used.length > 0 && used.every((c) => have.has(c.name));
};

/** What the goal judges (T3): what is optimized, and each limited column's worst case that is not one of them. */
function judgedAxes(a: Answer, q: Question): string[] {
  const own = new Set([q.goal?.column, ...q.objectives.map((o) => o.column)]);
  const seen = new Set<string>();
  return a.sets.filter((c) => {
    if (c.name === "#goal" || c.name === "#score" || /^#obj[1-9]\d*$/.test(c.name)) return true;
    const col = c.part === "worst" ? q.conditions[c.condition ?? -1]?.column : undefined;
    if (!col || own.has(col) || seen.has(col) || a.sets.some((x) => x.group === "param" && x.name === col)) return false;
    seen.add(col);
    return true;
  }).map((c) => c.name);
}

/** The axes a new answer starts with: the inputs and what the goal judges; with no goal yet the inputs and the outputs, up to
 *  8 in all (more is unreadable: any can be added with Columns). None that tells nothing. */
export function defaultAxes(a: Answer, q: Question): string[] {
  const keep = a.sets.filter((c) => (c.group === "param" || c.group === "output" || c.group === "derived") && !c.constant);
  const params = keep.filter((c) => c.group === "param").map((c) => c.name), judged = judgedAxes(a, q);
  if (judged.length) return [...params, ...judged];
  return [...params, ...keep.filter((c) => c.group !== "param").map((c) => c.name)].slice(0, Math.max(8, params.length + 2));
}

/** The axes after a new answer: still the first ones (nobody chose any) - this answer's own; else as chosen, with what the
 *  goal has just begun to judge. */
export function nextAxes(axes: string[], prev: Answer | null, a: Answer, q: Question): string[] {
  if (!axes.length) return defaultAxes(a, q);
  const was = prev?.asked;
  if (!prev || !was) return axes;
  if (JSON.stringify(axes) === JSON.stringify(defaultAxes(prev, was))) return defaultAxes(a, q);
  const had = new Set(judgedAxes(prev, was)), add = judgedAxes(a, q).filter((n) => !had.has(n) && !axes.includes(n));
  // the same column as it was drawn before it was judged leaves its place to it: not one quantity on two axes
  const of = (n: string) => (n === "#goal" ? q.goal?.column : /^#obj\d+$/.test(n) ? q.objectives[Number(n.slice(4))]?.column : q.conditions[a.sets.find((c) => c.name === n)?.condition ?? -1]?.column);
  const plain = new Set(add.map(of));
  return add.length ? [...axes.filter((x) => !plain.has(x) || a.sets.some((c) => c.name === x && c.group === "param")), ...add] : axes;
}

/** A study as a .svsweep document (also what autosave keeps). */
export function savedOf(s: Study): SavedStudy {
  const { pinned: _p, pinnedId: _i, ...view } = s.view;
  void _p; void _i;
  // the tables that can be made again (rows handed over cannot)
  const kept = s.tables.filter((x) => recipeFiles(x.recipe).length);
  const use = Math.max(0, kept.indexOf(s.tables[s.use]));
  return { kind: "signalviewer-sweep", version: 1, path: s.path, columns: s.columns.map((c) => ({ name: c.name, role: c.role, scale: c.scale })),
    question: s.question, view, merged: s.merged, log: s.log, iterations: s.iterations,
    tables: kept.map((x) => ({ name: x.name, recipe: x.recipe as TableRecipe })), use, ...(s.savedAs ? { name: s.savedAs } : {}) };
}
/** A table as the area itself keeps it (the autosave, a study put aside): also which table of the study it is - a file
 *  the user saves is opened on its own, so it never says that. */
export const savedHere = (s: Study): SavedStudy => ({ ...savedOf(s), ...(s.studyTable ? { studyTable: s.studyTable } : {}), ...(s.file ? { file: s.file } : {}) });
/** What a table's file holds, apart from how it is looked at: a difference is *changed since* (saveState.ts). */
export const fileSig = (s: Study): string => { const d = savedOf(s); return JSON.stringify([d.columns, d.question, d.merged, d.tables, d.use, d.name]); };

/** The column of tables a merge adds is a design choice (compared value by value), never a scenario: into the Design
 *  choices with the merged table, out of them with a table that has no such column. A tree of the user's own stays. */
function comparedBySource(s: Study, columns: StudyColumn[]): Question {
  let tree = s.question.options;
  const was = s.columns.find((c) => c.why?.code === "source"), now = columns.find((c) => c.why?.code === "source");
  if (was && was.name !== now?.name && tree) tree = removeOption(tree, was.name);
  if (now && now.role === "param" && !tree && (now.values?.length ?? 0) > 1) tree = asOption(tree, now.name, now.values ?? []);
  if (tree === s.question.options) return s.question;
  const q = { ...s.question };
  if (tree) q.options = tree; else delete q.options;
  return q;
}

/** A study working on another of its tables: the same question; the roles of columns it had kept
 *  (by name - `from`, else the study's), the others guessed; the sets are numbered anew. */
export function onTable(s: Study, i: number, from?: Record<string, { role: Role; scale: Scale }>): Study {
  const tb = s.tables[i], r = tb.opened;
  const by = from ?? Object.fromEntries(s.columns.map((c) => [c.name, { role: c.role, scale: c.scale }]));
  const mem = getPrefValue<Record<string, { role: Role; scale: Scale }>>(memoryKey(r.columns)) ?? {};
  const columns: StudyColumn[] = r.columns.map((c) => ({ ...c, guessRole: c.role, guessScale: c.scale,
    role: by[c.name]?.role ?? mem[c.name]?.role ?? c.role, scale: by[c.name]?.scale ?? mem[c.name]?.scale ?? c.scale }));
  const files = recipeFiles(tb.recipe).map(baseName);
  // SF-1: a study's name on screen, in the report and in a file is the table worked on (it stayed the first one's)
  return { ...s, question: from ? s.question : comparedBySource(s, columns), name: tb.name, tableId: tb.id, use: i, rows: r.rows, head: r.head, summary: r.summary, seconds: r.seconds, columns,
    sources: files.length ? files : [tb.name], answer: null, changed: false,
    view: { ...s.view, scope: { key: "", steps: [] }, pinned: null }, history: emptyHistory() };
}

/** What All runs asks to draw: the Settings cap, the brush (sweeps/selection.ts), the open set; `key` says
 *  which brush a sample was taken for. */
export function drawOf(s: Study): DrawSpec {
  const { sweepLines: cap, sweepOver: over } = useApp.getState();
  const select = runSelection(s), pinned = s.view.pinned ?? null, axes = axesSpec(s), colour = colourSpec(s);
  // a line per run may have an axis, or its colour, of a column the question does not use (the round, a run's number)
  const wanted = new Set([...s.view.axes, s.view.colorBy ?? ""]);
  const columns = s.columns.filter((c) => wanted.has(c.name) && !usedInRuns(s, c)).map((c) => c.name);
  return { cap, select, pinned, over, axes, colour, columns, key: JSON.stringify([cap, over, select, pinned, axes, colour ?? null, columns]) };
}
/** A column every line per run has (the inputs, the scenarios, the results); the others are asked for by name. */
export const usedInRuns = (s: Study, c: StudyColumn): boolean =>
  !s.question.removed.includes(c.name) && (c.role === "param" || c.role === "hold" || c.role === "output");
interface DrawSpec {
  columns: string[];
  cap: number; select: RunSelection; pinned: number | null; over: "density" | "sample";
  axes: { column: string; scale: string }[]; colour?: { column?: string; sets?: number[]; n: number }; key: string;
}
