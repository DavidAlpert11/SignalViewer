/* The Sweeps area's data model: the question asked of a results table, how its columns are shown,
   and the decoded answer. Plain types only - state.ts keeps them, components draw them. */
import type { Role, Scale } from "./api";
import type { OptionNode } from "./options";

export type Op = ">=" | "<=" | ">" | "<" | "==" | "!=";
export const OPS: Op[] = [">=", "<=", ">", "<", "==", "!="];
export type SetOp = "min" | "max" | "mean" | "median" | "p10" | "p90" | "std" | "spread" | "count" | "count_true" | "share";
export const SET_OPS: SetOp[] = ["min", "max", "mean", "median", "p10", "p90", "std", "spread", "count", "count_true", "share"];
export const OUTPUT_AGGS: SetOp[] = ["mean", "min", "max", "median", "p10", "p90", "spread"];
/** SX5: how a goal judges each set over its runs (the scenarios) - the worst case unless chosen; "p90": the value
 *  90 % of the runs reach (svcore/sweep/evaluate.py judge_op). */
export type Judge = "worst" | "mean" | "median" | "p90" | "best";
export const JUDGES: Judge[] = ["worst", "mean", "median", "p90", "best"];

/** A condition on an output (or a per-set column): met in every combination, in at least k, or in
 *  every combination of some must-hold-across values. */
export interface Condition {
  column: string; op: Op; value: number;
  mode: "all" | "atLeast" | "share" | "only";
  k?: number;
  /** SX5 mode "share": met in at least this % of the combinations */
  pct?: number;
  where?: Record<string, (string | number)[]>;
  /** MF01: a parameter among these values (a categorical one's levels); op / value are then unused */
  in?: (string | number)[];
  /** SX3: applies only in this branch of the design choices ("controller=PID", "controller=PID / filter_type=A");
   *  missing: every branch */
  branch?: string;
}

/** A condition in words: `p ∈ {a, b}` or `out <= 5`. */
export const condText = (c: Condition) => (c.in ? `${c.column} ∈ {${c.in.join(", ")}}` : `${c.column} ${c.op} ${c.value}`);

/** A new column: a formula per run, or an operation over the runs of each parameter set. A formula
 *  whose result is text (if(wind > 8, "high", "low")) - or a number one with role "hold" - is a
 *  must-hold-across column (a scenario); missing role: an output (S1, saved files stay as they were). */
export type Derived =
  | { name: string; kind: "row"; expr: string; role?: "output" | "hold" }
  | { name: string; kind: "set"; op: SetOp; column: string; where?: Record<string, (string | number)[]> };

/** A goal: conditions met together (and) or any of them (or), and what to optimize - the first ranks
 *  the sets, two or more also give the Pareto front and a weighted score. A study keeps several
 *  goals, to see what changes when one is changed ("what if the roll limit were 4?"). */
export interface GoalVariant {
  name: string;
  conditions: Condition[];
  combine: "and" | "or";
  optimize: Objective[];
  /** two or more to optimize: rank by the weighted score (missing) or by the Pareto front, then the
   *  closest to the ideal point (owner, 2026-11-03) */
  rankBy?: "score" | "pareto";
  /** SX5: each set judged over its runs by (missing: the worst case, as before) */
  judge?: Judge;
}

export const newGoal = (name: string): GoalVariant => ({ name, conditions: [], combine: "and", optimize: [] });

export interface Question {
  /** kept values of each must-hold-across column (missing or empty: all) */
  holdValues: Record<string, (string | number)[]>;
  goal: { column: string; direction: "max" | "min"; judge?: Judge } | null;
  conditions: Condition[];
  derived: Derived[];
  /** how the other outputs (not the goal) show per parameter set */
  outputAgg: SetOp;
  /** several goals at once: the Pareto front and a weighted score (worst case of each) */
  objectives: Objective[];
  /** runs left out (rows of the table), e.g. suspicious ones */
  exclude: number[];
  /** ... each by its values (backend/svcore/sweep/by_values.py), and whether only its row was known when the file was opened */
  excludeRuns?: Record<string, RunValues>; excludeOld?: boolean;
  /** the goals; `active` is the one answered - goal, conditions, objectives and combine above are its */
  goals: GoalVariant[];
  active: number;
  combine: "and" | "or";
  /** columns taken out in the cleaning step (constant, empty, or not wanted) */
  removed: string[];
  /** S2, the table's own edits - steps of the study, the file never changes (all optional: older
   *  studies open as they were): display names and units of columns, the runs kept by a condition,
   *  values fixed by hand (`row`: the table's row, as `exclude`) */
  labels?: Record<string, string>;
  units?: Record<string, string>;
  rowFilter?: string;
  cells?: CellFix[];
  /** rule L: of several ready tables put together, those not counted (by the name in the source column) */
  sourcesNotCounted?: string[];
  /** ... and of a table with rounds of its own and no study in hand: the rounds not counted */
  roundsNotCounted?: number[];
  /** robust to these parameters (S06, optional): the sets within each one's tolerance must hold
   *  too, and the goal is their worst case - for every goal of the study */
  robust?: Record<string, Tolerance>;
  /** Split by (owner, 2026-11-02): a condition whose values are studied apart - for one value a
   *  set must hold in every combination of the other conditions with that value (missing: none) */
  split?: string;
  /** TR1, Across a column (owner, 2026-12-03): a column studied value by value - the set chosen for one value, run on
   *  the others (missing: not set up) */
  across?: AcrossSpec;
  /** TR9 (owner, 2026-12-06): the working assumptions - the columns (role "hold", the Columns step's *Working
   *  assumption*) a set is chosen for and that may turn out otherwise; *Across* studies their combinations (missing:
   *  none - Across studies its one column) */
  assume?: string[];
  /** T3.1: a working assumption's value everything is judged at; T: a value preferred for other reasons; the decision (a
   *  table opened alone keeps them here, a study in its own file: `assumed`, `prefer`, `chosen`) */
  assumed?: Record<string, string | number>;
  prefer?: Record<string, string | number>;
  chosen?: Chosen;
  /** the active goal's ranking (see GoalVariant) */
  rankBy?: "score" | "pareto";
  /** M3 (optional): where the runs' recordings are when the table has no recording column - a folder and a file
   *  name made from the row (`flight_{run_id}.bin`; empty: the name ends with the run's number) */
  recordings?: RecordingsPlace;
  /** SX3 (owner, 2026-12-13): design choices nested to any depth - an option column, under each of its values the
   *  parameters that exist only there and further options; each branch answered at its own best (missing: no
   *  options - the question as it always was) */
  options?: OptionNode;
  /** MC (C7): with a Monte Carlo seed column, how a set's samples in one scenario are judged (missing: the mean) - set
   *  in the Goal step; a table of a study follows the study's `monte_carlo.statistic` */
  monteCarlo?: { statistic: McStatistic; chance?: number };
}

/** TR1: what *Across a column* studies and what its report shows (svcore/sweep/transfer.py, app/sweep_transfer.py). */
export interface AcrossSpec {
  /** the one column studied (a study without working assumptions; with them, the first of them) */
  column: string;
  /** TR9: the working assumptions studied together (missing: the question's `assume`, else `column`) */
  columns?: string[];
  /** TR9: which combinations of their values: every one the table has ("all", missing) or the i-th value of each
   *  together ("index") */
  pairing?: "all" | "index";
  /** TR9: combinations left out by the user, each the assumptions' values in their order */
  drop?: (string | number)[][];
  /** each working assumption's (or the one column's) values from the most likely to the least (owner, 2026-12-06):
   *  the values and combinations are studied, drawn and listed in that order (missing: the values' own order) */
  order?: Record<string, (string | number)[]>;
  /** the values a set is chosen for (missing / empty: every value) */
  anchors?: (string | number)[];
  /** the best k sets of each value (missing: 1) */
  top?: number;
  /** the robust choice - a set that holds in every value (missing: on) */
  robust?: boolean;
  /** the report's parts (missing: all): summary, violins, constraints (TR2), goal, matrix, margins, sets, values */
  include?: Partial<Record<AcrossPart, boolean>>;
  /** TR3: what colours the parallel plot: "#rank" (the set's rank at that value) or a column (missing: the goal) */
  colour?: string;
  /** TR3: the report's own words by language ({he: {summary: "..."}}; missing or empty: the default words) */
  texts?: Record<string, Record<string, string>>;
  /** R48-B1: no column - the study as asked, one case (the Decide tab of a plain sweep; never saved) */
  whole?: boolean;
}
export const ACROSS_PARTS = ["decision", "options", "summary", "level", "sensitivity", "violins", "constraints", "parallel", "goal", "matrix", "margins", "sets", "values"] as const;
export type AcrossPart = (typeof ACROSS_PARTS)[number];

export interface RecordingsPlace { folder: string; pattern: string }

/** run: the values of the run it was made on - it is found by them, wherever its row is now; old: only its row was known (an older file) */
export interface CellFix { row: number; column: string; value: string | number | null; run?: RunValues; old?: boolean }
export type RunValues = Record<string, string | number | boolean | null>;

/** How far a parameter may move: a percentage of its value, a value either way, or steps of the grid. */
export interface Tolerance {
  mode: "pct" | "abs" | "steps"; value: number;
  /** MF08: how the value spreads inside the band (missing: uniform); normal = the band is ±2σ */
  dist?: "uniform" | "triangular" | "normal";
}

export interface Objective { column: string; direction: "max" | "min"; weight: number;
  /** SM-E17: a study's table - the output's scale in the weighted score, as the study keeps it (sweeps/objective.ts) */
  lo?: number; hi?: number }

export const emptyQuestion = (): Question => ({ holdValues: {}, goal: null, conditions: [], derived: [], outputAgg: "mean", objectives: [], exclude: [],
  goals: [newGoal("1")], active: 0, combine: "and", removed: [] });

/** The active goal's parts, where the rest of the code reads them. */
export function materialize(q: Question): Question {
  const g = q.goals[q.active] ?? q.goals[0];
  if (!g) return q;
  const opt = g.optimize;
  return { ...q, conditions: g.conditions, combine: g.combine,
    goal: opt[0] ? { column: opt[0].column, direction: opt[0].direction, ...(g.judge && g.judge !== "worst" ? { judge: g.judge } : {}) } : null,
    objectives: opt.length >= 2 ? opt : [], rankBy: g.rankBy };
}

/** A question saved before goals had variants: its goal and conditions become goal 1. */
export function upgradeQuestion(q: Partial<Question>): Question {
  const base = { ...emptyQuestion(), ...q };
  // SX5: before SX5 a study's "mean over scenarios" was written as the goal column's output op ({goal: "mean"}) and
  // ignored by Results; now it is the goal's judge, and the other outputs' op is one op again
  const agg = q.outputAgg as unknown;
  if (agg && typeof agg === "object") {
    const opt = q.goals?.[q.active ?? 0]?.optimize[0] ?? q.goal;
    const was = opt ? (agg as Record<string, string>)[opt.column] : undefined;
    base.outputAgg = "mean";
    if (was === "mean" && q.goals?.length) {
      base.goals = q.goals.map((g, i) => (i === (q.active ?? 0) && !g.judge ? { ...g, judge: "mean" as Judge } : g));
    }
  }
  if (!q.goals?.length) {
    const optimize: Objective[] = q.objectives?.length ? q.objectives : q.goal ? [{ ...q.goal, weight: 1 }] : [];
    base.goals = [{ name: "1", conditions: q.conditions ?? [], combine: q.combine ?? "and", optimize }];
    base.active = 0;
  }
  return materialize(base);
}

/** The steps of the work, in order (2026-11-01, the owner's redesign): the data (the table, merged
 *  tables, as a table and as lines), the columns (what each one is, its limits and what to optimize), the
 *  results. "clean", "goals", "report" and "run" are older steps: a saved study that stands on one opens on
 *  its place now (normStep) - the columns, the report tool, the run tool. */
export type Step = "raw" | "clean" | "roles" | "goals" | "results" | "report" | "run";
export const normStep = (s: Step): Step => (s === "clean" || s === "goals" ? "roles" : s === "report" || s === "run" ? "results" : s);

/** What the middle of the area shows. */
/** A line of the study's journal (S08): when, what kind of step, its details (rendered in the
 *  report's language). */
export type LogKind = "open" | "merge" | "unmerge" | "template" | "reset" | "roles" | "clean" | "scenarios" | "derived"
  | "goalAdd" | "goalRemove" | "goal" | "robust" | "excludeRuns" | "keep" | "exclude" | "scopeBack" | "suggest" | "export" | "report" | "choose";
export interface LogEntry { at: string; kind: LogKind; args: Record<string, string | number>;
  /** left out of the report by hand (S20) */
  hidden?: boolean }
/** An iteration: the study after each table merged in (1: the first table) - its latest answer. */
export interface Iteration { n: number; label: string; at: string; sets: number; holding: number; best: number | null; /** what was asked: a step of another question is no step of this one (absent: saved before) */ asked?: string }

/** Next runs' choices and their last answer (S06), kept with the study and in the report. */
export interface NextRuns {
  /** the parameters to explore (missing: all) */
  focus?: string[];
  kinds?: string[];
  budget?: number;
  /** how the budget is shared among the kinds (missing: equal); manual: `shares` (owner, 2026-11-02) */
  split?: "equal" | "proportional" | "manual";
  shares?: Record<string, number>;
  result?: { suggestions: { params: Record<string, number | string | null>; kind: string; from: number; param?: string }[];
    available: Record<string, number>; at: string; focus: string[] | null;
    /** how many of each kind went into the suggestions, and the budget asked (S16) */
    taken?: Record<string, number>; budget?: number;
    /** the question it answered: when the question changes, it is out of date */
    key?: string };
  /** the run list written last */
  exported?: string;
}

export type Center = "lines" | "explore" | "charts" | "effects" | "model" | "map" | "scatter" | "next" | "health" | "compare" | "run" | "report" | "across";
/** The results' views (2026-11-01 redesign: the sets and the runs are both "lines"); the others of
 *  this list are from older studies and open the parameter sets (normCenter) - "report" too (TR7: the Report tab
 *  left Sweeps; the report is the top row's). */
export const MAIN_CENTERS: Center[] = ["lines", "charts", "next", "across"];
export const normCenter = (c: Center): Center => (MAIN_CENTERS.includes(c) ? c : "lines");

/** MF02: a pane of the chart desktop and what it shows. */
export type PaneKind = "lines" | "scatter" | "bubble" | "histogram" | "box" | "matrix" | "map" | "history" | "pareto" | "compare" | "broken" | "pca" | "som" | "contour";   // TB4 contour: z over x and y, filled
export interface DeskPane { kind: PaneKind; x?: string; y?: string; size?: string; columns?: string[]; corr?: "pearson" | "spearman";
  /** TB4 (contour): the column coloured over x and y, and how many bands (missing: 10) */
  z?: string; levels?: number;
  /** WP-D2 (contour): the parameters not on the axes - held at the best set ("best", missing) or every set ("all", each
   *  cell the mean); `at`: a value chosen for some of them (a number, or a text column's text) instead of the best's */
  rest?: "all" | "best"; at?: Record<string, number | string>;
  /** MF09 (pca): clusters by k-means or hierarchical, or a map by distances; k clusters */
  method?: "kmeans" | "hierarchical" | "mds"; k?: number;
  /** only this group's sets (an automatic group, "marked" or a user group's id; missing: all) */
  group?: string;
  /** in the report (missing: yes) */
  inReport?: boolean }

/** A range filter on an axis keeps a value inside any of its ranges; a category filter keeps the
 *  listed values (codes into the column's labels). */
export type Filter = { kind: "ranges"; ranges: [number, number][] } | { kind: "values"; values: number[] };

export interface View {
  /** a line per parameter set, or per run */
  mode: "sets" | "runs";
  /** the axes shown, in order */
  axes: string[];
  colorBy: string | null;
  filters: Record<string, Filter>;
  /** FT9: the tab each filter was made in (sweeps/tabs.ts); missing: Parameter sets (older studies) */
  filterTab?: Record<string, "sets" | "runs">;
  reversed: Record<string, boolean>;
  /** a scale for a column that is not a table column (a goal, a condition's worst case...) */
  scales: Record<string, Scale>;
  hideConstant: boolean;
  /** the notice of cells that are not numbers was answered: which cells it told of (others are told again) */
  notNumbersOk?: string;
  hideFlat: boolean;
  /** the parameter set open on the right */
  pinned: number | null;
  /** parameter sets to run again */
  rerun: number[];
  /** the same two by their values (heldSets.ts): a place in one answer is another combination in the next */
  rerunIds?: string[]; pinnedId?: string;
  onlyMissing: boolean;
  center: Center;
  /** the map's and the scatter's axes */
  mapX: string | null; mapY: string | null;
  scatterX: string | null; scatterY: string | null;
  /** the left side: the question, or the columns */
  left: "question" | "columns";
  /** the step on screen */
  step: Step;
  /** read the table again by itself when its file changes */
  follow: boolean;
  /** HiPlot's keep / exclude: steps that narrow what is shown to some parameter sets; Restore
   *  clears them. Valid for the question they were made with (`key`): the sets are its sets. */
  scope: { key: string; steps: { kind: "keep" | "exclude"; sets: number[]; /** by their values (heldSets.ts) */ ids?: string[] }[] };
  /** the parallel plot fits the width of the screen (every axis squeezed in) instead of scrolling
   *  sideways when its axes need more room (optional: older studies scroll) */
  fitAxes?: boolean;
  /** the table of sets: only the sets that hold (the export and the report's table follow it) -
   *  before `show`; read only to open older studies */
  onlyHolding?: boolean;
  /** which sets the results show - the table, the lines and the export alike (owner, 2026-11-02):
   *  "all", "holds", "fail" or a group's id (missing: all) */
  show?: string;
  /** Split by: the value of the split condition the results are for (missing / null: all together) */
  splitValue?: string | number | null;
  /** sets to run again for one value of the split condition (by their parameters: set numbers
   *  change with the value shown) */
  rerunSplit?: { id: string; column: string; value: string | number; params: Record<string, string | number | null> }[];
  /** the table's columns, in order (missing: the parameters, the goal and the conditions) */
  tableColumns?: string[];
  /** the table sorted by a column (missing: best first) */
  tableSort?: { column: string; desc: boolean } | null;
  /** the maps on screen, each two parameters and the rest: every value or a slice at the best set
   *  (missing: one map, of mapX / mapY) */
  maps?: MapSpec[];
  /** the point plots on screen (missing: one, of scatterX / scatterY) */
  scatters?: { x: string; y: string }[];
  /** *Page for the boss*: my conclusion, as typed there */
  conclusion?: string;
  /** next runs' choices and answer */
  next?: NextRuns;
  /** the report's journal: the final story (default) or everything (S20) */
  journalAll?: boolean;
  /** the journal line where the analysis starts (its time); before it is out of the report */
  journalStart?: string;
  /** how the plots look (S12) */
  style?: PlotStyle;
  /** axes taken off the lines lately, newest first (S15: one click brings one back) */
  axesOff?: string[];
  /** the chart desktop (MF02; missing: two panes from the study's columns). Since 2026-11-02 every
   *  pane is on screen, `perRow` of them in a row (older studies: the first `layout` panes) */
  desk?: { layout: 1 | 2 | 4; panes: DeskPane[]; perRow?: 1 | 2 | 4 };
  /** the user's groups of sets (MF00; optional: an old study has the automatic groups only) */
  groups?: import("./groups").Group[];
  /** *Run more from the app...* was asked for on a ready table: it has a Run step (missing: only while it is shown) */
  runStep?: boolean;
  /** the group the tools read (an automatic group's name or a user group's id; missing: all) */
  activeGroup?: string;
}

/** How the maps, point plots and *Which parameter matters* look (S12), for the study and its report. */
export interface PlotStyle {
  cmap?: "viridis" | "plasma" | "cividis" | "turbo" | "greys";
  /** a point's size, px */
  size?: number;
  /** a point's opacity, 0.1..1 (missing: less when there are many) */
  opacity?: number;
  grid?: boolean;
  minor?: boolean;
  /** the best goal written on a map's cells */
  numbers?: boolean;
}

export interface MapSpec { x: string; y: string; rest?: "all" | "best";
  /** the cells' colour: the share of sets that hold, or the best goal (missing: the goal when the
   *  goal has no conditions, else the share) */
  color?: "share" | "goal" }

export const emptyView = (): View => ({ mode: "sets", axes: [], colorBy: "#holds", filters: {}, reversed: {}, scales: {},
  hideConstant: true, hideFlat: false, pinned: null, rerun: [], onlyMissing: false,
  center: "lines", mapX: null, mapY: null, scatterX: null, scatterY: null, left: "question", step: "raw", follow: false, scope: { key: "", steps: [] } });

/** A decoded column of the answer. Text is codes into `labels`. */
export interface Col {
  name: string;
  kind: "num" | "cat";
  values: Float32Array;
  labels?: string[];
  /** "#apart": what each group was measured at (no combination in every scenario: a front for each group, none over them) */ at?: Record<string, (string | number)[]>[];
  /** where a value is no number, only a bound of the file: {set: "<0.05"} */ bounds?: Record<string, string>;
  /** "#at:wind": the scenario column whose value it says */
  column?: string;
  group: "param" | "hold" | "scenario" | "output" | "derived" | "condition" | "goal" | "result" | "run";
  agg?: string;
  /** SX5: the goal's column - how each set was judged over its runs */
  judge?: Judge;
  label?: string;
  part?: "worst" | "margin" | "passed";
  condition?: number;
  constant?: boolean;
  flat?: boolean;
  /** a number column of the runs: its range over the whole table (1.29) - the axis is built from it, not from the
   *  runs sent to draw (a sample, or the outliers of a density picture) */
  domain?: ColDomain;
}

export interface ColDomain { lo?: number; hi?: number; loPos?: number; places?: number[] }

/** Above the cap (1.29, the default): every run counted per cell of each pair of neighbouring axes - the runs kept
 *  by colour series, those left out apart - for the plot to draw as shaded bands; the runs of the sparse cells come
 *  as lines (backend svcore/sweep/density.py). `axes[i].centers`: each cell's value (a text column: its code). */
export interface Density {
  axes: { column: string; centers: number[] }[];
  pairs: { kept: DensityCells; out: DensityCells }[];
  series: number;
  sparseAt: number;
  sparse: number;
}
export interface DensityCells { a: number[]; b: number[]; s: number[]; n: number[] }

export interface Answer {
  /** the question it answers */
  asked?: Question;
  /** ... as it was sent (roles and split too) */
  wire?: string;
  counts: { sets: number; holding: number; held?: number; /** the set index of ★; null: none was measured in every scenario */ star?: number | null; /** "holds" is where it was measured (C4) */ where?: boolean; complete: number; /** those whose verdict is known: they hold, or something that came back breaks a limit */ judged?: number; /** the others: a run gave no result */ unknown?: number; combos: number; rows: number; missing?: number; failed?: number };
  conditions: { label: string; column: string; met: number; /** of those that can be judged */ broken?: number; needed?: number;
    /** R48-A3 (limits together): sets that would hold were this the only limit dropped; the value it would have to
     *  move to for the first of them to hold (null: none would, or not a plain comparison) */
    dropHolds?: number; firstAt?: number | null }[];
  sets: Col[];
  /** R48-A3: each number column's histogram on the whole table (the Goal step's Range column) */
  dist?: Record<string, { lo: number; hi: number; counts: number[]; of: "runs" | "sets"; n: number }>;
  /** the runs drawn (1.29): every one up to the Settings cap (`cap`, 0 = none), else a sample of those the brush
   *  keeps; `kept`: how many runs of the whole table the brush keeps (sent with a sample); `selKey`: the brush
   *  the sample was taken for (sweeps/selection.ts) */
  runs?: { columns: Col[]; sampled: boolean; total: number; n: number; cap?: number; kept?: number; selKey?: string; density?: Density };
  seconds: number;
  /** new columns used as scenarios: every value of each (S1) */
  newHolds?: Record<string, (string | number)[]>;
  /** MC (C7): a table with a Monte Carlo seed column - svcore/sweep/evaluate.py mc_answer */
  monteCarlo?: McAnswer;
  /** SF-1 (C4): some sets did not run in every scenario - what was measured (svcore/sweep/missed.py) */
  missed?: Missed;
  /** C1, A4: what is not as it should be in what was counted (svcore/counted.computed_on) */
  warnings?: import("./stripApi").StripWarning[];
  computed_on?: import("./stripApi").ComputedOn;
  /** SF-1 (C4): inputs that vary and are not used, and their values in the best set's runs */
  leftOut?: LeftOut[];
}
/** One sentence of the server's: its words are i18n/sweepsConclude.ts cc_<code>; `goal` "#score": cc_score. */
export interface Concluded { code: string; args: Record<string, string | number | string[] | { input: string; side: string; value: number }[] | { table: string; n: number }[] | Concluded[]>; text: string }
/** What was found one step away from a combination (`all`: the steps there are; `run`: those that were run). */
export interface Beside { how: "steps" | "nearest" | "none"; hold: number; run: number; all: number; /** came back without a value: not known */ blank?: number; worst: number | null }
export type Stands = "solid" | "edge" | "single" | "unknown" | "nearest" | /** it breaks a limit itself (a choice may) */ "fails";
type Values = Record<string, string | number>;
/** run false: not run there - the line is broken; holds null: there is no limit */
export interface LinePoint { x: number; run: boolean; goal: number | null; holds: boolean | null }
export interface ConclusionPlace { n: number; star: boolean; set: number; values: Values; goal: number | null; goals: Record<string, number | null>; holds: boolean | null; rank: number | null; table: string | null; chosen?: boolean; measured?: MeasuredAt | null; limits?: LimitLeft[]; /** its own sentence for each assumption (W7) */ assume?: Concluded[];
  /** null: the best itself; "unknown": not known whether they join */
  separate: "yes" | "unknown" | null; area: number | null; stands: Stands | null; beside: Beside; said: Concluded | null; /** how it stands, as the headline says it */ short?: Concluded | null;
  /** the combinations one step away that were not run, and how many runs would tell */
  unrun: Values[]; unrun_runs: number; ends: { input: string; side: "high" | "low"; value: number }[] }
interface AtValue { run: boolean; goal: number | null; holds: boolean | null; goals: Record<string, number | null> }
/** One working assumption alone turning out otherwise; `values[].places` in the order of the places. */
export interface ConclusionAssumption { column: string; assumed: string | number | null; values: { value: string | number; places: AtValue[]; chosen: AtValue | null }[]; hurts: string | number | null;
  damage: [number, number]; other: { n: number | "chosen"; goal: number; stands: Stands | null } | null; said: Concluded; other_said: Concluded | null; lines: { n: number; points: LinePoint[] }[];
  /** the chosen one's line there, and what each shown one gives there (the places in order, then the chosen one) */
  chosen_line: LinePoint[] | null; each: Concluded[] }
/** where a combination was measured; said (only when not everywhere): "Measured at wind 5 only." */
export interface MeasuredAt { all: boolean; k: number; n: number; at: Record<string, string | number>[]; said: Concluded | null }
/** a limit with this combination's own value and how far it is; near: 5 % of the limit or less is left */
export interface LimitLeft { label: string; column: string; op: string; limit: number; value: number | null; left: number | null; pct: number | null; near: boolean; said: Concluded | null }
/** ★ is not solid and another place is (people test 3, O9): both, and what the solid one costs */
export interface Lead { best: ConclusionPlace; solid: ConclusionPlace; cost: number; pct: number | null; said: Concluded }
/** one input's picture whole: its title, its lines and whose each is */
export interface InputPicture { title: Concluded[]; /** its title by the state of the answer (W9) */ head?: Concluded[]; lines: { n: number | "*" | "chosen"; star: boolean; chosen: boolean; x: number; goal: number | null; points: LinePoint[] }[] }
export interface LookCloser { how: "around"; sets?: number; runs: number; seconds?: number | null; error: string | null }
/** T2: the typed combinations no round was sent for (svcore/typed_left.py). all false: too many for once - the next spread of `rest` */
export interface RunLeft { how: "left"; sets: number; runs: number; seconds: number | null; all: boolean; rest: { sets: number; runs: number; seconds: number | null }; error: null }
export type NextWay = LookCloser | RunLeft;
/** W2: what would change the decision, by the chosen one's own runs; "none": all that is beside it and every other value of the assumptions was run, and holds */
export interface Changes { state: "breaks" | "unknown" | "none" | "fails" | null; said: Concluded[] }
/** who (the chosen one, the best, the second) x the values of the assumption that hurts most */
export interface ConclusionTable { kind: "assumption"; column: string; assumed: string | number | null; values: (string | number)[]; goal: string;
  rows: { who: "chosen" | "best" | "second" | "third"; n: number | "chosen"; star: boolean; values: Values; cells: AtValue[] }[] }
interface Measured { n: number; holding: number | null; pct: number | null; best: { set: number; values: Values; goal: number; /** several goals */ goals?: { column: string; value: number | null }[] } | null; /** the best of that scenario, of whichever table */ star?: boolean }
/** ready tables: each one x each scenario, counted where it was measured */
export interface ByTable { kind: "tables"; columns: string[]; values: Record<string, string | number>[]; goal: string | null; rows: { table: string | null; n: number; holding: number | null; pct: number | null; cells: Measured[] }[] }
export interface ConclusionPreferred { column: string; value: string | number; values: Values | null; set?: number; goal: number | null; goals?: Record<string, number | null>; holds: boolean | null; stands: Stands | null; beside?: Beside;
  /** measured at something else than the best, by what is not taken into account */ apart?: { at: string; best: string } | null;
  stands_said?: Concluded | null; price: number | null; pct: number | null; line: LinePoint[] | null; said: Concluded; cost_said: Concluded | null; /** the whole of it, as a place */ place?: ConclusionPlace | null }
/** The decision as it is kept: the study file's `chosen`, a table's own `question.chosen`. */
export interface Chosen { set: Values; /** of several ready tables: which one it is from */ table?: string | null; why: string; when: string; goal: number | null; best: { set: Values; goal: number | null } | null }
/** The headline of a conclusion: `lines` at most two, each its parts; `notes` always seen; `main` the action that comes first. */
export interface ConclusionHead {
  state: Conclusion["state"] | "nothing" | "unmatched" | "never_sent" | "so_far"; mark: "star" | "none" | "luck" | "chosen" | null; tone: "warn" | null;
  title: Concluded; title_set: number | null; lines: { mark: "star" | "none" | "luck" | "chosen" | number | null; set: number | null; parts: Concluded[]; text: string }[]; notes: Concluded[];
  main: "goal" | "limit" | "start" | "wait" | "match" | "run_again" | "go_on" | "complete" | "scenarios" | "between" | "left" | "again" | "record" | "boss" | "choose" | "tick" | null;
  picture_title: Concluded[]; text: string; /** the user's reason - with mark "chosen" only */ why?: string;
}
/** Rules T - T3: the whole conclusion (backend/svcore/sweep/conclusion.py), POST /api/sweep/conclusion. */
export interface Conclusion {
  /** the counts the headline is made of: every line and button beside it takes them from here (table: of this table of several) */
  counted?: { sent: number | null; back: number | null; have: number | null; table: string | null; missing: import("./stripApi").StripWarning | null } | null;
  state: "ok" | "luck" | "none_holds" | "missing" | "incomplete" | "by_scenario" | "no_goal" | "unranked";
  /** the combinations whose goal is no number, only below (or above) one - "<0.05" */ only_known?: { set: number; column: string; holds: boolean | null; below: boolean; x: number; text: string; values: Values; table: string | null }[];
  /** W9: what the screen opens with - decided by the server once (svcore/sweep/headline.py) */
  head: ConclusionHead | null;
  /** per combination that has no result in every scenario: where it has ("only wind 0"), by its number */
  partly?: Record<string, Concluded>;
  /** what the reading of the table found: cells that are no numbers, rows that are there twice */
  noticed?: Concluded[];
  /** T3.2: per combination, how many one step away meet the limits, were run, there are; null: no steps, or no limit */
  beside_column?: { hold: number[]; run: number[]; all: number[] } | null;
  judged_on: { judge: string; combos: number; /** several runs of one combination in the same scenario: which of them counts */ repeats?: { n: number; /** all of them so many times; false: up to */ each: boolean; said: Concluded } | null; scenarios: { column: string; n: number; values: (string | number)[] | null }[]; assumed: { column: string; value: string | number | null; values: (string | number)[] }[] };
  best: { set: number; values: Values; goal: number | null; goals: Record<string, number | null>; judged: Concluded } | null;
  lead?: Lead | null; places: ConclusionPlace[]; assumptions: ConclusionAssumption[]; preferred: ConclusionPreferred[]; tried: { n: number; of: number | null; more: number; /** some did not run in every scenario */ short?: Concluded | null; /** both counts, named: of those typed, and at other values */ said?: Concluded | null };
  /** where the best of a joined or compared table is among these places */ other_tables?: { table: string; name: string; same_as: string | number | null; said: Concluded | null }[];
  table: ConclusionTable | null; /** ... of every assumption */ tables?: ConclusionTable[]; by_table: ByTable | null;
  picture: { kind: "one" | "two" | "many"; goals: string[]; input: string | null; lines: Record<string, { n: number; points: LinePoint[] }[]>; title: Concluded[];
    /** the chosen one's own line along every input, the input along which it is narrowest, what is said of it */
    chosen: Record<string, LinePoint[]> | null; chosen_input: string | null; chosen_title: Concluded | null; inputs?: Record<string, InputPicture>; limits: { column: string; op: string; value: number }[] } | null;
  closest: { set: number; values: Values; breaks: { label: string; column: string; value: number; by: number }[]; /** the first of all, from the closest on */ order: number[]; /** the condition the picture is of: the one the closest is furthest from */ draw?: number | null; said: Concluded } | null;
  chosen: (Chosen & { /** where it is now: anything but "counted" - `now` is null, `said` says it, `out` which rounds or tables */
    state?: "counted" | "round_off" | "table_off" | "left_out" | "no_result" | "inputs" | "not_in_table" | "not_run"; out?: { rounds?: number[]; tables?: string[]; columns?: string[] } | null; now: (Omit<ConclusionPlace, "n" | "star" | "chosen"> & { is: number | null; judged: Concluded }) | null;
    assumptions: { column: string; assumed: string | number | null; values: ({ value: string | number } & AtValue)[] }[]; changes: Changes; /** why ★ was passed over, by the numbers; null: they show no reason */ why_not?: { reasons: Concluded[]; said: Concluded } | null; next?: LookCloser | null;
    beaten_by: { values: Values; goal: number; set: number } | null; said: Concluded }) | null;
  said: Concluded[]; facts: Concluded[]; split: Concluded | null; silent: string;
  /** no single input separates them: a value at which none, or every one, holds - with its count */
  one_value: Concluded[];
  /** how to go on, the first offer first (T2, W4); error: why it would send nothing. []: nothing to offer */
  next: NextWay[];
}
export interface LeftOut { column: string; values: number; at: (string | number)[] }
export interface MissedBest { params: Record<string, string | number | null>; goal: number | null; /** several goals: each one's value - the best of all of them together, as when this part is asked alone */ goals?: { column: string; value: number | null }[]; at?: Record<string, string | number | null> }
export interface Missed {
  sets: number; missed: number; whole: number; holding: number; scenarios: number;
  holds: string[]; params: string[]; goal: string | null;
  each: { at: Record<string, string | number | null>; runs: number; sets: number; holding: number; best: MissedBest | null }[];
  by_table?: { table: string; sets: number; holding: number; /** its best in each scenario by itself; star: the best there of all the tables */ each: { at: Record<string, string | number | null>; best: MissedBest | null; star: boolean }[] }[];
}

/** MC: how a set's samples in one scenario are judged (svcore/montecarlo.py STATISTICS). */
export type McStatistic = "mean" | "median" | "p90" | "worst";
export const MC_STATISTICS: McStatistic[] = ["mean", "median", "p90", "worst"];
export type McVerdict = "better" | "cannot_tell" | "too_few";
/** MC (C7): the Results screen's Monte Carlo part - the samples per set and scenario found, the leading sets' 95 %
 *  intervals of the goal and the best (set index) against the runner-up, paired on the seeds both ran. */
export interface McAnswer {
  statistic: McStatistic; chance: number; column: string | null; samples: { min: number; max: number };
  sets: { set: number; rank: number; n: number; ci_low: number | null; ci_high: number | null }[];
  compare: { best: number; runner_up: number; n: number; ci_low: number | null; ci_high: number | null; verdict: McVerdict } | null;
  note?: "pareto";
}

export type { Role, Scale };
