/* A line that works pasted over the open study: how it runs and its inputs are written into the study, whose goal,
   outputs and rounds stay (one Undo). Opened by a check's *Paste a command* (`pasteOpen`). */
import { useState } from "react";
import { useT } from "../../i18n";
import { Icon } from "../../icons";
import { useStudyPanel } from "../../sweeps/studyStore";
import { useEscape } from "../Overlays";
import { EMPTY_LINE } from "../../sweeps/startLine";
import LineRead from "./StartCommand";
import { Example } from "./Example";

export default function PasteCommand({ onClose }: { onClose: () => void }) {
  const t = useT();
  useEscape(onClose);
  const study = useStudyPanel((s) => s.study);
  const [text, setText] = useState(""), [line, setLine] = useState(EMPTY_LINE);
  if (!study) return null;
  return (
    <div className="scrim" onMouseDown={onClose}>
      <div className="dialog ss-paste-dialog" role="dialog" aria-label={t("ssRunPaste")} onMouseDown={(e) => e.stopPropagation()}>
        <div className="dialog-head"><h2>{t("ssRunPaste")}</h2><button className="iconbtn" onClick={onClose} aria-label={t("close")}><Icon.X /></button></div>
        <div className="dialog-pad sw-way">
          <textarea autoFocus className="su-in ss-line" dir="ltr" rows={2} value={text} spellCheck={false} aria-label={t("ssRunLabel")}
            onChange={(e) => { setLine((s) => ({ ...s, fixes: {}, later: false })); setText(e.target.value); }} />
          <Example say="line" field="command" text={t("ssRunPh")} always />
          {text.trim() && <LineRead text={text} state={line} setState={setLine} into={study} onDone={onClose} />}
        </div>
      </div>
    </div>
  );
}
