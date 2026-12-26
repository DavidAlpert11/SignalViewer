/* SX8 (owner, 2026-12-13: "guide the user to pick an example for EACH case and see it work, so that later he can plug
   in his own case"): the guided examples of *Run from the app*. Each is the PID example with one choice changed
   (backend svcore/study_cases.py - the same ids, a backend test keeps the two lists equal), written fresh into a
   folder of its own; its checklist (CaseChecklist.tsx) says what to press, what to see, what it shows, and where the
   user's own program goes. UI only: the checklist is not saved. */
import { api } from "../api";
import { translate } from "../i18n";
import { useApp } from "../store";
import { requestStudy } from "./studyOpen";
import { studyOpened } from "../templateExample";
import { goFlow } from "./goFlow";

/** The cases, by group (the order of the chooser). `table`: a finished table for I have results, not a study run. */
export const CASES = [
  { id: "one_at_a_time", group: "start" },
  { id: "parallel", group: "start" },
  { id: "wrapper", group: "start" },
  { id: "envelope_json", group: "start" },
  { id: "own_format", group: "start" },
  { id: "bin_xml", group: "start" },
  { id: "by_number", group: "start" },
  { id: "merge_program", group: "results" },
  { id: "clean_ask", group: "results" },
  { id: "failing", group: "results" },
  { id: "next_pool", group: "next" },
  { id: "next_near", group: "next" },
  { id: "next_genetic", group: "next" },
  { id: "next_optimizer", group: "next" },
  { id: "next_manual", group: "next" },
  { id: "options", group: "options" },
  { id: "options_table", group: "options", table: true },
] as const;
export type CaseId = typeof CASES[number]["id"];
type CaseGroup = typeof CASES[number]["group"];
export const CASE_GROUPS: CaseGroup[] = ["start", "results", "next", "options"];
export const isTableCase = (id: CaseId): boolean => CASES.some((c) => c.id === id && "table" in c);

export interface SweepCase { id: CaseId; path: string; program: string; source: string }

/** Write the case fresh (round 1 again), open it - a study on Next runs, a table on Columns - and its checklist. */
export async function openCase(id: CaseId): Promise<void> {
  const r = await api.sweepCase(id);
  useApp.setState({ sweepCase: null, demoGuide: null });
  // SF-1b: the study in hand waits, whole - *Back to my study* stays in sight
  (await import("./studyStore")).putAside();
  if (isTableCase(id)) {
    const [{ useSweeps }, { openStudyPath }] = await Promise.all([import("./state"), import("./fileMenu")]);
    await openStudyPath(r.path);                      // its .svsweep: the table and its question (no tree yet)
    const err = useSweeps.getState().error;
    if (err) throw new Error(err);
    useApp.setState({ sweepCase: { id, path: r.path, program: r.program, source: r.source } });
    goFlow("columns");
    return;
  }
  requestStudy(r.path);
  if (!await studyOpened()) throw new Error("not opened");
  useApp.setState({ sweepCase: { id, path: r.path, program: r.program, source: r.source } });
  goFlow("next");
  // the rounds run in it before are in a copy of their own (an example never replaces work): said, with the way to them
  const before = r.kept;
  if (before) useApp.getState().toast({ kind: "info", ms: 20000, key: "sv-case-kept", text: translate(useApp.getState().lang, before.rounds === 1 ? "csKept1" : "csKept", { n: before.rounds }),
    action: { label: translate(useApp.getState().lang, "csKeptOpen"), run: () => requestStudy(before.path) } });
}
