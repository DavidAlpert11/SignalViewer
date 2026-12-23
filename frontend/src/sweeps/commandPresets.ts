/* SM-E19 (owner, 2026-12-22: "ready options for the command, so the user need not remember the format"): the helpers of
   Next runs' command field - ready commands made from the study (its columns, its program word), the placeholders
   by what they mean, put in at the caret, and a command kept as a template of the user's own. Pure: the screen is
   components/sweeps/CommandTools.tsx. Nothing here turns a pasted command into placeholders by itself. */
import { splitProgram } from "./program";
import { joinCommand, planColumns, runWhere, setByNumber, setResults, setRun, setRunOptions, splitCommand } from "./setup";
import type { LauncherBlock, Study } from "./studyTypes";

/** The study's input columns, in Columns' order (what a run is given). */
export const inputNames = (s: Study): string[] => planColumns(s).filter((c) => c.role === "param" || c.role === "option" || c.role === "hold" || c.role === "assume").map((c) => c.name);

/** The program of the command as it is now (its words, as a command has them), kept by a ready command; none yet:
 *  Program.exe. */
export const programWord = (command: string): string => {
  const { program } = splitProgram(splitCommand(command));
  return !program.length || program[0].includes("study_cli") ? "Program.exe" : joinCommand(program);          // (the examples' own runner)
};

export type PresetId = "pairs" | "pairs_mc" | "flags" | "params_file" | "python" | "by_number";
export interface Preset { id: PresetId; command: string; byNumber?: boolean }

const PAIRS = "-per {{run_index}} -perdata {{param_count}} {{param_pairs}}";
/** A column's name as a placeholder can carry it (no braces). */
const plain = (n: string): boolean => !/[{}]/.test(n) && n.trim() === n && n !== "";

/** The ready commands for this study, for a program run on this PC: made from its columns and its program word. */
export function presets(s: Study): Preset[] {
  const prog = programWord(joinCommand(s.launcher?.submit ?? []));
  const names = inputNames(s);
  const out: Preset[] = [{ id: "pairs", command: `${prog} -o {{results_dir}} ${PAIRS}` }];
  // {{seed}} is a name only a study with Monte Carlo knows
  if (s.monte_carlo) out.push({ id: "pairs_mc", command: `${prog} -o {{results_dir}} -mc 1 -seed {{seed}} ${PAIRS}` });
  if (names.length >= 1 && names.length <= 12 && names.every(plain))
    out.push({ id: "flags", command: `${prog} -o {{results_dir}} ${names.map((n) => `--${n.replace(/\s+/g, "_")} {{${n}}}`).join(" ")}` });
  out.push({ id: "params_file", command: `${prog} {{params_file}}` });
  out.push({ id: "python", command: "python {{study_dir}}/sim.py {{params_file}}" });
  out.push({ id: "by_number", command: `${prog} -o {{results_dir}} ${PAIRS}`, byNumber: true });
  return out;
}

/** A ready command taken: it replaces the command (the program's own way stays this PC's); by number also sets that. */
export function applyPreset(s: Study, p: Preset): Study {
  const x = setRun(s, { where: "pc", command: p.command });
  return p.byNumber ? setByNumber(x, { on: true }) : x;
}

/** Text put into a command at the caret (or in place of the selection), a space kept on each side of it. Returns the
 *  new text and where the caret goes (after what was put in). */
export function insertAt(text: string, piece: string, start: number | null, end: number | null = start): { text: string; caret: number } {
  const a = Math.max(0, Math.min(start ?? text.length, text.length)), b = Math.max(a, Math.min(end ?? a, text.length));
  const before = text.slice(0, a), after = text.slice(b);
  const lead = before && !/\s$/.test(before) ? " " : "", tail = after && !/^\s/.test(after) ? " " : "";
  return { text: `${before}${lead}${piece}${tail}${after}`, caret: before.length + lead.length + piece.length };
}

/** A placeholder of the Insert menu: its name, and the group it is listed in. */
export interface InsertItem { name: string; group: "main" | "input" | "mc" | "files" | "more"; column?: boolean }
/** What can be put into the command, in the menu's order. {{program_dir}} is not one of them (it is the results
 *  folder's only), nor the examples' own {{study_cli}} / {{sim_exe}}; {{table}} only with two tables or more. */
export function insertItems(s: Study): InsertItem[] {
  const pc = runWhere(s) === "pc";
  const m = (name: string, group: InsertItem["group"]): InsertItem => ({ name, group });
  return [
    m("results_dir", "main"), ...(pc ? [m("param_pairs", "main"), m("param_count", "main"), m("run_index", "main")] : []),
    ...(pc ? inputNames(s).filter(plain).map((name): InsertItem => ({ name, group: "input", column: true })) : []),
    ...(pc && s.monte_carlo ? [m("seed", "mc"), m("mc_count", "mc"), m("mc_index", "mc")] : []),
    ...(pc ? [m("params_file", "files"), m("results_file", "files")] : [m("params_files", "files"), m("envelope", "files")]),
    ...(pc ? [m("run_id", "more")] : []), m("round", "more"), m("study_dir", "more"), m("round_dir", "more"),
    ...(s.tables.length > 1 ? [m("table", "more")] : []),
  ];
}

/** The placeholder being typed at the caret: from its brace(s) to the caret. null: the caret is not in one. */
export function completionAt(text: string, caret: number): { from: number; typed: string } | null {
  const m = /\{\{?([^{}]*)$/.exec(text.slice(0, caret));
  return m ? { from: m.index, typed: m[1].trim() } : null;
}

/** The items a typed beginning may mean: by the name first, then by what it means; all of them when nothing is typed. */
export function matching(items: InsertItem[], typed: string, said: (x: InsertItem) => string): InsertItem[] {
  const q = typed.toLowerCase();
  if (!q) return items;
  const rank = (x: InsertItem) => (x.name.toLowerCase().startsWith(q) ? 0 : x.name.toLowerCase().includes(q) ? 1 : said(x).toLowerCase().includes(q) ? 2 : 3);
  return items.map((x) => ({ x, r: rank(x) })).filter((y) => y.r < 3).sort((a, b) => a.r - b.r).map((y) => y.x);
}

/** The placeholder at the caret completed (its closing braces too, those already there not doubled). */
export function complete(text: string, caret: number, name: string): { text: string; caret: number } {
  const c = completionAt(text, caret);
  const from = c ? c.from : caret, after = text.slice(caret).replace(/^\}{1,2}/, "");
  const piece = `{{${name}}}`;
  return { text: `${text.slice(0, from)}${piece}${after}`, caret: from + piece.length };
}

// ------------------------------------------------------------------ a command kept as a template ("My commands")

/** A saved command: a subset of the study's launcher block under its own key names (so taking it is a merge). */
export interface CommandTemplate { version: 1; launcher: Pick<LauncherBlock, "submit" | "submit_mode" | "run_as" | "submit_returns" | "poll" | "cancel" | "by_number"> & {
  pairs_exclude?: string[] | string; workdir?: { folder: string }; results?: { dir?: string; pattern?: string; relative?: true } } }

const WAY_KEYS = ["run_as", "submit_returns", "poll", "cancel", "by_number", "pairs_exclude"] as const;
const absolute = (p: string): boolean => /^([A-Za-z]:[\\/]|[\\/])/.test(p.trim());
const empty = (v: unknown): boolean => v === undefined || v === null || v === "" || (Array.isArray(v) && !v.length) || (typeof v === "object" && !Array.isArray(v) && !Object.keys(v as object).length);

/** What of a study's launcher a saved command keeps: the command's words with their placeholders, the way of running,
 *  by number, what the pairs leave out, the results folder (never a full path), its files and its path form - and the
 *  program folder only when asked. Never: whether the folder is emptied, the workers, limits and retries, the files of
 *  the variables, anything of this study's rounds. */
export function commandTemplate(s: Study, keepFolder = false): CommandTemplate {
  const l = (s.launcher ?? {}) as LauncherBlock & Record<string, unknown>;
  const out: Record<string, unknown> = { submit: [...(l.submit ?? [])], submit_mode: l.submit_mode ?? "run" };
  for (const k of WAY_KEYS) if (!empty(l[k])) out[k] = structuredClone(l[k]);
  const folder = l.workdir?.per_run ? "" : l.workdir?.folder?.trim() ?? "";
  if (keepFolder && folder) out.workdir = { folder };
  const r = l.results ?? {}, keep: { dir?: string; pattern?: string; relative?: true } = {};
  if (r.dir?.trim() && !absolute(r.dir)) keep.dir = r.dir.trim();
  if (r.dir?.trim() && r.pattern) keep.pattern = r.pattern;
  if (r.relative) keep.relative = true;
  if (Object.keys(keep).length) out.results = keep;
  return { version: 1, launcher: out as CommandTemplate["launcher"] };
}

/** A saved command taken into a study: its keys replace the study's (the way of running whole - a key the template does
 *  not have is taken away), the results folder and the program folder only when it has them. Whether the folder is
 *  emptied, the workers and the rest of the study stay as they are. */
export function applyCommandTemplate(s: Study, tpl: CommandTemplate): Study {
  const t = (tpl.launcher ?? {}) as CommandTemplate["launcher"] & Record<string, unknown>;
  const l = { ...(s.launcher ?? {}) } as LauncherBlock & Record<string, unknown>;
  l.submit = [...(t.submit ?? [])];
  l.submit_mode = t.submit_mode === "round" ? "round" : "run";
  for (const k of WAY_KEYS) { if (empty(t[k])) delete l[k]; else (l as Record<string, unknown>)[k] = structuredClone(t[k]); }
  const here = l.run_as !== "wrapper" && l.submit_mode === "run" && !["submit_returns", "poll", "cancel"].some((k) => !empty(l[k]));
  if (!here) l.local_workers = null;                          // a wrapper's or a farm's: no pool of this PC
  let x: Study = { ...s, launcher: l };
  if (t.workdir?.folder) x = setRunOptions(x, { folder: t.workdir.folder });
  if (t.results) x = setResults(x, { ...(t.results.dir && !absolute(t.results.dir) ? { dir: t.results.dir } : {}), ...(t.results.pattern ? { pattern: t.results.pattern } : {}), relative: t.results.relative === true });
  return setRun(x, {});
}

/** How another study runs, to be taken into this one (the owner, 2026-12-23: "import the run's configuration - the
 *  program, the folders"): its command, program folder and results folder, as full paths where that study's own folder
 *  was meant - the results never: a folder inside the other study stays relative, inside this one. */
export function runOfStudy(other: Study, path: string): CommandTemplate {
  const tpl = commandTemplate(other, true);
  const home = path.replace(/[\\/][^\\/]*$/, "");
  const full = (p: string): string => (p.includes("{{study_dir}}") ? p.split("{{study_dir}}").join(home) : absolute(p) || p.includes("{{") ? p : `${home}/${p}`);
  const l = tpl.launcher;
  if (l.workdir?.folder) l.workdir = { folder: full(l.workdir.folder) };
  l.submit = (l.submit ?? []).map((a) => (a.includes("{{study_dir}}") ? full(a) : a));
  return tpl;
}

const BUILT_IN = new Set(["param_pairs", "param_count", "results_dir", "results_file", "run_index", "run_id", "seed", "mc_index", "mc_count", "round", "table", "round_dir", "study_dir",
  "study_cli", "params_file", "params_files", "envelope", "sim_exe"]);
/** The {{names}} of a command this study has no column for (a saved command made for other columns). */
export function unknownNames(s: Study, submit: string[]): string[] {
  const known = new Set(planColumns(s).map((c) => c.name));
  const out: string[] = [];
  for (const a of submit) for (const m of a.matchAll(/\{\{\s*([^{}]+?)\s*\}\}/g)) if (!BUILT_IN.has(m[1]) && !known.has(m[1]) && !out.includes(m[1])) out.push(m[1]);
  return out;
}
