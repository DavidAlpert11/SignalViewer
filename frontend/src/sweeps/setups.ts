/* H2 / E5: the one set-up - a template (the columns, the goal, how it runs) saved, started from, or taken into the study
   in hand part by part. What was saved before is in the same list: a columns file, a saved command
   (svcore/setup_file.py; /api/sweeps/setups). */
import { create } from "zustand";
import { joined, marked } from "../i18n/drawn";
import { onStudy } from "./keptStudies";
import { useApp } from "../store";
import { translate, type TFn, type TKey } from "../i18n";
import { confirmAsk, prompt } from "../components/Overlays";
import { helpApi, type Said, type SetupParts, type TemplateLeft } from "./helpApi";
import { newSetupStudy } from "./setup";
import { notify, notifyError } from "./notify";
import { useSweeps } from "./state";
import { studyApi } from "./studyApi";
import { sweepApi } from "./api";
import { pickPath } from "../store";
import { folderOf, sameFolder } from "./program";
import { STUDY_EXT } from "./studyFile";
import { editStudy, startFromStudy, startFromTemplate, useStudyPanel } from "./studyStore";

/** SWP-4: what the set-up dialog was opened for - to take from one, to keep the columns made here (*Save these columns…*),
 *  or to load saved ones (*Load columns…*): the same set-ups, the columns (and their limits) ticked. */
export const useSetupAsk = create<{ mode: "take" | "save" | "load" }>(() => ({ mode: "take" }));
export const openSetup = (mode: "save" | "load"): void => { useSetupAsk.setState({ mode }); useSweeps.setState({ templatesOpen: true }); };
/** The parts a columns set-up is ticked with: the columns and what is asked of them; never how it runs. */
export const columnParts = (has: Part[]): Part[] => has.filter((p) => p !== "run");

export type Setup = { name: string; path: string; has: string[]; kind: string; whose: "mine" | "lab" | "example" };
export type Part = SetupParts["has"][number];
export const PARTS: Part[] = ["columns", "goal", "run"];

/** what can be wrong in a columns file, by the server's code */
const COLUMN_ERRORS: Record<string, TKey> = { header: "cfErr_header", bad_role: "cfErr_role", column_exists: "cfErr_twice", empty: "cfErr_empty", extra: "cfErr_extra",
  bad_number: "cfErr_number", sense: "cfErr_sense" };
/** Why a set-up could not be read, in the page's language. */
export function setupError(t: TFn, e: Said): string {
  const a = e.args ?? {}, line = Number(a.line ?? 0);
  if (e.code === "unreadable") return t("ssErr_unreadable", { path: String(a.path ?? "") });
  if (e.code === "not_a_setup") return t("ssErr_not_a_setup", { name: marked`\u2068${String(a.name ?? "")}\u2069` });
  const w = marked`\u2068${String(a.word ?? "")}\u2069`, said = COLUMN_ERRORS[e.code];
  if (said && line) return t(said, { l: String(line), w });
  return line ? t("ssErr_line", { line, word: w }) : e.text ?? e.code;
}

/** A new study from any of them: a study template brings its scripts too; a columns file or a command, what it has. */
export async function startFromSetup(s: Setup): Promise<void> {
  if (s.kind === "setup" || s.kind === "study") { await startFromTemplate(s.path); return; }
  const r = await helpApi.setupTake({ study: newSetupStudy(""), path: s.path, parts: s.has });
  if (r.error) throw new Error(setupError((k, v) => translate(useApp.getState().lang, k, v), r.error));
  startFromStudy(r.study);
}

/** The ticked parts of a set-up in place of the study's own: one Undo, nothing saved. The scripts of a template that says
 *  how to run are written beside the study when it is saved. */
export async function takeSetup(t: TFn, s: Setup, parts: Part[], missing = false): Promise<boolean> {
  const study = useStudyPanel.getState().study;
  if (!study) return false;
  const r = await helpApi.setupTake({ study, path: s.path, parts, ...(missing ? { missing } : {}) });
  if (r.error) { notify(setupError(t, r.error), "error", 12000); return false; }
  if (useStudyPanel.getState().study !== study) return false;                 // edited meanwhile: what was shown is not so any more
  editStudy(() => r.study);
  if (parts.includes("run") && s.kind === "setup") useStudyPanel.setState({ fromTemplate: s.path });
  // FIN-1 A3: what stands between columns and could not come with the missing ones, by name
  const not = (r.not_come ?? []).map((x) => t(`ssNotCome_${x.kind}`, { x: marked`\u2066${x.text}\u2069` }));
  notify([t("ssTaken", { name: marked`\u2068${s.name}\u2069`, list: parts.map((p) => t(`ssPart_${p}` as TKey)).join(", ") }),
    ...(not.length ? [t("ssNotCome", { list: joined(not, ", ") })] : [])].join("\n"), "info", not.length ? 20000 : 9000);
  return true;
}

/** B1: what is not in the template and what in it only this computer has, a line each (nothing to say: none). */
export function leftLines(t: TFn, left: TemplateLeft): string[] {
  const gone = [...left.results.map((x) => marked`\u2068${x}\u2069`), ...(left.rounds ? [t(left.rounds === 1 ? "svRounds1" : "svRoundsN", { n: left.rounds })] : [])];
  return [...(gone.length ? [t("svNotIn", { list: joined(gone, ", ") })] : []),
    ...(left.only_here.length ? [t("svOnlyHere", { list: joined(left.only_here.map((x) => marked`\u2066${x}\u2069`), ", ") })] : [])];
}

/** Save ▾ A template: of the study run from the app - into the folder chosen (the app's templates folder is offered) -
 *  else of the table's roles, goal and plots, kept by name. Where it was saved is said. */
export async function saveTemplate(t: TFn): Promise<void> {
  const st = useSweeps.getState(), table = st.studies[st.active], common = st.common;
  const study = onStudy(st) && !common.demo ? common.study : null;
  try {
    if (study) {
      const home = (await helpApi.setups()).folder;
      const path = await pickPath({ mode: "save", title: t("ssTplPick"), exts: [STUDY_EXT], defaultName: (study.name || "study") + STUDY_EXT, startIn: home });
      if (!path) return;
      const saved = await helpApi.saveSetup(path, study, common.path || undefined);
      const listed = sameFolder(folderOf(saved.path), home);
      notify([t(listed ? "ssTplAt" : "ssTplElsewhere", { n: marked`\u2068${saved.name}\u2069`, path: marked`\u2066${saved.path}\u2069` }),
        ...leftLines(t, saved.left)].join("\n"), "info", 20000);
      return;
    }
    if (!table) return;
    const name = (await prompt(t("swSaveTemplate"), t("swTemplateName"), table.name.replace(/\.[^.]+$/, "")))?.trim();
    if (!name) return;
    if (st.templates.some((x) => x.name === name) && !(await confirmAsk(t("swTplReplace"), t("swTplReplaceAsk", { n: name })))) return;
    await st.saveTemplate(name);
    notify(t("swTplSavedIn", { n: marked`\u2068${name}\u2069`, path: marked`\u2066${(await sweepApi.templates()).folder}\u2069` }), "info", 9000);
  } catch (e) { notifyError(e); }
}

/** One of the user's own deleted, whatever kind it is. */
export async function deleteSetup(s: Setup): Promise<void> {
  if (s.kind === "columns") await studyApi.columnsDelete(s.name);
  else if (s.kind === "command") await studyApi.commandDelete(s.name);
  else await studyApi.deleteTemplate(s.path);
}

/** *Save these columns…*: a set-up of these parts alone, in the folder chosen (the app's templates folder is offered). */
export async function saveColumns(t: TFn, parts: Part[]): Promise<boolean> {
  const { study, path: at } = useStudyPanel.getState();
  if (!study) return false;
  try {
    const home = (await helpApi.setups()).folder;
    const path = await pickPath({ mode: "save", title: t("ssSaveColumns"), exts: [STUDY_EXT], defaultName: (study.name || "columns") + STUDY_EXT, startIn: home });
    if (!path) return false;
    const saved = await helpApi.saveSetup(path, study, at || undefined, parts);
    notify(t("ssColumnsAt", { n: marked`\u2068${saved.name}\u2069`, path: marked`\u2066${saved.path}\u2069` }), "info", 12000);
    return true;
  } catch (e) { notifyError(e); return false; }
}
