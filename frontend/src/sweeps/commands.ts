/* SM-E3: the commands of a study's first runs, for Run settings (the command) and Columns (the files of its variables).
   SM-E19: asked without a command too (the folders the round writes to are known before one is typed), and once for
   the several places that show the same answer (the summary, the command, the folders). */
import { useEffect, useState } from "react";
import { studyApi } from "./studyApi";
import { useStudyPanel } from "./studyStore";
import type { CommandPreview as Preview, Study } from "./studyTypes";
import { resultsTold } from "./setup";

/** What changes the commands (the rest of the study does not). */
const keyOf = (s: Study): string => JSON.stringify([s.launcher, s.shared, s.search, s.monte_carlo, s.start, s.next?.scenarios, s.next?.folder,
  s.tables.map((t) => [t.id, t.rename, t.roles, t.params_template]), s.history?.length ?? 0]);

let last: { id: string; answer: Promise<Preview> } | null = null;        // the same question asked by several parts: one request
/** Asked again by the next request (a tried run, a round that came back: the files in the folders changed). */
export const forgetCommands = (): void => { last = null; };

/** The commands of the first runs as the server would start them, asked again when what they depend on changes.
 *  round: the round whose folders are answered (the next one to run). No command yet: `runs` is empty. */
export function useCommands(on = true, round?: number): { key: string; hasCmd: boolean; p: Preview | null; error: string | null } {
  const study = useStudyPanel((x) => x.study);
  const path = useStudyPanel((x) => x.path);
  const [out, setOut] = useState<{ p: Preview | null; error: string | null }>({ p: null, error: null });
  const hasCmd = !!study?.launcher?.submit?.length;
  const key = on && study ? `${round ?? ""}|${keyOf(study)}` : "";
  useEffect(() => {
    if (!key || !study) { setOut({ p: null, error: null }); return; }
    let live = true;
    const timer = window.setTimeout(() => {
      const id = `${path}|${key}`;
      if (last?.id !== id) last = { id, answer: studyApi.commands({ study, ...(path ? { study_path: path } : {}), ...(round ? { round } : {}) }) };
      last.answer
        .then((p) => { if (live) setOut({ p, error: null }); })
        .catch((e: unknown) => { if (live) setOut({ p: null, error: e instanceof Error ? e.message : String(e) }); });
    }, 300);
    return () => { live = false; window.clearTimeout(timer); };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- the key holds what the answer depends on
  }, [key, path]);
  return { key, hasCmd, ...out };
}

/** A file pattern after its folder, with the folder's own separator. */
export const inFolder = (dir: string, name: string): string => (name ? `${dir.replace(/[\\/]+$/, "")}${dir.includes("\\") ? "\\" : "/"}${name}` : dir);

/** typed: there is a command; ok: nothing is missing for a run (the command, a word that tells the program where to
 *  write, no problem found by the server); problem: the server found one. */
export function useRunReady(k: number): { typed: boolean; told: boolean; problem: boolean; ok: boolean } {
  const study = useStudyPanel((x) => x.study);
  const { p, error, hasCmd } = useCommands(true, k);
  const told = !!study && resultsTold(study);
  const problem = hasCmd && (!!error || !!p?.problems.length);
  return { typed: hasCmd, told, problem, ok: hasCmd && told && !problem };
}
