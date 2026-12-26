import { wantsInstruments } from "../fewer";
import { collectEvents } from "../events";
import { momentText } from "../moment";
import { useEffect, useMemo, useState } from "react";
import { api, type LogEvent, type LogInfo, type LogParam } from "../api";
import { ensureLogs } from "../logs";
import { actions, activeTab, pickPath, useApp } from "../store";
import { tabRun } from "../tabRun";
import { useT } from "../i18n";
import { Icon } from "../icons";
import { runLabels } from "../names";
import { Checks, FileView, RunParams } from "./ChecksView";
import Instruments from "./Instruments";   // F4
import { copyText } from "../errorReport";
import PanelFrame, { usePlace } from "../shell/PanelFrame";

/* D7 Checks - for any open file: its checks (limits, data quality, a log's health check), its parameters
   and its structure (The file); a flight log adds its events (messages, flight modes, events, errors),
   its own parameter view and its hardware. */

// 26.U8: one list - the log's own events, and the health findings, conditions and limit violations
type Kind = LogEvent["kind"] | "finding" | "condition" | "limit" | "tracking" | "state" | "command" | "navigation";
/** the log's own kinds (its Events list has them already); every other kind comes from collectEvents */
const LOG_KINDS = new Set<string>(["mode", "event", "error", "msg"]);
const KINDS: Kind[] = ["mode", "event", "error", "msg", "finding", "condition", "limit", "tracking", "navigation", "state", "command"];
type Row = { t: number; t2?: number; kind: Kind; text: string; level: string };

const fmtTime = (t: number, lang: "en" | "he") => momentText(t, lang, Math.abs(t) >= 1000 ? 7 : 5);
const fmtParam = (v: number) => (Number.isInteger(v) ? String(v) : String(Number(v.toPrecision(7))));
const toParamFile = (ps: LogParam[]) => ps.map((p) => `${p.name},${fmtParam(p.value)}`).join("\r\n") + "\r\n";

export default function LogPanel() {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const runs = useApp((s) => s.runs);
  const logs = useApp((s) => s.logs);
  const markers = useApp((s) => s.logMarkers);
  const cursorT = useApp((s) => (s.cursor.on ? s.cursor.t1 : null));
  // D7: the Checks view for any open file; a flight log adds its events, parameters and hardware
  const files = runs.filter((r) => r.format !== "derived");
  const logRuns = files.filter((r) => r.log);
  const names = runLabels(runs);
  // unless another was asked for over this very tab: of the recording the tab in front is of (tabRun.ts)
  const front = useApp((s) => { const tb = activeTab(s.ws); return tb.check ? tabRun(tb, s.runs) : null; });
  const [picked, setPicked] = useState<{ rid: string; over: string | null } | null>(null);
  const setRid = (r: string) => setPicked({ rid: r, over: front });
  const rid = picked && picked.over === front ? picked.rid : null;
  const asked = useApp((s) => s.checksRun);          // the strip's Checks chip: open on its run, not the first log
  useEffect(() => { if (asked) { setPicked({ rid: asked, over: front }); useApp.setState({ checksRun: null }); } }, [asked, front]);
  const run = files.find((r) => r.id === rid) ?? files.find((r) => r.id === front) ?? logRuns[0] ?? files[0];
  const info = run?.log ? logs[run.id] : undefined;
  const place = usePlace();
  const [tab, setTab] = useState<"health" | "events" | "params" | "hw" | "file" | "instruments">("health");

  useEffect(() => { ensureLogs(); }, [runs]);
  const instruments = useApp((s) => !!run && wantsInstruments(run, s));      // H: an attitude or a speed recognised, or live
  const instAsked = useApp((s) => !!s.unfolded.instrumentsNow);              // (Ctrl+K: opened once, as the tab)
  if (instAsked && tab !== "instruments") setTab("instruments");
  useEffect(() => { if (instAsked) useApp.setState((s) => ({ unfolded: { ...s.unfolded, instrumentsNow: false } })); }, [instAsked]);

  if (!run) return <PanelFrame id="log" title={t("chkTitle")} className="log-panel" bodyClass="log-body"
    index={<p className="hint" style={{ padding: "0 14px" }}>{t("chkNone")}</p>} />;
  const isLog = !!run.log;
  const shownTab = tab;
  const runKey = `${run.samples}:${run.log?.events ?? 0}:${run.timeOffset}`;
  const tabBtn = (id: typeof tab, label: React.ReactNode) => (
    <button role="tab" aria-selected={shownTab === id} className={shownTab === id ? "on" : ""} onClick={() => setTab(id)} data-tab={id}>{label}</button>
  );
  // UX5.2: the file and its sections are the index, the section is the main part - beside the plots one under the
  // other, on a page (the ⤢) side by side like the other workspaces (shell/PanelFrame.tsx)
  const index = <>
    {files.length > 1 && (
      <label className="afield log-file"><span>{t("file")}</span>
        <select value={run.id} onChange={(e) => setRid(e.target.value)}>
          {files.map((r) => <option key={r.id} value={r.id}>{names.get(r.id) ?? r.name}</option>)}
        </select></label>
    )}
    {info?.firmware && <div className="log-fw" title={info.firmware}>{info.firmware}</div>}
    {isLog && files.length > 1 && (
      <div className="log-actions">
        <button className="btn" onClick={() => useApp.setState({ syncFor: run.id })} title={t("syncMenu")}><Icon.Link /> {t("syncShort")}</button>
      </div>
    )}
    <div className={`seg wide log-tabs${place === "stage" ? " vertical" : ""}`} role="tablist" aria-orientation={place === "stage" ? "vertical" : "horizontal"}>
      {tabBtn("health", t("chkTabChecks"))}
      {/* N8: every file has events - a log's own, and what the app finds in any file (not following, states, steps, navigation) */}
      {tabBtn("events", isLog ? <>{t("logEvents")} <span className="cnt">{run.log!.events}</span>
        {run.log!.errors > 0 && <span className="lvl-dot error" title={t("logErrorsN", { n: run.log!.errors })} />}</> : t("logEvents"))}
      {tabBtn("params", <>{t("logParams")}{isLog && <> <span className="cnt">{run.log!.params}</span></>}</>)}
      {/* CC7 (owner, 2026-11-26: not overloaded): the file's structure, its instruments and a log's hardware are one
          tab - The file - in sections, not three tabs */}
      {tabBtn("file", t("chkTabFile"))}
    </div>
  </>;
  const main = shownTab === "health" ? <Checks key={run.id} runId={run.id} isLog={isLog} runKey={runKey} />
    : shownTab === "file" || shownTab === "instruments" || shownTab === "hw" ? <>
        <FileView key={run.id} runId={run.id} runKey={runKey} />
        {instruments && <details className="file-sec" open={shownTab === "instruments"}><summary>{t("insTab")}</summary>
          <Instruments key={`i${run.id}`} runId={run.id} runKey={runKey} /></details>}
        {isLog && info?.hardware && info.hardware.sections.length > 0 && (
          <details className="file-sec" open={shownTab === "hw"}><summary>{t("logHardware")}</summary><Hardware hw={info.hardware} /></details>)}
      </>
    : shownTab === "events" && !isLog ? <Events key={run.id} runId={run.id} info={{ events: [], timeOffset: 0 }} lang={lang} cursorT={cursorT} markers={markers} />
    : !isLog ? <RunParams key={run.id} runId={run.id} />
    : !info ? <p className="hint" style={{ padding: "0 14px" }}>…</p>
    : shownTab === "events" ? <Events key={run.id} runId={run.id} info={info} lang={lang} cursorT={cursorT} markers={markers} />
      : <Params key={run.id} info={info} lang={lang} others={logRuns.filter((r) => r.id !== run.id).map((r) => ({ id: r.id, name: names.get(r.id) ?? r.name }))} />;
  return <PanelFrame id="log" title={t("chkTitle")} className="log-panel" bodyClass="log-body" index={index} main={main} indexFirst />;
}

/* ------------------------------------------------------------------------- hardware */
/** 1.21: the board, frame and sensors the log describes (as ArduPilot's Hardware Report) */
function Hardware({ hw }: { hw: NonNullable<LogInfo["hardware"]> }) {
  const t = useT();
  const text = hw.sections.map((s) => `${s.name}\n` + s.rows.map(([k, v]) => `  ${k ? k + ": " : ""}${v}`).join("\n")).join("\n");
  return (
    <div className="log-hw">
      {hw.sections.map((s) => (
        <section key={s.name}>
          <h3>{s.name}</h3>
          <dl>{s.rows.map(([k, v], i) => <div key={i} className={k ? "" : "note"}>{k && <dt>{k}</dt>}<dd>{v}</dd></div>)}</dl>
        </section>
      ))}
      <button className="btn" onClick={async () => {
        const ok = await copyText(text);
        useApp.getState().toast(ok ? { kind: "info", text: t("logHardwareCopied") } : { kind: "error", text: t("copyTextFailed") });
      }}><Icon.Copy /> {t("logCopy")}</button>
    </div>
  );
}

/* ------------------------------------------------------------------------- events */
function Events({ runId, info, lang, cursorT, markers }: { runId: string; info: Pick<LogInfo, "events" | "timeOffset">; lang: "en" | "he"; cursorT: number | null; markers: string }) {
  const t = useT();
  const [q, setQ] = useState("");
  const [kinds, setKinds] = useState<Record<Kind, boolean>>({ msg: true, mode: true, event: true, error: true, finding: true, condition: true, limit: true, tracking: true, state: true, command: true, navigation: true });
  const [important, setImportant] = useState(false);
  const off = info.timeOffset || 0;
  // 26.U8: the findings, conditions and limit violations of this file, beside the log's own events
  const condResults = useApp((s) => s.condResults);
  const ws = useApp((s) => s.ws);
  const [extra, setExtra] = useState<Row[]>([]);
  useEffect(() => {
    let gone = false;
    collectEvents(runId).then((all) => { if (!gone) setExtra(all.filter((e): e is typeof e & { kind: Kind } => !LOG_KINDS.has(e.kind) && e.kind !== "note")); })
      .catch(() => {});
    return () => { gone = true; };
  }, [runId, condResults, ws.conditions, ws.tabs, ws.activeTab, off]);
  const rows: Row[] = useMemo(() => [...info.events.map((e) => ({ ...e, t: e.t + off })), ...extra].sort((a, b) => a.t - b.t), [info, extra, off]);
  const counts = useMemo(() => {
    const c: Record<Kind, number> = { msg: 0, mode: 0, event: 0, error: 0, finding: 0, condition: 0, limit: 0, tracking: 0, state: 0, command: 0, navigation: 0 };
    rows.forEach((e) => { c[e.kind]++; });
    return c;
  }, [rows]);
  const shown = useMemo(() => {
    const ql = q.trim().toLowerCase();
    return rows.filter((e) => kinds[e.kind] && (!important || e.level !== "info") && (!ql || e.text.toLowerCase().includes(ql)));
  }, [rows, q, kinds, important]);
  // the event in force at the cursor (the last one at or before it)
  const current = useMemo(() => {
    if (cursorT === null) return -1;
    let k = -1;
    shown.forEach((e, i) => { if (e.t <= cursorT + 1e-9) k = i; });
    return k;
  }, [shown, cursorT]);
  useEffect(() => {
    if (current >= 0) document.getElementById(`logev-${current}`)?.scrollIntoView({ block: "nearest" });
  }, [current]);
  // N16c: an event marked as a finding is a note over its time (open, kept with the session; [[findings]] lists it)
  const notes = useApp((s) => s.ws.notes);
  const same = (n: { t: number; text: string }, e: { t: number; text: string }) => Math.abs(n.t - e.t) < 1e-6 && n.text === e.text;
  const marked = (e: { t: number; text: string }) => (notes ?? []).some((n) => n.status && same(n, e));
  const markAll = (evs: { t: number; t2?: number; text: string }[]) => useApp.getState().commit((ws) => {
    const have = ws.notes ?? [];
    const add = evs.filter((e) => !have.some((n) => n.status && same(n, e)));
    ws.notes = [...have, ...add.map((e) => ({ id: `n${Math.random().toString(36).slice(2, 10)}`, t: e.t, ...(e.t2 !== undefined && e.t2 > e.t ? { t2: e.t2 } : {}),
      text: e.text, status: "open" as const }))];
    return ws;
  });
  const toggleMark = (e: { t: number; t2?: number; text: string }) => {
    if (marked(e)) useApp.getState().commit((ws) => { ws.notes = (ws.notes ?? []).filter((n) => !(n.status && same(n, e))); return ws; });
    else markAll([e]);
  };
  const warnings = shown.filter((e) => e.level !== "info" && !marked(e));

  return (
    <>
      <label className="filter">
        <Icon.Search />
        <input value={q} onChange={(e) => setQ(e.target.value)} placeholder={t("logSearchEvents")} aria-label={t("logSearchEvents")} />
        {q && <button className="iconbtn" style={{ height: 20, minWidth: 20 }} onClick={() => setQ("")} aria-label={t("close")}><Icon.X /></button>}
      </label>
      <div className="log-chips" role="group" aria-label={t("logKinds")}>
        {KINDS.filter((k) => counts[k] > 0).map((k) => (
          <button key={k} className={`chipbtn ${kinds[k] ? "on" : ""}`} aria-pressed={kinds[k]} onClick={() => setKinds({ ...kinds, [k]: !kinds[k] })}>
            <span className={`kind-dot ${k}`} />{t(`logKind_${k}` as "logKind_msg")} <span className="cnt">{counts[k]}</span>
          </button>
        ))}
        <button className={`chipbtn ${important ? "on" : ""}`} aria-pressed={important} onClick={() => setImportant(!important)}>
          <span className="lvl-dot warning" />{t("logImportant")}
        </button>
        {warnings.length > 0 && <button className="chipbtn log-mark-all" title={t("logMarkAllHint")} onClick={() => markAll(warnings)}>☆ {t("logMarkAll", { n: warnings.length })}</button>}
      </div>
      <ol className="log-list" aria-label={t("logEvents")}>
        {shown.map((e, i) => (
          <li key={i} id={`logev-${i}`}>
            <button className={`log-row lvl-${e.level}${i === current ? " current" : ""}`}
              onClick={() => {
                // a stretch (a condition, a limit violation): shown whole, the cursor at its start
                if (e.t2 !== undefined && e.t2 > e.t) actions.showSpan(e.t - (e.t2 - e.t) * 0.5, e.t2 + (e.t2 - e.t) * 0.5);
                actions.goToTime(e.t);
              }}
              title={t("logGoTo")}>
              <span className="log-t">{fmtTime(e.t, lang)}</span>
              <span className={`kind-dot ${e.kind}`} aria-label={t(`logKind_${e.kind}` as "logKind_msg")} />
              <span className="log-text">{e.text}</span>
            </button>
            {/* N16c (owner, 2026-12-09: "mark the faults found and show them in the report"): the event as a finding -
                a note over its time, listed by the report's [[findings]] */}
            <button className={`log-mark${marked(e) ? " on" : ""}`} aria-pressed={marked(e)} title={t(marked(e) ? "logUnmark" : "logMark")}
              aria-label={t(marked(e) ? "logUnmark" : "logMark")} onClick={() => toggleMark(e)}>{marked(e) ? "★" : "☆"}</button>
          </li>
        ))}
        {!shown.length && <li className="hint" style={{ padding: "6px 14px" }}>{t("logNoMatch")}</li>}
      </ol>
      <label className="afield log-markers"><span>{t("logOnPlots")}</span>
        <select value={markers} onChange={(e) => useApp.setState({ logMarkers: e.target.value as "off" | "important" | "all" })}>
          <option value="important">{t("logMarkersImportant")}</option>
          <option value="all">{t("logMarkersAll")}</option>
          <option value="off">{t("logMarkersOff")}</option>
        </select></label>
    </>
  );
}

/* ------------------------------------------------------------------------- parameters */
type PFilter = "all" | "changed" | "nondefault" | "diff";

function Params({ info, lang, others }: { info: LogInfo; lang: "en" | "he"; others: { id: string; name: string }[] }) {
  const t = useT();
  const logs = useApp((s) => s.logs);
  const [q, setQ] = useState("");
  const [filter, setFilter] = useState<PFilter>("all");
  const [other, setOther] = useState<string>(others[0]?.id ?? "");
  const off = info.timeOffset || 0;
  const otherInfo = filter === "diff" && other ? logs[other] : undefined;
  const otherMap = useMemo(() => new Map((otherInfo?.params ?? []).map((p) => [p.name, p.value])), [otherInfo]);
  const changedN = info.params.filter((p) => p.changes.length).length;
  const nonDefN = info.params.filter((p) => p.default !== null && p.default !== p.value).length;

  const shown = useMemo(() => {
    const ql = q.trim().toLowerCase();
    let ps = info.params;
    if (filter === "changed") ps = ps.filter((p) => p.changes.length);
    else if (filter === "nondefault") ps = ps.filter((p) => p.default !== null && p.default !== p.value);
    else if (filter === "diff" && otherInfo) {
      const names = new Set([...ps.map((p) => p.name), ...otherInfo.params.map((p) => p.name)]);
      const mine = new Map(ps.map((p) => [p.name, p]));
      ps = [...names].sort().filter((n) => mine.get(n)?.value !== otherMap.get(n))
        .map((n) => mine.get(n) ?? { name: n, value: NaN, first: NaN, default: null, changes: [] });
    }
    return ql ? ps.filter((p) => p.name.toLowerCase().includes(ql)) : ps;
  }, [info, q, filter, otherInfo, otherMap]);

  const copy = async () => {
    if (await copyText(toParamFile(shown.filter((p) => Number.isFinite(p.value))))) useApp.getState().toast({ kind: "info", text: t("logParamsCopied", { n: shown.length }) });
    else useApp.getState().toast({ kind: "error", text: t("copyTextFailed") });
  };
  const save = async () => {
    const path = await pickPath({ mode: "save", title: t("logSaveParams"), exts: [".param"], defaultName: "params.param" });
    if (!path) return;
    try {
      const r = await api.saveText(path, toParamFile(shown.filter((p) => Number.isFinite(p.value))), ".param", false);
      useApp.getState().toast({ kind: "info", text: t("savedTo", { path: r.path }) });
    } catch (e) { useApp.getState().toast({ kind: "error", text: String((e as Error).message) }); }
  };

  return (
    <>
      <label className="filter">
        <Icon.Search />
        <input value={q} onChange={(e) => setQ(e.target.value)} placeholder={t("logSearchParams")} aria-label={t("logSearchParams")} />
        {q && <button className="iconbtn" style={{ height: 20, minWidth: 20 }} onClick={() => setQ("")} aria-label={t("close")}><Icon.X /></button>}
      </label>
      <div className="log-chips" role="group">
        <button className={`chipbtn ${filter === "all" ? "on" : ""}`} aria-pressed={filter === "all"} onClick={() => setFilter("all")}>{t("logAll")}</button>
        {changedN > 0 && <button className={`chipbtn ${filter === "changed" ? "on" : ""}`} aria-pressed={filter === "changed"} onClick={() => setFilter("changed")}
          title={t("logChangedHint")}>{t("logChanged")} <span className="cnt">{changedN}</span></button>}
        {info.hasDefaults && <button className={`chipbtn ${filter === "nondefault" ? "on" : ""}`} aria-pressed={filter === "nondefault"} onClick={() => setFilter("nondefault")}>
          {t("logNotDefault")} <span className="cnt">{nonDefN}</span></button>}
        {others.length > 0 && <button className={`chipbtn ${filter === "diff" ? "on" : ""}`} aria-pressed={filter === "diff"} onClick={() => setFilter("diff")}>{t("logDiff")}</button>}
      </div>
      {filter === "diff" && others.length > 0 && (
        <label className="afield log-file"><span>{t("logCompareWith")}</span>
          <select value={other} onChange={(e) => setOther(e.target.value)}>
            {others.map((o) => <option key={o.id} value={o.id}>{o.name}</option>)}
          </select></label>
      )}
      <div className="log-params" role="table" aria-label={t("logParams")}>
        <div className="prow head" role="row">
          <span role="columnheader">{t("logName")}</span>
          <span role="columnheader">{filter === "diff" ? t("logThisFile") : t("logValue")}</span>
          {filter === "diff" && <span role="columnheader">{t("logOtherFile")}</span>}
        </div>
        {shown.map((p) => {
          const us = p.name.indexOf("_");
          const nonDef = p.default !== null && p.default !== p.value;
          return (
            <div key={p.name} className="prow" role="row">
              <span className="pname" role="cell" title={p.name}>
                {us > 0 ? <><b>{p.name.slice(0, us)}</b>{p.name.slice(us)}</> : <b>{p.name}</b>}
              </span>
              <span className={`pval${nonDef ? " nondef" : ""}`} role="cell"
                title={nonDef ? t("logDefaultIs", { v: fmtParam(p.default!) }) : undefined}>
                {Number.isFinite(p.value) ? fmtParam(p.value) : "—"}
                {nonDef && filter !== "diff" && <span className="pdef">{fmtParam(p.default!)}</span>}
              </span>
              {filter === "diff" && <span className="pval other" role="cell">{otherMap.has(p.name) ? fmtParam(otherMap.get(p.name)!) : "—"}</span>}
              {p.changes.length > 0 && filter !== "diff" && (
                <span className="pchanges" role="cell">
                  {fmtParam(p.first)}
                  {p.changes.map(([ct, v], i) => (
                    <button key={i} className="pchange" onClick={() => actions.goToTime(ct + off)} title={t("logGoTo")}>
                      → {fmtParam(v)} <span className="at">{t("atMoment", { t: fmtTime(ct + off, lang) })}</span>
                    </button>
                  ))}
                </span>
              )}
            </div>
          );
        })}
        {!shown.length && <div className="hint" style={{ padding: "6px 14px" }}>{t("logNoMatch")}</div>}
      </div>
      <div className="log-foot">
        <button className="btn" onClick={copy} disabled={!shown.length}><Icon.Copy /> {t("logCopy")}</button>
        <button className="btn" onClick={save} disabled={!shown.length}><Icon.Save /> {t("logSaveParams")}</button>
      </div>
      <p className="hint log-note">{filter === "all" && !q ? t("logParamNote") : t("logParamNoteShown", { n: shown.length })}</p>
    </>
  );
}
