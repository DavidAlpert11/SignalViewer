import type { Concluded } from "./model";
/* W0 contract: the study file (.svstudy.json, docs/dev/study.schema.json, svcore/study.py) and the
   /api/sweeps/* response shapes (tests/fixtures/sweeps/*.json). Types only - the panel and
   its calls build on these. Unknown keys of a study are kept: a study is edited as a whole object and
   saved back, so fields this version does not know survive. */

/** mc_seed (MC): the Monte Carlo seed column (svcore/montecarlo.py) */
export type Role = "shared" | "scenario" | "local" | "output" | "ignore" | "mc_seed";
export type Reason = "limits" | "explore" | "refine" | "boundary" | "gap" | "start" | "pool" | "manual" | "external" | "genetic" | "missing" | "samples";
export type RunState = "pending" | "submitted" | "done" | "failed" | "partly done";
import type { OptionNode } from "./options";
import type { StudyObjective } from "./objective";

type Extra = { [k: string]: unknown };
export type Values = Record<string, number | string>;

export interface StudyTable extends Extra {
  id: string; name?: string; paths: string[];
  rename?: Record<string, string>; roles?: Record<string, Role>; drop?: Record<string, (number | string)[]>;
  constraints?: string[]; objective?: StudyObjective; aggregate?: "worst" | "mean" | "median" | "p90" | "best";
  sim_exe?: string; params_template?: string; params_template_file?: string;
  /** TR9: the working assumptions - scenario columns the sets are chosen for that may turn out otherwise (the opened
   *  table's question `assume` follows it; missing: none) */
  assume?: string[];
  /** MS-1: an input added in the middle of the study - the value it had in the runs made before it */
  fill?: Record<string, number | string>;
  /** MS-1: an input no longer varied - of the earlier runs, only those made with this value count */
  only?: Record<string, number | string>;
}
export interface SearchParam extends Extra { min?: number | null; max?: number | null; step?: number | null; values?: number[] | null; integer?: boolean; log?: boolean;
  /** EV0c: the envelope as typed (`1:1:15, 18`); `link`: a group's name - linked parameters move together */
  text?: string; link?: string; /** RES-1: a list of numbers is searched between them too */ between?: boolean; /** RES-1: the words typed, when `text` is what they were read as */ typed?: string }
export interface LauncherBlock extends Extra {
  params_template?: string; params_template_file?: string; params_name?: string;
  submit?: string[]; submit_mode?: "round" | "run"; sim_exe?: string;
  results?: { glob?: string; format?: "csv_row" | "csv_series" | "json" | "loader"; reduce?: Record<string, string>; json_keys?: Record<string, string>; converter?: string[];
    /** EV3: the folder the runs write to and its files (set: replaces glob); emptied before a round; how close a row's inputs must be */
    dir?: string; pattern?: string; clean?: CleanWhen; match_tol?: number;
    /** SM-E9: {{results_dir}} goes to the program relative to the folder it starts in */
    relative?: boolean };
  /** EV2: run_timeout_s - a run stopped after that long (failed, the log says so) */
  status?: { failed_glob?: string; timeout_s?: number | null; run_timeout_s?: number | null };
  local_workers?: number | null;
  /** a run's own windows: hidden (absent), or seen as they open */
  windows?: "hidden" | "shown";
  /** EV2: retry a failed run N times, then go on or stop the round */
  on_fail?: { retries?: number; then?: "continue" | "stop" };
  /** EV2: each run in its own folder (round_k/work/<run_id>), kept or deleted after */
  workdir?: { per_run?: boolean; keep?: boolean; in_program?: boolean; folder?: string };
  /** SM-E8: column -> the file its value is a field of: {{param_pairs}} sends `<file>:<column>` */
  sources?: Record<string, string>;
  /** SM-E11: a run is started as `<program> <flag> <number>`, its command written in this JSON file */
  by_number?: { flag?: string; file?: string; format?: "map" | "rows" };
  /** EV4: who makes the round's table - the app, the wrapper's file, or my program ({{results_dir}} {{out}} {{round_dir}}) */
  merge?: { by?: MergeBy; file?: string; command?: string[] };
  /** the command each way to run had last (this PC, the wrapper, a farm): switching back restores it */
  commands?: Partial<Record<"pc" | "wrapper" | "farm", string[]>>;
  /** "wrapper": the round's command is a sweep wrapper run on this PC in the background (sweep_wrapper.py) */
  run_as?: "" | "program" | "wrapper";
  /** C2: "queued" - the farm's submit only queues the runs (its return ends none); absent: "done" */
  submit_returns?: "done" | "queued";
  /** C4: the queue check (squeue / job view) - a run whose match text (default {{run_id}}) has left its output, with no
   *  result, is missing; every every_s seconds (default 30) */
  poll?: { command?: string[] | string; match?: string; every_s?: number } | string[] | string;
  /** C5: run by Stop now for the runs still waiting (scancel / job cancel) - per run when it names {{run_id}} */
  cancel?: string[] | string;
}
export interface DemoBlock extends Extra { sleep_ms?: number; noise?: number; seed?: number; tolerance_pct?: number; max_rounds?: number; reference?: string; start_grid?: number; scenarios?: Record<string, Record<string, (number | string)[]>> }
export interface StudyProposal extends Extra { run_id: string; table: string; values: Values; reason: Reason; state: RunState }
/** EV1: what a round takes from the envelope (svcore/run_pool.py) */
export interface RoundPick { how: "all" | "first" | "spread" | "where"; n?: number | null; where?: string }
export interface StudyRound extends Extra { round: number; date: string; folder: string; proposals: StudyProposal[]; strategy?: string; typed?: Record<string, string>; pick?: RoundPick;
  /** FIN-1 B2: runs tried before the round, to be counted in it: were they, and what changed since when not */
  trial?: { run: number; counted: boolean; why?: string | string[] }[] }
export interface SetAside { values?: string; file?: string; param?: SearchParam; tolerance?: number; grid?: number; assumed?: number | string; prefer?: number | string; options?: OptionNode }
export interface Study extends Extra {
  version: 1; name?: string;
  tables: StudyTable[];
  shared?: { name: string; tolerance?: number }[];
  /** CO-1: the columns' order as the user set it in Columns (names not in it come after); {{param_pairs}} follows it */
  column_order?: string[];
  /** D5: inputs whose kind (chosen, or must hold in all its values) was not said yet */
  unanswered?: string[];
  /** W5: what a column carries that its kind of now has no place for (setup.ts setPlanRole) - back with the kind that has */
  set_aside?: Record<string, SetAside>;
  /** T3: a working assumption -> the value everything is judged at; an input -> its value preferred for other reasons */
  assumed?: Record<string, number | string>;
  prefer?: Record<string, number | string>;
  /** FIN-1 C6: the user's note of a round, and the runs starred in it, by the round's number */
  round_notes?: Record<string, string>;
  starred?: Record<string, number[]>;
  /** *Why are they different?*: the answers kept (svcore/which_input.py; the server writes them) */
  why_different?: Record<string, unknown>[];
  numbers_used?: number;
  /** K6: what the user wrote under the decision: the page for the boss, the report and study-report have it */
  my_conclusion?: string;
  combine?: { mode: "auto" | "minworst" | "pareto"; weights?: Record<string, number> };
  search?: { params: Record<string, SearchParam>; constraints?: string[] };
  /** SX3: the design choices (svcore/sweep/options.py; missing: none) - every table of the study that has the columns */
  options?: OptionNode;
  next?: { batch?: number; mix?: { refine: number; boundary: number; gap: number }; folder?: string; columns?: string[] | null; format?: "csv" | "xlsx";
    /** EV5: how the next round is chosen, what a pool round takes, my optimizer, when the loop stops */
    strategy?: Strategy; strategy_before?: Strategy; pick?: RoundPick | null; external?: { command?: string[]; snap?: boolean }; stop?: StopRules | null;
    /** EV6: the genetic algorithm (absent: population = batch, mutation 0.3, elite 2, seed 0) */
    genetic?: GeneticSettings;
    /** SWP-1 / SWP-5: what one press of Run makes - one round (absent), `rounds` rounds, `runs` runs in all, or round after
     *  round until a stop condition */
    run?: "round" | "rounds" | "runs" | "converge"; rounds?: number; runs?: number;
    /** SWP-5: `batch` was typed as a number of runs (the field shows runs) */
    batch_in?: "runs";
    /** SX3: the branches of the design choices stopped (by hand, or by the rule - `why`), by label */
    branches?: Record<string, { stopped?: boolean; why?: string }>;
    /** SX3: a branch stopped when its best is worse than the best branch's by more than pct % for `rounds` rounds */
    branch_rule?: { pct?: number; rounds?: number };
    /** SX2: a new envelope by hand, edited in Next runs (a parameter not named: as in the space); pick absent: all of it */
    manual?: { envelope?: Record<string, string>; pick?: RoundPick };
    /** SC: how each proposed set meets the scenarios (absent: every scenario for each set) - svcore/scenarios.py */
    scenarios?: ScenarioSettings;
    /** RN-2: the round about to be sent, changed by hand (svcore/round_edit.py; for this round and proposal only) */
    edited_runs?: EditedRuns;
    /** D1: another way chosen after that round, with these values typed - `strategy` decides the next round, not they */
    not_typed?: { round: number; values: Record<string, string> };
    /** V3: the runs that complete combinations are not wanted in the round after this one */
    complete?: { round: number; on: boolean };
    /** W4, *Look closer around ★*: what the next round goes around (one round's), and the inputs left as they are (with strategy near) */
    around?: { of?: "best" | Values; not?: string[] } };
  launcher?: LauncherBlock; demo?: DemoBlock | null; history?: StudyRound[];
  /** C1: round 1 of a study with no runs yet - values per parameter (one count or per parameter) x each table's scenarios */
  start?: StartBlock | null;
  /** C5: what only the Sweeps area needs (each table as shown, the place last shown); the engine never reads it */
  workspace?: WorkspaceBlock | null;
  /** MC: Monte Carlo - each set judged over random samples (svcore/montecarlo.py; absent: off) */
  monte_carlo?: MonteCarloBlock | null;
  /** the user's choices about rounds (their numbers), beside `history`, which only the engine writes: out of the
   *  calculation, taken by their run numbers, returned rows left out, gone on without the failed runs */
  not_counted?: number[]; by_number?: number[]; left_out?: number[]; gone_on_without?: number[];
  ready_tables?: { id: string; name?: string; path: string; table?: string; as?: "join" | "compare"; rename?: Record<string, string> }[]; tables_not_counted?: string[];
  table_doubles?: { keep?: "both" | string[]; equal_once?: boolean };
  /** keys the user said to keep though they look like a typed mistake (svcore/study_check.py) */
  keys_kept?: string[];
}
/** A file the study names that is not there (svcore/study_move.py). */
export interface MissingFile { table: string; path: string; full: string; name: string }
/** An unknown key close to a known one, found as the file was opened. */
export interface Typo { at: string; key: string; meant: string }
/** MC: the study's `monte_carlo` block as the file holds it (every key optional; svcore/montecarlo.from_block reads it) */
export interface MonteCarloBlock extends Extra {
  enabled?: boolean; count?: number; seeds?: string | number[]; mode?: "per_run" | "inside";
  statistic?: import("./model").McStatistic; chance?: number; column?: string;
  adaptive?: { enabled?: boolean; top?: number; up_to?: number; step?: number } | boolean;
}
export interface StartBlock extends Extra { grid?: number | Record<string, number>; scenarios?: Record<string, Record<string, (number | string)[]>>; pick?: RoundPick;
  /** SC: table -> continuous scenario column (no list of values) -> [lo, hi]; each set runs next.scenarios.draws common draws */
  ranges?: Record<string, Record<string, [number, number]>> }
/** SC: every scenario for each proposed set (all, the default), one per set (sample), or the chosen values (chosen) */
export type ScenarioMode = "all" | "sample" | "chosen";
export interface ScenarioSettings extends Extra { mode?: ScenarioMode; chosen?: Record<string, Record<string, (number | string)[]>>; draws?: number; seed?: number }
/** SC: the study's scenarios as the server sees them (run_pool summary's `scenarios`, svcore/scenarios.describe) */
export interface ScenarioInfo {
  mode: ScenarioMode; draws: number; seed: number; chosen: Record<string, Record<string, (number | string)[]>>;
  tables: { table: string; columns: { name: string; values: (number | string)[] | null; chosen: (number | string)[] | null; continuous: [number, number] | null }[];
    cross: number; chosen: number; local: number; per_point: number; draws: Record<string, number>[] }[];
  has: boolean; continuous: boolean; per_point: number; cross: number; affordable: boolean;
  /** MC: the study's Monte Carlo resolved (svcore/montecarlo.describe; null: off) - `runs_per_combo` is in `per_point` */
  monte_carlo?: { count: number; seeds: number[]; mode: "per_run" | "inside"; statistic: string; chance: number; column: string;
    runs_per_combo: number; adaptive: { top: number; up_to: number; step: number } | null;
    /** what in the block cannot work as meant (svcore/montecarlo.warnings, in English) */
    warnings?: string[] } | null;
}
export interface WorkspaceBlock extends Extra {
  version: 1;
  /** each table of the area as its single-table file holds it (.svsweep's document) */
  sweeps: import("./state").SavedStudy[];
  active?: number;
  place?: { part: "setup" | "table" | "together"; table?: number };
}

/** The request of every /api/sweeps/* POST: a saved study, or the panel's study as it is now. */
export interface StudyReq { study_path?: string; study?: Study; folder?: string; write?: boolean }

/** EV1 /api/sweeps/pool: the envelope as a pool (svcore/run_pool.py) - never listed, counted. `sets` null: a continuous
 *  range (no step) - no count; `estimated`: the conditions checked on a sample only (a pool over 5 M sets). */
export interface PoolSummary {
  sets: number | null; runs: number | null; remaining: number | null; remaining_runs?: number; /** with those only written: chosen already, not run */ not_run_runs?: number | null; estimated: boolean; raw: number | null;
  combos: number; continuous: string[]; taken: number;
  params: { name: string; count: number | null; link: string | null; min?: number; max?: number }[];
  pick?: { sets: number; runs: number; checked: number; capped: boolean; preview: Values[] };
  /** SC: how each set meets the scenarios and what it costs (null: the study's tables could not be read) */
  scenarios?: ScenarioInfo | null;
}

// ------------------------------------------------------------------ W14 /api/sweeps/common
export interface TableResult {
  table: string; status: "pass" | "fail" | "not_run"; score: number | null;
  local: Values | null; worst: Values | null;
  /** MS-1: no_value - the output a run has no value for (goal: the goal's); before - the input added after the run */
  failed: { scenario: Values | null; constraint: string; by: number | null; no_value?: string; goal?: boolean; before?: string } | null;
  runs: number[];                         // row indices in that table (to open the runs)
  /** SC: the scenario combinations it ran of the table's, and the ones it misses (the first 50) */
  covered?: number; combos?: number; missing?: Values[];
}
export interface CommonRow { values: Values; feasible: boolean; rank: number | null; pareto: boolean; score: number | null; tables: TableResult[];
  /** SC: it misses scenarios in a table it ran (its numbers are over what it ran) */
  incomplete?: boolean }
export interface CommonResult {
  study: string; mode: "minworst" | "pareto"; shared: string[];
  tables: { id: string; name: string; files: string[]; rows: number; objective: string; sense: "min" | "max";
    /** SM-E17: several outputs with weights - the goal in words (svcore/objective.label) */
    goal?: string }[];
  mapping: { table: string; column: string; name: string; score: number; confirmed: boolean }[];
  rows: CommonRow[]; counts: { values: number; feasible: number }; seconds: number;
  /** what is not as it should be in what was counted (runs missing: no best yet) */
  warnings?: { code: string; star?: boolean }[];
}

// ------------------------------------------------------------------ W15 /api/sweeps/next-runs
export interface NextRun { run_id: string; table: string; round: number; reason: Reason; values: Values }
export interface NextRunsResult {
  study: string; round: number; written: boolean; folder: string; files: string[];
  candidates: { values: Values; reason: Reason; note: string }[];
  runs: NextRun[];
  counts: { candidates: number; runs: number; refine: number; boundary: number; gap: number };
  pending: number; exhausted: boolean;
}

// ------------------------------------------------------------------ W17 launcher
export interface LauncherSubmitResult {
  study: string; round: number; mode: "round" | "run"; command: string[]; cwd: string; results_dir?: string; params_files: string[];
  submitted: number; log: string; exit_code: number | null; needs_confirm: boolean; emptied?: number;
  /** the command as text, quoted for this OS (an argument with spaces reads as one) */
  command_text?: string;
  /** A4: the pool size the round runs with (null: no pool), and whether it is the default (the study sets none) */
  workers?: number | null; workers_default?: boolean;
  /** a round only written: how many of its runs the user's own program ran - read, never sent again (`submitted`: the others) */
  there?: number;
  /** A1: what the app noticed in the command (a column named like a built-in placeholder) */
  warnings?: string[];
}
/** EV3: when the results folder is emptied before a round (a study without it: never). */
export type CleanWhen = "ask" | "always" | "never";
/** EV5: this round only - chosen another way, or a new envelope by hand */
/** manual: a new envelope by hand ({envelope, pick}), or exactly these sets ({sets}: Next runs' suggestions run as they are) */
export interface LoopMore { strategy?: Strategy;
  /** C2: it begins later - at a time (seconds since 1970), or when a study of the Runs page ends */ begin?: { at: number } | { after: string };
  /** RN-2: the proposal the table showed (another one now is refused, not sent in its place) */
  shown?: string; manual?: { steady: true } | { elsewhere: true } | { envelope: Record<string, string>; pick: RoundPick } | { sets: Record<string, number | string | null>[] }
  /** SC: run the missing scenarios - of every set that misses some (true), or of these sets */
  | { missing: true | Record<string, number | string | null>[] }
  /** *Run them again*: the runs that were sent and gave no result - all of them, or of these sets */
  | { failed: true | { /** each run of these rounds that has no result, once */ rounds: number[] } | Record<string, number | string | null>[] }
  /** V4 *Complete 3 more*: only the runs that complete combinations a scenario value added since was not sent for */
  | { complete: true }
  /** MC: more samples for the leading sets only (svcore/loop.more_samples_round) */
  | { samples: true } }
/** EV5: how the next round is chosen */
export interface GeneticSettings { population?: number; mutation?: number; elite?: number; seed?: number }
export type Strategy = "pool" | "left" | "near" | "genetic" | "external" | "manual";
/** EV5: the loop stops when the first holds */
export interface StopRules { max_rounds?: number; max_runs?: number; converge_rounds?: number; converge_pct?: number; target?: number; hours?: number;
  /** MS-1: the goal `target` was typed for (written by the loop at the next round; dropped when the number changes) */
  target_goal?: string }
export type MergeBy = "app" | "file" | "command";
/** EV4: a run as the live table shows it */
export type LiveState = "pending" | "queued" | "running" | "done" | "failed" | "timed_out" | "missing" | "submitted" | "stopped" | "not_started";
/** EV4: the check of a round (round_<k>/round_report.json) */
/** Start over: where the rounds went, and - when they were elsewhere - the result files */
export interface StartedOver { moved_to: string; moved: number; results?: string[]; files?: number }
export interface RoundReport {
  round: number; sent: number; back: number; missing: number; /** of the missing: Stop ended them, or never let them start */ stopped?: number; running: number; timed_out: number;
  failed: { run_id: string; code: number | null; timed_out: boolean; reason?: string }[];
  unmatched: number; duplicates: number; outputs_missing: string[]; merge: MergeBy; finished: boolean;
  /** C7: the merge program failed - the round ended without its table */
  merge_error?: string;
  /** B1: why the round ended (null while it runs); optional: older servers and reports */
  ended?: { reason: RoundEndReason; at: number } | null;
  /** B2: merged before the round ended (Merge now: a snapshot) */
  partial?: boolean;
  /** B2: the runs without a result (the first ones; no_result_count says how many) */
  no_result?: string[]; no_result_count?: number;
  /** results read before whose files have moved aside since (the folder emptied): they stay; where: the folders they are in */
  kept?: { n: number; where: string };
  /** B4: the empty lines / rows of empty cells the results files had (skipped), by file and line */
  skipped?: SkippedRows;
  /** B3 - B7: the rows against the inputs their runs were sent */
  match?: { state: "ok" | "unmatched" | "by_number"; rows: number; far: number; by_inputs: number; unchecked: number; example: MatchRow | null; returned: (MatchRow & { rows: number }) | null };
}
export interface MatchRow { run: number; run_id: string; column: string; sent: number | string | null; back: number | string | null }
export type RoundEndReason = "runs_ended" | "results_in" | "time_limit" | "queue_gone" | "stopped";
/** B4: what reading a results file skipped */
export interface SkippedRows { rows: number; where: { file: string; lines: number[] }[] }
/** EV3: what emptying the results folder would delete (POST /api/sweeps/launcher/clean-preview). */
export interface CleanPreview {
  round: number; clean: CleanWhen; pattern: string; files: number;
  dirs: { path: string; files: number; allowed: boolean; reason: string }[];
}
export interface LauncherStatusResult {
  study: string; round: number;
  counts: { submitted: number; done: number; failed: number; missing: number };
  runs: { run_id: string; table: string; state: "submitted" | "done" | "failed" | "missing" | "pending"; result: string | null;
    /** EV4: the live table */
    live?: LiveState; code?: number | null; seconds?: number | null; log?: string | null;
    /** RB-1: why a run failed when its exit code does not say (its result file is no result, its time limit) - the server's sentence */
    reason?: string;
    /** C3: the same as a code */
    why?: { code: "exit" | "start_denied" | "start_interpreter" | "start_missing" | "start_other" | "stopped" | "not_started" | "marker" | "no_file" | "not_back" | "far" | "bad_file" | "time_limit" | "unmatched"; limit_s?: number; exit?: number; said?: string; /** a program that never started, and what its first line asks for (or the system's own word) */ program?: string; name?: string; column?: string; sent?: number | string | null; back?: number | string | null } }[];
  duplicates: number; timed_out: boolean; finished: boolean;
  /** EV3: rows in the results folder that match no run (kept in the table, matched = 0) */
  unmatched?: number;
  report?: RoundReport;
}

// ------------------------------------------------------------------ W18 demo
/** The loop of any study (svcore/loop.py progress()): rounds so far, the runs now, the best, every value tried. */
/** U4: how long. null fields: not known (a farm: no time per run) */
export interface Estimate { basis: "test_run" | "rounds" | "this_round"; per_run_s: number | null; at_once: number | null; left_s: number | null; ends_at: number | null }
/** results: a goal of several results - each one's own value for this combination */
export interface BestSoFar { values: Values; score: number; results?: Record<string, number> | null }
export type RoundNow = NonNullable<LoopProgress["now"]>;
/** by: in the limit's own units (+ over, - met; null: not known), far: over its scale (0: met), in: the scenario it is worst in */
/** flag: the limit says only yes or no */
export interface LimitReach { limit: string; table?: string; by: number | null; far: number | null; flag?: boolean; in?: Values }
export interface Reach {
  meets: number; sets: number; unknown: number;
  closest: { values: Values; total: number; round: number; limits: LimitReach[]; /** the limit that keeps it out most */ blocks: number | null } | null;
  rounds: { round: number; sets: number; /** in this round */ here: number; /** up to it */ meets: number; total: number | null; nearer: boolean | null }[];
}
/** SWP-2 (backend svcore/steady.py): a round of small changes around `values`. breaks: the change of one parameter that leaves a limit (limit null: no
 *  result there), the most sensitive first; instead: a combination already run that is expected to bear them */
export interface SteadySaid {
  round: number; values: Values; best: boolean; score: number | null; of: number; sent: number; holds: number; unknown: number; steady: boolean; change: Record<string, number>;
  /** RES-1: what the small changes do to the goal; null: no goal */ goal?: { here: number; worst: number } | null;
  breaks: { column: string; by: number; at: number; limit: string | null }[]; instead?: { values: Values; score: number; chance: number } | null;
}
export interface LoopProgress {
  /** SWP-2: the rounds that looked elsewhere since the best was found, none better */ checked?: { rounds: number[]; sets: number; runs: number } | null;
  steady?: SteadySaid | null;
  /** what can be checked of the best: the runs of each such round (steady 0: they all ran) */
  offer?: { steady: number; change: Record<string, number>; still: string[]; why_not: string | null; elsewhere: number } | null;
  /** Run was pressed and the round is still being made: what is there is the one before it */ starting?: boolean;
  /** FIN-1 C2: it waits to begin - at a time, or when the study `name` ends */ begin?: { at?: number; after?: string; name?: string } | null;
  /** RMT-1: ... on this computer of the list, by SSH */ starting_on?: string | null;
  study: string; round: number; running: boolean; converged: boolean; exhausted: boolean;
  state: "" | "running" | "converged" | "exhausted" | "stopped" | "error" | "no_solution" | "target" | "max_rounds" | "max_runs" | "time"; error: string;
  /** SWP-1: how many combinations meet every limit, how far the nearest is from each (backend svcore/reach.py); null: no limit */ reach?: Reach | null;
  /** U4: the round that runs now - waiting is not running. known false: a farm's or a wrapper's runs, only `running` is told */
  now?: { round: number; sent: number; done: number; failed: number; running: number; waiting: number; known: boolean;
    /** U6: five first failures alike - it waits for *Go on anyway* (loop action go_on) or Stop */
    paused: { why: "same_failure"; runs: number; said: string; exit: number; at: number; /** alike but for the numbers in the message */ differ?: boolean; /** none of them started */ start?: { code: string; program: string; name: string } } | null;
    slow: { run_index: number | null; run_id: string; seconds: number; median_s: number }[]; estimate: Estimate | null } | null;
  /** U5: the best while the round runs - no star */
  so_far?: { round: number; back: number; sent: number; best: BestSoFar | null; held: number; of: number; at: number } | null;
  /** U1: the last round was stopped with runs that never ran - the next press runs exactly those */
  interrupted?: { round: number; sent: number; back: number; failed: number; left: number; why: "closed" | "disk_full" | "stopped" | "not_started"; /** not_started: why it could not be */ said?: string; at: number | null } | null;
  /** what one run takes (left_s 0): the last round's, or the test run's */
  estimate?: Estimate | null;
  /** U3: the PC slept while a round ran here */
  slept?: { from: number; to: number } | null;
  /** E2: another program that runs the study now (null: none) */
  runner?: { by: "app" | "cli"; pid: number; host: string; since: string; round: number | null; file: string } | null;
  /** the last round that was sent, as it is now: what a notice of its end is made of */
  last?: { round: number; sent: number; back: number; stopped: boolean } | null;
  /** it ended, and a run that ended well has no result yet: looked at again for a while */ arriving?: boolean;
  /** the last round, while its results are still looked for: nothing is said to have failed, and it is not offered again */ looking?: { round: number; sent: number; back: number; seconds: number } | null;
  /** the last round brought nothing back: the next press sends it again (optional: older servers) */
  again?: boolean;
  /** a round nobody sent, and how many of its results are there all the same (his own program ran them) */
  written?: { round: number; runs: number; there: number } | null;
  strategy?: Strategy;
  runs: { done: number; running: number; failed: number; waiting?: number };
  /** goal: what the round was judged by (a best under another goal is not compared with it) */
  points: { round: number; runs: number; best: number | null; gap_pct: number | null; goal?: string | null;
    /** MS-1: judged by the goal of now; the first round of another goal than the round before (absent: older servers) */
    current?: boolean; new_goal?: boolean;
    /** the whole front of several goals: how many are on it, the last round that made it grow, what the rounds since added (a part of it) */
    front?: { n: number; grew: number; by: number };
    /** false: the round is not in the calculation */
    counted?: boolean;
    /** MC: a round of more samples for the leaders only; the leaders not told apart yet; the paired verdict */
    samples?: boolean; mc_open?: boolean; mc_verdict?: "better" | "cannot_tell" | "too_few" | null;
    /** RES-1: the best lies outside what is typed now - the best of those inside (null: none meets); results beside each other jump by this part */
    within?: { values: Values | null; best: number | null } | null; jumps?: number }[];
  /** RES-1: what the search's own estimates say (svcore/estimates.py); null: not searched, or too few runs */
  estimates?: { moves: { limit: string; by: { name: string; part: number }[] }[]; foretold: { of: string; share: number }[]; promise: number | null } | null;
  best: BestSoFar | null;
  /** MS-1: the goal changed since the last round (its best is another goal's number); the round after which it last
   *  changed and that goal in words; a target typed for another goal; what changed in the columns (loop.changes) */
  /** the last round gave nothing and its columns are not the study's any more: the next press makes it anew */
  outdated?: boolean;
  goal_changed?: boolean; goal_since?: number | null; goal_was?: string | null;
  target_ignored?: { target: number; goal: string } | null;
  changes?: MidStudy | null;
  /** K4: what the columns changed since the last round do to the final table (loop.table_changes) */
  table_changes?: { code: string; args: { rounds?: number[] } & Record<string, unknown>; text: string }[];
  /** C1: what the best was computed on (svcore/counted.computed_on), and what is not as it should be */
  computed_on?: { rounds: number[]; sent: number; back: number; failed: number; not_run: number; per_round?: import("./stripApi").ComputedOn["per_round"] } | null;
  warnings?: ({ code: string; rounds?: number[]; round?: number; sent?: number; back?: number; failed?: number; not_run?: number } & Partial<Omit<NeverSent, "code">>)[];
  /** V2, V5: the last round's failed runs, for its one line (svcore/whole.failures); null: none */
  failed_round?: FailedRound | null;
  tried: { values: Values; round: number; feasible: boolean; state?: RunState }[];
  axes: string[];
  /** default_workers (A4): the pool size used when the study sets no local_workers - null when no default applies */
  launcher: { command: string[]; mode: "run" | "round"; local_workers: number | null; run_as?: string | null; results: string; default_workers?: number | null };
}
/** V4: combinations that miss a scenario value added since (svcore/whole.never_sent) - ahead: how many of them may still be better;
 *  next: how many the next press completes; star: the best may be called the best all the same */
export interface NeverSent { code: "never_sent"; values: Record<string, (number | string)[]>; combinations: number; completed: number; of: number; ahead: number; next: number; proves: boolean; star: boolean }
/** V3: the line above the table of the next round: n combinations, their runs, and which runs of the shown round they are */
export interface Completing { kind: "never_sent"; n: number; runs: number; ticked: boolean; round: number; values: Record<string, (number | string)[]>; left: number; numbers: number[] }
/** V2, V5: at - every run at one value failed and no other did; outside - one reason on different values; twice - failed for the
 *  same reason again; offer - how many *Run them again* sends */
/** A run with no result, by its newest send (svcore/whole.no_result). */
export type NoResult = Pick<RoundRun, "why" | "reason"> & { round: number; run_index: number; table: string; values: Record<string, unknown> };
export interface FailedRound { round: number; n: number; sent: number; reason: string; reasons: { reason: string; n: number }[];
  /** each reason with how many it is true of; one: they all said the same, word for word */ said?: Concluded[]; one?: boolean;
  at: { column: string; value: number | string; n: number; reason: string;
    fix: { code: "leave_out"; args: { column: string; value: number | string }; edits: Record<string, unknown>[]; gone_on_without: number } | null } | null;
  /** every run at these values failed, and none elsewhere; again: they would fail again the same way */
  at_values?: { column: string; values: (number | string)[]; n: number } | null; again?: Concluded | null;
  outside: boolean; twice: { n: number; reason: string; /** all of them the same words */ one?: boolean; combinations: Values[] } | null; offer: number;
  /** no result file was found: where it was looked for, and where the program wrote files all the same (launcher.written_elsewhere) */
  looked?: string | null; elsewhere?: Elsewhere | null;
  /** the one file every run wrote over (launcher.one_file_for_all); fix: the command with a folder of its own for each run; own_folder: it has one by now */
  one_file?: { file: string; own_folder: boolean; fix: { at: number; arg: string }[] | null } | null }
export interface Elsewhere { folder: string; /** as the study says a folder */ dir: string; n: number; file: string }
/** MS-1: what changed in the columns since the earlier rounds (svcore/loop.py changes()). */
export interface MidStudy {
  added: { column: string; rounds: number[]; fill: number | string | null }[];
  removed: { column: string; rounds: number[]; values: (number | string)[]; only: number | string | null }[];
  empty: { column: string; rounds: number[]; runs: number }[];
  unsent: string[];
}
/** The demo: the loop's progress plus the full grid's reference. */
export interface DemoProgress extends LoopProgress {
  optimum: { values: Values; score: number };
  full_grid: { values: number; runs: number };
  saving: number | null; tolerance_pct: number; seconds: number;
}

/** SM-E3: the whole command of a few real runs (launcher.commands_of) */
/** SM-E19: the folders of a round as the server resolves them. results_arg: the results folder as the command gets it
 *  (relative, when the study says so); clean: what *Empty before a round* would delete there (null: no results folder);
 *  error: why a folder could not be resolved (no program folder, another drive); saved false: the study has no file
 *  yet, so the full paths are not known. */
export interface RunFolders {
  round: number; saved: boolean; study_dir: string; program_dir: string; start: string; results_dir: string; results_arg: string; pattern: string; error: string;
  clean: { files: number; allowed: boolean; reason: string } | null;
  /** rule R: `results_dir` is where the results are really read; added: the command's word that adds to {{results_dir}};
   *  run_folder: the folder of each run inside it (`run_{{run_index}}`) */
  added?: string; run_folder?: string;
  /** E1: a folder that is another study's (by: its name) or holds files nobody marked - this study takes `to` instead */
  moved?: { code: "folder_taken"; what: "rounds" | "results"; path: string; by: string; to: string }[];
}
/** D4: every run (or every round) would write to one place - the round is refused; fixes: what to write where */
export interface OnePlace { code: "one_file" | "fixed_folder" | "same_command"; words: string; put: string; message: string;
  fixes: { code: OnePlace["code"]; at: number; arg: string; words: string; put: string }[] }
export interface CommandPreview {
  one_place?: OnePlace | null;
  folders?: RunFolders;
  /** SWP-4 (asked with `fill`): the columns that had no value and the one shown for each; no_columns: the sample's own */
  sampled?: { name: string; value: string }[]; no_columns?: boolean;
  round: number; per_run: boolean; problems: string[]; unsent: string[]; warnings: string[];
  /** SM-E8: each file of launcher.sources as the program finds it; count: how many such fields an XML has (null: not looked) */
  sources: { name: string; file: string; path: string; exists: boolean; count: number | null; value: string | null }[];
  /** RN-2: what a run starts, as a full path, and whether it is there (null: it cannot be told) */
  program?: { path: string; found: boolean | null } | null;
  runs: { run_id: string; run_index: number | null; command: string[]; command_text: string; values: Record<string, number | string | boolean | null>; cwd: string; results_dir: string;
    /** what each {{...}} is in this run: used in the command, or offered; column: an input column of the study */
    parts: { name: string; value: string; used: boolean; column: boolean }[];
    /** SM-E11: a run started by its number - the JSON file, its key and the arguments under it */
    numbers?: { file: string; key: string; value: string } | null }[];
}
/** RN-2: the user's changes to one round (`next.edited_runs`), by the runs' numbers */
export interface EditedRuns { round: number; proposal: string; set?: Record<string, Record<string, number | string | null>>; off?: number[];
  /** K7: runs a round not counted ran already, ticked to run again */
  on?: number[];
  add?: { table?: string; values: Record<string, number | string | null> }[] }
/** why a run cannot be sent as it is */
export interface RowProblem { code: "empty" | "number" | "whole" | "same"; column?: string; value?: string; other?: number }
export type RoundRun = LauncherStatusResult["runs"][number];
/** SWP-1: why a combination was chosen (svcore/next_sets.py `_said`; near the best and genetic only). limit: the one it is about;
 *  now / expected: that limit's distance (its own units, + broken) of the combination it started from, and what is expected here */
export interface RowWhy { kind: "limits" | "best" | "edge" | "explore"; limit?: string; table?: string; now?: number; expected?: number; chance?: number; goal?: number; moves?: string[]; from?: Values }
/** a run of the round: its values by the inputs' common names; was: the changed ones as proposed; run (sent): its state */
export interface RoundRow { n: number; table: string; values: Record<string, number | string | null>; changed?: string[]; was?: Record<string, number | string | null>;
  added?: boolean; off?: boolean; why?: RowWhy;
  /** K7: it came back in this round, which is not counted: off until ticked */
  ran?: number; problem?: RowProblem; run?: RoundRun;
  /** its values no earlier round ran, and where they lie among those that ran ({}: only together are they new) */
  fresh?: Record<string, "between" | "below" | "above" | "new"> }
/** W4: which combination(s) the round goes around (svcore/around.py). one: exactly this one, input by input - best: it is ★; new: values
 *  not among the typed ones; on: not unticked; why: a code where there is no value; beyond: past the end of what was run; failed: neighbours that failed; error: nothing would be sent.
 *  several: near the best few */
export type Around = { mode: "one"; values: Values | null; best: boolean; sets?: number; runs?: number;
  inputs?: { column: string; at: number | string | null; values: (number | string)[]; new: (number | string)[]; typed: boolean; on: boolean;
    beyond: (number | string)[]; failed: (number | string)[]; why: string | null }[];
  error?: { code: "no_best" | "bad_set" | "nothing" | "all_unticked"; text: string } | null }
  | { mode: "several"; of: { values: Values; rank: number | null }[]; more: number };
/** RN-2 POST /api/sweeps/round: a page of the round about to be sent (next) or of the last one (sent) */
export interface RoundTable {
  /** U4: how long the round would take, before the press */
  estimate?: Estimate | null;
  view: "next" | "sent"; round: number;
  /** new: proposed now; again: the last one, nothing of it came back; resend: what Stop now left of it; ask: my optimizer
   *  was not asked yet; none: there is no round to show (`error` says why) */
  kind: "new" | "again" | "resend" | "exhausted" | "ask" | "none" | "running" | "sent";
  /** total: the round's runs (unticked ones too); shown: how many of them can be paged; last: the last proposed run's number (the added ones follow) */
  total: number; shown: number; offset: number; last: number;
  rows: RoundRow[]; columns: { name: string; numeric: boolean; blank: boolean; seed: boolean; tables: string[] }[]; tables: string[];
  error: string; proposal: string; editable: boolean; cap: number;
  /** changes in the file that were made on another proposal: not used */
  stale: number; problems: (RowProblem & { n: number; at: number })[]; problem_count: number;
  counts: { runs: number; sets: number; changed: number; added: number; off: number };
  /** V3: the runs that complete combinations; null: nothing to complete */
  complete?: Completing | null;
  /** D1: values typed since the last round - on: the round runs them */
  typed?: { on: boolean; changed: { column: string; was: string; now: string }[] } | null;
  /** D2: the values of the round no round sent yet: the first ones, and how many */
  new_values?: Record<string, { values: (number | string)[]; count: number }>;
  /** D3: the runs of each set that has a row on the page */
  set_runs?: number[][];
  /** the round is (again) the first one: no round before it counts; way: how it is chosen (a strategy, typed, start) */
  start?: boolean; way?: string;
  /** W4: the round is around ★ */
  /** exhausted, and of the values typed n never ran: typed - the next of them; missing - sent, and cut off */ rest?: { n: number; how: "typed" | "missing" | null; rounds?: number[]; runs?: number } | null;
  around?: Around | null; /** exhausted, but some did not run in every scenario */ short?: Concluded | null; /** exhausted, and its last round was only written */ unsent?: { round: number; runs: number } | null;
  /** FIN-1 B2: the tried runs that count in a round not sent yet; stayed: its result is with the study this one was saved from, so it is run */
  tried?: { id: string; run: number; round: number; stayed: boolean }[];
  /** K7: the runs of it that came back in rounds not counted and are not ticked; sets: combinations of which nothing is sent */
  held?: { runs: number; sets: number; rounds: number[] } | null;
  /** T3: *All that are left* (svcore/typed_left.py) - what it sends now, all: that is all of them, else the next spread of `rest`;
   *  seconds null: no time is known. null: there is no count */
  left?: { sets: number; runs: number; seconds: number | null; all: boolean; rest: { sets: number; runs: number; seconds: number | null } } | null;
  /** kind none: why, in a word the page has its own text for */
  code?: "none_counted";
}
export interface SentTable extends Pick<RoundTable, "round" | "total" | "shown" | "offset" | "rows" | "columns" | "tables"> { /** its files are there, nobody sent it */ written?: boolean;
  view: "sent"; kind: "sent"; all: number; live: boolean; again: number; status: Omit<LauncherStatusResult, "runs">;
  edited?: { changed: number; added: number; off: number } | null }

/** SM-E4: what one tried run did (launcher.try_run) */
export interface TryRun {
  command_text: string; cwd: string; folder: string; results_dir: string; pattern: string; exit_code: number; timed_out: boolean; limit_s: number;
  seconds: number; output: string; files: string[]; matched: number; rows: number; columns: string[]; sample: (string | null)[][]; missing_outputs: string[];
  /** program_changed with no round of its own: another build than the last round's */
  warnings?: { code: string; was_round?: number }[];
  elsewhere?: Elsewhere | null;
  /** its file's name says nothing of the run: several runs would write over each other; fix: the command with a folder for each */
  one_name?: { file: string; fix: { at: number; arg: string }[] } | null;
  /** FIN-1 B2: its run can be counted in the round about to be sent; null: it cannot (launch/trial.py keep) */
  count?: { id: string; round: number } | null;
}

/** FIN-1 C5, B5, B3, B6 (svcore/what_matters.py): numbers only - the words are sweeps/knows.ts */
export interface Knows {
  /** which parameter moves the goal ("#goal"; several weighed into one: "#score"; a whole front: each by its name, `goal`) and each limit,
   *  the largest first; none: why */
  matters: { of: string; goal?: boolean; table?: string; by: { name: string; part: number }[]; why: "few" | "weak" | "same" | null }[];
  /** the combinations that cannot be told from the best, by the estimate's own error; null: the results do not jump */
  alike: { values: Values; goal: number; error: number; of: number; count: number; others: { values: Values; goal: number }[] } | null;
  /** the limit that holds the best back most, one round step looser; measured: runs that are there already say so */
  costs: { of: string; table?: string; column: string; from: number; to: number; now: number; then: number; gain: number; measured: boolean; sets: Record<string, string | number>[] } | null;
  together: { a: string; b: string; part: number; only: boolean } | null;
}
