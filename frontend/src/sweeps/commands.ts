/* SM-E3: the commands of a study's first runs, for Next runs (the program, the command, the folders) and Columns (the files of its variables).
   SM-E19: asked without a command too (the folders the round writes to are known before one is typed), and once for
   the several places that show the same answer (the summary, the command, the folders). */
import { useEffect, useMemo, useState } from "react";
import { inFolder, inputNames } from "./commandPresets";
import { splitProgram, studyPlace } from "./program";
import { STUDY_EXT } from "./studyFile";
import { runWhere } from "./setup";
import { studyApi } from "./studyApi";
import { useStudyPanel } from "./studyStore";
import type { CommandPreview as Preview, Study } from "./studyTypes";

/** What changes the commands (the rest of the study does not). */
const keyOf = (s: Study): string => JSON.stringify([s.name, s.launcher, s.shared, s.search, s.monte_carlo, s.start, s.next?.scenarios, s.next?.folder, s.column_order,
  s.tables.map((t) => [t.id, t.rename, t.roles, t.params_template]), s.history?.length ?? 0]);

const kept: { id: string; answer: Promise<Preview> }[] = [];        // the same question asked by several parts: one request
const askOnce = (id: string, ask: () => Promise<Preview>): Promise<Preview> => {
  const had = kept.find((x) => x.id === id);
  if (had) return had.answer;
  const answer = ask();
  kept.unshift({ id, answer });
  kept.length = Math.min(kept.length, 6);
  return answer;
};
/** Asked again by the next request (a tried run, a round that came back: the files in the folders changed). */
export const forgetCommands = (): void => { kept.length = 0; };

/** The file a study with none yet would first be saved as (saveStudyDialog offers it): its folders are those of that
 *  place. "": the program has no folder of its own, so no place is known. */
export function savePlace(s: Study): string {
  const at = studyPlace(s);
  return at.folder ? inFolder(at.folder, `${s.name || at.name || "study"}${STUDY_EXT}`) : "";
}

/** The commands of the first runs as the server would start them, asked again when what they depend on changes.
 *  round: the round whose folders are answered (the next one to run). No command yet: `runs` is empty. one (RN-2): one
 *  run of the table - of the round about to be sent or of the last one; tag: what else its answer depends on. */
export function useCommands(on = true, round?: number, one?: { view: "next" | "sent"; run?: number; tag: string }, as?: (s: Study) => Study, fill = false): { key: string; hasCmd: boolean; p: Preview | null; error: string | null; place: string } {
  const mine = useStudyPanel((x) => x.study);
  const study = useMemo(() => (mine && as ? as(mine) : mine), [mine, as]);
  const path = useStudyPanel((x) => x.path);
  // (the place goes with the answer it was asked with: an older answer is never read as the new place's)
  const [out, setOut] = useState<{ p: Preview | null; error: string | null; place: string }>({ p: null, error: null, place: "" });
  const hasCmd = !!study?.launcher?.submit?.length;
  const place = !path && study ? savePlace(study) : "";
  const key = on && study ? `${fill}|${place}|${round ?? ""}|${one ? `${one.view}|${one.run ?? ""}|${one.tag}|` : ""}${keyOf(study)}` : "";
  useEffect(() => {
    if (!key || !study) { setOut({ p: null, error: null, place: "" }); return; }
    let live = true;
    const timer = window.setTimeout(() => {
      const id = `${path}|${key}`;
      askOnce(id, () => studyApi.commands({ study, ...(path ? { study_path: path } : {}), ...(place ? { place } : {}), ...(fill ? { fill } : {}), ...(round ? { round } : {}), ...(one ? { view: one.view, ...(one.run ? { run: one.run } : {}) } : {}) }))
        .then((p) => { if (live) setOut({ p, error: null, place }); })
        .catch((e: unknown) => { if (live) setOut({ p: null, error: e instanceof Error ? e.message : String(e), place }); });
    }, 300);
    return () => { live = false; window.clearTimeout(timer); };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- the key holds what the answer depends on
  }, [key, path]);
  return { key, hasCmd, ...out };
}

/** The study with a command that names every placeholder a ready argument uses: what each becomes is asked for at once. */
function everyName(s: Study): Study {
  const words = splitProgram(s.launcher?.submit ?? []).program;
  const names = runWhere(s) === "pc" ? ["results_dir", "results_file", "params_file", "run_index", "param_pairs", ...inputNames(s)] : ["results_dir", "params_files", "envelope"];
  const { by_number: _b, ...launcher } = s.launcher ?? {};
  // {{params_file}} is made of a template: any one does for its name (the command line writes the study's own when it is sent)
  return { ...s, launcher: { ...launcher, params_template: launcher.params_template || "{}", submit: [...(words.length ? words : ["x"]), ...names.map((n) => `{{${n}}}`)] } };
}

/** What each {{...}} is in run 1 of round `round`, by its name; {} until it is known. */
export function useSample(round: number): Record<string, string> {
  const { p } = useCommands(true, round, undefined, everyName, true);
  return useMemo(() => Object.fromEntries((p?.runs[0]?.parts ?? []).map((x) => [x.name, x.value])), [p]);
}
