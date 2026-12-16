/* W10: Save / Don't save / Cancel when the app's window closes with unsaved work (unsaved.ts). */
import { useEffect, useState } from "react";
import { useT } from "../i18n";
import { saveSession } from "../files";
import { closeAnswered, closeAsk, closeCancelled, saveAll, unsavedParts } from "../unsaved";
import { useEscape } from "./Overlays";

export default function UnsavedDialog() {
  const t = useT();
  const [open, setOpen] = useState(closeAsk.open);
  useEffect(() => {
    const f = () => setOpen(closeAsk.open);
    closeAsk.listeners.add(f);
    return () => { closeAsk.listeners.delete(f); };
  }, []);
  useEscape(closeCancelled, open);
  if (!open) return null;
  const parts = unsavedParts();
  // COH-7: the session and any area's own unsaved work (a Sweeps study file)
  // UP4: the same answers when an update ends the app (unsaved.ts askBeforeEnding)
  const save = async () => { if (await saveAll(saveSession)) closeAnswered(); };
  return (
    <div className="scrim" onMouseDown={closeCancelled}>
      <div className="dialog small unsaved-dialog" role="alertdialog" aria-label={t("unsavedTitle")} onMouseDown={(e) => e.stopPropagation()}>
        <div className="dialog-head"><h2>{t("unsavedTitle")}</h2></div>
        <div className="dialog-pad">
          {parts.ws && <p className="confirm-text">{t("unsavedText")}</p>}
          {parts.others.map((x) => <p key={x} className="confirm-text">{x}</p>)}
        </div>
        <div className="dialog-foot unsaved-foot">
          <button className="btn outline discard" onClick={closeAnswered}>{t("unsavedDiscard")}</button>
          <button className="btn outline" autoFocus onClick={closeCancelled}>{t("cancel")}</button>
          <button className="btn primary" onClick={save}>{t("unsavedSave")}</button>
        </div>
      </div>
    </div>
  );
}
