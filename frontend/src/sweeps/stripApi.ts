/* Rules L, M, N, O and H6: what the strip on top of Data and Results asks the server (backend app/routes/sweep_strip.py,
   sweeps_help.py), and its shapes. Everything said comes as a code and its arguments; the page words it (stripText.ts). */
import { call } from "./stillOpen";
import type { Said } from "./helpApi";
import type { WireCol } from "./decode";
import type { WireQuestion } from "./api";
import type { Concluded, Density } from "./model";
import type { Study } from "./studyTypes";

type Values = Record<string, string | number | null>;
/** the best of one chip by itself, by what is asked now */
/** A round's goal as it was recorded (svcore/loop.goal_parts); over: how a combination is judged (null: not recorded) */
export interface GoalParts { sense: string; expr: string; limits: string[]; over: string | null }
export interface ChipBest { values: Values; goal: number | null; score?: number | null; /** several goals: each one's number */ goals?: { column: string; value: number | null }[] }
export interface Chip {
  /** a joined table: what is not certain about it, for as long as it is in the study */
  reservations?: Concluded[];
  round?: number; table?: string; name?: string; as?: "join" | "compare";
  runs: number; /** of a round nobody sent: its files wait */ written?: number; sets: number; holding: number; best: ChipBest | null; star: boolean; counted: boolean; can_count: boolean;
  /** its best by itself, when another round's newer result of the same combination counts instead */
  own_best?: ChipBest | null; why_not?: { code: string; args: { round: number; goal: number | null; own: number | null }; said?: Concluded | null } | null;
  /** why it is not counted (a table), left_out (a round), or where: *Keep runs where* leaves none of it */
  why?: "unticked" | "match_columns" | "file_changed" | "file_gone" | "file" | "compare" | "not_read" | "left_out" | "where";
  /** a joined table: how many of its rows count (the rounds ran the others again) */
  new?: number;
  /** ... none of them: whether the rounds ran them all (else a filter or a double took some out) */
  all_ran?: boolean;
  missing?: string[]; only?: string[]; part?: boolean; no_result?: number;
  back?: number; failed?: number; not_run?: number; unmatched?: number; waiting?: number;
  when?: string; how?: string; changed?: { added?: string[]; removed?: string[]; goal?: { was: GoalParts; now: GoalParts } } | null;
  /** a table only compared: its best and the study's over the scenarios both have; a row per scenario when they differ */
  not_checked?: string[];
  beside?: { scenarios: number; of: number; best: ChipBest | null; each?: { at: Values; best: ChipBest | null; study: ChipBest | null }[] } | null;
}
export interface Cut { code: "older" | "double" | "again" | "excluded" | "where" | "values" | "before" | "only" | "other"; n: number; expr?: string; columns?: Record<string, unknown>; left?: Record<string, unknown> }
export interface SaidTable { id: string; name: string; rows: number; no_result?: number; why?: string; missing?: string[] }
export interface Doubles { both: number; same: number; other: number; repeats: number; inside?: { name: string; rows: number }[]; keep: string | string[]; choices: string[]; said: Said[] }
export interface ComputedOn {
  /** one table of a study of several: every count is of it alone */ table?: string;
  rounds: number[]; not_counted: number[]; cut: Cut[]; runs: number; fixed?: number;
  sent?: number; /** of all that were sent: their result is there (also from another round), gone on without the others or not */ have?: number; back?: number; failed?: number; not_run?: number; unmatched?: number; waiting?: number; /** its files are there, nobody sent it */ written?: { rounds: number[]; runs: number };
  per_round?: { round: number; sent: number; back: number; failed: number; not_run: number; unmatched: number; waiting: number; /** its files are there, nobody sent it */ written?: number; counted: boolean }[];
  tables?: SaidTable[]; tables_not_counted?: SaidTable[]; tables_compared?: SaidTable[]; doubles?: Doubles;
  rows?: number; no_result?: number;
}
export interface StripWarning { code: string; round?: number | null; was_round?: number; /** runs_missing: every run sent, of any counted round */ of?: number; /** ... and how many *Run the N that are missing* sends */ again?: number; fix?: { code: string; args: { rounds: number[] } }; rounds?: number[]; used?: number | null; state?: string; runs?: number; sent?: number; back?: number; failed?: number; not_run?: number;
  table?: string; name?: string; path?: string; values?: Values; score?: number; goals?: ChipBest["goals"]; best?: number | null; text?: string }
export interface StripAnswer { kind: "study" | "tables"; many: boolean; /** *Keep runs where* reads nothing but `round`: a tick changes it */ round_filter?: boolean; all_counted: boolean; one: Chip | null; chips: Chip[]; computed_on: ComputedOn; warnings: StripWarning[]; said: string[]; /** ready tables: what was looked for in their rows (R10) */ checked?: { double: number; empty: number; shared: number; said: Concluded[] } | null }

export interface ReadRounds { typed: string; rounds: number[] | null; text: string | null; count: number | null; runs: number | null; of: number;
  ask: (Said & { choices: { code: "all_but" | "last"; text: string; count: number; runs: number | null }[] }) | null; error: (Said & { fix?: string | null }) | null }

/** what the plot shows (L4): what is counted, everything, one round or one table */
export type Show = "all" | { round: number } | { table: string };
export interface ShownRuns { columns: WireCol[]; sampled: boolean; total: number; n: number; cap?: number; kept?: number; density?: Density }


export type Which = "best" | "top" | "holding";
export interface BestTable { columns: { name: string; group: string }[]; rows: (string | number | null)[][]; sets: number; runs: number; commands: "written" | "none" | "capped"; problem: string }
interface BestAsk { id: string; question: WireQuestion; which: Which; n?: number; per_run?: boolean; /** with "top": the best n of each scenario */ each?: boolean; /** this combination, not the best (the chosen one's command) */ set?: Record<string, unknown>; study?: Study; study_path?: string }

/** a table from outside, checked against the study (backend svcore/table_match.py) */
export interface Answers { match?: Record<string, string>; unit?: Record<string, "same" | "convert" | "other" | number>; values?: Record<string, string | number | null> }
export interface TableQuestion extends Said { /** the answer it has (TableCheck.answered) */ given?: Answers; choices: { code: "convert" | "same" | "other" | "match" | "value" | "not_known"; args?: Record<string, unknown>; answer: Answers }[] }
export interface TableCheck {
  file: string; name: string; rows: number; ask: boolean; id?: string;
  columns: { name: string; kind: "input" | "scenario" | "output"; read_by: ("goal" | "limit")[]; file_column: string | null; how: string; convert?: { scale: number; offset: number }; value?: unknown; suggested?: string | null }[];
  only_in_file: string[]; questions: TableQuestion[];
  /** the questions that were answered, each with its answer: *Change* shows them */
  answered?: TableQuestion[]; join: { allowed: boolean; why: Said[] };
  compare: { new: number; common: number; said: Said } | null; notes: Said[]; line: Said | null; marked: "compare" | null; doubles: Doubles | null;
}
/** A question answered (again): only its column's answer is another, the rest stay (people test O3). */
export function answeredWith(now: Answers, q: TableQuestion, a: Answers): Answers {
  const c = String(q.args?.column ?? "");
  const but = <T,>(x: Record<string, T> | undefined, drop: (k: string, v: T) => boolean) => Object.fromEntries(Object.entries(x ?? {}).filter(([k, v]) => !drop(k, v)));
  const missing = q.code === "missing_input";
  return { match: { ...but(now.match, (_, v) => missing && v === c), ...a.match },
    // a column of the file named for it now: "not the same column", said of another one, is over
    unit: { ...but(now.unit, (k) => k === c && (!missing || !!a.match)), ...a.unit },
    values: { ...but(now.values, (k) => k === c), ...a.values } };
}
interface Refused { refused?: Said }
interface TableAsk { study: Study; study_path: string; table?: string }

export const stripApi = {
  strip: (id: string, question: WireQuestion, name = "") => call<StripAnswer>("/api/sweep/strip", { id, question, name }),
  /** what a tick, *Only this* or *Count all* makes of the study's choices, whole - one Undo step of the page */
  count: (study: Study, what: { do: "only" | "all" | "on" | "off"; round?: number; table?: string }) =>
    call<{ not_counted: number[]; tables_not_counted: string[] }>("/api/sweeps/study/count", { study, ...what }),
  readRounds: (text: string, rounds: { round: number; runs: number }[]) => call<ReadRounds>("/api/sweeps/read-rounds", { text, rounds }),
  /** the plot's *Show*: evaluate's drawing of what is not counted too; `#counted` per run, `#set` -1: not in the answer */
  shown: (id: string, question: WireQuestion, show: Show | "counted", draw: Record<string, unknown>) =>
    call<{ runs: ShownRuns; rows: number; counted: number }>("/api/sweep/shown", { id, question, show, ...draw }),
  best: (ask: BestAsk) => call<BestTable>("/api/sweep/best", ask),
  bestExport: (ask: BestAsk, path: string) => call<{ path: string; rows: number; problem: string }>("/api/sweep/best/export", { ...ask, path }),
  tableCheck: (ask: TableAsk, file: string, answers?: Answers) => call<TableCheck & Refused>("/api/sweeps/table/check", { ...ask, file, answers }),
  tableApply: (ask: TableAsk, what: { file?: string; answers?: Answers; as_?: "join" | "compare"; id?: string; remove?: boolean }) =>
    call<{ study?: Study; id?: string; check?: TableCheck } & Refused>("/api/sweeps/table/apply", { ...ask, ...what }),
  tableDoubles: (ask: TableAsk, what: { without?: string[]; keep?: "both" | string[]; equal_once?: boolean }) =>
    call<{ study?: Study; doubles?: Doubles | null } & Refused>("/api/sweeps/table/doubles", { ...ask, ...what }),
};
