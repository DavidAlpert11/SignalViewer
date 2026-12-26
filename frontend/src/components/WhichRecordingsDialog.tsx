import { joined, marked } from "../i18n/drawn";
import { useEffect, useMemo, useRef, useState } from "react";
import { fileLabel, useApp } from "../store";
import { useT } from "../i18n";
import { Icon } from "../icons";
import { askJoin, joinCandidates, type JoinSet } from "../recGroups";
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
  // a recording joined while the dialog is open (its Join offer) stands in for its files
  const recs = useMemo(() => listRecordings(runs).filter((r) => q?.candidates.includes(r.id) || r.members.some((m) => q?.candidates.includes(m))), [runs, q]);
  const cands = recs.map((r) => r.id);
  // MR6: open files that look like one recording but are not joined - Join in one click (as in What changed?)
  const [joinSets, setJoinSets] = useState<JoinSet[]>([]);
  const membersKey = recs.flatMap((r) => r.members).join(",");
  useEffect(() => {
    let gone = false;
    setJoinSets([]);
    if (q && membersKey) joinCandidates(membersKey.split(",")).then((sets) => { if (!gone) setJoinSets(sets); });
    return () => { gone = true; };
  }, [q, membersKey]);
  const init = useMemo(() => initialChoice(runs, cands, q?.preselect, last),
    // the first state only: what the dialog opened with
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [q]);
  const [mode, setMode] = useState(init.mode);
  const [picked, setPicked] = useState<string[]>(init.picked);
  const [layout, setLayout] = useState<RecordingChoice["layout"]>(init.layout);
  /* the dialog takes the focus, not its Open button: the Enter that started the automation (Ctrl+K) would otherwise
     reach the button just focused and answer at once; Enter in the dialog answers (onKeyDown) */
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => { if (q) box.current?.focus(); }, [q]);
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
      <div ref={box} tabIndex={-1} className="dialog small which-rec" role="dialog" aria-label={title} onMouseDown={(e) => e.stopPropagation()}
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
          {joinSets.length > 0 && (
            <p className="hint which-rec-join">{t("mrrJoinHint", { files: joined(joinSets.flatMap((j) => j.ids).map((id) => marked`\u2068${fileLabel(runs, id)}\u2069`), ", ") })}{" "}
              <button className="btn outline sm which-rec-join-btn" onClick={() => { askJoin(joinSets); setJoinSets([]); }}>{t("mrwJoin")}</button></p>
          )}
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
          <button className="btn primary which-rec-ok" disabled={!chosen.length} onClick={ok}>{t("mrrOpen")}</button>
        </div>
      </div>
    </div>
  );
}
