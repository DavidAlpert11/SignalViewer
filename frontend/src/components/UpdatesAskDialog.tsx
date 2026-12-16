/* UP3: the first-start question - how should Signal Viewer look for new versions? Asked once per user (also after an
   upgrade from a version without it); closing it without answering keeps the default (*In a folder*) and it is not
   asked again. The same choices are in Settings ▸ Updates later. */
import { useState } from "react";
import type { UpdatesMode } from "../api";
import { useT } from "../i18n";
import { useApp } from "../store";
import { answerQuestion } from "../updates";
import { useEscape } from "./Overlays";
import { UpdateChoices, useOnlineOff } from "./UpdatesSection";

export default function UpdatesAskDialog() {
  const t = useT();
  const s = useApp((x) => x.upgState);
  const [mode, setMode] = useState<UpdatesMode>(s?.settings.mode ?? "folder");
  const [folder, setFolder] = useState(s?.settings.folder || s?.suggestedFolder || "");
  const onlineOff = useOnlineOff(s);
  const ok = () => { void answerQuestion(mode, folder.trim()); };
  const close = () => { void answerQuestion("folder", folder.trim()); };     // closing = the default
  useEscape(close, true);
  return (
    <div className="scrim" onMouseDown={close}>
      <div className="dialog small upg-ask" role="dialog" aria-label={t("upgAskTitle")} onMouseDown={(e) => e.stopPropagation()}>
        <div className="dialog-head"><h2>{t("upgAskTitle")}</h2></div>
        <div className="dialog-pad">
          <UpdateChoices name="upg-ask-mode" mode={mode} folder={folder} onMode={setMode} onFolder={setFolder} onFolderDone={() => {}} onlineOff={onlineOff} />
          <p className="hint">{t("upgAskText")}</p>
        </div>
        <div className="dialog-foot">
          <button className="btn primary upg-ask-ok" autoFocus onClick={ok}>{t("upgAskOk")}</button>
        </div>
      </div>
    </div>
  );
}
