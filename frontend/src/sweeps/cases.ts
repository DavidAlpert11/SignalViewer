/* SX8 (owner, 2026-12-13: "guide the user to pick an example for EACH case and see it work, so that later he can plug
   in his own case"): the guided examples of *Run from the app*. Each is the PID example with one choice changed
   (backend svcore/study_cases.py - the same ids, a backend test keeps the two lists equal), written fresh into a
   folder of its own; its checklist (CaseChecklist.tsx) says what to press, what to see, what it shows, and where the
   user's own program goes. UI only: the checklist is not saved. */
import { api } from "../api";
import { useApp } from "../store";
import { requestStudy } from "./studyOpen";
import { studyOpened } from "../templateExample";
import { goFlow } from "./goFlow";

/** The cases, by group (the order of the chooser). */
export const CASES = [
  { id: "one_at_a_time", group: "start" },
  { id: "parallel", group: "start" },
] as const;
export type CaseId = typeof CASES[number]["id"];
export type CaseGroup = typeof CASES[number]["group"];
export const CASE_GROUPS: CaseGroup[] = ["start"];

export interface SweepCase { id: CaseId; path: string; program: string; source: string }

/** Write the case fresh (round 1 again), open its study on Next runs, and its checklist beside it. */
export async function openCase(id: CaseId): Promise<void> {
  const r = await api.sweepCase(id);
  useApp.setState({ sweepCase: null, demoGuide: null });
  requestStudy(r.path);
  if (!await studyOpened()) throw new Error("not opened");
  useApp.setState({ sweepCase: { id, path: r.path, program: r.program, source: r.source } });
  goFlow("next");
}
