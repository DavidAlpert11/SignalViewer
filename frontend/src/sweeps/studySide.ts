/* Data's start side: does the study have anything of its own to show there (components/sweeps/DataSide.tsx)? */
import { onStudy } from "./keptStudies";
import { useStudy, useSweeps } from "./state";
import { ownTable } from "./tableRoles";

/** Whether there is anything of the study's own to show there: several systems, a demo, a definition that is not the
 *  Columns step's (the open table is not the study's). */
export function useStudySide(): boolean {
  const study = useStudy();
  const common = useSweeps((s) => s.common);
  return useSweeps(onStudy) && (common.demo || (common.study?.tables.length ?? 0) > 1 || (!study && !!common.path) || (!!study && !ownTable(common.study, study)));
}

