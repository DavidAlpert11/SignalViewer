/* The study's name in the Sweeps area's top row, and beside it *Save* with its state in words and *Save as…* (COH-7,
   SWP-3): a study run from the app is its study file, a table alone its .svsweep. A press on the name renames. Loaded
   lazily with the area. */
import { useEffect } from "react";
import { useApp } from "../../store";
import { notify } from "../../sweeps/notify";
import { useT } from "../../i18n";
import { saveStudy, saveStudyAsNew, savesStudyFile } from "../../sweeps/fileMenu";
import { saveSaid, type Saving } from "../../sweeps/saveState";
import { fileSig, useSweeps } from "../../sweeps/state";
import { editStudy, isUnsaved, studyFileName } from "../../sweeps/studyStore";
import { prompt } from "../Overlays";

const stem = (s: string) => s.replace(/\.[a-z0-9]{2,8}$/i, "");

let saidBecame = false;

export default function SweepsWorkName() {
  const t = useT(), lang = useApp((s) => s.lang);
  const st = useSweeps();
  const table = st.studies[st.active], c = st.common;
  const whole = savesStudyFile(st);
  // B4: a second table makes a saved view into a study with a file of its own - said once
  const became = whole && !c.demo && !c.path && st.studies.length > 1 && st.studies.some((s) => s.file);
  useEffect(() => { if (became && !saidBecame) { saidBecame = true; notify(t("svBecame"), "info", 15000); } }, [became, t]);
  if (whole ? c.demo : !table) return null;
  const name = whole ? c.study?.name || studyFileName(c) || t("wsUntitled") : table!.savedAs || stem(table!.name);
  const saving: Saving = whole ? { file: !!c.path, changed: isUnsaved(c), at: c.savedAt }
    : { file: !!table!.file, changed: !!table!.file && table!.file.sig !== fileSig(table!), at: table!.file?.at };
  const said = saveSaid(saving, lang), words = t(said.key, { time: said.time });
  const path = whole ? c.path : table!.file?.path;
  const rename = async () => {
    const next = (await prompt(t("svRename"), t("svName"), name))?.trim();
    if (!next || next === name) return;
    if (whole) editStudy((s) => ({ ...s, name: next }));
    else useSweeps.setState((x) => ({ studies: x.studies.map((s) => (s.tableId === table!.tableId ? { ...s, savedAs: next } : s)) }));
  };
  return (
    <>
      <button className={`work-name sw-work-name${said.unsaved ? " unsaved" : ""}`} onClick={() => { void rename(); }} title={`${name}\n${t(whole ? "svKindStudy" : "svKindView")}\n${path || t("wsUntitled")}\n${t("svRenameHint")}`}
        aria-label={`${name} - ${t("svRenameHint")}`}>
        <span className="work-name-text">{name}</span>{said.unsaved && <span className="work-dot" aria-hidden="true">●</span>}
      </button>
      <button className="btn outline sm sw-save" title={t("svSaveTip")} onClick={() => { void saveStudy(t); }}>{t("svSave")}</button>
      <span className={`sw-save-state${said.unsaved ? " unsaved" : ""}`} role="status">{words}</span>
      <button className="btn ghost sm sw-save-as" title={t("swSaveStudyAs")} onClick={() => { void saveStudyAsNew(t); }}>{t("swSaveAsShort")}</button>
    </>
  );
}
