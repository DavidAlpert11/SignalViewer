/* One way through every study (SF, owner 2026-12-23): 1 Columns and goal · 2 Run · 3 Data · 4 Results. A ready table has
   no Run (*Run more from the app...* adds it) and opens on Data. The steps are places, not a wizard: each can be pressed.
   Their ids are those of before ("next" is Run), as is what a study saves.
   A table's own steps (its saved `view.step` / `view.center`) and the study file's parts (`part`: its problem
   definition, the demo's About, the systems together, the runs) are two ways of saying where the user is; this
   file reads one step out of both and says what a click on a step changes. UI only: nothing here is saved. */
import { normCenter, normStep, type Center, type Step, type View } from "./model";
import type { Part } from "./state";

export type FlowStep = "data" | "columns" | "results" | "next";
export const FLOW: FlowStep[] = ["columns", "next", "data", "results"];
export const flowSteps = (run: boolean): FlowStep[] => (run ? FLOW : FLOW.filter((s) => s !== "next"));

/** Is there a Run step: a study that runs from the app has one; a ready table once it was asked for (`runStep`, or a
 *  view saved on it), also when a study was filled in from it (`ready`); recordings (FR5) have no runs to send. */
export function hasRun(a: { recordings: boolean; study: boolean; ready: boolean; part: Part; view?: { center: Center; runStep?: boolean } | null }): boolean {
  if (a.recordings) return false;
  return (a.study && !a.ready) || a.part === "run" || !!a.view?.runStep || (!!a.view && normCenter(a.view.center) === "next");
}

/** Where the area stands: the part shown, the active table's step (null: no table open), the study file. */
export interface FlowAt {
  part: Part;
  table: { step: Step; center: Center } | null;
  common: boolean;                 // a study file is open
  systems: number;                 // its tables (systems): two or more are a view of Results together
}

/** EV0b: the study file's parts that stand for a step with no table open - the study planned, no runs yet (or its
 *  tables not opened): Data says there are none, Columns is the definition (Set up) with the study's goal. */
export const PLAN_PARTS: Part[] = ["data", "setup", "results"];

export function flowStep(a: FlowAt): FlowStep {
  if (a.part === "run") return "next";               // a study file with no table open
  if (a.part === "setup") return "columns";          // EV0b: the definition is the Columns step
  if (a.part === "data" || a.part === "about") return "data";
  if (a.part === "together" || a.part === "results") return "results";
  if (a.table) {
    const s = normStep(a.table.step);
    if (s === "raw") return "data";
    if (s === "roles") return "columns";
    return normCenter(a.table.center) === "next" ? "next" : "results";
  }
  return a.common && a.systems > 1 ? "results" : "data";
}

/** What a click on a step changes (the part shown, the active table's view), or null: nothing open. A study file
 *  opens every step before it has data (EV0b): Columns defines it, Data and Results say what comes next. */
export function flowGo(a: FlowAt, to: FlowStep): { part: Part; view?: Partial<View> } | null {
  const off = a.table && normCenter(a.table.center) === "next" ? { center: "lines" as Center } : {};
  switch (to) {
    case "data": return a.table ? { part: "table", view: { step: "raw" } } : a.common ? { part: "data" } : null;
    case "columns": return a.table ? { part: "table", view: { step: "roles" } } : a.common ? { part: "setup" } : null;
    case "results": return a.table ? { part: "table", view: { step: "results", ...off } }
      : a.common ? { part: a.systems > 1 ? "together" : "results" } : null;
    // a table keeps its place in its own view (saved with it: it opens again on Next runs)
    case "next": return a.table ? { part: "table", view: { step: "results", center: "next" } } : a.common ? { part: "run" } : null;
  }
}
