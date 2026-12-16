/* RE2: the Report screen's library of ready-made parts and ready reports (reportReady.ts) - by category, each part
   a click (or a drag) into the text where the cursor is; the reference object and the baseline file guessed and
   changeable; the user's own report templates kept and offered again. */
import { useEffect, useState } from "react";
import { api, type ReportScan } from "../api";
import { pickPath, useApp } from "../store";
import { useT } from "../i18n";
import { prompt } from "./Overlays";
import { sweepForReport } from "../reportDoc";
import { mapKinds } from "../mapProfile";
import { deleteMyPart, mapProfile, deleteMyReport, mergeLibrary, myParts, myReports, onMyReports, saveMyPart, type MyPart, partCategories, readyReports, saveMyReport, type Choice, type MyReport, type ReadyReport } from "../reportReady";

export default function ReportParts({ block, ready, text, selected }: { block: (s: string) => void; ready: (s: string) => void; text: string;
  /** the text selected in the editor now ("" when none) - what *Save as my part* keeps */
  selected: () => string }) {
  const t = useT();
  const lang = useApp((s) => s.ws.report?.lang ?? s.lang);
  const appLang = useApp((s) => s.lang);
  const allConditions = useApp((s) => s.ws.conditions);
  const version = useApp((s) => s.runs.map((r) => r.id + ":" + (r.version ?? "")).join(","));
  const notes = useApp((s) => (s.ws.notes ?? []).length > 0);
  const [scan, setScan] = useState<ReportScan | null>(null);
  const [choice, setChoice] = useState<Choice>({});
  const diffTop = useApp((s) => s.diffTop);
  const diffSmall = useApp((s) => s.diffSmall);
  const [mine, setMine] = useState<MyReport[]>(myReports);
  const [own, setOwn] = useState<MyPart[]>(myParts);
  const streamsKey = useApp((s) => JSON.stringify(s.ws.messageStreams ?? []));
  useEffect(() => onMyReports(() => setMine(myReports())), []);
  useEffect(() => {
    let gone = false;
    api.reportParts(undefined, useApp.getState().ws.messageStreams).then((r) => { if (!gone) setScan(r); }).catch(() => { if (!gone) setScan(null); });
    return () => { gone = true; };
  }, [version, streamsKey]);
  // TM0: the ready reports and their texts come from the server (one builder with the command line)
  const [readyList, setReady] = useState<ReadyReport[]>([]);
  // TM4: the kinds the map's objects were set to choose the ready report's profile
  const kindsKey = useApp((s) => JSON.stringify(mapKinds(s.ws.tabs)));
  const readyChoice: Choice = { ...choice, top: choice.top ?? diffTop, small: choice.small ?? diffSmall, sweeps: sweepForReport()?.names() ?? [],
    profile: mapProfile(JSON.parse(kindsKey) as string[]) };
  const readyKey = JSON.stringify([readyChoice, lang, notes]);
  useEffect(() => {
    if (!scan) return;
    let gone = false;
    readyReports(scan, lang, JSON.parse(readyKey)[0] as Choice, notes).then((r) => { if (!gone) setReady(r); }).catch(() => { if (!gone) setReady([]); });
    return () => { gone = true; };
  }, [scan, readyKey]); // eslint-disable-line react-hooks/exhaustive-deps
  if (!scan) return null;
  const item = (label: string, insert: string, title?: string, run?: () => void) => (
    <button key={label + insert} className="rd-lib-item" title={title ?? insert} draggable
      onDragStart={(e) => { e.dataTransfer.setData("application/x-sv-report", insert); e.dataTransfer.setData("text/plain", insert); }}
      onClick={run ?? (() => block(insert))}>{label}</button>
  );
  const save = async () => {
    const name = await prompt(t("rpSaveMine"), t("rpSaveMineAsk"), "");
    if (!name?.trim()) return;
    setMine(saveMyReport(name.trim(), text));
    useApp.getState().toast({ kind: "info", text: t("rpSavedMine", { name: name.trim() }) });
  };
  const savePart = async () => {
    const sel = selected().trim();
    if (!sel) { useApp.getState().toast({ kind: "error", text: t("rpMyPartNoSel") }); return; }
    const name = await prompt(t("rpMyPartSave"), t("rpMyPartAsk"), sel.split("\n")[0].replace(/^#+\s*/, "").slice(0, 40));
    if (!name?.trim()) return;
    setOwn(saveMyPart(name.trim(), sel));
    useApp.getState().toast({ kind: "info", text: t("rpMyPartSaved", { name: name.trim() }) });
  };
  // REV B1: my templates and parts to a file (to send a colleague) and back
  const exportLib = async () => {
    if (!mine.length && !own.length) { useApp.getState().toast({ kind: "error", text: t("rpLibEmpty") }); return; }
    const path = await pickPath({ mode: "save", title: t("rpLibExport"), exts: [".json"], defaultName: "report_library.json" });
    if (!path) return;
    try {
      const r = await api.exportReportLibrary(path, mine, own);
      useApp.getState().toast({ kind: "info", text: t("rpLibExported", { n: r.reports, m: r.parts, path: r.path }) });
    } catch (e) { useApp.getState().toast({ kind: "error", text: String((e as Error).message) }); }
  };
  const importLib = async () => {
    const path = await pickPath({ mode: "open", title: t("rpLibImport"), exts: [".json"] });
    if (!path) return;
    try {
      const r = await api.importReportLibrary(path);
      const n = mergeLibrary(r.reports, r.parts);
      setMine(myReports()); setOwn(myParts());
      useApp.getState().toast({ kind: "info", text: t("rpLibImported", { n: n.reports, m: n.parts }) });
    } catch (e) { useApp.getState().toast({ kind: "error", text: String((e as Error).message) }); }
  };
  // TR18: the differences' top N and tolerance - Settings' defaults, changed here for this report
  const conditions = (allConditions ?? []).filter((c) => !c.combine);
  const top = choice.top ?? diffTop, small = choice.small ?? diffSmall;
  const cats = partCategories(scan, lang, { ...choice, top, small, sweep: sweepForReport()?.name() || null, conditions });
  return (
    <div className="rd-parts">
      <h3 className="eyebrow">{t("rpReady")}</h3>
      {/* review D-8: in a report of the other language the parts below are in its words, by design - said, so it does
          not look untranslated */}
      {lang !== appLang && <p className="hint rd-lang-hint">{t("rpLangHint", { lang: lang === "he" ? "עברית" : "English" })}</p>}
      <div className="rd-lib-tab rd-ready">
        {readyList.map((r) => item(r.label, r.text, r.hint, () => ready(r.text)))}
        {mine.map((m) => (
          <span key={m.name} className="rd-mine">
            {item("★ " + m.name, m.text, t("rpMineHint"), () => ready(m.text))}
            <button className="iconbtn rd-mine-del" title={t("rpMineDelete")} aria-label={t("rpMineDelete")} onClick={() => setMine(deleteMyReport(m.name))}>×</button>
          </span>
        ))}
        <button className="btn outline rd-save-mine" onClick={save}>{t("rpSaveMine")}</button>
        {(scan.chain ?? []).length >= 2 && (
          <fieldset className="rd-flights" title={t("rpFlightsPickHint")}>
            <legend className="hint">{t("rpFlightsPick").replace(/\*/g, "")}</legend>
            {(scan.chain ?? []).map((f) => {
              const on = !choice.flights || choice.flights.includes(f);
              return (
                <label key={f}><input type="checkbox" checked={on} data-flight={f}
                  onChange={() => {
                    const cur = choice.flights ?? scan.chain ?? [];
                    const next = on ? cur.filter((x) => x !== f) : [...cur, f];
                    if (next.length) setChoice({ ...choice, flights: next.length === (scan.chain ?? []).length ? undefined : next });
                  }} /> {f}</label>
              );
            })}
          </fieldset>
        )}
        <span className="rd-lib-file">
          <button className="btn ghost sm rd-lib-export" title={t("rpLibExportHint")} onClick={exportLib}>{t("rpLibExport")}</button>
          <button className="btn ghost sm rd-lib-import" title={t("rpLibImportHint")} onClick={importLib}>{t("rpLibImport")}</button>
        </span>
      </div>
      <h3 className="eyebrow">{t("rpParts")}</h3>
      {cats.map((c) => (
        <details key={c.id} className={`rd-cat rd-cat-${c.id}`} open={!c.empty}>
          <summary><b>{c.title}</b>{c.found && <span className="hint"> · {c.found}</span>}</summary>
          {c.id === "navigation" && scan.objects.length >= 2 && (
            <label className="afield rd-choice"><span>{t("rpReference")}</span>
              <select value={choice.reference ?? scan.reference ?? ""} onChange={(e) => setChoice({ ...choice, reference: e.target.value })}>
                {scan.objects.map((o) => <option key={o.name} value={o.name}>{o.name} ({o.cls}){o.name === scan.reference ? ` - ${t("rpGuessed")}` : ""}</option>)}
              </select></label>
          )}
          {c.id === "compare" && scan.files.length >= 2 && (
            <label className="afield rd-choice"><span>{t("rpBaseline")}</span>
              <select value={choice.base ?? scan.base ?? scan.files[0].name} onChange={(e) => setChoice({ ...choice, base: e.target.value })}>
                {scan.files.map((f) => <option key={f.id} value={f.name}>{f.name}{f.name === scan.base ? ` - ${t("rpGuessed")}` : ""}</option>)}
              </select></label>
          )}
          {c.id === "compare" && scan.files.length >= 2 && (
            <div className="rd-diff-opts">
              <label className="afield rd-choice rd-diff-top" title={t("rpDiffTopHint")}><span>{t("rpDiffTopN")}</span>
                <input type="number" min={1} max={100} step={1} value={top}
                  onChange={(e) => { const v = Number(e.target.value); if (Number.isInteger(v) && v >= 1 && v <= 100) setChoice({ ...choice, top: v }); }} /></label>
              <label className="afield rd-choice rd-diff-small" title={t("rpDiffSmallHint")}><span>{t("rpDiffSmall")}</span>
                <input type="number" min={0.1} max={100} step={0.5} value={small}
                  onChange={(e) => { const v = Number(e.target.value); if (Number.isFinite(v) && v > 0 && v <= 100) setChoice({ ...choice, small: v }); }} /></label>
            </div>
          )}
          {c.empty ? <p className="hint">{c.empty}</p> : <div className="rd-lib-tab">{c.parts.map((p) => item(p.label, p.insert, p.title))}</div>}
        </details>
      ))}
      <details className="rd-cat rd-cat-mine" open>
        <summary><b>{t("rpMyParts")}</b>{own.length > 0 && <span className="hint"> · {own.length}</span>}</summary>
        {own.length === 0 && <p className="hint" title={t("rpMyPartsEmpty")}>{t("rpMyPartsEmptyShort")}</p>}
        <div className="rd-lib-tab">
          {own.map((m) => (
            <span key={m.name} className="rd-mine">
              {item(m.name, m.text, m.text.slice(0, 300))}
              <button className="iconbtn rd-mine-del" title={t("rpMineDelete")} aria-label={t("rpMineDelete")} onClick={() => setOwn(deleteMyPart(m.name))}>×</button>
            </span>
          ))}
          <button className="btn outline rd-save-part" onMouseDown={(e) => e.preventDefault()} onClick={savePart}>{t("rpMyPartSave")}</button>
        </div>
      </details>
    </div>
  );
}
