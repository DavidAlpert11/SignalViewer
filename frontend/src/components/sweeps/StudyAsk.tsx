/* SAVE-1: the dialog of sweeps/studyAsk.ts. */
import { useEffect, useState } from "react";
import { useT } from "../../i18n";
import { Icon } from "../../icons";
import { useStudyAsk, type Question } from "../../sweeps/studyAsk";
import { useEscape } from "../Overlays";

export default function StudyAsk() {
  const q = useStudyAsk((s) => s.q);
  return q ? <Ask key={q.title + q.text} q={q} /> : null;
}

function Ask({ q }: { q: Question }) {
  const t = useT();
  const [value, setValue] = useState(q.value);
  useEscape(() => q.resolve(null));
  useEffect(() => { document.querySelector<HTMLInputElement>(".sv-ask input:checked")?.focus(); }, []);
  return (
    <div className="scrim" onMouseDown={() => q.resolve(null)}>
      <form className="dialog sv-ask" role="dialog" aria-label={q.title} onMouseDown={(e) => e.stopPropagation()}
        onSubmit={(e) => { e.preventDefault(); q.resolve(value); }}>
        <div className="dialog-head"><h2>{q.title}</h2><button type="button" className="iconbtn" onClick={() => q.resolve(null)} aria-label={t("close")}><Icon.X /></button></div>
        <div className="dialog-body">
          <p>{q.text}</p>
          <div role="radiogroup" aria-label={q.title} className="sv-answers">
            {q.answers.map((a) => <label key={a.value} className={`sv-answer${value === a.value ? " on" : ""}`} data-answer={a.value}>
              <input type="radio" name="sv-answer" checked={value === a.value} onChange={() => setValue(a.value)} />
              <span><b>{a.label}</b><span className="hint">{a.what}</span></span>
            </label>)}
          </div>
          {q.note && <p className="hint sv-ask-note">{q.note}</p>}
        </div>
        <div className="dialog-foot"><span className="spacer" />
          <button type="button" className="btn outline" onClick={() => q.resolve(null)}>{t("cancel")}</button>
          <button type="submit" className="btn primary sv-ask-ok">{q.ok}</button></div>
      </form>
    </div>
  );
}
