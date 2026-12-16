import { useMemo, useState } from "react";
import { fileLabel, useApp } from "../store";
import { useT } from "../i18n";
import { Icon } from "../icons";
import { useEscape } from "./Overlays";
import MultiSignalPicker, { type MultiOption } from "./MultiSignalPicker";
import { COND, addStateRows, overviewRun, rowKey, stateChoices, stripHas, tabStripRuns } from "../stripRows";

/** MR5: the + of a strip (the overview strip's, the tab's *+ state*) and Ctrl+K - several states ticked at once, a row
 *  for each in one Undo. Text states first, then the numeric phases (a few whole numbers), then named conditions
 *  (the overview strip only). */
export default function StripPicker() {
  const t = useT();
  const strip = useApp((s) => s.stripPick);
  const runs = useApp((s) => s.runs);
  const ws = useApp((s) => s.ws);
  const close = () => useApp.setState({ stripPick: null });
  useEscape(close);
  const [chosen, setChosen] = useState<string[]>([]);
  const options = useMemo<MultiOption[]>(() => {
    if (!strip) return [];
    const has = stripHas(strip, ws);
    const kindWord = (k: "text" | "number") => t(k === "text" ? "mrsKindText" : "mrsKindNumber");
    if (strip === "overview") {
      const run = overviewRun(runs);
      const sigs = stateChoices(ws, run?.signals ?? []).filter((x) => !has.has(rowKey({ kind: "state", name: x.sig.name })))
        .map((x) => ({ id: x.sig.id, label: x.sig.name, group: kindWord(x.kind) }));
      const conds = (ws.conditions ?? []).filter((c) => !has.has(rowKey({ kind: "cond", id: c.id })))
        .map((c) => ({ id: COND + c.id, label: `⧉ ${c.name}`, group: t("mrsKindCond") }));
      return [...sigs, ...conds];
    }
    const recs = tabStripRuns(runs);
    const many = recs.length > 1;
    const all = recs.flatMap((r) => stateChoices(ws, r.signals).map((x) => ({ ...x, file: r.id })));
    // texts of every file first, then the numbers (stateChoices orders within one file)
    return [...all.filter((x) => x.kind === "text"), ...all.filter((x) => x.kind === "number")].filter((x) => !has.has(x.sig.id))
      .map((x) => ({ id: x.sig.id, label: x.sig.name, group: many ? `${kindWord(x.kind)} · ${fileLabel(runs, x.file)}` : kindWord(x.kind) }));
  }, [strip, runs, ws, t]);
  if (!strip) return null;
  const add = () => { const ids = chosen; close(); void addStateRows(strip, ids); };
  const title = t(strip === "overview" ? "mrsPickOverview" : "mrsPickTab");
  return (
    <div className="scrim" onMouseDown={close}>
      <div className={`dialog strip-pick strip-pick-${strip}`} role="dialog" aria-label={title} onMouseDown={(e) => e.stopPropagation()}>
        <div className="dialog-head"><h2>{title}</h2>
          <button className="iconbtn" onClick={close} aria-label={t("close")}><Icon.X /></button></div>
        <div className="dialog-pad">
          <p className="hint">{t("mrsPickHint")}</p>
          {options.length ? <MultiSignalPicker options={options} value={chosen} onChange={setChosen} />
            : <p className="hint strip-pick-none">{t("mrsNone")}</p>}
        </div>
        <div className="dialog-foot">
          <span style={{ flex: 1 }} />
          <button className="btn" onClick={close}>{t("cancel")}</button>
          <button className="btn primary strip-pick-go" disabled={!chosen.length} onClick={add}>{t("mrsAddN", { n: chosen.length })}</button>
        </div>
      </div>
    </div>
  );
}
