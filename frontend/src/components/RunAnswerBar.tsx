import { useEffect, useState, type ReactNode } from "react";
import { readReport } from "../reportLook";
import { api, type Compared, type RunInfo, type RunLine, type RunMark, type StageCard } from "../api";
import { chainOpts } from "../autoSettings";
import { useT, type TKey } from "../i18n";
import { mapFly } from "../globeBridge";
import { goToFinding } from "../quality";
import { answerOf, runLineOn, stepAfter } from "../runAnswer";
import { chainAsked, chainOnItsWay, lineOf, useLineKey } from "../standouts";
import { actions, activeTab, fileLabel, useApp, type Tab } from "../store";
import type { CheckStep } from "../store/model";
import { openRecordings, stepsOf, tabRun } from "../tabRun";

/** WA-6: the bottom line of the run over the tab of its check, and the next step. Nothing on any other tab. */
export default function RunAnswerBar() {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const tab = useApp((s) => activeTab(s.ws));
  const tabs = useApp((s) => s.ws.tabs);
  const as = useApp((s) => s.runLineAs);
  // off: by Settings, unless it was asked for on this tab - or taken off on this tab, whatever Settings says
  const on = tab ? runLineOn(tab, as) : false;
  // asked for on a map a person made: any recording's own line
  const step = on ? tab?.check ?? (tab?.runLine === "shown" ? "look" as const : undefined) : undefined;
  // the tab's own recording and no other: a line under another one's name is untrue (tabRun.ts)
  const runs = useApp((s) => s.runs);
  const rid = step ? tabRun(tab, runs) : null;
  const run = runs.find((r) => r.id === rid);
  const got = useApp((s) => (rid ? s.chainOf[rid] : undefined));
  const [wait, setWait] = useState<string | null>(null);
  const [failed, setFailed] = useState<{ run: string; err: string } | null>(null);
  const [again, setAgain] = useState(0);
  const fresh = !!got && !!run && got.lang === lang && got.version === (run.version ?? "");
  useEffect(() => {
    if (!step || step === "look" || !run || fresh) return;
    let gone = false;
    setWait(run.id); setFailed(null);
    const done = () => { if (!gone) setWait(null); };
    const version = run.version ?? "";
    // a check on its way (the opening's) is waited for; it may have been asked in another language, or before the file was read again
    const ask = async () => {
      await chainOnItsWay(run.id);
      const at = useApp.getState().chainOf[run.id];
      if (gone || (at?.lang === lang && at.version === version)) return;
      const res = await chainAsked(run.id, api.chain(run.id, lang, chainOpts(useApp.getState().autoEvents)));
      if (!gone) useApp.setState((s) => ({ chainOf: { ...s.chainOf, [run.id]: { lang, version, res } } }));
    };
    void ask().catch((e) => { if (!gone) setFailed({ run: run.id, err: String((e as Error).message) }); }).finally(done);
    return () => { gone = true; };
    // the run object is made anew at every refresh of the list: its id and version say when to ask again
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [step, run?.id, run?.version, lang, fresh, again]);
  if (step === "look" && run) return <LookLine key={run.id} tab={tab} runId={run.id} />;
  if (step && run && !got && wait === run.id) return <p className="hint ra-wait" role="status">{t("raChecking")}</p>;
  if (step && run && !got && failed?.run === run.id) return <Failed err={failed.err} again={() => setAgain((n) => n + 1)} />;
  if (!step || !run || !got) return null;
  const steps = stepsOf(tabs, runs, run.id), have = [...steps.keys()];
  const a = answerOf(got.res, step, have, lang);
  // a run whose end and navigation cannot be told (a flight log with one GNSS): what stands out in it, as any recording's
  const to = (s: CheckStep | "report" | null) => {
    if (s === "report") return <button className="btn primary ra-next ra-report" onClick={() => { void toReport(run); }}>{t("raNext", { step: t("raStep_report") })}</button>;
    const go = s && steps.get(s);
    return go ? <button className="btn primary ra-next" onClick={() => actions.switchTab(go.id)}>{t("raNext", { step: t(`raStep_${s}` as TKey) })}</button> : undefined; };
  if (!a) return step === "map" ? <LookLine key={run.id} tab={tab} runId={run.id} go={to(stepAfter("map", have))} /> : null;
  return (
    <Line key={tab.id} tab={tab} step={step} run={run.id} mark={step === "map" ? got.res.answer?.front?.mark : null} before={step === "map" ? got.res.answer?.front?.end : ""} short={a.short} head={a.head}
      lead={a.lead && <>{a.lead}{step === "map" && got.res.answer && <Against runId={run.id} of={got.res.answer} />}</>}
      absent={a.absent} meanwhile={a.meanwhile} own={step === have[0] && (run.siteOrigin && got.res.answer?.heights?.corner !== undefined ? <PlacedBy runId={run.id} at={run.siteOrigin} file={run.name} /> : !!got.res.plan?.unplacedLocal?.length && !run.siteOrigin && <StartPlace runId={run.id} />)}
      go={to(a.next)} card={step !== "map" && a.card?.rows.length ? <StageTable card={a.card} /> : null} />
  );
}

/** After the last step: the report as it is, or - nothing written yet - the automatic one of this recording. */
async function toReport(run: RunInfo) {
  readReport();
  if (useApp.getState().ws.report?.doc?.text.trim()) { actions.openReport(); return; }
  const { writeReady } = await import("../reportReady");
  actions.openReport();
  await writeReady("auto", [run]).catch((e) => useApp.getState().toast({ kind: "error", text: String((e as Error).message) }));
}

/** (the short line has no full stop: that alone is nothing more to read) */
const bare = (x: string) => x.replace(/[\u2066-\u2069]/g, "").trim().replace(/\.$/, "");

/** The line itself: whole, or only the largest finding with the rest a press away (nothing at all when nothing was found and there is
 *  no step to go on to); `go`, the next step, stands at one place on every tab, whether the line is whole or short; `more`: how many
 *  findings are behind the press. × takes it off this tab - the plot's ⋯ menu brings it back. */
function Line({ tab, step, run, mark, before = "", short, head, lead, next, go, own, absent, meanwhile, card, more = 0 }: { absent?: string; meanwhile?: string; card?: ReactNode; own?: ReactNode; run: string; mark?: RunMark | null; /** said in `head` before the first item: how it ended */ before?: string; more?: number; tab: Tab; step: string; short: string; head: string; lead: ReactNode; next?: ReactNode; go?: ReactNode }) {
  const t = useT();
  const as = useApp((s) => s.runLineAs);
  const [open, setOpen] = useState(false);
  const whole = as === "full" || open;
  // the first item's place on this tab's map, by its number: the map draws the mark (Globe3D), a press here goes to it
  const map = mark ? tab.plots.find((p) => p.mode === "3d" || p.mode === "geo") : undefined, seen = !!map && (whole || !!short);
  useEffect(() => {
    if (!seen || !mark) return;
    const mine = { run, mark };
    useApp.setState({ runMark: mine });
    return () => useApp.setState((s) => (s.runMark === mine ? { runMark: null } : {}));
  }, [seen, run, mark]);
  if (!whole && !short && !go && tab.runLine !== "shown") return null;
  const file = <OfFile runId={run} />;
  const badge = seen && mark && map && <button className="ra-mark" style={{ background: mark.color }} aria-label={t("raMark", { what: mark.what })} title={t("raMark", { what: mark.what })}
    onClick={() => { if (mark.t !== null) goToFinding(mark.t, null); mapFly.get(map.id)?.({ lat: mark.lat, lon: mark.lon, alt: mark.alt ?? undefined }); }}>{mark.n}</button>;
  const end = <span className="ra-end">{go}<button className="iconbtn sm ra-close" aria-label={t("raClose")} title={t("raCloseHint")} onClick={() => actions.setRunLine(tab.id, "hidden")}>×</button></span>;
  if (!whole) return (
    <section className="run-answer ra-short" aria-label={t("raLabel")} data-step={step}>
      {file}{badge}<div className="ra-row"><p className="ra-one">{short || head}</p>
      {(!!lead || !!next || !!short && bare(short) !== bare(head)) && <button className="linkbtn ra-more" aria-expanded={false} onClick={() => setOpen(true)}>{more > 0 ? t("raMoreN", { n: more }) : t("raMore")}</button>}</div>{end}
      {meanwhile && <p className="ra-meanwhile">{meanwhile}</p>}
      {(absent || own) && <div className="ra-under">{absent && <p className="ra-absent">{absent}</p>}{own}</div>}{card}
    </section>
  );
  return (
    <section className="run-answer" aria-label={t("raLabel")} data-step={step}>
      <div className="ra-text">
        {file}
        <h2 className="ra-head">{badge && before && head.startsWith(before) ? <>{before} {badge}{head.slice(before.length).trimStart()}</> : <>{badge}{head}</>}</h2>
        {meanwhile && <p className="ra-meanwhile">{meanwhile}</p>}
        {lead && <p className="ra-lead">{lead}{open && as !== "full" && <button className="linkbtn ra-less" aria-expanded onClick={() => setOpen(false)}>{t("raLess")}</button>}</p>}
        {(absent || own) && <div className="ra-under">{absent && <p className="ra-absent">{absent}</p>}{own}</div>}
      </div>
      {next}{end}{card}
    </section>
  );
}

/** Whose answer it is, where more than one recording is open. */
function OfFile({ runId }: { runId: string }) {
  const runs = useApp((s) => s.runs);
  return openRecordings(runs).length > 1 ? <bdi className="ra-file">{fileLabel(runs, runId)}</bdi> : null;
}

const ROWS = 7;
/** GEN 8: what proves a stage's answer - a row per aim, per loop, per actuator; the ones that are off marked, and pressed to go there. */
function StageTable({ card }: { card: StageCard }) {
  const t = useT();
  const [all, setAll] = useState(false);
  // more than fit: the ones that are off first, in the order they stand
  const rows = all || card.rows.length <= ROWS + 1 ? card.rows : [...card.rows].sort((a, b) => Number(b.off) - Number(a.off)).slice(0, ROWS);
  const go = (r: StageCard["rows"][0]) => goToFinding(r.t, r.t, r.ids[r.ids.length - 1]);
  return (
    <div className="ra-card">
      <table>
        <thead><tr>{card.cols.map((c) => <th key={c} scope="col">{c}</th>)}</tr></thead>
        <tbody>{rows.map((r, i) => (
          <tr key={i} className={r.off ? "off" : ""} data-off={r.off ? "1" : "0"}>
            {r.cells.map((c, k) => (k ? <td key={k}><bdi>{c}</bdi></td>
              : <th key={k} scope="row">{r.off && r.t !== null ? <button className="linklike" title={t("chkGoHint")} onClick={() => go(r)}>{c}</button> : c}</th>))}
          </tr>))}</tbody>
      </table>
      {card.rows.length > ROWS + 1 && <button className="linkbtn ra-rows" aria-expanded={all} onClick={() => setAll(!all)}>{all ? t("raLess") : t("raRows", { n: card.rows.length - ROWS })}</button>}
    </div>
  );
}

/** Local metres have the place somebody wrote: whose word it is, where, and one press to change it. */
function PlacedBy({ runId, at, file }: { runId: string; at: { at: number[]; via: string }; file: string }) {
  const t = useT();
  const [open, setOpen] = useState(false);
  const [la, lo] = at.at, pos = `${Math.abs(la).toFixed(2)} ${la < 0 ? "S" : "N"} ${Math.abs(lo).toFixed(2)} ${lo < 0 ? "W" : "E"}`;
  return open ? <StartPlace runId={runId} at={at.at} done={() => setOpen(false)} />
    : <p className="ra-placed">{t(at.via === file ? "raPlacedNote" : "raPlacedBy", { file: at.via })} <bdi dir="ltr">{pos}</bdi>. <button className="linkbtn" onClick={() => setOpen(true)}>{t("raWhere")}</button></p>;
}

/** GEN 7: local metres that start nowhere known: where they start, typed here - kept beside the recording, and the map drawn. */
function StartPlace({ runId, at, done }: { runId: string; at?: number[]; done?: () => void }) {
  const t = useT();
  const [text, setText] = useState(at?.join(", ") ?? ""), [busy, setBusy] = useState(false);
  const v = text.split(/[\s,;]+/).filter(Boolean).map(Number);
  const ok = (v.length === 2 || v.length === 3) && v.every(Number.isFinite) && Math.abs(v[0]) <= 90 && Math.abs(v[1]) <= 180;
  const put = async () => {
    setBusy(true);
    try {
      await api.keepOrigin(runId, [v[0], v[1], v[2] ?? 0]);
      const runs = await api.listRuns();
      useApp.setState({ runs });
      await (await import("../found")).placeRun(runId);
      done?.();
    } catch (e) { useApp.getState().toast({ kind: "error", text: (e as Error).message }); }
    setBusy(false);
  };
  return (
    <form className="ra-start" onSubmit={(e) => { e.preventDefault(); if (ok && !busy) void put(); }}>
      <label>{t("raStart")} <input dir="ltr" value={text} placeholder="47.3921, 9.6512, 412" title={t("raStartTip")} onChange={(e) => setText(e.target.value)} /></label>
      <button className="btn" type="submit" disabled={!ok || busy}>{t("raStartGo")}</button>
    </form>
  );
}

const fileOf = (p: string) => p.slice(Math.max(p.lastIndexOf("/"), p.lastIndexOf("\\")) + 1);
/** What the navigation is compared with, changed here: kept in the recording's names file, so the map, the checks and the
 *  report compare with the same. Nothing to choose from: no control (the sentence before it says what was done). */
function Against({ runId, of }: { runId: string; of: Compared }) {
  const t = useT();
  const kept = useApp((s) => s.runs.find((r) => r.id === runId)?.names?.reference);
  const [busy, setBusy] = useState(false);
  if (!of.said || of.choices.length < 2) return null;
  const put = async (name: string | null) => {
    setBusy(true);
    try {
      const r = await api.keepReference(runId, name);
      const runs = await api.listRuns();
      useApp.setState((s) => { const chainOf = { ...s.chainOf }; delete chainOf[runId]; return { runs, chainOf }; });
      useApp.getState().toast({ kind: "info", text: name ? t("raAgainstDone", { name, file: fileOf(r.file ?? r.wouldWrite ?? "") }) : t("raAgainstBack") });
      const { showReference } = await import("../found");
      await showReference(runId, name);
    } catch (e) { useApp.getState().toast({ kind: "error", text: (e as Error).message }); }
    setBusy(false);
  };
  return (
    <select className="ra-against" value={of.ref ?? ""} disabled={busy} aria-label={t("raAgainst")} title={t("raAgainstTip", { file: "names.json" })}
      onChange={(e) => void put(e.target.value === "\n" ? null : e.target.value)}>
      {of.ref === null && <option value="" disabled>{t("raAgainstNone")}</option>}
      {of.choices.map((c) => <option key={c.name} value={c.name}>{c.name}</option>)}
      {kept && <option value={"\n"}>{t("raAgainstUsual")}</option>}
    </select>
  );
}

/** The finding on a time plot: the one that shows its signal in this tab, else a tab of its own - never put into a map. */
function show(line: RunLine, runId: string) {
  const sig = line.signal ? `${runId}/${line.signal}` : null;
  const tab = activeTab(useApp.getState().ws);
  if (sig && !tab.plots.some((p) => (!p.mode || p.mode === "time") && p.signals.some((s) => s.sig === sig))) actions.plotSignalsInNewTab([sig], line.signal!);
  goToFinding(line.t0, line.t1 ?? line.t0);
}

/** WA-8: any recording, as it opened: what stands out in it most, and *Show it* - the place, on the plots. */
function Failed({ err, again }: { err: string; again: () => void }) {
  const t = useT();
  return <p className="hint ra-wait ra-failed" role="status">{t("raFailed", { err })} <button className="linkbtn" onClick={again}>{t("tryAgain")}</button></p>;
}

function LookLine({ tab, runId, go }: { tab: Tab; runId: string; go?: ReactNode }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const [line, setLine] = useState<RunLine | null>(null);
  const [err, setErr] = useState("");
  const [again, setAgain] = useState(0);
  const key = useLineKey(runId);
  useEffect(() => {
    let gone = false;
    lineOf(runId, lang, key, () => !gone).then((l) => { if (!gone) { setLine(l); setErr(""); } }).catch((e) => { if (!gone) { setLine(null); setErr(String((e as Error).message)); } });
    return () => { gone = true; };
  }, [runId, lang, key, again]);
  if (err) return <Failed err={err} again={() => { setErr(""); setAgain((n) => n + 1); }} />;
  if (!line) return null;
  return (
    <Line tab={tab} step="look" run={runId} mark={line.mark} meanwhile={line.meanwhile || undefined} go={go} short={line.short} head={line.head} more={line.n - 1}
      lead={<><span>{line.brief}</span> <span className="ra-looked">{line.looked}</span>{line.nav && <Against runId={runId} of={line.nav} />}</>}
      next={line.t0 !== null && <button className="btn primary ra-next" onClick={() => show(line, runId)}>{t("raShow")}</button>} />
  );
}
