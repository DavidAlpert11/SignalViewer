import { useState } from "react";
import { useApp } from "../store";
import { useT } from "../i18n";
import { Icon } from "../icons";
import { useEscape } from "./Overlays";

/** IV3: a list of files to tick, then one button (Make also for ▸ Chosen files…). What the list is for, its words and
 *  what runs on the ticked files come from the opener (ui state `pickFiles`). */
export default function PickFilesDialog() {
  const t = useT();
  const d = useApp((s) => s.pickFiles)!;
  const close = () => useApp.setState({ pickFiles: null });
  useEscape(close);
  const [sel, setSel] = useState<string[]>(d.checked);
  const toggle = (id: string) => setSel((s) => (s.includes(id) ? s.filter((x) => x !== id) : d.items.map((x) => x.id).filter((x) => s.includes(x) || x === id)));
  const ok = sel.length >= (d.min ?? 1);
  const go = () => { if (!ok) return; close(); d.run(sel); };
  return (
    <div className="scrim" onMouseDown={close}>
      <div className="dialog join-dialog pick-files" role="dialog" aria-label={d.title} onMouseDown={(e) => e.stopPropagation()}>
        <div className="dialog-head"><h2>{d.title}</h2>
          <button className="iconbtn" onClick={close} aria-label={t("close")}><Icon.X /></button></div>
        <div className="dialog-pad">
          {d.lead && <p className="hint">{d.lead}</p>}
          <div className="join-files" role="group" aria-label={d.title}>
            {d.items.map((x) => (
              <label key={x.id} className="join-file pick-file" data-id={x.id}>
                <input type="checkbox" checked={sel.includes(x.id)} disabled={x.disabled} onChange={() => toggle(x.id)} />
                <span className="run-name">{x.label}</span>
                {x.note && <span className="hint">{x.note}</span>}
              </label>
            ))}
          </div>
        </div>
        <div className="dialog-foot">
          <span style={{ flex: 1 }} />
          <button className="btn" onClick={close}>{t("cancel")}</button>
          <button className="btn primary pick-files-go" disabled={!ok} onClick={go}>{d.ok}</button>
        </div>
      </div>
    </div>
  );
}
