/* The name of the study (or the table) a recording was opened from - loaded only when one is (folderSummary.ts). */
import { useSweeps } from "./state";
import { studyFileName, useStudyPanel } from "./studyStore";

export function studyLabel(): string {
  const c = useStudyPanel.getState(), s = useSweeps.getState();
  return (c.open && (c.study?.name || studyFileName(c))) || s.studies[s.active]?.name || "";
}
