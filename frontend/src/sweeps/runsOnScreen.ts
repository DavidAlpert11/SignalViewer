/* A line (a point) per run (1.29): every run up to the Settings cap, else what stands for all of them (density, or a
   sample of those the brush keeps) - asked again when the brush, the open set, the cap or a column chosen that the page
   does not have yet change, once it rests. Data's plot and Results' charts both draw them. */
import { useEffect } from "react";
import { useApp } from "../store";
import { drawOf, useSweeps, type Study } from "./state";

export function useRunsOnScreen(study: Study) {
  const cap = useApp((s) => s.sweepLines), over = useApp((s) => s.sweepOver);
  const runs = study.view.mode === "runs" ? study.answer?.runs : undefined;
  const partial = !!(runs?.sampled || runs?.density);               // not every run is a line on the page
  const want = runs ? drawOf(study) : null, wantKey = want?.key ?? "";
  const lacks = !!want?.columns.some((c) => !runs!.columns.some((x) => x.name === c));
  useEffect(() => {
    if (!runs || runs.selKey === wantKey || (!partial && runs.cap === cap && !lacks)) return;
    const h = window.setTimeout(() => useSweeps.getState().refreshRuns(), 250);
    return () => window.clearTimeout(h);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [wantKey, runs, cap, over]);
  return { runs, partial, wantKey };
}
