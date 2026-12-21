/* The rows a Sweeps chart pane draws: the sets (or runs) on screen - the scope, its group - and the brush's mask
   over them. Shared by the Desk's panes (Desk.tsx, ContourPane.tsx). */
import { useMemo } from "react";
import type { Study } from "./state";
import { modeKeep } from "./tabs";
import { groupRows, scopedColumns } from "./view";

/** The sets on screen (scope, hidden groups) and the brush's mask over them. */
export function useRows(study: Study, group?: string) {
  const { cols, n, index } = useMemo(() => scopedColumns(study), [study]);
  const inGroup = useMemo(() => groupRows(study, group, cols, n, index), [cols, study, n, group, index]);
  const kept = useMemo(() => {
    const k = modeKeep(study, cols, n, index), g = inGroup;
    if (g) for (let r = 0; r < n; r++) k[r] &= g[r];
    return k;
  }, [cols, study, n, index, inGroup]);
  return { cols, n, kept, index, inGroup };
}

