/* SWP-1: Runs - a small job manager of what runs in the background: a row a study, the cores it may use, its priority,
   pause, stop; above them how many cores of this computer are for runs. A change is taken from the next run that starts. */
import { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { fmtInt, useT, type TKey } from "../i18n";
import { useApp } from "../store";
import { Icon } from "../icons";
import { howLong } from "../sweeps/roundNow";
import { changeRun, computerCores, dismissRun, endedWhy, goOnAnyway, nameOf, showStudy, stopRun, useRunning, type Job, type Priority } from "../running";
import { useEscape } from "./Overlays";
import "../styles/runs_window.css";

/** A whole number from 1 typed or stepped: said when the field is left or Enter is pressed ("": null). */
function Count({ value, label, ph, cls, disabled, onDone }: { value: number | null | undefined; label: string; ph?: string; cls: string; disabled?: boolean; onDone: (v: number | null) => void }) {
  const [text, setText] = useState<string | null>(null);
  const done = () => {
    if (text === null) return;
    const v = text.trim() ? Math.max(1, Math.round(Number(text))) : null;
    setText(null);
    if (v !== (value ?? null) && (v === null || Number.isFinite(v))) onDone(v);
  };
  return <input type="number" min={1} step={1} className={`rnw-num ${cls}`} aria-label={label} title={label} placeholder={ph} disabled={disabled}
    value={text ?? value ?? ""} onChange={(e) => setText(e.target.value)} onBlur={done} onKeyDown={(e) => { if (e.key === "Enter") done(); }} />;
}

const PRIORITIES: { p: Priority; key: TKey; tip: TKey }[] = [
  { p: "first", key: "rnwFirst", tip: "rnwFirstTip" }, { p: "normal", key: "rnwNormal", tip: "rnwNormalTip" }, { p: "free", key: "rnwFree", tip: "rnwFreeTip" }];

function Row({ j, now }: { j: Job; now: number }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const state = j.state ?? "running";
  const left = j.ends_at ? Math.max(0, j.ends_at - now / 1000) : null;
  return (
    <li className="rnw-row" data-id={j.id} data-state={state} data-name={nameOf(j)}>
      <div className="rnw-head">
        <b><bdi>{nameOf(j)}</bdi></b>
        <span className={`rnw-state ${state}`}>{t(`rnwSt_${state}` as TKey)}</span>
        <span>{t("rnwRound", { k: j.round ?? 0 })}</span>
        <span className="rnw-done">{t("rnwDone", { done: fmtInt(j.done ?? 0, lang), of: fmtInt(j.sent ?? 0, lang) })}</span>
        {left !== null && state === "running" && <span>{t("rnwLeft", { time: howLong(t, left) })}</span>}
      </div>
      {state === "stuck" && <p className="rnw-error rnw-waits">{t("pausedWaits")}</p>}
      <div className="rnw-set">
        <label>{t("rnwAtOnce")} <Count cls="rnw-atonce" label={t("rnwAtOnce")} value={j.at_once} ph={t("rnwRule")} disabled={!j.here} onDone={(v) => { void changeRun(j, { at_once: v }); }} /></label>
        <span aria-hidden="true">×</span>
        <label><Count cls="rnw-per" label={t("rnwPerRun")} value={j.cores_per_run ?? 1} disabled={!j.here} onDone={(v) => { void changeRun(j, { cores_per_run: v ?? 1 }); }} /> {t("rnwPerRun")}</label>
        {j.shared && j.here && j.may != null && <span className="hint rnw-may" data-may={j.may}>{t("rnwShared", { n: j.may })}</span>}
        {!j.here && <span className="hint">{t("rnwNotHere")}</span>}
        <span className="seg rnw-priority" role="radiogroup" aria-label={t("rnwPriority")}>
          {PRIORITIES.map((x) => <button key={x.p} role="radio" aria-checked={(j.priority ?? "normal") === x.p} data-priority={x.p} title={t(x.tip)}
            className={(j.priority ?? "normal") === x.p ? "on" : ""} disabled={!j.here} onClick={() => { void changeRun(j, { priority: x.p }); }}>{t(x.key)}</button>)}
        </span>
      </div>
      <div className="rnw-acts">
        {state === "stuck" && <button className="btn outline sm rnw-anyway" onClick={() => { void goOnAnyway(j); }}>{t("rnwGoAnyway")}</button>}
        {j.here && <button className="btn outline sm rnw-pause" onClick={() => { void changeRun(j, { paused: !j.paused }); }}>{t(j.paused ? "rnwGoOn" : "rnwPause")}</button>}
        <button className="btn outline sm rnw-stop" onClick={() => { void stopRun(j, false); }}>{t("rnwStopAfter")}</button>
        <button className="btn outline sm rnw-stop-now" onClick={() => { void stopRun(j, true); }}>{t("rnwStopNow")}</button>
        <span className="rnw-gap" />
        <button className="btn outline sm rnw-show" onClick={() => { void showStudy(j, "next"); }}>{t("rnwShow")}</button>
        <button className="btn outline sm rnw-results" onClick={() => { void showStudy(j, "results"); }}>{t("rnwResults")}</button>
      </div>
    </li>
  );
}

function Ended({ j }: { j: Job }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  return (
    <li className="rnw-row ended" data-id={j.id} data-state="ended" data-how={j.how} data-name={nameOf(j)}>
      <div className="rnw-head">
        <b><bdi>{nameOf(j)}</bdi></b>
        <span className="rnw-state">{t("rnwEnded", { why: endedWhy(j) })}</span>
        {!!j.round && <span>{t("rnwRound", { k: j.round })}</span>}
        {!!j.sent && <span>{t("rnwDone", { done: fmtInt(j.done ?? 0, lang), of: fmtInt(j.sent, lang) })}</span>}
      </div>
      {j.error && <p className="rnw-error" dir="auto">{j.error.split("\n")[0]}</p>}
      <div className="rnw-acts">
        <span className="rnw-gap" />
        <button className="btn outline sm rnw-show" onClick={() => { void showStudy(j, "next"); }}>{t("rnwShow")}</button>
        <button className="btn outline sm rnw-results" onClick={() => { void showStudy(j, "results"); }}>{t("rnwResults")}</button>
        <button className="btn outline sm rnw-dismiss" onClick={() => { void dismissRun(j); }}>{t("rnwDismiss")}</button>
      </div>
    </li>
  );
}

export default function RunsWindow() {
  const t = useT();
  const data = useRunning((s) => s.data);
  const close = () => useRunning.setState({ open: false });
  useEscape(close, true);
  // the time left goes on between two answers
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => { const h = window.setInterval(() => setNow(Date.now()), 5000); return () => window.clearInterval(h); }, []);
  const c = data?.computer;
  return createPortal(
    <div className="scrim" onMouseDown={(e) => { if (e.target === e.currentTarget) close(); }}>
      <div className="dialog runs-window" role="dialog" aria-label={t("rnwTitle")}>
        <div className="dialog-head"><h2>{t("rnwTitle")}</h2><button className="iconbtn" onClick={close} aria-label={t("dismiss")} title={t("dismiss")}><Icon.X /></button></div>
        <div className="dialog-pad rnw-body">
          {c && <p className="rnw-computer">{t("rnwComputer")}{" "}
            <Count cls="rnw-cores" label={t("rnwCoresLabel")} value={c.cores} onDone={(v) => { void computerCores(v); }} />{" "}
            {t("rnwCoresOf", { of: c.of })} · <span className="rnw-used" data-used={data.used}>{t("rnwUsed", { n: data.used })}</span></p>}
          {!data?.running.length && !data?.ended.length && <p className="hint">{t("rnwNothing")}</p>}
          <ul className="rnw-list">
            {data?.running.map((j) => <Row key={j.id} j={j} now={now} />)}
            {data?.ended.map((j) => <Ended key={`e${j.id}`} j={j} />)}
          </ul>
        </div>
      </div>
    </div>, document.body);
}
