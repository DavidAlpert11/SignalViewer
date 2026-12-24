/* RN-2 (the owner, 2026-12-23: "it was hard to find where each thing goes"): the command as the screen shows it - the
   program in one card, what follows it in another. The study file keeps one list of words (`launcher.submit`) and the
   program's folder (`launcher.workdir.folder`: where each run starts); the split is the screen's. How many of the
   first words are the program: as svcore/launcher.py _program_words says it. */
import { joinCommand, portableFolder, runWhere, setRun, setRunOptions, splitCommand } from "./setup";
import type { Study } from "./studyTypes";

const PYTHON = /^(python|py)[\d.]*(\.exe)?$/i;
const base = (p: string): string => p.split(/[\\/]/).pop() ?? p;
const isPython = (w: string): boolean => PYTHON.test(base(w));
/** a file a command starts, by its ending */
const RUNS = /\.(exe|bat|cmd|com|py|sh|jar|m)$/i;
const absolute = (p: string): boolean => /^([A-Za-z]:[\\/]|[\\/])/.test(p);

/** The program's words and the rest. A command that does not begin with a program (an option, a placeholder of the
 *  run's) has none: it is shown whole. */
export function splitProgram(submit: string[]): { program: string[]; rest: string[] } {
  const [a, b] = submit;
  if (!a || /^-/.test(a) || (/^\{\{/.test(a) && !/^\{\{\s*(study_cli|study_dir|sim_exe)\s*\}\}/.test(a))) return { program: [], rest: submit };
  let n = 1;
  if (/^\{\{\s*study_cli\s*\}\}$/.test(a)) n = b === "wrap" ? 3 : 1;
  else if (isPython(a)) {
    const i = submit.findIndex((w, k) => k > 0 && !w.startsWith("-"));
    n = i < 0 ? submit.length : i + 1;
  }
  return { program: submit.slice(0, n), rest: submit.slice(n) };
}

/** The word of the program that is a file: the script of python, else the program itself. */
const fileAt = (program: string[]): number => (program.length > 1 && (isPython(program[0]) || /study_cli/.test(program[0])) ? program.length - 1 : 0);

/** The program folder of a study whose runs start in one. */
export const programFolder = (s: Study): string => (s.launcher?.workdir?.per_run ? "" : s.launcher?.workdir?.folder?.trim() ?? "");

/** The program as one text: with its folder, where the command names it by its file name alone. */
export function programText(s: Study): string {
  const words = [...splitProgram(s.launcher?.submit ?? []).program];
  const folder = runWhere(s) === "pc" ? programFolder(s) : "";
  const i = fileAt(words), w = words[i];
  if (folder && w && RUNS.test(w) && !absolute(w) && !w.includes("{{"))
    words[i] = `${folder.replace(/[\\/]+$/, "")}${folder.includes("\\") && !folder.includes("/") ? "\\" : "/"}${w}`;
  return joinCommand(words);
}
/** The program as a person says it: a script the app's own Python runs, without the words that run it. */
export const programShort = (text: string): string => text.replace(/^\{\{study_cli\}\}\s+wrap\s+/, "").replace(/^("?)\{\{study_dir\}\}[\\/]/, "$1");
export const restText = (s: Study): string => joinCommand(splitProgram(s.launcher?.submit ?? []).rest);

/** A program as typed or pasted: its words, and what follows them when a whole command was pasted. A path with spaces
 *  needs no quotes: it ends where its .exe / .py ends. */
export function readProgram(text: string): { program: string[]; rest: string[] } {
  const t = text.trim();
  if (!t) return { program: [], rest: [] };
  if (!/["']/.test(t)) {
    const py = /^(\S*?(?:python|py)[\d.]*(?:\.exe)?)\s+([^-].*)$/i.exec(t);
    const lead = py && isPython(py[1]) ? [py[1]] : [];
    const tail = lead.length ? py![2] : t;
    if (/[\\/]/.test(tail) && !/^\{\{\s*study_cli/.test(tail)) {
      const m = /^(.*?\.(?:exe|bat|cmd|com|py|sh))(?:\s+(.*))?$/i.exec(tail);
      if (m) return { program: [...lead, m[1]], rest: splitCommand(m[2] ?? "") };
      if (!/\s-|\{\{(?!\s*study_dir)/.test(tail)) return { program: [...lead, tail], rest: [] };
    }
  }
  return splitProgram(splitCommand(t));
}

/** The program changed: its file name goes into the command and its folder becomes the one each run starts in (this PC).
 *  A file name alone keeps the folder there is; a whole command pasted replaces the whole command. */
export function setProgram(s: Study, text: string, studyDir = ""): Study {
  const was = splitProgram(s.launcher?.submit ?? []);
  const got = readProgram(text);
  const words = [...got.program], rest = got.rest.length ? got.rest : was.rest;
  const pc = runWhere(s) === "pc", perRun = !!s.launcher?.workdir?.per_run;
  let folder: string | null = null;
  const i = fileAt(words), w = words[i];
  if (pc && !perRun && w && !/study_cli/.test(words[0])) {
    const m = /^(.*)[\\/]([^\\/]+)$/.exec(w);
    if (m && m[1]) { folder = studyDir ? portableFolder(m[1], studyDir) : m[1]; words[i] = m[2]; }
    else if (!m && !RUNS.test(w)) folder = "";                  // a name on the PATH (matlab): no folder of its own
  } else if (pc && !perRun && !words.length) folder = "";
  const x = setRun(s, { command: joinCommand([...words, ...rest]) });
  return folder === null || folder === programFolder(x) ? x : setRunOptions(x, { folder });
}

/** What follows the program changed. With no program yet - or when the program is typed again at its beginning - it is
 *  the whole command. */
export function setRest(s: Study, text: string): Study {
  const { program } = splitProgram(s.launcher?.submit ?? []);
  const typed = splitCommand(text);
  if (!program.length) return typed.length ? wholeCommand(s, text) : setRun(s, { command: "" });
  const again = splitProgram(typed).program;
  if (again.length === program.length && again.every((w, i) => base(w).toLowerCase() === base(program[i]).toLowerCase())) return wholeCommand(s, text);
  return setRun(s, { command: joinCommand([...program, ...typed]) });
}

/** A whole command: its program goes to its card, with its folder when it names one. */
export function wholeCommand(s: Study, text: string): Study {
  const { program, rest } = splitProgram(splitCommand(text));
  if (!program.length || /\{\{/.test(program.join(" ")) || !/[\\/]/.test(program[fileAt(program)])) return setRun(s, { command: text });
  const x = setRun(s, { command: joinCommand([...program, ...rest]) });
  return absolute(program[fileAt(program)]) ? setProgram(x, joinCommand(program)) : x;
}

/** Where a study of this program is first saved: the folder that holds the program's folder (project/ for project/bin) and
 *  the program's name. Nothing where the program has no folder of its own (a name on the PATH, the examples' runner). */
export function studyPlace(s: Study): { folder?: string; name?: string } {
  const words = splitProgram(s.launcher?.submit ?? []).program, w = words[fileAt(words)] ?? "";
  const name = /\{\{/.test(w) ? undefined : base(w).replace(/\.[A-Za-z]{1,4}$/, "") || undefined;
  const dir = programFolder(s).replace(/[\\/]+$/, "");
  if (!absolute(dir) || dir.includes("{{")) return { name };
  const up = dir.replace(/[\\/][^\\/]*$/, "");
  return { name, folder: /[\\/]./.test(up) ? up : dir };         // (never the disk's root)
}
