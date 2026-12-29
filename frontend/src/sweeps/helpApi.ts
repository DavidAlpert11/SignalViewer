/* SF-2 (owner, 2026-12-23: "how will they know what to write"): the shared readers of the server (app/routes/sweeps_help.py)
   - what was typed is understood in one place for the page, the command line and an agent. Every answer carries a code
   and its arguments; `text` is its English, the page words it by the code (helpText.ts). */
import { call } from "../api";
import type { Study } from "./studyTypes";

/** something said: a code, what it is about, its English */
export interface Said { code: string; args?: Record<string, unknown>; text?: string }

export interface ReadValues { /** words alone, for an input that takes numbers: it is a choice among them */ choice?: string;
  typed: string; text: string | null; kind: "range" | "list" | "open" | "text" | null; whole: boolean | null;
  values: (number | string)[]; count: number | null; last: number | string | null;
  ask: (Said & { choices: { text: string; step?: number; count: number }[] }) | null;
  error: (Said & { fix?: string }) | null;
}
export interface Understood { i: number; typed: string; meaning: string; args?: Record<string, unknown>; changes: string; can: string[]; put?: string; text?: string }
export interface ReadCommand {
  program: { words: string[]; name: string; folder: string; found: boolean; path: string; how: string };
  command: string[]; command_text: string;
  columns: { name: string; value: number | string; file?: string | null; vary: string; i: number }[];
  results: { typed?: string; folder: string; pattern: string; relative?: boolean; said: boolean };
  understood: Understood[]; unsure: (Said & { i: number; typed: string; can: string[] })[]; ask: Said[]; error: Said | null;
  study?: Study; refused?: Said;
}
export interface Correction { i?: number; meaning?: string; name?: string; program_folder?: string }
export interface Check extends Said {
  level: "error" | "warning" | "info"; where?: { column?: string; field?: string };
  fix?: { code: string; args?: Record<string, unknown> } | null;
}
export interface Counts { sets: number | null; runs: number | null; left: number | null }
export interface Checked { checks: Check[]; ready: boolean; counts: Counts }
export interface FieldHelpAnswer extends Said { field: string; column?: string; what: string; example: string; becomes: string; mistake: string; put: string | null }
export interface EditColumn { name: string; role: string; text: string; count: number | null; file: string; link: string; asked: boolean;
  at_least: number | null; at_most: number | null; optimize: string; weight: number | null }
export interface Edited extends Checked { study: Study; columns: EditColumn[]; refused: Said | null }
export interface SetupParts { name: string; kind: "setup" | "study" | "columns" | "command"; has: ("columns" | "goal" | "run")[];
  columns: { name: string; role: string; text: string; count: number | null; file: string }[]; goal: Record<string, unknown>; run: Record<string, unknown>;
  not_taken: string[]; go: string[]; come: string[]; change: Record<string, string>[]; rounds: number }

/** B1: what a template saved from a study does not hold, and what in it only this computer has */
export interface TemplateLeft { results: string[]; rounds: number; only_here: string[] }

export const helpApi = {
  readValues: (text: string, words = false) => call<ReadValues>("/api/sweeps/read-values", { text, words }),
  readCommand: (r: { text: string; folder?: string; corrections?: Correction[]; answers?: Record<string, { role?: string; values?: string; assumed?: string }>; study?: Study; name?: string }) =>
    call<ReadCommand>("/api/sweeps/read-command", r),
  /** `../model/config.xml:record 1` pasted into a name's field, read by the same reader; null: a plain name */
  readOneValue: (text: string) => call<{ one: { name: string; file: string; value: string | null } | null }>("/api/sweeps/read-one-value", { text }),
  buildCommand: (r: { program: string; names: { name: string; role?: string; values?: string; assumed?: string }[]; folder?: string; style?: "pairs" | "flags" }) =>
    call<{ study: Study; command: string[]; command_text: string; refused?: Said }>("/api/sweeps/read-command", r),
  check: (study: Study, study_path?: string) => call<Checked>("/api/sweeps/check", { study, study_path }),
  fieldHelp: (study: Study | null, field: string, column = "", at: { study_path?: string; place?: string } = {}) => call<FieldHelpAnswer>("/api/sweeps/field-help", { study, field, column, ...at }),
  setups: () => call<{ setups: { name: string; path: string; has: string[]; kind: string; whose: "mine" | "lab" | "example" }[]; folder: string }>("/api/sweeps/setups"),
  /** a study template in the folder chosen: the file's name is the template's */
  saveSetup: (path: string, study: Study, study_path?: string, parts?: string[]) => call<{ path: string; name: string; left: TemplateLeft }>("/api/sweeps/setups/save", { path, study, study_path: study_path ?? "", ...(parts ? { parts } : {}) }),
  openFolder: (path: string) => call<{ folder: string }>("/api/sweeps/open-folder", { path }),
  setupParts: (r: { study?: Study; setup?: Study; path?: string }) => call<SetupParts>("/api/sweeps/setup/parts", r),
  setupTake: (r: { study: Study; path: string; parts: string[]; missing?: boolean }) => call<Checked & { study: Study; taken: string[]; not_taken: string[]; not_come?: { kind: "link" | "condition" | "choices"; text: string }[]; error?: Said }>("/api/sweeps/setup/take", r),
  edit: (r: { study?: Study; study_path?: string; name?: string; edits: Record<string, unknown>[] }) => call<Edited>("/api/sweeps/edit", r),
};
