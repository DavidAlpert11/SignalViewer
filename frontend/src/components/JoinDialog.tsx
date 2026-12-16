import { useEffect, useState } from "react";
import { api } from "../api";
import { fileLabel, useApp } from "../store";
import { useT } from "../i18n";
import { Icon } from "../icons";
import { useEscape } from "./Overlays";
import { joinRuns } from "../recGroups";

/** RG3: join open files into one recording - the files that look like one with the file the menu was opened on are
 *  ticked (GET /api/groups/suggest), the user ticks the rest and names it. */
export default function JoinDialog() {
  const t = useT();
  const runs = useApp((s) => s.runs);
  const from = useApp((s) => s.joinFor);
  const close = () => useApp.setState({ joinFor: null });
  useEscape(close);
  const files = runs.filter((r) => r.format !== "derived" && r.format !== "group");
  const [sel, setSel] = useState<string[]>(from ? [from] : []);
  const [name, setName] = useState("");
  useEffect(() => {
    let gone = false;
    api.groupsSuggest().then((r) => {
      if (gone) return;
      const g = r.groups.find((x) => !from || x.ids.includes(from)) ?? null;
      if (g) { setSel(g.ids); setName(g.name); }
    }).catch(() => {});
    return () => { gone = true; };
  }, [from]);
  const toggle = (id: string) => setSel((s) => (s.includes(id) ? s.filter((x) => x !== id) : [...files.map((f) => f.id).filter((x) => s.includes(x) || x === id)]));
  const ok = sel.length >= 2;
  const join = () => {
    if (!ok) return;
    joinRuns(sel, name || fileLabel(runs, sel[0]));
    close();
  };
  return (
    <div className="scrim" onMouseDown={close}>
      <div className="dialog join-dialog" role="dialog" aria-label={t("rgTitle")} onMouseDown={(e) => e.stopPropagation()}>
        <div className="dialog-head"><h2>{t("rgTitle")}</h2>
          <button className="iconbtn" onClick={close} aria-label={t("close")}><Icon.X /></button></div>
        <div className="dialog-pad">
          <p className="hint">{t("rgExplain")}</p>
          <label className="afield"><span>{t("rgName")}</span>
            <input value={name} onChange={(e) => setName(e.target.value)} placeholder={sel.length ? fileLabel(runs, sel[0]) : ""} data-testid="join-name" /></label>
          <div className="join-files" role="group" aria-label={t("rgFiles")}>
            {files.map((r) => (
              <label key={r.id} className="join-file">
                <input type="checkbox" checked={sel.includes(r.id)} onChange={() => toggle(r.id)} />
                <span className="run-name">{fileLabel(runs, r.id)}</span>
                <span className="hint">{t("nSignals", { n: r.signals.length })}</span>
              </label>
            ))}
          </div>
        </div>
        <div className="dialog-foot">
          {!ok && <span className="hint">{t("rgNeedTwo")}</span>}
          <span style={{ flex: 1 }} />
          <button className="btn" onClick={close}>{t("cancel")}</button>
          <button className="btn primary" disabled={!ok} onClick={join} data-testid="join-go">{t("rgJoinN", { n: sel.length })}</button>
        </div>
      </div>
    </div>
  );
}
