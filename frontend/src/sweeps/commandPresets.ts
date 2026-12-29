/* SM-E19 (owner, 2026-12-22: "ready options for the command, so the user need not remember the format"): the helpers of
   Next runs' command field - whole lines to start from, ready arguments pressed in and out, the placeholders
   by what they mean, put in at the caret. Pure: the screen is
   components/sweeps/CommandTools.tsx. Nothing here turns a pasted command into placeholders by itself. */
import { splitProgram } from "./program";
import { joinCommand, planColumns, runWhere, setRun, splitCommand } from "./setup";
import type { RunFolders, Study } from "./studyTypes";

/** The study's input columns, in Columns' order (what a run is given). */
export const inputNames = (s: Study): string[] => planColumns(s).filter((c) => c.role === "param" || c.role === "option" || c.role === "hold" || c.role === "assume").map((c) => c.name);

/** The program of the command as it is now (its words, as a command has them), kept by a ready command; none yet:
 *  Program.exe. */
export const programWord = (command: string): string => {
  const { program } = splitProgram(splitCommand(command));
  return !program.length || program[0].includes("study_cli") ? "Program.exe" : joinCommand(program);          // (the examples' own runner)
};

export type PresetId = "pairs" | "params_file" | "wrapper";
export interface Preset { id: PresetId; command: string; where: "pc" | "wrapper" }

const PER = "-per {{run_index}}", PAIRS = "-perdata {{param_count}} {{param_pairs}}";
/** the seed of a Monte Carlo study ({{seed}} is a name only Monte Carlo knows) */
const SEED = "-mc 1 -seed {{seed}}";
/** A column's name as a placeholder can carry it (no braces). */
const plain = (n: string): boolean => !/[{}]/.test(n) && n.trim() === n && n !== "";

/** The arguments of a whole command, as a study of this kind gives them: where to write, the run's number, the seed of
 *  a Monte Carlo study, the pairs. */
export const exampleArgs = (s: Study): string => ["-o {{results_dir}}", PER, ...(s.monte_carlo ? [SEED] : []), PAIRS].join(" ");

/** The study whose run 1 is shown before there is one in the table: its own command, or - with nothing after the program -
 *  the whole example (a wrapper's: the list of its parameter files). */
export function shownStudy(s: Study): Study {
  const submit = s.launcher?.submit ?? [];
  if (splitProgram(submit).rest.length) return s;
  const { by_number: _b, ...launcher } = s.launcher ?? {};
  const args = runWhere(s) === "pc" ? exampleArgs(s) : "-o {{results_dir}} --list {{params_files}}";
  // (the files of the list are made of a template: with none yet, any one does for their names)
  const template = launcher.params_template || launcher.params_template_file ? {} : { params_template: "{}" };
  return { ...s, launcher: { ...launcher, ...template, submit: splitCommand(`${programWord(joinCommand(submit))} ${args}`) } };
}

/** *Start from*: the whole lines of the usual cases, made from the study's program word - values as arguments (with the
 *  seed of a Monte Carlo study), a parameters file, a wrapper that runs the whole round itself. */
export function presets(s: Study): Preset[] {
  const prog = programWord(joinCommand(s.launcher?.submit ?? []));
  return [
    { id: "pairs", command: `${prog} ${exampleArgs(s)}`, where: "pc" },
    { id: "params_file", command: `${prog} {{params_file}}`, where: "pc" },
    { id: "wrapper", command: `${prog} --list {{params_files}}`, where: "wrapper" },
  ];
}

/** A ready line taken: it replaces the command, and says who runs it (this PC, or a wrapper). */
export const applyPreset = (s: Study, p: Preset): Study => setRun(s, { where: p.where, command: p.command });

export type ReadyId = "results_dir" | "results_file" | "by_name" | "pairs" | "in_order" | "params_file" | "run_index" | "seed" | "params_files" | "envelope";
export interface Ready { id: ReadyId; piece: string }

/** The ready arguments pressed into the line at the caret: what a program of this study is usually given. */
export function readyArgs(s: Study): Ready[] {
  const out: Ready[] = [{ id: "results_dir", piece: "-o {{results_dir}}" }];
  if (runWhere(s) !== "pc") return [...out, { id: "params_files", piece: "--list {{params_files}}" }, { id: "envelope", piece: "{{envelope}}" }];
  const names = inputNames(s).filter(plain);
  const at = (n: string) => `{{${n}}}`;
  out.push({ id: "results_file", piece: "-o {{results_file}}" });
  if (names.length) out.push({ id: "by_name", piece: joinCommand(names.flatMap((n) => [`--${n.replace(/\s+/g, "_")}`, at(n)])) });
  out.push({ id: "pairs", piece: PAIRS });
  if (names.length) out.push({ id: "in_order", piece: joinCommand(names.map(at)) });
  out.push({ id: "params_file", piece: "{{params_file}}" }, { id: "run_index", piece: PER });
  if (s.monte_carlo) out.push({ id: "seed", piece: SEED });
  return out;
}

const NAME = /\{\{\s*([^{}]*?)\s*\}\}/g;
const namesIn = (word: string): string[] => [...word.matchAll(NAME)].map((m) => m[1]);
/** an option before a value (`-o`, `--wind`), not one that carries a placeholder of its own */
const isFlag = (w: string | undefined): boolean => !!w && /^-/.test(w) && !w.includes("{{");
/** The words of the line that are this argument: for each of its placeholders, where it stands (with the option before
 *  it). null: one of them is not in the line. A value by its name and a value in its order are told apart by the option.
 *  The pairs are there with their placeholder alone; the count and the option before them go with them. */
function wordsOf(words: string[], r: Ready): Set<number> | null {
  const out = new Set<number>();
  const pairs = r.id === "pairs";
  for (const name of namesIn(r.piece)) {
    const i = words.findIndex((w, k) => namesIn(w).includes(name)
      && (r.id === "by_name" ? isFlag(words[k - 1]) || /^-.*=/.test(w) : r.id === "in_order" ? !isFlag(words[k - 1]) && !/^-/.test(w) : true));
    if (i < 0) { if (pairs && name === "param_count") continue; return null; }
    out.add(i);
    // the option before it goes with it - but the one before all the values in order is not theirs
    if (!pairs && r.id !== "in_order" && isFlag(words[i - 1])) out.add(i - 1);
  }
  const first = Math.min(...out);
  if (pairs && words[first - 1] === "-perdata") out.add(first - 1);
  if (r.id === "seed") { const at = words.indexOf("-mc"); if (at >= 0 && words[at + 1] === "1") { out.add(at); out.add(at + 1); } }
  return out;
}
export const inLine = (rest: string, r: Ready): boolean => wordsOf(splitCommand(rest), r) !== null;
export function takeOut(rest: string, r: Ready): string {
  const words = splitCommand(rest), at = wordsOf(words, r);
  return at ? joinCommand(words.filter((_w, i) => !at.has(i))) : rest;
}
/** What an argument looks like in a run: each placeholder by its value there; one with no value yet stays. */
export const looksLike = (piece: string, values: Record<string, string>): string => piece.replace(NAME, (m, n: string) => values[n] ?? m);

/** The line cut into what is a placeholder and what is not (the field's coloured words). */
export const pieces = (text: string): { text: string; name: boolean }[] =>
  text.split(/(\{\{[^{}]*\}\})/).filter(Boolean).map((t) => ({ text: t, name: /^\{\{[^{}]*\}\}$/.test(t) }));

/** Text put into a command at the caret (or in place of the selection), a space kept on each side of it. Returns the
 *  new text and where the caret goes (after what was put in). */
export function insertAt(text: string, piece: string, start: number | null, end: number | null = start): { text: string; caret: number } {
  const a = Math.max(0, Math.min(start ?? text.length, text.length)), b = Math.max(a, Math.min(end ?? a, text.length));
  const before = text.slice(0, a), after = text.slice(b);
  const lead = before && !/\s$/.test(before) ? " " : "", tail = after && !/^\s/.test(after) ? " " : "";
  return { text: `${before}${lead}${piece}${tail}${after}`, caret: before.length + lead.length + piece.length };
}

/** A ready argument put in where the caret is; never in it: at the end, but before `-perdata`, whose pairs end the line. */
export function insertArg(text: string, piece: string, start: number | null, end: number | null = start): { text: string; caret: number } {
  const tail = start === null && !piece.startsWith("-perdata") ? /(^|\s)-perdata(\s|$)/.exec(text) : null;
  return tail ? insertAt(text, piece, tail.index + tail[1].length) : insertAt(text, piece, start, end);
}
/** The line with the seed a Monte Carlo study gives its runs, what is there kept. */
export function addSeed(rest: string): string {
  if (/\{\{\s*seed\s*\}\}/.test(rest)) return rest;
  return insertArg(rest, splitCommand(rest).includes("-mc") ? "-seed {{seed}}" : SEED, null).text;
}

/** A command line as text cut into its words (quoted ones whole) and what is between them: joined again it is the line
 *  itself. Each word is drawn on its own (CommandText), so a Hebrew name does not reorder its neighbours. */
export const shellPieces = (text: string): string[] => text.match(/\s+|(?:"(?:\\.|[^"\\])*"?|'[^']*'?|[^\s"'])+/g) ?? [];
/** The same for a place that takes plain text only: each word on its own, left to right. */
export const isolated = (text: string): string => shellPieces(text).map((w) => (/^\s+$/.test(w) ? w : `\u2066${w}\u2069`)).join("");
/** A long text with its middle cut out, more of its end kept (a path ends with what tells it apart). */
export function cutMiddle(text: string, max: number): string {
  const c = [...text];
  if (c.length <= max) return text;
  const head = Math.floor((max - 1) / 3);
  return `${c.slice(0, head).join("")}…${c.slice(c.length - (max - 1 - head)).join("")}`;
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

/** A file pattern after its folder, with the folder's own separator. */
export const inFolder = (dir: string, name: string): string => (name ? `${dir.replace(/[\\/]+$/, "")}${dir.includes("\\") ? "\\" : "/"}${name}` : dir);

const norm = (p: string): string => p.replace(/\\/g, "/").replace(/\/+$/, "");
export const underFolder = (p: string, dir: string): boolean => !!dir && norm(p).startsWith(`${norm(dir)}/`);

/** The whole path a round's files get, the pattern as their name. A study with no file yet (`place`: where it would be
 *  saved) has the path of that place; `later`: it holds once the study is saved there. No place known and the folder is
 *  the study's: `beside` - the part under the study's own folder. */
export function roundWrites(f: RunFolders | undefined, place: string, dir: string | undefined, pattern: string): { path: string; later: boolean; beside: string } {
  if (!f?.results_dir) return { path: "", later: false, beside: "" };
  const name = pattern || "*.csv", run = (f.run_folder ?? "").replace(/\{\{\s*run_index\s*\}\}/g, "1");
  const at = run ? inFolder(f.results_dir, run) : f.results_dir;
  const own = /^([A-Za-z]:|[\\/])/.test(dir ?? "") || underFolder(f.results_dir, f.program_dir);       // known without the study's folder
  if (f.saved || own) return { path: inFolder(at, name), later: false, beside: "" };
  if (place) return { path: inFolder(at, name), later: true, beside: "" };
  return { path: "", later: true, beside: inFolder(underFolder(at, f.study_dir) ? at.slice(norm(f.study_dir).length + 1) : at, name) };
}

