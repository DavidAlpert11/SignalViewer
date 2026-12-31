/* Rule T1 on the page, in the picture's place: what makes the program record and where it writes it (asked once), and the list of
   what was recorded - combination, scenario, result as before or not, its file and size. Nothing opens by itself. */
import { marked } from "../../i18n/drawn";
import { useState } from "react";
import { fmtInt, useT } from "../../i18n";
import { pickPath, useApp } from "../../store";
import { setSaid, val, type SetValues } from "../../sweeps/conclusion";
import { helpApi } from "../../sweeps/helpApi";
import { notify, notifyError } from "../../sweeps/notify";
import { fileOf, isRecording, listed, openRecorded, recordApi, recordHow, recordRuns, setRecordHow, sizeText, triedOf, useRecordings, whyText, type RecordHow, type Recorded } from "../../sweeps/record";
import { setScreen, useScreen } from "../../sweeps/screen";
import type { Study } from "../../sweeps/state";
import { editStudy, useStudyPanel } from "../../sweeps/studyStore";
import { splitCommand } from "../../sweeps/setup";
import { Example, type ExampleProps } from "./Example";
import { openUnder } from "./exportMenus";
import { saveStudyDialog } from "./StudyPanel";

export function BackToPicture({ study }: { study: Study }) {
  const t = useT();
  return <button className="btn ghost sm fr-back" data-act="picture" onClick={() => setScreen(study.tableId, { panel: "picture", record: null })}>{t("rvBackToPicture")}</button>;
}

/** What makes the program record. Two forms (T1.1): a value it reads, or words of its command. */
export function RecordSetup({ study }: { study: Study }) {
  const t = useT(), lang = useApp((s) => s.lang);
  const waiting = useScreen(study.tableId).record;
  const was = useStudyPanel((s) => recordHow(s.study)) ?? {};
  const [by, setBy] = useState<"name" | "words">(was.words?.length ? "words" : "name");
  const [name, setName] = useState(was.name ?? ""), [value, setValue] = useState(String(was.value ?? 1)), [file, setFile] = useState(was.file ?? "");
  const [words, setWords] = useState((was.words ?? []).join(" "));
  const [other, setOther] = useState(!!(was.folder || was.pattern)), [folder, setFolder] = useState(was.folder ?? ""), [pattern, setPattern] = useState(was.pattern ?? "");
  const [busy, setBusy] = useState(false);
  const combos = study.answer?.counts.combos ?? 1, n = waiting ? waiting.sets.length * (waiting.many === "all" ? combos : 1) : 0;
  const ready = by === "name" ? !!name.trim() : !!words.trim();
  /** V2: `../model/config.xml:record 1` in the name's field, as the program's line has it: split into the three fields. */
  const readName = async () => {
    const is = { name: name.trim(), value: value.trim(), file: file.trim() };
    const one = /[:=\s]/.test(is.name) ? (await helpApi.readOneValue(is.name)).one : null;
    if (!one) return is;
    const got = { name: one.name, value: one.value ?? is.value, file: one.file || is.file };
    setName(got.name); setValue(got.value); setFile(got.file);
    return got;
  };
  const save = async () => {
    const said = by === "name" ? await readName() : null, v = said?.value ?? "";
    const how: RecordHow = { ...(said ? { name: said.name, value: v !== "" && Number.isFinite(Number(v)) ? Number(v) : v, ...(said.file ? { file: said.file } : {}) } : { words: splitCommand(words) }),
      ...(other && folder.trim() ? { folder: folder.trim() } : {}), ...(other && pattern.trim() ? { pattern: pattern.trim() } : {}) };
    setRecordHow(how);
    if (!waiting) { setScreen(study.tableId, { panel: triedOf(useStudyPanel.getState().study).length ? "recordings" : "picture" }); return; }
    setBusy(true);
    try { await recordRuns(t, study, waiting.sets, waiting.many, () => saveStudyDialog(t)); } catch (e) { notifyError(e); } finally { setBusy(false); }
  };
  const field = (label: string, v: string, set: (x: string) => void, cls: string, say?: ExampleProps["say"], text?: string, title?: string) => <label className="rd-field" title={title}><span>{label}</span><input className={`input mono ${cls}`} dir="ltr" value={v} aria-label={label} onChange={(e) => set(e.target.value)} onBlur={cls === "rd-name" ? () => { void readName().catch(notifyError); } : undefined} />{say && <Example say={say} text={text} />}</label>;
  return (
    <section className="fr-card rd-setup" data-testid="sw-record-setup">
      <div className="fr-bar"><h2>{t("rdHowTitle")}</h2><span className="fr-gap" /><BackToPicture study={study} /></div>
      <p className="hint">{t("rdHowLead")}</p>
      <label className="rd-way"><input type="radio" name="rd-by" checked={by === "name"} onChange={() => setBy("name")} /> {t("rdByValue")}</label>
      {by === "name" && <div className="rd-fields">{field(t("rdName"), name, setName, "rd-name", "column", "record")}{field(t("rdVal"), value, setValue, "rd-value")}{field(t("rdIn"), file, setFile, "rd-in", "file", "../model/config.xml", t("rdInTip"))}</div>}
      <label className="rd-way"><input type="radio" name="rd-by" checked={by === "words"} onChange={() => setBy("words")} /> {t("rdByWords")}</label>
      {by === "words" && <div className="rd-fields">{field(t("rdByWords"), words, setWords, "rd-words", "command", "-record")}</div>}
      <h2>{t("rdWhere")}</h2>
      <label className="rd-way"><input type="radio" name="rd-where" checked={!other} onChange={() => setOther(false)} /> {t("rdOwn")}</label>
      <label className="rd-way"><input type="radio" name="rd-where" checked={other} onChange={() => setOther(true)} /> {t("rdElse")}</label>
      {other && <div className="rd-fields">{field(t("rdFolder"), folder, setFolder, "rd-folder", "folder", "../logs")}{field(t("rdPattern"), pattern, setPattern, "rd-pattern", "recording", "flight_{{run_index}}.bin")}</div>}
      <div className="fr-bar"><button className="btn primary rd-ok" disabled={!ready || busy} onClick={() => { void save().catch(notifyError); }}>{waiting ? t("rdRunNow", { n: fmtInt(n, lang) }) : t("rdSave")}</button>
        <button className="btn outline" onClick={() => setScreen(study.tableId, { panel: "picture", record: null })}>{t("rdCancel")}</button></div>
    </section>
  );
}

export function RecordingsList({ study }: { study: Study }) {
  const t = useT(), lang = useApp((s) => s.lang);
  const [again, setAgain] = useState(0), [off, setOff] = useState<Record<string, boolean>>({});
  const kept = useStudyPanel((s) => triedOf(s.study)), got = useRecordings(true, again);
  const now = got?.now?.running && got.now.record !== false ? got.now : null;
  const list = listed([...(got?.recordings ?? kept), ...(now?.runs ?? []).filter((r) => r.state === "waiting" || r.state === "running")]), made = list.filter(isRecording).length;
  const can = list.filter((r) => fileOf(r)), ticked = can.filter((r) => !off[r.id]);
  const holds = [...new Set(list.flatMap((r) => Object.keys(r.scenario ?? {})))], goal = study.question.goal?.column ?? "";
  const pick = async (r: Recorded) => {
    const p = await pickPath({ mode: "open", title: t("rdChooseFile"), exts: [] });
    if (!p) return;
    const a = await recordApi.file(r.id, p);
    editStudy(() => a.study);
    if (!(await saveStudyDialog(t))) return;
    setAgain((x) => x + 1);
    notify(a.found.length > 1 || list.length === 1 ? t("rdFound", { folder: marked`\u2066${a.record.folder || r.folder || ""}\u2069`, name: marked`\u2066${a.record.pattern}\u2069` }) : t("rdFound1"), "info", 9000);
  };
  const result = (r: Recorded) => {
    const k = goal in (r.result ?? {}) ? goal : Object.keys(r.result ?? {})[0], v = k ? r.result?.[k] : null, b = k ? r.before?.[k] : null;
    if (r.state === "waiting" || r.state === "running") return <span className="hint">{t(r.state === "waiting" ? "rdWaiting" : "rdGoing")}</span>;
    if (r.state === "stopped") return <span className="hint">{t("rdStopped")}</span>;
    if (r.state === "failed") return <span className="sw-error">{t("rdFailed", { why: whyText(t, r.reason) })}</span>;
    return <><span className="mono">{v === null || v === undefined ? "–" : val(v)}</span>{b !== null && b !== undefined && r.same_as_before !== null && <span className={r.same_as_before ? "hint" : "sw-warn-txt"}> {r.same_as_before ? t("rdSame") : t("rdWas", { v: val(b) })}</span>}</>;
  };
  const file = (r: Recorded) => {
    const f = fileOf(r) ?? r.files?.[0];
    if (f) return <><bdi dir="ltr" className="mono" title={f.path}>{f.path.split(/[\\/]/).slice(-2).join("/")}</bdi> <span className="hint">{f.gone ? t("rdGone") : <bdi dir="ltr">{sizeText(f.size)}</bdi>}</span></>;
    return r.state === "done" ? <><span className="hint">{t("rdNoFile", { folder: marked`\u2066${String(r.reason?.folder ?? r.folder ?? "")}\u2069` })}</span> <button className="btn outline sm rd-choose" onClick={() => { void pick(r).catch(notifyError); }}>{t("rdChooseFile")}</button></> : null;
  };
  return (
    <section className="fr-card fr-list rd-list" data-testid="sw-recordings" data-running={now ? 1 : 0}>
      <div className="fr-bar"><h2>{made === 1 ? t("rdOne") : made ? t("rdMany", { n: fmtInt(made, lang) }) : t("rdNone")}</h2>
        {now && <><span role="status">{t("rdRunning", { done: now.done + now.failed, count: now.count })}</span><button className="btn outline sm" onClick={() => { void recordApi.stop().catch(notifyError); }}>{t("rdStop")}</button></>}
        {!now && got?.now?.error && <span className="sw-error">{got.now.error}</span>}
        {ticked.length > 1 && <button className="btn primary sw-main-act rd-together" onClick={() => openRecorded(ticked)}>{t("rdOpenN", { n: fmtInt(ticked.length, lang) })}</button>}
        <span className="fr-gap" /><button className="linklike rd-how" onClick={() => setScreen(study.tableId, { panel: "record", record: null })}>{t("rdSettings")}</button><BackToPicture study={study} /></div>
      {list.length > 0 && <div className="fr-scroll"><table className="sw-table">
        <thead><tr><th /><th>{t("rdCombination")}</th>{holds.map((h) => <th key={h}><bdi dir="ltr">{h}</bdi></th>)}<th>{goal || t("rdResult")}</th><th>{t("rdFile")}</th><th /></tr></thead>
        <tbody>{list.map((r) => { const f = fileOf(r); return (
          <tr key={r.id} data-id={r.id} data-state={r.state}>
            <td>{f && <input type="checkbox" aria-label={setSaid(r.values)} checked={!off[r.id]} onChange={(e) => setOff({ ...off, [r.id]: !e.target.checked })} />}</td>
            <td><bdi>{setSaid(r.values as SetValues)}</bdi></td>{holds.map((h) => <td key={h} className="mono">{val(r.scenario?.[h])}</td>)}<td>{result(r)}</td><td>{file(r)}</td>
            <td>{f && <button className="btn outline sm rd-open" onClick={() => openRecorded([r])}>{t("rdOpen")}</button>}
              {(r.files?.filter((x) => x.opens && !x.gone).length ?? 0) > 1 && <button className="iconbtn sm" aria-label={t("rdFile")} onClick={(e) => openUnder(e, r.files!.filter((x) => x.opens && !x.gone).map((x) => ({ label: `${x.path.split(/[\\/]/).pop()} · ${sizeText(x.size)}`, run: () => openRecorded([{ ...r, files: [x] }]) })))}>▾</button>}</td>
          </tr>); })}</tbody></table></div>}
    </section>
  );
}
