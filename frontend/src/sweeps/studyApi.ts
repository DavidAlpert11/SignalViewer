/* W14 / W15 / W17 / W18: the calls of the Common parameters panel (backend app/routes/sweeps_common.py,
   sweeps_farm.py). Types: studyTypes.ts (the W0 contract). */
import { call } from "../api";
import type { FromTable } from "./setup";
import type { ConclusionHead } from "./model";
import type { Knows, NoResult, CleanPreview, CommandPreview, EditedRuns, RoundTable, SentTable, TryRun, LoopMore, RoundReport, CommonResult, DemoProgress, StartedOver, LoopProgress, LauncherStatusResult, LauncherSubmitResult, NextRunsResult, RoundPick, PoolSummary, Study, StudyReq, MissingFile, Typo } from "./studyTypes";

/** C2: each table's files by round, and the history's rounds (the navigator's Tables). */
export interface StudyTables {
  study: string; folder: string; demo_work: string | null;
  /** `whole`: EV0f - the system's one table (every round, a `round` column), written on asking (`wholeTable`) */
  tables: { id: string; name: string; paths: string[]; rows: number; whole?: string;
    rounds: { round: number | null; rows: number; new: boolean; files: { path: string; rows: number | null; mtime: number | null; new: boolean; error?: string }[] }[] }[];
  history: { round: number; date: string; folder: string; runs: number; done: number; failed: number; pending: number }[];
}

/** B3: what a packed study holds, and what could not go in */
export interface PackSaid { files: number; bytes: number; not_in: { code: string; path?: string; round?: number }[]; only_here: string[] }

/** what of a study's rounds *Save as* takes to another folder */
export type Rounds = "take" | "leave" | "none";

/** EV7: a study template (not a table template: the setup of a study run from the app, and the scripts it runs) */
interface StudyTemplate { name: string; kind: "example" | "lab" | "mine"; path: string; saved: string }

interface ColumnTemplates { folder: string; templates: { name: string; path: string }[] }

export const studyApi = {
  fromTable: (id: string, roles: Record<string, string>) => call<FromTable>("/api/sweeps/setup/from-table", { id, roles }),
  /** EV0c: Columns' *Paste a header line* - each name's role guessed from the name (param / hold / output / ignore) */
  fromHeader: (names: string[]) => call<{ roles: Record<string, string> }>("/api/sweeps/setup/from-header", { names }),
  fileHeader: (path: string) => call<{ names: string[] }>("/api/sweeps/setup/file-header", { path }),
  tables: (study_path: string, since?: number | null) =>
    call<StudyTables>(`/api/sweeps/study/tables?study_path=${encodeURIComponent(study_path)}${since ? `&since=${since}` : ""}`),
  /** study: the one in hand, when it is not saved as it is (its names are the table's) */
  wholeTable: (study_path: string, table: string, study?: Study) => call<{ path: string }>("/api/sweeps/whole-table", { study_path, table, ...(study ? { study } : {}) }),
  open: (study_path: string) => call<{ path: string; study: Study; stamp?: string; typos?: Typo[] }>("/api/sweeps/study/open", { study_path }),
  /** E2: `base` - the study as this page read it: what another program wrote since is kept. A setting changed on both
   *  sides: nothing is written and `conflicts` names it, until `prefer` says whose */
  save: (path: string, study: Study, more: { template?: string; base?: Study; prefer?: "mine" | "theirs"; was?: string; rounds?: Rounds } = {}) =>
    call<{ path: string; saved?: boolean; conflicts?: string[]; study?: Study; written: string[]; stamp?: string; /** the study with rounds that was there: kept as this file */ kept?: string }>("/api/sweeps/study/save", { path, study,
      ...(more.template ? { template: more.template } : {}), ...(more.base ? { base: more.base } : {}), ...(more.prefer ? { prefer: more.prefer } : {}),
      ...(more.was ? { was: more.was } : {}), ...(more.rounds ? { rounds: more.rounds } : {}) }),
  /** *Save as* into another folder: the rounds there are and what taking them along would copy */
  saveAsPreview: (was: string, path: string, study: Study) =>
    call<{ rounds: number; done: number; files: number; bytes: number; other_folder: boolean }>("/api/sweeps/study/save-as/preview", { was, path, study }),
  packPreview: (study_path: string, study: Study) => call<{ with: PackSaid; without: PackSaid }>("/api/sweeps/study/pack", { study_path, study }),
  pack: (study_path: string, study: Study, target: string, results: boolean) => call<PackSaid & { path: string }>("/api/sweeps/study/pack", { study_path, study, target, results }),
  missing: (study_path: string, study: Study) => call<{ missing: MissingFile[] }>("/api/sweeps/study/missing", { study_path: study_path || undefined, study }),
  /** *Locate…*: the missing files that are in the folder chosen are named from there (nothing saved) */
  locate: (study_path: string, study: Study, folder: string) => call<{ study: Study; found: number; missing: MissingFile[] }>("/api/sweeps/study/locate", { study_path, study, folder }),
  /** E2: was the file written since `stamp` (of open / save) */
  changed: (study_path: string, stamp: string) =>
    call<{ stamp: string; changed: boolean; missing: boolean }>(`/api/sweeps/study/changed?study_path=${encodeURIComponent(study_path)}&stamp=${encodeURIComponent(stamp)}`),
  /** EV7: study templates - the examples' studies that run from the app, then the user's (~/.signalviewer/study_templates) */
  templates: () => call<{ templates: StudyTemplate[]; folder: string }>("/api/sweeps/study/templates"),
  saveTemplate: (name: string, study: Study, study_path?: string) =>
    call<{ path: string; templates: StudyTemplate[] }>("/api/sweeps/study/templates/save", { name, study, ...(study_path ? { study_path } : {}) }),
  startTemplate: (path: string) => call<{ study: Study; files: string[] }>("/api/sweeps/study/templates/start", { path }),
  deleteTemplate: (path: string) => call<{ templates: StudyTemplate[] }>("/api/sweeps/study/templates/delete", { path }),
  /** SM-E15: the Columns step's definition - a CSV file the user chose (path), or a template by name (columnsFile.ts) */
  columnTemplates: () => call<ColumnTemplates>("/api/sweeps/columns/templates"),
  columnsSave: (at: { path: string } | { name: string }, text: string) => call<ColumnTemplates & { path: string }>("/api/sweeps/columns/save", { ...at, text }),
  columnsLoad: (at: { path: string } | { name: string }) => call<{ path: string; text: string | null; study: Study | null }>("/api/sweeps/columns/load", at),
  columnsDelete: (name: string) => call<ColumnTemplates>("/api/sweeps/columns/delete", { name }),
  /** a command saved by name before there was one set-up (sweeps/setups.ts deletes it) */
  commandDelete: (name: string) => call<unknown>("/api/sweeps/commands/delete", { name }),
  /** the example sweep wrapper beside the study (kept when one is there) */
  copyWrapper: (study_path: string) => call<{ path: string; existed: boolean }>("/api/sweeps/study/wrapper", { study_path }),
  mapping: (paths: Record<string, string[]>) =>
    call<{ columns: Record<string, string[]>; roles: Record<string, Record<string, string>>; mapping: { table: string; column: string; name: string; score: number }[] }>("/api/sweeps/mapping", { paths }),
  /** FIN-1: what the search's estimates know of the runs (svcore/what_matters.py); null: the app does not search this study */
  knows: (req: StudyReq) => call<Knows | null>("/api/sweeps/study/knows", req),
  head: (req: StudyReq) => call<{ head: ConclusionHead | null; best?: Record<string, number | string> | null }>("/api/sweeps/study/head", req),
  common: (req: StudyReq) => call<CommonResult>("/api/sweeps/common", req),
  runs: (req: StudyReq, table: string, rows: number[]) =>
    call<{ table: string; columns: string[]; rows: (number | string | null)[][] }>("/api/sweeps/common/runs", { ...req, table, rows }),
  exportCsv: (req: StudyReq, path: string) => call<{ path: string; rows: number }>("/api/sweeps/common/export", { ...req, path }),
  /** C10: one report of the study (HTML) - its words sent in the user's language */
  report: (req: StudyReq, path: string, labels: Record<string, string>, lang: string) =>
    call<{ path: string; values: number }>("/api/sweeps/study/report", { ...req, path, labels, lang }),
  nextRuns: (req: StudyReq & { as_shown?: boolean; shown?: string }) => call<NextRunsResult>("/api/sweeps/next-runs", req),
  /** RN-2: a page of the round about to be sent (the study as it is now, with the user's changes); ask: my optimizer is
   *  run for it - else nothing is written or started */
  round: (req: StudyReq, page: { offset: number; limit: number }, ask = false) => call<RoundTable>("/api/sweeps/round", { ...req, ...page, ...(ask ? { ask } : {}) }),
  /** the last round sent: a page of its runs with their states (failed: only those that failed or gave nothing) */
  roundSent: (study_path: string, page: { offset: number; limit: number }, only: "" | "failed", runs?: number[]) => call<SentTable>("/api/sweeps/round", { study_path, view: "sent", ...page, only, ...(runs ? { runs } : {}) }),
  roundExport: (req: StudyReq, path: string) => call<{ path: string; rows: number }>("/api/sweeps/round/export", { ...req, path }),
  roundImport: (req: StudyReq, path: string) => call<{ edits: EditedRuns }>("/api/sweeps/round/import", { ...req, path }),
  /** EV1: the envelope's counts, and what a round would take from it */
  pool: (req: StudyReq, pick?: RoundPick | null, preview = 0) => call<PoolSummary>("/api/sweeps/pool", { ...req, pick: pick ?? null, preview }),
  submit: (study_path: string, confirmed: boolean, clean?: boolean, round?: number) =>
    call<LauncherSubmitResult>("/api/sweeps/launcher/submit", { study_path, confirmed, ...(round !== undefined ? { round } : {}), ...(clean !== undefined ? { clean } : {}) }),
  /** SM-E3: the whole command of a few real runs (the study as it is now; nothing written or started) */
  commands: (req: StudyReq & { round?: number; view?: "next" | "sent"; run?: number; place?: string; fill?: boolean }) => call<CommandPreview>("/api/sweeps/launcher/commands", req),
  /** SM-E4: one run started now, apart from every round (the saved study) */
  /** FIN-1 B2: the tried run is not run again when its round is sent (on), or is as any other */
  countTried: (study_path: string, id: string, on: boolean) => call<{ id: string; round: number; count: boolean }>("/api/sweeps/launcher/try/count", { study_path, id, on }),
  tryRun: (study_path: string, view: "next" | "sent", run?: number) => call<TryRun>("/api/sweeps/launcher/try", { study_path, view, ...(run ? { run } : {}) }),
  /** collect false (EV4's live table): read only - nothing written */
  /** B7: a round whose rows came back with other inputs - counted by the runs' numbers, left out, or neither (saved in the study) */
  unmatched: (study_path: string, round: number, choice: "by_number" | "left_out" | null) => call<LauncherStatusResult>("/api/sweeps/launcher/unmatched", { study_path, round, choice }),
  status: (study_path: string, collect = true, round?: number) =>
    call<LauncherStatusResult>(`/api/sweeps/launcher/status?study_path=${encodeURIComponent(study_path)}${collect ? "" : "&collect=false"}${round ? `&round=${round}` : ""}`),
  demoStep: (study_path: string, action: "next" | "run" | "reset" | "stop") => call<DemoProgress & { started_over?: { moved_to: string } }>("/api/sweeps/demo/step", { study_path, action }),
  /** EV3 clean: empty the results folder before each round (undefined: as the study says) */
  loop: (study_path: string, action: "next" | "run" | "stop" | "stop_now" | "go_on" | "reset" | "start_over", clean?: boolean, more?: LoopMore) =>
    call<LoopProgress & { started_over?: StartedOver }>("/api/sweeps/loop", { study_path, action, ...(clean !== undefined ? { clean } : {}), ...(more ?? {}) }),
  /** EV3: what emptying the results folder before the round would delete (nothing is deleted) */
  /** EV4: Merge again / Re-run failed / one run's log */
  /** (`round`: an older one, from the strip's Details; none: the last) */
  merge: (study_path: string, round?: number) => call<RoundReport>("/api/sweeps/launcher/merge", { study_path, ...(round ? { round } : {}) }),
  rerunFailed: (study_path: string, round?: number) => call<LauncherSubmitResult & { again: number }>("/api/sweeps/launcher/rerun-failed", { study_path, ...(round ? { round } : {}) }),
  runLost: (study_path: string, rounds: number[], table?: string) => call<{ again: number }>("/api/sweeps/loop/again", { study_path, rounds, ...(table ? { table } : {}) }),
  noResult: (study_path: string, rounds: number[], table?: string) => call<{ runs: NoResult[] }>("/api/sweeps/no-result", { study_path, rounds, ...(table ? { table } : {}) }),
  runLog: (study_path: string, run_id: string, round?: number) =>
    call<{ path: string; text: string }>(`/api/sweeps/launcher/log?study_path=${encodeURIComponent(study_path)}&run_id=${encodeURIComponent(run_id)}${round ? `&round=${round}` : ""}`),
  cleanPreview: (study_path: string, next: boolean, round?: number) => call<CleanPreview>("/api/sweeps/launcher/clean-preview", { study_path, next, ...(round !== undefined ? { round } : {}) }),
  loopProgress: (study_path: string) => call<LoopProgress>(`/api/sweeps/loop/progress?study_path=${encodeURIComponent(study_path)}`),
  /** MS-1: the progress of the study as it is in the panel now (its unsaved edits) - what a change does to the earlier rounds */
  loopProgressNow: (study_path: string, study: Study) => call<LoopProgress>("/api/sweeps/loop/progress", { study_path, study }),
  copyDemo: (study_path: string, folder: string) => call<{ path: string }>("/api/sweeps/demo/copy", { study_path, folder }),
  demoProgress: (study_path: string) => call<DemoProgress>(`/api/sweeps/demo/progress?study_path=${encodeURIComponent(study_path)}`),
};
