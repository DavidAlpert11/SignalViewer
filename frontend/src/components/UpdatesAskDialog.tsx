/* UP3: the first-start question - how should Signal Viewer look for new versions? Asked once per user (also after an
   upgrade from a version without it); closing it without answering keeps the default (*In a folder*) and it is not
   asked again. The same choices are in Settings ▸ Updates later. */
import { useEffect, useRef, useState } from "react";
import type { UpdatesMode } from "../api";
import { useT } from "../i18n";
import { useApp } from "../store";
import { answerQuestion, useOnlineOff } from "../updates";
import { useEscape } from "./Overlays";
import { UpdateChoices } from "./UpdatesSection";

export default function UpdatesAskDialog() {
  const t = useT();
  const s = useApp((x) => x.upgState);
  // a pip install has no folder: online or not at all, and not online unless chosen
  const pip = s?.kind === "pip";
  const [mode, setMode] = useState<UpdatesMode>(pip && s?.settings.mode !== "folder+online" ? "off" : s?.settings.mode ?? "folder");
  const known = s?.settings.folder || s?.suggestedFolder || "";
  const [folder, setFolder] = useState(known);
  // the server finds its suggestion in the background: filled in when it arrives, unless the user typed there already
  const typed = useRef(false);
  useEffect(() => { if (known && !typed.current) setFolder(known); }, [known]);
  const type = (f: string) => { typed.current = true; setFolder(f); };
  // nothing typed and nothing suggested yet: no folder saved, so the suggestion found later still counts
  const chosen = () => (typed.current || folder.trim() ? folder.trim() : undefined);
  const onlineOff = useOnlineOff(s);
  const ok = () => { void answerQuestion(mode, chosen()); };
  const close = () => { void answerQuestion(pip ? "off" : "folder", chosen()); };     // closing = the default
  useEscape(close, true);
  return (
    <div className="scrim" onMouseDown={close}>
      <div className="dialog small upg-ask" role="dialog" aria-label={t("upgAskTitle")} onMouseDown={(e) => e.stopPropagation()}>
        <div className="dialog-head"><h2>{t("upgAskTitle")}</h2></div>
        <div className="dialog-pad">
          <UpdateChoices name="upg-ask-mode" mode={mode} folder={folder} onMode={setMode} onFolder={type} onFolderDone={() => {}} onlineOff={onlineOff} pip={pip} />
          <p className="hint">{t("upgAskText")}</p>
        </div>
        <div className="dialog-foot">
          <button className="btn primary upg-ask-ok" autoFocus onClick={ok}>{t("upgAskOk")}</button>
        </div>
      </div>
    </div>
  );
}
