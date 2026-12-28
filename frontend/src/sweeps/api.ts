/* The Sweeps area's calls (backend app/routes/sweep.py). */
import { call } from "./stillOpen";

/** TR1: one chosen set at one value of the column studied */
export interface AcrossCell {
  value: string | number; ran: boolean; /** a run of it gave no result, so it neither holds nor fails: where ("wind 5"; "": not said) */ lacks?: string; holds?: boolean; complete?: boolean; goal?: number | null; best?: number | null;
  loss?: number | null; lossPct?: number | null; rank?: number | null; of?: number;
  conditions?: { ok: boolean; worst: number | null; margin: number | null; norm: number | null }[];
  /** the limiting condition's index (the smallest margin) */
  binding?: number | null;
  /** TR2: its runs there one by one (one per scenario): the goal and each condition's column as they came out */
  runs?: { scenario: string[]; goal: (number | null)[]; conditions: (number | null)[][];
    /** TR3: each scenario column and output, run by run (the parallel plot) */
    values?: Record<string, (string | number | null)[]>;
    /** a big table (svcore transfer.for_page): the values above are height steps and these how many runs each holds;
     *  `n` - the cell's runs (the run-by-run lines are the report's) */
    w?: { goal: number[]; conditions: number[][] }; n?: number };
}
export interface AcrossChosen {
  /** the value it was chosen for, or "*" - the robust choice */
  anchor: string | number; place: number; params: Record<string, string | number | null>; at: AcrossCell[];
  holdsIn: number; ranIn: number; worstGoal: number | null; maxLoss: number | null;
  /** TR9: each working assumption alone wrong - the combinations that differ from the anchor's in that column only
   *  (null: one column, or the robust choice) */
  sensitivity?: AcrossSens[] | null;
}
export interface AcrossSens { column: string; cells: number; ran: number; fails: number; worstLoss: number | null; worstLossPct: number | null }
/** TR21: one option of a parameter - its best sets of the other parameters (at its own value), its price against the
 *  best option; none holds: the closest set and what it breaks; its best set's goal run by run (or by height steps). */
export interface AcrossOption {
  value: string | number; sets: number; holding: number; /** some run gave no result: not known */ open?: number; best: number | null; price: number | null; pricePct: number | null; /** measured at another value of what is not taken into account than the best: no price */ elsewhere?: boolean;
  top: (AcrossCell & { place: number; /** several goals: each one's number */ goals?: { column: string; value: number | null }[]; /** where it was measured, by what is not taken into account */ left?: { column: string; at: (string | number)[] }[]; params: Record<string, string | number | null>; pricePct?: number | null })[];
  closest?: (AcrossCell & { params: Record<string, string | number | null> }) | null;
  bestRuns?: { goal: (number | null)[]; w?: number[]; n?: number } | null;
  /** options that may not be set beside each other: the best of each in each scenario, ★ the best there */
  each?: NonNullable<import("./options").OptionTreeNode["each"]>;
}
export interface AcrossAnswer {
  /** TR21: "options" - a parameter studied option by option (a choice: nothing chosen for one value and run at the
   *  others); "assume" (or missing) - a scenario / working assumptions */
  kind?: "options" | "assume" | "whole"; options?: AcrossOption[]; differs?: string[]; bestOption?: string | number | null; /** measured in different scenarios: no best option, `options[].each` instead */ apart?: boolean;
  /** several goals: what is best is by all of them */ goals?: string[]; /** the inputs not taken into account */ unused?: string[]; /** sets run at every value, of how many */ everywhere?: number; sets?: number; /** inside a value the sets were measured in different scenarios */ inside?: boolean;
  column: string; values: (string | number)[]; params: string[]; scenarios?: string[]; outputs?: string[]; goal: { column: string; direction: "min" | "max" };
  conditions: { label: string; column: string; op?: string | null; limit: number | null }[];
  perValue: { value: string | number; sets: number; holding: number; best: number | null; goals?: { column: string; value: number | null }[];
    /** TR10: the goal over every set that holds there, worst to best ([min, max]; null: none holds) */
    goalRange?: [number, number] | null; bestParams: Record<string, string | number | null> | null; runs: number }[];
  chosen: AcrossChosen[]; top: number;
  /** TR9: the working assumptions studied and each value's combination (their values in that order; a value is the
   *  combination's label "a / b / c") */
  columns?: string[]; combos?: (string | number)[][]; pairing?: "all" | "index";
}

/** mc_seed (MC): the Monte Carlo seed - the rows of a set in one scenario that differ only by it are its samples */
export type Role = "param" | "hold" | "output" | "id" | "recording" | "ignore" | "mc_seed";
export type Scale = "linear" | "log" | "category" | "ordinal";

export interface SweepColumn {
  name: string; kind: "number" | "text"; distinct: number; missing: number;
  constant: boolean; empty: boolean; min?: number; max?: number; integer?: boolean;
  values?: (number | string)[]; role: Role; scale: Scale;
  /** a text column whose values are file names or paths (a recording) */
  paths?: boolean;
  /** its unit, as the file says it: in a line under the names, or a sign on each number (54.6%); absent: none, or the name has it */
  unit?: string;
  /** SF-1: why the role was guessed, as a code the page words (swWhy_*) */
  why?: { code: string; args: Record<string, string | number> };
}
export interface NotNumbers { column: string; n: number; first: string; row: number; /** of several tables: which */ table?: string }
export interface SweepSummary {
  rows: number; params: string[]; holds: string[]; outputs: string[];
  combos: number; sets: number; complete: number; missing: number; duplicates: number; failedRuns: number; /** RB-1: cells that are not numbers in a column of numbers, read as empty (absent: none) */ notNumbers?: NotNumbers[];
  /** every run of the table, when the conditions' values keep only some (`rows` is then those) */
  rowsAll?: number;
  /** SF-1: the columns only some of the tables put together have */
  onlyIn?: { column: string; tables: string[] }[];
  /** what the file was taken for, in one line, and what of it is asked */
  readAs?: Concluded[];
  asks?: FileAsk[];
}
/** How a file is read, when a person says it: the row of the names (the first is 1), what a comma is, blanks as the value above them. */
export interface HowRead { header?: number; decimal?: "," | "."; /** ... of a column alone */ marks?: Record<string, "," | ".">; /** the columns whose mark is not known are asked one by one */ each?: boolean; fill?: boolean; /** rows of the file that are runs, or none, whatever they look like */ keep?: number[]; drop?: number[];
  /** labels that differ by spaces and case are one; similar: by - and _ too */ join?: boolean; similar?: boolean; /** numbers that say nothing was measured */ missing?: number[]; /** the lines above the blocks as a column */ blocks?: boolean;
  units?: Record<string, string>; cells?: Record<string, "numbers" | "words" | "yesno">; /** which of an Excel file's sheets */ sheet?: string }
/** Where the file can be read in two ways: the question, each way and which is taken until it is answered. */
export interface FileAsk { ask: Concluded; now: number; options: { say: Concluded; read: HowRead }[]; table?: string }
/** The first rows of a file, to choose from. */
export interface FileRows { path: string; files: string[]; rows: string[][]; header: number; units: number | null; read: HowRead; found: { filled?: { columns: string[]; cells: number }; blanks?: { columns: string[]; cells: number }; left?: { row: number; kind: string; first: string }[]; joined?: { column: string; to: string; was: string }[]; missing?: { column: string; value: number }[]; undressed?: { column: string; cell: string }[]; words?: { column: string; cell?: string }[]; as_words?: string[]; yesno?: string[]; sheets?: { n: number; name: string; names: string[] }; blocks?: { column: string } };
  columns: string[]; units_of: Record<string, string>; /** the decimal mark it is read with */ decimal: string; /** the columns that say passed or failed */ verdicts: string[] }
/** How a table was made, to make it again (a saved study): a file (with what was merged into it in
 *  place, before 2026-11-02), or tables merged into a new one. */
export type TableRecipe =
  | { path: string; /** how the file is read, as chosen by hand (none: found by itself) */ read?: HowRead; merged?: { path: string; keys?: string[]; prefer?: string }[] }
  | { merge: MergeSpec & { parts: TableRecipe[] } };
/** A merge of the Data step: rows added (concat) or side by side on key columns (join). */
export interface MergeSpec { names: string[]; how: "concat" | "join"; keys: string[]; source: string; dedupe: boolean;
  /** rule O: a combination that is in two of the tables - both, one table's (the first named wins), or compared (apart) */
  doubles?: { keys: string[]; keep: "both" | "apart" | string[] } }
export interface SweepOpened {
  id: string; path: string; name: string; rows: number; columns: SweepColumn[];
  head: (number | string | null)[][]; summary: SweepSummary; seconds: number;
  recipe?: TableRecipe;
  /** what of the file is no run (a title, the units, a total) and what was read as meant: the server's sentences (absent: nothing) */
  read?: Concluded[];
  /** the names a table's columns had before, where that changed ("force.1" -> "force (column 7)"): what a saved study calls them */
  was?: Record<string, string>;
  /** B4: empty lines / rows of empty cells skipped while reading (absent: none) */
  skipped?: { rows: number; where: { file: string; lines: number[] }[] };
  /** RB-1: cells that are not numbers in a column of numbers, read as empty (absent: none) */
  notNumbers?: NotNumbers[];
}

import type { WireCol } from "./decode";
import { FILE_NOTICE, refusedText } from "./refused";
import type { Doubles, Show, StripWarning } from "./stripApi";
import type { RunSelection, WireFilter } from "./selection";
import type { AcrossSpec, CellFix, RunValues, Condition, Density, Derived, Judge, McAnswer, McStatistic, Objective, SetOp, Tolerance, Chosen, Conclusion, ConclusionAssumption, ConclusionPreferred, Concluded, Beside, Stands, LeftOut, Missed, MissedBest } from "./model";
import type { OptionNode, OptionTreeAnswer } from "./options";

/** The study a table belongs to and its choices of what is counted (backend svcore/counted.of_table). */
export interface CountsBlock { path: string; table: string; not_counted: number[]; left_out: number[]; gone_on_without: number[]; tables_not_counted: string[]; /** the names of now, saved or not: the program's -> the study's */ rename?: Record<string, string> }

/** What the server is asked: the roles of the columns and the question. */
export interface WireQuestion {
  roles: Record<string, Role>;
  combine: "and" | "or";
  holdValues: Record<string, (string | number)[]>;
  goal: { column: string; direction: "max" | "min"; judge?: Judge } | null;
  conditions: Condition[];
  derived: Derived[];
  outputAgg: Record<string, SetOp>;
  objectives: Objective[];
  scoreRuns?: boolean;
  assumed?: Record<string, string | number>;
  exclude: number[];
  robust?: Record<string, Tolerance>;
  rankBy?: "pareto";
  cells?: CellFix[];
  rowFilter?: string;
  /** rule L: what is counted, as the page has it now (its unsaved ticks too) - a study's rounds and tables, or ready tables */
  study?: CountsBlock | { not_counted: number[] };
  sources_not_counted?: string[];
  /** SX3: the design choices (read by /api/sweep/options; the rest of the server ignores it) */
  options?: OptionNode;
  /** MC: how a set's samples are judged - sent only with a column of role mc_seed (the server turns Monte Carlo on
   *  for a question that has it) */
  monteCarlo?: { statistic: McStatistic; chance?: number };
}
/** A question with what only the conclusion reads (none: the study file's own). */
export interface BossAsk { id: string; question: ConclusionQuestion; lang: "en" | "he"; title: string; name: string; mine: string; how: boolean }
export type ConclusionQuestion = WireQuestion & { assume?: string[]; prefer?: Record<string, string | number>; chosen?: Chosen | null };
export type WhatIf = ({ kind: "assumption" } & ConclusionAssumption) | ({ kind: "preferred" } & ConclusionPreferred);
/** R48-A3: a column's histogram on the whole table - an output over every run, a parameter over every set */
interface Dist { lo: number; hi: number; counts: number[]; of: "runs" | "sets"; n: number }
interface WireAnswer {
  /** of the sets not complete: missing - a scenario was never sent; failed - all were, and a run gave no result */
  counts: { sets: number; holding: number; held?: number; complete: number; combos: number; rows: number; missing?: number; failed?: number; star?: number | null; where?: boolean };
  conditions: { label: string; column: string; met: number; dropHolds?: number; firstAt?: number | null }[];
  sets: WireCol[];
  dist?: Record<string, Dist>;
  runs?: { columns: WireCol[]; sampled: boolean; total: number; n: number; cap?: number; kept?: number; density?: Density };
  seconds: number;
  newHolds?: Record<string, (string | number)[]>;
  monteCarlo?: McAnswer;
  missed?: Missed; leftOut?: LeftOut[];
  /** C1, A4: what is not as it should be in what was counted (the strip words it) */
  warnings?: StripWarning[]; computed_on?: import("./stripApi").ComputedOn;
}
export interface SetDetail {
  /** how it stands: what was found one step from it - the conclusion's own count (T3.2) */
  stands?: Stands | null; beside?: Beside; stands_said?: Concluded | null;
  params: Record<string, string | number | null>;
  columns: string[]; holds: string[];
  runs: (string | number | null)[][];
  why: { condition: number; column: string; broken: number; of: number; worst: number | null; noResult?: boolean;
    where: Record<string, string | number | null> | null }[];
  missingCombos: number;
  measured?: import("./model").MeasuredAt | null; limits?: import("./model").LimitLeft[];
  /** what it gives at each value of each working assumption (T7) */
  assumptions?: { column: string; assumed: string | number | null; values: (string | number)[]; cells: { run: boolean; goal: number | null; holds: boolean | null }[]; said: Concluded | null }[];
  /** SC: the combinations it did not run (the first 50) */
  missingList?: Record<string, string | number | null>[];
  /** ... and those it was sent in with no result */
  failedCombos?: number; failedList?: Record<string, string | number | null>[];
  rows: number[];
  recordings: string[];
  /** each run's recording, in the order of `runs` (null: none) */
  recordingPerRun: (string | null)[];
  /** M3: the file names looked for and not found (the first 20) - only when found by a folder */
  notFound?: string[];
}
/** A template: the roles, scales, question and view of a study, without its table - for the next
 *  table with the same columns. */
export interface SweepTemplate {
  name: string;
  /** when it was saved (local time, "YYYY-MM-DD HH:MM"; older templates have none) */
  saved?: string;
  columns: { name: string; role: Role; scale: Scale }[];
  question: unknown;
  view: unknown;
}
export interface VariantResult { holding?: number; sets?: number; error?: string; stands_said?: Concluded | null;
  best?: { value: number; params: Record<string, string | number | null>; score?: number | null } | null; /** no one best for all: the best of each scenario */ each?: { at: Record<string, string | number | null>; best: MissedBest | null }[]; conditions?: { label: string; met: number }[] }
export interface PairMap { x: string; y: string; xs: (number | string)[]; ys: (number | string)[]; share: (number | null)[][]; best: (number | null)[][]; count: number[][]; /** combinations there of which nobody can say: a run gave no result */ unknown?: number[][] }
export type SuggestKind = "edge" | "best" | "disagree" | "gaps" | "missing" | "robust";
interface Suggestion { params: Record<string, number | string | null>; kind: SuggestKind; from: number; param?: string; distance?: number; set?: number }

/** LF2 (c): a table's run count, known from its opening and its summaries - over BIG_ROWS its heavy questions
 *  (evaluate / summary / run-charts) go as a background job: the jobs bar with Stop after a moment, instead of a page
 *  that waits with no word; the page keeps its last answer meanwhile. */
const tableRows = new Map<string, number>();
const BIG_ROWS = 500_000;
function noteRows(id: string, rows: number | undefined) { if (id && rows != null) tableRows.set(id, rows); }

function opened<T extends { id: string; rows: number }>(o: T): T { noteRows(o.id, o.rows); return o; }

/** The job running in each lane (a table's answer, its runs to draw): a newer call in the lane stops it, so a new
 *  limit does not wait behind the answer to the one before (owner, 2026-12-15). Tickets keep the calls' order: a call
 *  whose job starts after a newer call came is itself the one to stop. */
const lanes = new Map<string, { ticket: number; job?: string }>();
let tickets = 0;
export function enterLane(lane: string): number {
  const t = ++tickets;
  lanes.set(lane, { ticket: t, job: lanes.get(lane)?.job });
  return t;
}
/** The job of `ticket` has started: the job to stop - the lane's one before, or this one when a newer call came. */
export function laneStarted(lane: string, ticket: number, job: string): string | undefined {
  const cur = lanes.get(lane);
  if (!cur || cur.ticket !== ticket) return job;
  lanes.set(lane, { ticket, job });
  return cur.job;
}
export function leaveLane(lane: string, job: string) {
  const cur = lanes.get(lane);
  if (cur?.job === job) lanes.set(lane, { ticket: cur.ticket });
}

export async function heavy<T>(what: "evaluate" | "summary" | "run-charts", body: { id: string } & Record<string, unknown>, lane?: string): Promise<T> {
  const big = (globalThis as { __svBigRows?: number }).__svBigRows ?? BIG_ROWS;     // e2e lowers it
  if ((tableRows.get(body.id) ?? 0) < big) return call<T>(`/api/sweep/${what}`, body);
  const key = lane ? `${body.id} ${lane}` : "";
  const ticket = key ? enterLane(key) : 0;
  const [{ api }, { followJob }, { useApp }, { translate }] = await Promise.all([import("../api"), import("../files"), import("../store"), import("../i18n")]);
  const lang = useApp.getState().lang;
  const label = translate(lang, "swJobWorking", { n: (tableRows.get(body.id) ?? 0).toLocaleString() });
  const job = await api.startJob("sweepCall", { call: what, body }, label);
  const stop = key ? laneStarted(key, ticket, job.id) : undefined;
  if (stop) api.cancelJob(stop).catch(() => { /* it has ended meanwhile */ });
  let r: T | null;
  try { r = await followJob<T>(job, label, 600); } finally { if (key) leaveLane(key, job.id); }
  if (r == null) throw new Error(translate(lang, "swJobStopped"));
  return r;
}

/** MS-1: the columns of a table that hold no value in any run (a header with nothing under it, a stray comma). */
export const emptyColumns = (cols: Pick<SweepColumn, "name" | "distinct" | "missing">[]): string[] =>
  cols.filter((c) => c.distinct === 0 && c.missing > 0).map((c) => c.name);
/** A few names, then how many more. */
export const namesShort = (names: string[], n = 6): string => names.slice(0, n).join(", ") + (names.length > n ? `, +${names.length - n}` : "");

/** The study in hand, saved or not (studyStore registers it): what is said of its next round is of it, never of the file as last saved -
 *  the page said 12 runs, and Run, which asks with the study in hand, 9. Nothing for a table that is no study's. */
let inHandNow: (() => { path: string; study: unknown } | null) | null = null;
export const registerStudyInHand = (f: typeof inHandNow): void => { inHandNow = f; };
const handed = (q: { study?: unknown }): { study?: unknown } => {
  const now = inHandNow?.(), of = (q.study as { path?: string } | undefined)?.path;
  return now && of && of === now.path ? { study: now.study } : {};
};

export const sweepApi = {
  /** a table opened as a background job (owner, 2026-12-06: a big file must not stall the app): the jobs bar with
   *  Cancel when it takes a while; cancelled - an error that says so */
  open: async (path: string): Promise<SweepOpened> => {
    const [{ api }, { followJob }, { useApp }, { translate }] = await Promise.all([import("../api"), import("../files"), import("../store"), import("../i18n")]);
    const label = path.split(/[\\/]/).pop() || path;
    useApp.setState((s) => ({ toasts: s.toasts.filter((x) => x.key !== FILE_NOTICE) }));
    const r = await followJob<SweepOpened>(await api.startJob("sweepOpen", { path }, label), label, 400).catch((e: Error) => { throw new Error(refusedText(useApp.getState().lang, e.message)); });
    if (!r) throw new Error(translate(useApp.getState().lang, "swOpenStopped", { name: label }));
    noteRows(r.id, r.rows);
    if (r.skipped?.rows) {           // B4: said where every message goes (the notices), with where they were
      const lang = useApp.getState().lang;
      // (MS-1: an Excel or Parquet file has no line numbers - the file alone)
      const where = r.skipped.where.map((w) => translate(lang, w.lines.length ? "swRowsSkippedAt" : "swRowsSkippedIn", { file: w.file.split(/[\\/]/).pop() ?? w.file, lines: w.lines.join(", ") })).join("; ");
      useApp.getState().toast({ kind: "info", key: FILE_NOTICE, text: translate(lang, "swRowsSkipped", { name: label, n: r.skipped.rows, where }), ms: 9000 });
    }
    // MS-1: the columns with no value in any run - said once, with one click to hide them in Data (shown again there)
    const empty = emptyColumns(r.columns);
    if (empty.length) {
      const lang = useApp.getState().lang;
      const { useSweeps } = await import("./state");
      useApp.getState().toast({ kind: "info", key: `sw-empty:${r.path}`, ms: 12000,
        text: translate(lang, empty.length === 1 ? "swEmptyCols1" : "swEmptyCols", { name: label, n: empty.length, list: namesShort(empty) }),
        action: { label: translate(lang, empty.length === 1 ? "swEmptyHide1" : "swEmptyHide"), run: () => useSweeps.getState().setEmptyHidden(r.id, true) } });
    }
    return r;
  },
  summary: (id: string, roles: Record<string, Role>, holdValues?: Record<string, (string | number)[]>,
    edits?: { cells?: CellFix[]; rowFilter?: string; derived?: Derived[]; need?: string[]; /** the goal and the limits: a cell written "<0.05" may be judged by one */ judged?: object }) =>
    heavy<SweepSummary>("summary", { id, roles, ...(holdValues ? { holdValues } : {}), ...(edits ?? {}) })
      .then((r) => { noteRows(id, r.rowsAll ?? r.rows); return r; }),
  combine: (ids: string[], spec: MergeSpec, name: string) => call<SweepOpened>("/api/sweep/combine", { ids, ...spec, name }).then(opened),
  combinePreview: (ids: string[], spec: MergeSpec) =>
    call<{ rows: number; partial: string[]; common: string[]; error: string; doubles: Doubles | null; repeated?: { name: string; rows: number }[] }>("/api/sweep/combine", { ids, ...spec, preview: true }),
  build: (recipe: TableRecipe, name: string) => call<SweepOpened>("/api/sweep/build", { recipe, name }).then(opened),
  drop: (id: string) => call<{ ok: boolean }>("/api/sweep/drop", { path: id }),
  values: (id: string, column: string) => call<{ values: [string | number, number][]; total: number; numeric: boolean }>("/api/sweep/values", { id, column }),
  formulaPreview: (id: string, expr: string, derived: unknown[]) =>
    call<{ ok: boolean; value?: number | string | null; text?: boolean; error?: string }>("/api/sweep/formula-preview", { id, expr, derived }),
  exportTable: (id: string, path: string, format: "csv" | "parquet" | "xlsx" | "html",
    body: { title?: string; axes?: string[]; labels?: Record<string, string>; lang?: string; view?: unknown; question?: unknown; recipe?: unknown; cap?: number } = {}) =>
    call<{ path: string; rows: number }>("/api/sweep/export-table", { id, path, format, ...body }),
  example: () => call<{ path: string; refine: string }>("/api/sweep/example"),
  /** EV0a: a file, a folder with a file per run, a folder of recordings, both (ask) or nothing usable */
  folderKind: (path: string) => call<{ folder: string; kind: "file" | "runs" | "recordings" | "ask" | "none"; tables: number; recordings: number;
    /** the table files: each a table of its own, or one run's rows (then the folder is one table); files: when they are few enough to be tables */
    each?: "table" | "run"; files?: string[] }>(
    `/api/sweep/folder-kind?path=${encodeURIComponent(path)}`),
  variants: (id: string, question: WireQuestion, variants: { goal: unknown; conditions: unknown; combine: string; objectives: unknown }[]) =>
    call<{ variants: VariantResult[] }>("/api/sweep/variants", { id, question, variants }),
  rows: (id: string, offset: number, limit: number, sort?: string, desc?: boolean) =>
    call<{ total: number; offset: number; columns: string[]; rows: (string | number | null)[][]; index: number[] }>(
      `/api/sweep/rows?id=${encodeURIComponent(id)}&offset=${offset}&limit=${limit}${sort ? `&sort=${encodeURIComponent(sort)}&desc=${!!desc}` : ""}`),
  /** the same page, of the lines the plot above it keeps (`question`: none before a column is a parameter) */
  rowsOf: (id: string, of: { question?: WireQuestion; show?: Show; select: { filters: Record<string, WireFilter>; sets?: number[] | null } }, offset: number, limit: number, sort?: string, desc?: boolean) =>
    call<{ total: number; offset: number; columns: string[]; rows: (string | number | null)[][]; index: number[] }>("/api/sweep/rows", { id, ...of, offset, limit, sort: sort ?? null, desc: !!desc }),
  /** the Data step's lines: every run up to `cap`, else a sample of those `filters` keep (+ the picked run) */
  raw: (id: string, draw: { cap: number; filters?: Record<string, WireFilter>; picked?: number | null; over?: string;
    axes?: { column: string; scale: string }[]; colour?: unknown }) =>
    call<{ columns: WireCol[]; n: number; total: number; sampled: boolean; cap: number; kept: number; density?: Density }>("/api/sweep/raw",
      { id, question: {}, cap: draw.cap, ...(draw.filters ? { select: { filters: draw.filters } } : {}), ...(draw.picked != null ? { picked: draw.picked } : {}),
        over: draw.over ?? "density", axes: draw.axes ?? [], ...(draw.colour ? { colour: draw.colour } : {}) }),
  /** `draw` with runs: the cap, the brush (above the cap the sample is of the runs it keeps) and the open set */
  /** `lane`: a newer call in the same lane of the table stops this one on a big table (the answer, the runs to draw) */
  /** rules T - T3: the whole conclusion of the answer on screen, asked after it (the answer never waits for it) */
  /** the page for the boss, made by the server; file: what its file is called */
  boss: (a: BossAsk) => call<{ html: string; title: string; file: string; decided: boolean }>("/api/sweep/boss", { ...a, ...handed(a.question) }),
  /** ... as a file: .html, .pdf (this page printed by the computer's browser, else the report's PDF) or .docx */
  bossSave: (a: BossAsk, path: string) => call<{ path: string; made: "page" | "browser" | "report" }>("/api/sweep/boss/save", { ...a, ...handed(a.question), path }),
  conclusion: (id: string, question: ConclusionQuestion) => call<Conclusion>("/api/sweep/conclusion", { id, question, ...handed(question) }),
  whatIf: (id: string, question: ConclusionQuestion, column: string, value: string | number) => call<WhatIf>("/api/sweep/what-if", { id, question, ...handed(question), column, value }),
  /** the block to keep for a decision (the study's `chosen`, a table's question.chosen) - the page saves it */
  choose: (id: string, question: ConclusionQuestion, set: Record<string, string | number>, why: string) => call<Chosen>("/api/sweep/choose", { id, question, ...handed(question), set, why }),
  evaluate: (id: string, question: WireQuestion, runs: boolean, draw?: { cap: number; select?: RunSelection; pinned?: number | null;
    over?: string; axes?: { column: string; scale: string }[]; colour?: unknown; columns?: string[] }, lane?: "answer" | "runs") =>
    heavy<WireAnswer>("evaluate", { id, question, runs, ...(runs && draw ? { cap: draw.cap, ...(draw.select ? { select: draw.select } : {}),
      ...(draw.pinned != null ? { pinned: draw.pinned } : {}), over: draw.over ?? "density", axes: draw.axes ?? [],
      ...(draw.colour ? { colour: draw.colour } : {}), ...(draw.columns?.length ? { columns: draw.columns } : {}) } : {}) }, lane),
  set: (id: string, question: WireQuestion, set: number, recordings?: { folder: string; pattern: string }) =>
    call<SetDetail>("/api/sweep/set", { id, question, set, ...(recordings ? { recordings } : {}) }),
  openRows: (name: string, columns: string[], rows: (string | number | null)[][]) => call<SweepOpened>("/api/sweep/open-rows", { name, columns, rows }).then(opened),
  clusters: (id: string, question: WireQuestion, columns: string[], sets: number[] | null, method: string, k: number) =>
    call<ClustersResult>("/api/sweep/clusters", { id, question, columns, sets, method, k }),
  map: (id: string, question: WireQuestion, x: string, y: string, rest: "all" | "best" = "all") =>
    call<PairMap & { rest: "all" | "best"; fixed: Record<string, string | number | null> | null; goal: boolean; direction: "max" | "min"; bestAt: [number, number] | null }>("/api/sweep/map", { id, question, x, y, rest }),
  suggest: (id: string, question: WireQuestion, kinds: SuggestKind[], budget: number, focus: string[] | null,
    split: "equal" | "proportional" | "manual" = "equal", shares?: Record<string, number>, studyPath?: string | null) =>
    call<{ suggestions: Suggestion[]; available: Record<string, number>; taken: Record<string, number>; budget: number }>("/api/sweep/suggest",
      // SR9: the study open beside it - the server uses its envelope when the table is one of its tables
      { id, question, kinds, budget, focus, split, ...(shares ? { shares } : {}), ...(studyPath ? { study_path: studyPath } : {}) }),
  suggestExport: (id: string, question: WireQuestion, params: Suggestion["params"][], path: string, combos = true) =>
    call<{ path: string; rows: number }>("/api/sweep/suggest/export", { id, question, params, path, combos }),
  merge: (id: string, path: string, keys: string[], prefer: "new" | "old" | "both") =>
    call<SweepOpened & { added: number; replaced: number; sources: string[] }>("/api/sweep/merge", { id, path, keys, prefer }).then(opened),
  unmerge: (id: string, path: string) => call<SweepOpened & { sources: string[] }>("/api/sweep/unmerge", { id, path }).then(opened),
  exportSets: (id: string, question: WireQuestion, sets: number[], values: SetColumns, columns: string[], labels: Record<string, string>, path: string) =>
    call<{ path: string; rows: number }>("/api/sweep/export-sets", { id, question, sets, values, columns, labels, path }),
  /** what the brush of All runs selects, on the whole table (sweeps/selection.ts) */
  select: (id: string, question: WireQuestion, sel: RunSelection) =>
    call<{ sets: number[]; runs: number; total: number }>("/api/sweep/select", { id, question, ...sel }),
  exportRows: (id: string, question: WireQuestion, sel: { sets?: number[]; rows?: number[]; select?: RunSelection; values?: SetColumns }, path: string) =>
    call<{ path: string; rows: number }>("/api/sweep/export-rows", { id, question, ...sel, path }),
  /** the app was started again under the open page: the table made again under its id */
  reopen: (id: string, recipe: TableRecipe, name: string) => call<{ id: string; rows: number }>("/api/sweep/reopen", { id, recipe, name }),
  reload: (id: string) => call<SweepOpened>("/api/sweep/reload", { path: id }).then(opened),
  /** the file's first rows and how it is read now; nothing changes */
  fileRows: (id: string, path = "") => call<FileRows>("/api/sweep/read-as", { id, path, look: true }),
  readAs: (id: string, path: string, read: HowRead, table = "", add = false) => call<SweepOpened>("/api/sweep/read-as", { id, path, read, table, add }).then(opened),
  changed: (id: string) => call<{ changed: boolean; missing?: boolean }>(`/api/sweep/changed?id=${encodeURIComponent(id)}`),
  templates: () => call<{ templates: SweepTemplate[]; folder: string }>("/api/sweep/templates"),
  saveTemplate: (name: string, template: Omit<SweepTemplate, "name">) => call<{ templates: SweepTemplate[] }>("/api/sweep/templates/save", { name, template }),
  exportTemplate: (name: string, path: string) => call<{ path: string }>("/api/sweep/templates/export", { name, path }),
  importTemplate: (path: string) => call<{ templates: SweepTemplate[]; name: string }>("/api/sweep/templates/import", { path }),
  deleteTemplate: (name: string) => call<{ templates: SweepTemplate[] }>("/api/sweep/templates/delete", { name }),
  report: (id: string, question: WireQuestion, body: Record<string, unknown>) =>
    call<{ path: string; size: number }>("/api/sweep/report", { id, question, ...body }),
  /** TR1: the study across a column's values (svcore/sweep/transfer.py); with `save`, its report written instead */
  across: (id: string, question: WireQuestion, across: AcrossSpec) =>
    call<AcrossAnswer>("/api/sweep/across", { id, question, across }),
  /** SX3: the question answered within each branch of the design choices (svcore/sweep/options.py) */
  options: (id: string, question: WireQuestion, top = 3) => call<OptionTreeAnswer>("/api/sweep/options", { id, question, top }),
  /** SX3: the design choices the table holds by itself (columns empty where an option has other values) */
  recogniseOptions: (id: string, roles: Record<string, Role>) =>
    call<{ tree: OptionNode | null }>("/api/sweep/options/recognise", { id, roles }),
  /** TR5: the across report as text for the report document, each part a live [[sweep across KEY]] */
  acrossSkeleton: (id: string, question: WireQuestion, across: AcrossSpec, lang: string) =>
    call<{ text: string }>("/api/sweep/across", { id, question, across, lang, skeleton: true }),
  /** TR3: the report's own words in a language (what a study may put its own words over) */
  acrossTexts: (lang: string) => call<Record<string, string>>(`/api/sweep/across/texts?lang=${encodeURIComponent(lang)}`),
  /** TR23: the decision view the tab shows - the saved page's own (null + why: a question it cannot answer) */
  acrossPage: (id: string, question: WireQuestion, across: AcrossSpec, lang: string) =>
    call<{ html: string | null; why?: string }>("/api/sweep/across", { id, question, across, lang, format: "page" }),
  acrossReport: (id: string, question: WireQuestion, across: AcrossSpec, save: { format: string; path: string; lang: string; title?: string }) =>
    call<{ path: string; size: number }>("/api/sweep/across", { id, question, across, ...save }),
  saveText: (path: string, text: string) => call<{ path: string }>("/api/sweep/save-text", { path, text }),
  loadText: (path: string) => call<{ path: string; text: string }>("/api/sweep/load-text", { path }),
  autosave: () => call<{ state: unknown; damaged?: string }>("/api/sweep/autosave"),
  autosaveSave: (state: unknown) => call<{ ok: boolean }>("/api/sweep/autosave", state),
  /** the runs in these rows, by their values */
  runsAt: (id: string, rows: number[]) => call<{ runs: Record<string, RunValues> }>("/api/sweep/runs-at", { id, rows }),
  /** extra: sets by their parameters, each for the combinations with these condition values (Split by) */
  exportRerun: (id: string, question: WireQuestion, sets: number[], values: SetColumns, onlyMissing: boolean, path: string,
    extra: { params: Record<string, string | number | null>; holds: Record<string, string | number> }[] = []) =>
    call<{ path: string; rows: number }>("/api/sweep/export", { id, question, sets, values, onlyMissing, path, extra }),
};

/** The inputs of some combinations, a list for each: what they are, whatever their numbers are by now. */
export type SetColumns = Record<string, (string | number | null)[]>;

/** MF09: the sets' shape (svcore/sweep/clusters.py analyse); rows in the order of `sets`. */
export interface ClustersResult {
  columns: string[]; n: number; sets: number[];
  pca: { coords: number[][]; explained: number[]; explainedAll: number[]; loadings: number[][] };
  clusters?: { labels: number[]; sizes: number[]; inertia: number };
  mds?: { coords: number[][]; stress: number };
  som?: { w: number; h: number; node: number[]; umatrix: number[]; hits: number[]; qerror: number };
}
