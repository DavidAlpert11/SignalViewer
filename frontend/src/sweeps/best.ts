/* SX6: the best set of an answer and what "Run near it" does - shared by Results' card and the Goal step's line. */
import { useSweeps, type Study } from "./state";
import { setColumns } from "./view";
import { goFlow } from "./goFlow";
import { editStudy, useStudyPanel } from "./studyStore";
import { setNext } from "./setup";

/** the set ranked first (-1: none is ranked - none holds, or no goal) */
export function bestIndex(study: Study): number {
  const rank = setColumns(study).get("#rank")?.values;
  let best = -1;
  if (rank) for (let i = 0; i < rank.length; i++) if (Number.isFinite(rank[i]) && (best < 0 || rank[i] < rank[best])) best = i;
  return best;
}

/** Run near it: a study run from the app - its next round chosen near the best; a table alone - Next runs' *Near the
 *  best* suggestions. Either way Next runs opens. */
export function runNear(study: Study): void {
  const file = useStudyPanel.getState().study;
  if (file) editStudy((s) => setNext(s, { strategy: "near" }));
  else useSweeps.getState().setView({ next: { ...(study.view.next ?? {}), kinds: ["best"] } });
  goFlow("next");
}

