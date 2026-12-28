/* COH-7: the Sweeps area's work name in the top row, as Recordings' (TopBar WorkName): the study file's name with a
   dot while it has unsaved changes; a click saves it. Shown only while the study needs a file of its own - a single
   table is its own file and is autosaved. Loaded lazily with the area. */
import { onStudy } from "../../sweeps/keptStudies";
import { useT } from "../../i18n";
import { useSweeps } from "../../sweeps/state";
import { isUnsaved, studyFileName, studyNeedsFile } from "../../sweeps/studyStore";
import { saveStudyDialog } from "./StudyPanel";

export default function SweepsWorkName() {
  const t = useT();
  const common = useSweeps((s) => s.common);
  useSweeps((s) => s.studies.length);          // a second table makes the study need its file
  if (!useSweeps(onStudy) || !studyNeedsFile(common)) return null;      // (a table beside the study: its tab is its name)
  const unsaved = isUnsaved(common);
  const name = studyFileName(common) || t("wsUntitled");
  const tip = `${common.path || t("wsUntitled")}${unsaved ? ` · ${t("wsUnsaved")}` : ""}\n${t("swSaveStudyHint")}`;
  return (
    <><button className={`work-name sw-work-name${unsaved ? " unsaved" : ""}`} onClick={() => { void saveStudyDialog(t, false, true); }} title={tip}
      aria-label={`${name}${unsaved ? `, ${t("wsUnsaved")}` : ""} - ${t("swSaveStudyHint")}`}>
      <span className="work-name-text">{name}</span>{unsaved && <span className="work-dot" aria-hidden="true">●</span>}
    </button>
    <button className="btn ghost sm sw-save-as" title={t("swSaveStudyAs")} onClick={() => { void saveStudyDialog(t, true, true); }}>{t("swSaveAsShort")}</button></>
  );
}
