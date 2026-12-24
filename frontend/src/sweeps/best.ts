/* SX6: the best set of an answer, and the ways from it - Data, the next round. */
import { onStudy } from "./keptStudies";
import { useSweeps, type Study } from "./state";
import { scopeMask, setColumns, showMask } from "./view";
import { goFlow } from "./goFlow";
import { editStudy, useStudyPanel } from "./studyStore";
import { setNext } from "./setup";
import { aroundBest } from "./around";
import { writeEdits } from "./runEdits";

/** the set ranked first (-1: none is ranked - none holds, or no goal) */
export function bestIndex(study: Study): number {
  // ★ is the server's; the first of the ranking is not it when nothing ran in every scenario
  const star = study.answer?.counts.star;
  if (star !== undefined) return star ?? -1;
  const rank = setColumns(study).get("#rank")?.values;
  let best = -1;
  if (rank) for (let i = 0; i < rank.length; i++) if (Number.isFinite(rank[i]) && (best < 0 || rank[i] < rank[best])) best = i;
  return best;
}

/** *Show in Data*: this set's line in front - a line per combination, itself among those shown. */
export function showInData(study: Study, set: number): void {
  const st = useSweeps.getState(), show = showMask(study), scope = scopeMask(study);
  if (scope && !scope[set]) st.restore(true);                       // an Exclude (or a Keep) of before took it off
  st.setView({ mode: "sets", pinned: set, ...(show && !show[set] ? { show: "all" } : {}) });
  goFlow("data");
}

/** *Run the 184 left* (T2): the typed combinations no round was sent for, as the next round; Run opens - on the
 *  whole of it: ticks and changes made to a list before are not taken along (the number on the button is what runs). */
export function runLeft(): void {
  editStudy((s) => setNext(aroundBest(writeEdits(s, null), false), { strategy: "left" }));
  goFlow("next");
}

/** Run near it: a study run from the app - its next round chosen near the best; a table alone - Next runs' *Near the
 *  best* suggestions. Either way Next runs opens. of (*Look closer around ★ / ✓*): around the best, or that combination, only (W4). */
export function runNear(study: Study, of?: "best" | Record<string, string | number>): void {
  const file = onStudy(useSweeps.getState()) ? useStudyPanel.getState().study : null;
  // (the table's own names of the inputs -> the study's)
  const names = file?.tables.find((x) => x.id === study.studyTable)?.rename as Record<string, string> | undefined;
  const whose = of && of !== "best" ? Object.fromEntries(Object.entries(of).map(([k, v]) => [names?.[k] ?? k, v])) : of;
  if (file) editStudy((s) => aroundBest(setNext(writeEdits(s, null), { strategy: "near" }), whose ?? false));
  else useSweeps.getState().setView({ next: { ...(study.view.next ?? {}), kinds: ["best"] } });
  goFlow("next");
}
