import { useMemo, useState } from "react";
import { useApp } from "../store";
import { useT } from "../i18n";
import { Icon } from "../icons";
import { listRecordings } from "../recordings";
import { tagStyle } from "../tagInk";
import { answerRecordings, chosenOf, initialChoice, recordingTag, thisRecording, type RecordingChoice } from "../whichRecordings";
import { useEscape } from "./Overlays";

/** MR8: *On which recordings? / How?* - the one question of every automation that binds a file (whichRecordings.ts).
 *  ◉ this one ○ chosen ☐A ☐B ○ all that fit; ◉ a tab for each ○ together in one tab. */
export default function WhichRecordingsDialog() {
  const q = useApp((s) => s.whichRec);
  const runs = useApp((s) => s.runs);
  const last = useApp((s) => s.whichRecLast);
  const t = useT();
  const cancel = () => answerRecordings(null);
  useEscape(cancel, !!q);
  const recs = useMemo(() => listRecordings(runs).filter((r) => q?.candidates.includes(r.id)), [runs, q]);
  const cands = recs.map((r) => r.id);
  const init = useMemo(() => initialChoice(runs, cands, q?.preselect, last),
    // the first state only: what the dialog opened with
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [q]);
  const [mode, setMode] = useState(init.mode);
  const [picked, setPicked] = useState<string[]>(init.picked);
  const [layout, setLayout] = useState<RecordingChoice["layout"]>(init.layout);
  if (!q) return null;
  const one = thisRecording(runs, cands, q.preselect);
  const oneRec = recs.find((r) => r.id === one);
  const chosen = chosenOf(mode, picked, cands, one);
  const ok = () => { if (chosen.length) answerRecordings({ recordings: chosen, layout: chosen.length > 1 ? layout : "tabs" }); };
  const tag = (id: string) => {
    const r = recs.find((x) => x.id === id);
    return <span className="file-tag" style={tagStyle(r?.color)}>{recordingTag(r)}</span>;
  };
  const title = t("mrrTitle");
  return (
    <div className="scrim" onMouseDown={cancel}>
      <div className="dialog small which-rec" role="dialog" aria-label={title} onMouseDown={(e) => e.stopPropagation()}
        onKeyDown={(e) => { if (e.key === "Enter" && chosen.length) ok(); }}>
        <div className="dialog-head"><h2>{title}</h2><button className="iconbtn" onClick={cancel} aria-label={t("close")}><Icon.X /></button></div>
        <div className="dialog-pad">
          <fieldset className="sw-mode which-rec-which">
            <legend>{t("mrrWhich")}</legend>
            <label className="which-rec-this"><input type="radio" name="wr-which" checked={mode === "this"} onChange={() => setMode("this")} />
              {t("mrrThis")} {tag(one)} <span className="hint">{oneRec?.label}</span></label>
            <label className="which-rec-chosen"><input type="radio" name="wr-which" checked={mode === "chosen"} onChange={() => setMode("chosen")} />
              {t("mrrChosen")}</label>
            <div className="which-rec-list">
              {recs.map((r) => (
                <label key={r.id} data-rec={r.id}>
                  <input type="checkbox" checked={mode === "chosen" ? picked.includes(r.id) : chosen.includes(r.id)} onChange={(ev) => {
                    // ticking a box is choosing: start from what is shown now
                    const base = mode === "chosen" ? picked : chosen;
                    setPicked(ev.target.checked ? [...base, r.id] : base.filter((x) => x !== r.id));
                    setMode("chosen");
                  }} />
                  {tag(r.id)} <span>{r.label}</span>
                </label>
              ))}
            </div>
            <label className="which-rec-all"><input type="radio" name="wr-which" checked={mode === "all"} onChange={() => setMode("all")} />
              {t("mrrAll", { n: cands.length })}</label>
          </fieldset>
          <fieldset className="sw-mode which-rec-how" disabled={chosen.length < 2}>
            <legend>{t("mrrHow")}</legend>
            <label className="which-rec-tabs"><input type="radio" name="wr-how" checked={layout === "tabs"} onChange={() => setLayout("tabs")} />
              {t("mrrTabs")}</label>
            <label className="which-rec-together"><input type="radio" name="wr-how" checked={layout === "together"} onChange={() => setLayout("together")} />
              {t("mrrTogether")}</label>
          </fieldset>
        </div>
        <div className="dialog-foot"><span className="spacer" />
          <button className="btn outline" onClick={cancel}>{t("cancel")}</button>
          <button className="btn primary which-rec-ok" autoFocus disabled={!chosen.length} onClick={ok}>{t("mrrOpen")}</button>
        </div>
      </div>
    </div>
  );
}
