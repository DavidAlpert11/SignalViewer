/* SWP-1: Runs - the job manager of what runs in the background: the computer's cores drawn, then a line a study (what
   runs, what waits, what ended) with its runs at once, cores per run, priority, pause, stop; a line opens to the runs going
   now. A change is taken from the next run that starts. */
import { useEffect, useRef, useState, type CSSProperties } from "react";
import { fmtInt, useT, type Lang, type TFn, type TKey } from "../i18n";
import { useApp } from "../store";
import { Icon } from "../icons";
import { atTime, howLong } from "../sweeps/roundNow";
import { showRunsPage } from "../sweeps/runsPage";
import { commandSaid, roundOf, stateWord, stoppingWords, waitsWords } from "../sweeps/jobWords";
import { beginNow, changeRun, clearEnded, computerCores, dismissRun, endedWhy, goOnAnyway, heldWords, nameOf, notBegun, openRan, ranWith, runDetail, runLog, runsOf, showStudy, startAgain, stopRun, takeBack, useRunning, watchRunning, whatRan, whenEnds,
  type Job, type Priority, type Ran, type RunDetail, type RunLine } from "../running";
import { RunsFar } from "./RunsFar";
import "../styles/runs_page.css";

const COLOURS = ["var(--info)", "var(--amber)", "var(--role-output)", "var(--role-mc)", "var(--ok)", "var(--warn)"];
/** A study's mark: its colour and its letter (never the colour alone), by the order they began. */
interface Mark { letter: string; colour: string }
const marksOf = (jobs: Job[]): Map<string, Mark> => new Map([...jobs].sort((a, b) => (a.began ?? 0) - (b.began ?? 0))
  .map((j, i) => [j.id, { letter: String.fromCharCode(65 + (i % 26)), colour: COLOURS[i % COLOURS.length] }]));
const tint = (m: Mark): CSSProperties => ({ "--job": m.colour } as CSSProperties);
const Chip = ({ m }: { m: Mark }) => <span className="rq-mark" style={tint(m)}>{m.letter}</span>;

/** A whole number from 1, typed or stepped: said when the field is left or Enter is pressed (""): null. What is being typed
 *  stays while the page refreshes. */
function Count({ value, label, ph, cls, disabled, onDone }: { value: number | null | undefined; label: string; ph?: string; cls: string; disabled?: boolean; onDone: (v: number | null) => void }) {
  const [text, setText] = useState<string | null>(null);
  const done = () => {
    if (text === null) return;
    const v = text.trim() ? Math.max(1, Math.round(Number(text))) : null;
    setText(null);
    if (v !== (value ?? null) && (v === null || Number.isFinite(v))) onDone(v);
  };
  return <input type="number" min={1} step={1} className={`rq-num ${cls}`} aria-label={label} title={label} placeholder={ph} disabled={disabled}
    value={text ?? value ?? ""} onChange={(e) => setText(e.target.value)} onBlur={done} onKeyDown={(e) => { if (e.key === "Enter") done(); }} />;
}

/** When a study ends: a notice, and the user's own command (typed: taken when the field is left or Enter is pressed). */
function WhenEnds({ tell, command }: { tell: boolean; command: string }) {
  const t = useT();
  const [text, setText] = useState<string | null>(null);
  const done = () => { if (text !== null && text.trim() !== command) void whenEnds({ command: text.trim() }); setText(null); };
  return (
    <div className="rq-ends">
      <label className="rq-tell" title={t("rnwTellTip")}><input type="checkbox" checked={tell} onChange={(e) => { void whenEnds({ tell: e.target.checked }); }} /> {t("rnwTell")}</label>
      <label className="rq-command"><span>{t("rnwCommand")}</span>
        <input type="text" dir="ltr" spellCheck={false} value={text ?? command} placeholder={t("rnwCommandNone")} title={t("rnwCommandTip")} aria-describedby="rq-command-gets"
          onChange={(e) => setText(e.target.value)} onBlur={done} onKeyDown={(e) => { if (e.key === "Enter") done(); if (e.key === "Escape") setText(null); }} /></label>
      <span className="hint" id="rq-command-gets">{t("rnwCommandGets")} <bdi dir="ltr">SV_STUDY, SV_STUDY_NAME, SV_ENDED, SV_BEST</bdi></span>
    </div>
  );
}

/** The computer: a square a core (more than 64: a bar) - whose it is, free, or not for runs. */
function Computer({ jobs, marks }: { jobs: Job[]; marks: Map<string, Mark> }) {
  const t = useT();
  const data = useRunning((s) => s.data)!;
  const c = data.computer;
  const taken = jobs.map((j) => ({ j, n: (j.running ?? 0) * (j.cores_per_run ?? 1) })).filter((x) => x.n > 0);
  const used = taken.reduce((a, x) => a + x.n, 0);
  const free = Math.max(0, c.cores - used), off = Math.max(0, c.of - Math.max(c.cores, used)), all = used + free + off;
  const said = `${t("rnwUsed", { n: used })}, ${t("rnwFreeCores", { n: free })}`;
  const parts = [...taken.map((x) => ({ key: x.j.id, n: x.n, m: marks.get(x.j.id)!, kind: "used", title: nameOf(x.j) })),
    { key: "free", n: free, m: null, kind: "free", title: t("rnwFreeCores", { n: free }) }, { key: "off", n: off, m: null, kind: "off", title: t("rnwNotForRuns", { n: off }) }];
  return (
    <section className="rq-computer" aria-label={t("rnwComputer")}>
      <div className="rq-computer-row">
        {all <= 64 ? <div className="rq-cores" role="img" aria-label={said}>
          {parts.flatMap((p) => Array.from({ length: p.n }, (_, i) => <span key={`${p.key}-${i}`} className={`rq-core ${p.kind}`} title={p.title}
            style={p.m ? tint(p.m) : undefined}>{p.m?.letter}</span>))}</div>
          : <div className="rq-bar" role="img" aria-label={said}>{parts.map((p) => p.n > 0 && <span key={p.key} className={`rq-core ${p.kind}`} title={p.title}
            style={{ ...(p.m ? tint(p.m) : {}), flexGrow: p.n }}>{p.m?.letter}</span>)}</div>}
        <span className="rq-computer-set">{t("rnwComputer")}{" "}
          <Count cls="rq-cores-n" label={t("rnwCoresLabel")} value={c.cores} onDone={(v) => { void computerCores(v); }} />{" "}{t("rnwCoresOf", { of: c.of })}</span>
        <span className="rq-used" data-used={used} data-free={free}>{said}</span>
      </div>
      {jobs.some((j) => !j.begin) && <ul className="rq-legend">{jobs.filter((j) => !j.begin).map((j) => <li key={j.id}><Chip m={marks.get(j.id)!} /><bdi>{nameOf(j)}</bdi></li>)}</ul>}
      <WhenEnds tell={c.tell} command={c.command} />
    </section>
  );
}

const PRIORITIES: { p: Priority; key: TKey; tip: TKey }[] = [
  { p: "first", key: "rnwFirst", tip: "rnwFirstTip" }, { p: "normal", key: "rnwNormal", tip: "rnwNormalTip" }, { p: "free", key: "rnwFree", tip: "rnwFreeTip" }];

function Progress({ j, lang, t }: { j: Job; lang: Lang; t: TFn }) {
  const sent = j.sent ?? 0, done = j.done ?? 0, failed = j.failed ?? 0, pct = (n: number) => `${sent ? (100 * n) / sent : 0}%`;
  return (
    <span className="rq-cell rq-progress">
      <span className="rq-track" aria-hidden="true"><span className="rq-ok" style={{ width: pct(done) }} /><span className="rq-failed" style={{ width: pct(failed) }} /></span>
      <span className="rq-said rnw-done">{t("rnwDone", { done: fmtInt(done, lang), of: fmtInt(sent, lang) })}{failed ? ` · ${t("rnwFailed", { n: fmtInt(failed, lang) })}` : ""}</span>
    </span>
  );
}

/** A line's name, state, progress and round - the same for what runs and what ended. */
function Head({ j, m, state }: { j: Job; m: Mark | undefined; state: React.ReactNode }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  return (
    <>
      <span className="rq-cell rq-name">{m && <Chip m={m} />}<b title={j.study}><bdi>{nameOf(j)}</bdi></b></span>
      <span className="rq-cell rq-state">{state}</span>
      <Progress j={j} lang={lang} t={t} />
      <span className="rq-cell rq-round">{roundOf(t, j)}</span>
    </>
  );
}

const Act = ({ cls, label, icon: I, onClick }: { cls: string; label: string; icon: typeof Icon.Play; onClick: () => void }) =>
  <button className={`iconbtn ${cls}`} title={label} aria-label={label} onClick={onClick}><I /></button>;

function RunList({ j, runs, failed }: { j: Job; runs: RunLine[]; failed?: boolean }) {
  const t = useT();
  const [log, setLog] = useState<{ id: string; text: string } | null>(null);
  return (
    <ul className={`rq-runs${failed ? " failed" : ""}`}>
      {runs.map((r) => (
        <li key={r.run_id} data-run={r.run_index}>
          <span className="rq-run-n">{t("rnwRun", { n: r.run_index })}</span>
          <code dir="ltr">{Object.entries(r.values).map(([k, v]) => `${k} ${v}`).join("  ")}</code>
          {r.seconds !== null && <span>{howLong(t, r.seconds)}</span>}
          {r.reason && <span className="rq-why" dir="auto">{r.reason}</span>}
          {r.log && <button className="linklike rq-log-btn" aria-expanded={log?.id === r.run_id}
            onClick={() => { if (log?.id === r.run_id) setLog(null); else void runLog(j, r.run_id).then((text) => setLog({ id: r.run_id, text })); }}>{t("rnwLog")}</button>}
          {log?.id === r.run_id && <pre className="rq-log" dir="ltr">{log.text}</pre>}
        </li>))}
    </ul>
  );
}

/** A line opened: the runs going now and the last ones that failed, asked for while it is open. */
function Open({ j }: { j: Job }) {
  const t = useT();
  const [d, setD] = useState<RunDetail | null>(null);
  useEffect(() => {
    let on = true;
    const ask = () => { void runDetail(j.id).then((x) => { if (on && x) setD(x); }); };
    ask();
    const h = window.setInterval(ask, 2000);
    return () => { on = false; window.clearInterval(h); };
  }, [j.id]);
  return (
    <div className="rq-open">
      {!d ? <p className="hint">{t("loading")}</p> : <>
        <h3>{t("rnwGoing", { n: d.going.length })}</h3>
        <RunList j={j} runs={d.going} />
        {!!d.failed.length && <><h3>{t("rnwLastFailed")}</h3><RunList j={j} runs={d.failed} failed /></>}
      </>}
    </div>
  );
}

/** One that waits to begin: until when or for whom, *Start now* and *Cancel*. */
function Waits({ j, m }: { j: Job; m: Mark }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  return (
    <li className="rq-row rnw-row" data-id={j.id} data-state="begins" data-name={nameOf(j)}>
      <div className="rq-line">
        <span className="rq-twist" />
        <span className="rq-cell rq-name"><Chip m={m} /><b title={j.study}><bdi>{nameOf(j)}</bdi></b></span>
        <span className="rq-cell rq-waits" title={t("rnwWaitsTip")}><span className="rq-badge begins">{waitsWords(t, j.begin!, lang)}</span></span>
        <span className="rq-cell rq-acts rq-waits-acts">
          <button className="btn outline sm rnw-begin-now" onClick={() => { void beginNow(j); }}>{t("rnwStartNow")}</button>
          <button className="btn outline sm rnw-cancel" title={t("rnwCancelTip")} onClick={() => { void takeBack(j); }}>{t("rnwCancel")}</button>
          <Act cls="rnw-show" label={t("rnwShow")} icon={Icon.Eye} onClick={() => { void showStudy(j, "next"); }} />
        </span>
      </div>
    </li>
  );
}
const After = ({ j }: { j: Job }) => {
  const t = useT();
  return j.after ? <p className="rq-note rnw-after">{t("rnwAfterSaid", { name: `\u2068${j.after.name}\u2069`, why: t(`rnwEnd_${j.after.how || "done"}` as TKey) })}</p> : null;
};

function Line({ j, m, now }: { j: Job; m: Mark; now: number }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const [open, setOpen] = useState(false);
  const stop = useRef<HTMLDetailsElement>(null);
  const state = j.state ?? "running";
  const held = heldWords(j, useRunning((s) => s.data?.computer.cores ?? 0));
  const left = j.ends_at && state === "running" ? Math.max(0, j.ends_at - now / 1000) : null;
  const stopNow = (at_once: boolean) => { stop.current?.removeAttribute("open"); void stopRun(j, at_once); };
  return (
    <li className="rq-row rnw-row" data-id={j.id} data-state={state} data-name={nameOf(j)}>
      <div className="rq-line">
        <button className="iconbtn rq-twist" aria-expanded={open} title={t("rnwOpenLine")} aria-label={t("rnwOpenLine")} onClick={() => setOpen(!open)}>
          <span aria-hidden="true">{open ? "▾" : "▸"}</span></button>
        <Head j={j} m={m} state={<span className={`rq-badge ${state}`}>{stateWord(t, j)}</span>} />
        <span className="rq-cell rq-time">{left !== null && <><span>{t("rnwLeft", { time: howLong(t, left) })}</span><span className="hint">{t("rnwEndsAt", { at: atTime(j.ends_at!, lang) })}</span></>}</span>
        <span className="rq-cell rq-set">
          <span className="rq-set-fields">
            <Count cls="rnw-atonce" label={t("rnwAtOnce")} value={j.at_once} ph={j.may != null ? String(j.may) : ""} disabled={!j.here} onDone={(v) => { void changeRun(j, { at_once: v }); }} />
            <span aria-hidden="true">×</span>
            <Count cls="rnw-per" label={t("rnwPerRun")} value={j.cores_per_run ?? 1} disabled={!j.here} onDone={(v) => { void changeRun(j, { cores_per_run: v ?? 1 }); }} />
          </span>
          {held && <span className="hint rnw-may" data-may={j.may}>{held}</span>}
          {!j.here && <span className="hint">{t("rnwNotHere")}</span>}
        </span>
        <span className="rq-cell rq-priority">
          <span className="seg rnw-priority" role="radiogroup" aria-label={t("rnwPriority")}>
            {PRIORITIES.map((x) => <button key={x.p} role="radio" aria-checked={(j.priority ?? "normal") === x.p} data-priority={x.p} title={t(x.tip)}
              className={(j.priority ?? "normal") === x.p ? "on" : ""} disabled={!j.here} onClick={() => { void changeRun(j, { priority: x.p }); }}>{t(x.key)}</button>)}
          </span>
        </span>
        <span className="rq-cell rq-acts">
          {j.here && <Act cls="rnw-pause" label={t(j.paused ? "rnwGoOn" : "rnwPause")} icon={j.paused ? Icon.Play : Icon.Pause} onClick={() => { void changeRun(j, { paused: !j.paused }); }} />}
          <details className="rq-stop" ref={stop}>
            <summary className="iconbtn rnw-stop-menu" title={t("rnwStop")} aria-label={t("rnwStop")}><Icon.Stop /><span aria-hidden="true">▾</span></summary>
            <div className="menu rq-stop-list">
              <button className="rnw-stop" onClick={() => stopNow(false)}>{t("rnwStopAfter")}</button>
              <button className="rnw-stop-now" onClick={() => stopNow(true)}>{t("rnwStopNow")}</button>
            </div>
          </details>
          <Act cls="rnw-show" label={t("rnwShow")} icon={Icon.Eye} onClick={() => { void showStudy(j, "next"); }} />
          <Act cls="rnw-results" label={t("rnwResults")} icon={Icon.Star} onClick={() => { void showStudy(j, "results"); }} />
        </span>
      </div>
      <After j={j} />
      {j.stopping && <p className="rq-note rnw-stopping">{stoppingWords(t, j)}</p>}
      {state === "stuck" && <p className="rq-note rnw-waits">{t("pausedWaits")}{" "}<button className="btn outline sm rnw-anyway" onClick={() => { void goOnAnyway(j); }}>{t("rnwGoAnyway")}</button></p>}
      {open && <Open j={j} />}
    </li>
  );
}

function Ended({ j }: { j: Job }) {
  const t = useT();
  return (
    <li className="rq-row rnw-row ended" data-id={j.id} data-state="ended" data-how={j.how} data-name={nameOf(j)}>
      <div className="rq-line">
        <span className="rq-twist" />
        <Head j={j} m={undefined} state={<span className="rq-badge ended">{j.how === "not_begun" ? endedWhy(j) : t("rnwEnded", { why: endedWhy(j) })}</span>} />
        <span className="rq-gap" />
        <span className="rq-cell rq-acts">
          {j.how === "not_begun" && !j.gone && <button className="btn outline sm rnw-start-again" onClick={() => { void startAgain(j); }}>{t("rnwStartNow")}</button>}
          <Act cls="rnw-show" label={t("rnwShow")} icon={Icon.Eye} onClick={() => { void showStudy(j, "next"); }} />
          <Act cls="rnw-results" label={t("rnwResults")} icon={Icon.Star} onClick={() => { void showStudy(j, "results"); }} />
          <Act cls="rnw-dismiss" label={t("rnwDismiss")} icon={Icon.X} onClick={() => { void dismissRun(j); }} />
        </span>
      </div>
      {j.how === "not_begun" && <p className="rq-note rnw-not-begun">{notBegun(j)}</p>}
      {j.error && <p className="rq-note" dir="auto">{j.error.split("\n")[0]}</p>}
      <After j={j} />
      {j.command_said && <p className="rq-note rnw-command-said">{commandSaid(t, j.command_said)}</p>}
    </li>
  );
}

/** What ran in the last 30 days: asked for when it is opened, and again when something ends. */
function WhatRan({ ended }: { ended: number }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const [open, setOpen] = useState(false);
  const [ran, setRan] = useState<Ran[] | null>(null);
  const [words, setWords] = useState("");
  const [all, setAll] = useState(false);
  useEffect(() => {
    if (!open) return;
    let on = true;
    void whatRan().then((x) => { if (on && x) setRan(x); });
    return () => { on = false; };
  }, [open, ended]);
  const found = ranWith(ran ?? [], words), shown = all ? found : found.slice(0, RAN_SHOWN);
  return (
    <details className="rq-ran" onToggle={(e) => setOpen(e.currentTarget.open)}>
      <summary><b>{t("rnwRan")}</b> <span className="hint">{t("rnwRanDays")}</span></summary>
      {ran && !ran.length && <p className="hint rq-ran-none">{t("rnwRanNone")}</p>}
      {!!ran?.length && <>
        <input type="search" className="rq-ran-find" value={words} placeholder={t("rnwRanFind")} aria-label={t("rnwRanFind")} onChange={(e) => setWords(e.target.value)} />
        {found.length ? <div className="rq-ran-scroll"><table className="rq-ran-table">
          <thead><tr><th>{t("rnwColStudy")}</th><th>{t("rnwRanWhen")}</th><th>{t("rnwRanLong")}</th><th>{t("rnwRanRuns")}</th><th>{t("rnwRanHow")}</th><th>{t("rnwRanBest")}</th></tr></thead>
          <tbody>{shown.map((x) => <tr key={`${x.id}-${x.ended_at}`} data-name={nameOf(x)} data-how={x.how}>
            <td><button className="linklike rq-ran-open" title={x.study} onClick={() => { void openRan(x); }}><bdi>{nameOf(x)}</bdi></button></td>
            <td>{atTime(x.ended_at, lang)}</td>
            <td>{x.began ? howLong(t, Math.max(0, x.ended_at - x.began)) : ""}</td>
            <td>{fmtInt(x.runs ?? 0, lang)}{x.failed_runs ? ` · ${t("rnwFailed", { n: fmtInt(x.failed_runs, lang) })}` : ""}</td>
            <td title={x.error || undefined}>{endedWhy(x)}</td>
            <td className="rq-ran-best">{x.best ? <bdi dir="ltr" title={x.best}>{x.best}</bdi> : x.none_met ? t("rnwNoneMet") : null}</td></tr>)}</tbody></table></div>
          : <p className="hint">{t("rnwRanNotFound")}</p>}
        {found.length > shown.length && <button className="linklike rq-ran-all" onClick={() => setAll(true)}>{t("rnwRanAll", { n: fmtInt(found.length, lang) })}</button>}
      </>}
    </details>
  );
}
const RAN_SHOWN = 50;

const ORDER = { running: 0, waiting: 1, paused: 1, stuck: 1, begins: 2 } as const;

/** What runs, then what waits - kept in place while a field or a menu of the list is in use. */
function useOrdered(jobs: Job[]): [Job[], { onFocus: () => void; onBlur: (e: React.FocusEvent) => void }] {
  const [held, setHeld] = useState<string[] | null>(null);
  const byState = [...jobs].sort((a, b) => ORDER[a.state ?? "running"] - ORDER[b.state ?? "running"] || (a.began ?? 0) - (b.began ?? 0));
  const at = (j: Job) => { const i = held!.indexOf(j.id); return i < 0 ? held!.length : i; };
  const shown = held ? [...byState].sort((a, b) => at(a) - at(b)) : byState;
  return [shown, { onFocus: () => setHeld((h) => h ?? shown.map((j) => j.id)),
    onBlur: (e) => { if (!e.currentTarget.contains(e.relatedTarget as Node | null)) setHeld(null); } }];
}

export default function RunsPage({ back }: { back: boolean }) {
  const t = useT();
  const data = useRunning((s) => s.data);
  useEffect(watchRunning, []);
  // the time left goes on between two answers
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => { const h = window.setInterval(() => setNow(Date.now()), 2000); return () => window.clearInterval(h); }, []);
  const [running, keep] = useOrdered(data?.running ?? []);
  const ended = data?.ended ?? [];
  const marks = marksOf(data?.running ?? []);
  return (
    <div className="runs-page">
      <header className="rq-head">
        {back && <button className="btn ghost rq-back" onClick={() => showRunsPage(false)}>{t("rnwBack")}</button>}
        <h1>{t("rnwTitle")}</h1>
      </header>
      {data && <Computer jobs={running} marks={marks} />}
      <RunsFar now={now} Head={Head} Act={Act} />
      {data && !running.length && !ended.length && !runsOf(data).length && <div className="rq-none">
        <p className="rq-none-say">{t("rnwNothing")}</p>
        <p className="hint">{t("rnwWhatIsHere")}</p>
        <button className="btn primary rq-go-run" onClick={() => { showRunsPage(false); void import("../sweeps/goFlow").then((m) => m.goFlow("next")); }}>{t("rnwToRun")}</button>
      </div>}
      {!!(running.length || ended.length) && <div className="rq-table">
        <div className="rq-line rq-titles" aria-hidden="true">
          <span className="rq-twist" /><span className="rq-cell rq-name">{t("rnwColStudy")}</span><span className="rq-cell rq-state">{t("rnwColState")}</span>
          <span className="rq-cell rq-progress">{t("rnwColDone")}</span><span className="rq-cell rq-round">{t("rnwColRound")}</span><span className="rq-cell rq-time">{t("rnwColTime")}</span>
          <span className="rq-cell rq-set">{t("rnwColAtOnce")}</span><span className="rq-cell rq-priority">{t("rnwPriority")}</span><span className="rq-cell rq-acts" />
        </div>
        <ul className="rq-list" {...keep}>{running.map((j) => (j.begin ? <Waits key={j.id} j={j} m={marks.get(j.id)!} /> : <Line key={j.id} j={j} m={marks.get(j.id)!} now={now} />))}</ul>
        {!!ended.length && <>
          <p className="rq-ended-head"><b>{t("rnwEndedHead")}</b><button className="btn outline sm rq-clear" onClick={() => { void clearEnded(ended); }}>{t("rnwClear")}</button></p>
          <ul className="rq-list">{ended.map((j) => <Ended key={j.id} j={j} />)}</ul>
        </>}
      </div>}
      {data && <WhatRan ended={Math.max(0, ...ended.map((j) => j.ended_at ?? 0))} />}
    </div>
  );
}
