/* The Run screen of a study run from the app (rules T2, U; the owner, 2026-12-23: he could not find "where each thing goes").
   From the top: the answer - what the button will run, or the round that runs - with ONE main button, *Try one* and *More*
   (RunMore); what the rounds so far say, one line each (RoundNotices); the program, and behind it the real line of the run
   selected and the results' folder (RunSettings, CommandPreview, Folders), open until a round came back well and when
   something in them is wrong; the runs about to be sent, with how they are chosen above them (RunTable). The demo's
   controls are here too, and a table opened alone gets its study file here, with *Run from the app*. */
import { onStudy } from "../../sweeps/keptStudies";
import LoopAnswer from "./LoopAnswer";
import { useEffect, useState } from "react";
import { fmtInt, useT } from "../../i18n";
import { useApp } from "../../store";
import { Icon } from "../../icons";
import { useSweeps } from "../../sweeps/state";
import { hasGoal, knowsOutputs, mcSamples, pickOf, planColumns, readiness, round1Parts, setPick } from "../../sweeps/setup";
import { MANY_RUNS, usePool } from "../../sweeps/pool";
import type { RoundPick, RoundTable as NextTable } from "../../sweeps/studyTypes";
import type { Check } from "../../sweeps/helpApi";
import { demoAction, editStudy, isUnsaved, launcherCommand, roundChoice, sendToLauncher, setupFromOpenTable, suggestNext } from "../../sweeps/studyStore";
import { Field } from "./Field";
import { FieldHelp, ReadLine } from "./FieldHelp";
import { toRunField } from "../../sweeps/folds";
import { Advanced, RunHow } from "./RunSettings";
import { Opened } from "./Opened";
import { writtenRound } from "../../sweeps/writtenRound";
import { MoreMenu, type MoreState, type Panel, type Tab } from "./RunMore";
import { CommandRow, TryAnswer } from "./CommandPreview";
import { fixCheck } from "../../sweeps/fixCheck";
import { useLastReport } from "../../sweeps/lastReport";
import RoundNotices from "./RoundNotices";
import { TableChanges } from "./ColumnValues";
import { useCheck } from "../../sweeps/useHelp";
import { newOutputs } from "../../sweeps/tried";
import { saidText } from "../../sweeps/helpText";
import NextTabs from "./RoundsView";
import { AroundInputs } from "./AroundInputs";
import { aroundSaid, setWords } from "../../sweeps/around";
import { useNextTable, useSentRound, useSentTable, type View } from "../../sweeps/roundTable";
import { studyApi } from "../../sweeps/studyApi";
import type { TryRun } from "../../sweeps/studyTypes";
import { chooseWay } from "../../sweeps/nextWay";
import { writeEdits } from "../../sweeps/runEdits";
import { atTime, before, timeOf } from "../../sweeps/roundNow";
import { loopAct } from "../../sweeps/loopAct";
import { onPlaceRequest, placeAsked, takePlace } from "../../sweeps/studyOpen";
import type { TableState } from "./RunTable";
import { askClean } from "../../sweeps/askClean";
import { goFlow } from "../../sweeps/goFlow";
import { confirmAsk } from "../Overlays";
import { notify, notifyError } from "../../sweeps/notify";
import { saveStudyDialog } from "./StudyPanel";
import ConvergenceChart from "./ConvergenceChart";
import LoopSection, { NowLine, Paused, RunButtons, RunUntil } from "./LoopSection";
import NextChoice, { Branches, PoolTake, StopWhen, StrategySelect } from "./NextChoice";
import ScenarioChoice from "./ScenarioChoice";
import { Example } from "./Example";

let confirmedThisSession = false;                // W17: the launcher command is shown once per session
/** The round the main button runs, and whether it is round 1 of a study from nothing. */
function useRound(): { k: number; first: boolean; running: boolean; again: boolean } {
  const p = useSweeps((s) => s.common.loopProgress);
  const sent = useSweeps((s) => s.common.study?.history?.length ?? 0);
  const guess = useSweeps((s) => !!s.common.guess);
  const running = !!p?.running;
  const again = !!p?.again && !running;
  const k = (p?.round ?? sent) + (again || running ? 0 : 1);
  return { k: Math.max(1, k), first: k === 1 && !guess, running, again };
}

/** Next runs: a study's own rounds; the demo's controls; a table opened alone gets the offer of a study file. */
export default function RunPanel() {
  const t = useT();
  const common = useSweeps((s) => s.common);
  const table = useSweeps((s) => s.studies[s.active]);
  const on = useSweeps(onStudy), own = on && !!common.study && !common.demo;
  return (
    <section className="sw-run" aria-label={t("rcTitle")}>
      {!own && <h3 className="sw-run-title">{t("rcTitle")}</h3>}
      {on && common.study ? (common.demo ? <DemoControls /> : <OwnRounds />) : table ? <RunOffer /> : null}
    </section>
  );
}

/** Which round the table shows, its row and its page - shared by the bar (how many runs, *Try one run*) and the table.
 *  The round being sent, and one nothing came back from (its reasons and logs), are shown by themselves. */
function useTable(k: { running: boolean; again: boolean; outdated: boolean }): TableState {
  const sentAny = useSentRound() > 0;
  const [picked, setPicked] = useState<View | null>(null);
  const [sel, setSel] = useState<number | null>(null);
  const [page, setPage] = useState(0);
  const [only, setOnly] = useState<"" | "failed">("");
  const [n, setN] = useState(0);
  const [each, setEach] = useState(false);
  const [adds, setAdds] = useState(0);
  const view: View = !sentAny ? "next" : picked ?? (k.running || (k.again && !k.outdated) ? "sent" : "next");
  const setView = (v: View | null) => { setPicked(v); setSel(null); setPage(0); setOnly(""); };
  const [was, setWas] = useState(k.running);
  if (was !== k.running) { setWas(k.running); setView(k.running ? "sent" : null); }        // a round starts: its runs, live; it ended: the next one
  const next = useNextTable(view === "next" ? page : 0, n);
  const sent = useSentTable(view === "sent", view === "sent" ? page : 0, only, n);
  return { view, setView, sel, setSel, page, setPage, next, sent, only, setOnly, again: () => setN(n + 1), each, setEach, adds, askAdd: () => setAdds(adds + 1) };
}

function OwnRounds() {
  const t = useT();
  const { k, running, again } = useRound();
  const outdated = useSweeps((s) => !!s.common.loopProgress?.outdated);
  const table = useTable({ running, again, outdated });
  // the answer of *Try one*, when it ran, and its place while it runs (what is under it must not move when it comes)
  const [tried, setTried] = useState<{ r: TryRun; at: number } | "running" | null>(null);
  const [tab, setTab] = useState<Tab>("runs");
  const [open, setOpen] = useState<ReadonlySet<Panel>>(new Set());
  const show = (p: Panel, on: boolean) => setOpen((x) => { const y = new Set(x); if (on) y.add(p); else y.delete(p); return y; });
  const more: MoreState = { tab, setTab, open, show };
  // Ctrl+K "Scenarios for each proposed point" is in Advanced: opened for it (ScenarioChoice takes the request)
  useEffect(() => {
    const go = () => { if (takePlace("map")) setTab("map"); if (placeAsked() === "scenarios") setOpen((x) => new Set(x).add("advanced")); };
    go();
    return onPlaceRequest(go);
  }, []);
  const stop = useStopped(k, table);
  return (
    <>
      <NextRound table={table} stop={stop} tried={tried && tried !== "running" ? tried.r : null} onTried={(r) => setTried(r && r !== "running" ? { r, at: Date.now() } : r)} more={more} />
      {open.has("until") && <Opened title={t("rxStopTitle")} className="rc-until" onClose={() => show("until", false)}><RunUntil stopped={stop.stopped} /><StopWhen /></Opened>}
      {open.has("advanced") && <Advanced onClose={() => show("advanced", false)}><RoundsMore k={k} table={table} /></Advanced>}
      {tried === "running" && <div className="su-tried" role="status"><p>{t("suTryBusy")}</p></div>}
      {tried && tried !== "running" && <TryAnswer r={tried.r} at={tried.at} onClose={() => setTried(null)} />}
      <RunHow k={k}><SelectedRun k={k} s={table} /></RunHow>
      <NextTabs table={table} tab={tab} onLimit={() => show("advanced", true)} onRuns={() => setTab("runs")} how={<HowChosen table={table} />} />
    </>);
}

/** Above the runs: how they are chosen - round 1 from the values typed, a later one by its strategy, with what the way needs. */
function HowChosen({ table }: { table: TableState }) {
  const study = useSweeps((s) => s.common.study)!;
  const { first, again, running } = useRound();
  const outdated = useSweeps((s) => !!s.common.loopProgress?.outdated);
  const [many, setMany] = useState(false);
  const setup = readiness(study, useSweeps((s) => s.common.guess)).missing.some((m) => m !== "command");
  const nx = table.next.t;
  if (running || setup || table.view === "sent" || nx?.kind === "resend") return null;     // a round sent again is not chosen anew
  // every round before was left out: this is the start again, not "near the best"
  if (first || nx?.start) return <><TakeFromEnvelope /><TakeNotes /></>;
  if (again && !outdated) return null;
  const typed = nx?.typed;
  return <><StrategySelect typed={typed} left={nx?.left} around={nx?.around !== undefined} onMany={() => setMany(true)} />{many && !typed?.on && <PoolTake />}{!typed?.on && <NextChoice />}{nx?.around?.mode === "one" && !typed?.on && <AroundInputs a={nx.around} />}</>;
}

/** The command of the row selected in the table (the first one when none is). */
function SelectedRun({ k, s }: { k: number; s: TableState }) {
  const t = useT();
  const nx = s.next.t, next = s.view === "next";
  const row = (next ? nx?.rows : s.sent.t?.rows)?.find((r) => r.n === s.sel);
  const wrong = row?.problem && row.problem.code !== "same";
  // nothing to show the command of: said in the table; here only that it follows
  const none = next && nx && ["none", "exhausted", "ask", "running"].includes(nx.kind);
  const tag = next ? `${nx?.proposal ?? ""}|${JSON.stringify(row?.values ?? nx?.counts ?? "")}` : `${s.sent.t?.round ?? ""}`;
  return <CommandRow k={k} view={s.view} n={row?.n} off={!!row?.off} tag={tag} say={none ? t("rnCmdNoRun") : wrong ? t("rnCmdBadRow", { n: row!.n }) : undefined} />;
}

/** D4 / D5: why the round cannot be sent now, "" when it can - what is not given yet (`miss`), an error of the study's
 *  checks (`elsewhere`: those whose field is not on this screen, said here with their fix), a run that cannot be sent. */
interface Stop { miss: string[]; stopped: string; quiet: boolean; elsewhere: Check[] }
const SAID_AS_MISSING = new Set(["no_command", "no_inputs", "no_values"]);
const HERE = new Set(["command", "program", "program_folder"]);
function useStopped(k: number, table: TableState): Stop {
  const t = useT();
  const study = useSweeps((s) => s.common.study)!;
  const guess = useSweeps((s) => s.common.guess);
  const miss = readiness(study, guess).missing;
  const errors = (useCheck(k)?.checks ?? []).filter((c) => c.level === "error" && !SAID_AS_MISSING.has(c.code));
  const nx = table.next.t, known = !!nx && !table.next.busy && nx.total > 0;
  const elsewhere = errors.filter((c) => !HERE.has(c.where?.field ?? ""));
  const first = elsewhere[0] ?? errors[0];
  const none = nx?.kind === "none" && !table.next.busy ? (nx.code === "none_counted" ? t("rvNoneCounted") : nx.error) : "";         // the server cannot make the round: it says why
  const used = nx?.kind === "exhausted" && !table.next.busy;                   // said in the table, with what to do
  const stopped = miss.length ? t("rcMissingTitle", { k }) : first ? saidText(t, "check", first)
    : known && (nx.problem_count > 0 || !nx.counts.runs) ? (nx.problem_count > 0 ? t("rnBlocked") : nx.held && nx.held.runs === nx.total ? t("rvAllHeld", { k: nx.held.rounds.join(", ") }) : t("rtNoneTicked")) : used ? nx.unsent ? t("rtUnsent", { k: nx.unsent.round, n: nx.unsent.runs }) : aroundSaid(t, nx.around) || t("rtExhausted") : none;
  return { miss, stopped, quiet: miss.length > 0 || elsewhere.length > 0 || ((used || !!none) && table.view === "next"), elsewhere };
}

/** SM-E4: one run started now, apart from every round - the row selected, else the first. What it did is said under its
 *  command. */
function TryOne({ table, missing, main, onTried }: { table: TableState; missing: boolean; main: boolean; onTried: (r: TryRun | "running" | null) => void }) {
  const t = useT();
  const [busy, setBusy] = useState(false);
  const go = async () => {
    if (isUnsaved() || !useSweeps.getState().common.path) { if (!(await saveStudyDialog(t, "run"))) return; }
    const path = useSweeps.getState().common.path;
    if (!path) return;
    setBusy(true); onTried("running");
    // (the round is asked again: how long it takes is known now)
    try { onTried(await studyApi.tryRun(path, table.view, table.sel ?? undefined)); table.again(); } catch (e) { onTried(null); notifyError(e); } finally { setBusy(false); }
  };
  // asked for from Columns (*Try one run* where there is no goal yet): done here, once
  const asked = useSweeps((s) => s.tryAsked);
  useEffect(() => {
    if (!asked) return;
    useSweeps.setState({ tryAsked: false });
    if (!missing) void go();
    // eslint-disable-next-line react-hooks/exhaustive-deps -- the request is taken once
  }, [asked]);
  return <button className={`btn ${main ? "primary" : "outline"} su-try`} disabled={busy || missing} title={t("suTryTip")} onClick={() => { void go(); }}>{t(busy ? "suTryBusy" : "rnTry")}</button>;
}

/** SX2: the space as Columns defines it - read only here (each round takes from it; it is edited in Columns). */
function SpaceSummary() {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const study = useSweeps((s) => s.common.study)!;
  const path = useSweeps((s) => s.common.path);
  const { pool } = usePool(study, path);
  const cols = planColumns(study).filter((c) => (c.role === "param" || c.role === "hold") && c.text);
  if (!cols.length) return null;
  const r = readiness(study);
  const runs = pool?.runs ?? r.fullRuns;
  return (
    <div className="rc-space" aria-label={t("rcSpace")} title={t("rcSpaceHint")}>
      <span className="su-row"><b>{t("rcSpace")}</b>{runs !== null && runs !== undefined && <span className="card-meta rc-space-runs">{t("rcSpaceRuns", { runs: fmtInt(runs, lang) })}</span>}
        <button className="linklike rc-space-edit" onClick={() => useSweeps.setState({ part: "setup" })}>{t("rcSpaceEdit")} →</button></span>
      <ul className="rc-space-list">
        {cols.map((c) => <li key={c.name} data-col={c.name} className={c.role === "hold" ? "hold" : ""}><bdi dir="ltr"><b>{c.name}</b>: <code>{c.text}</code></bdi></li>)}
      </ul>
    </div>
  );
}

/** SX2: what round 1 runs, one count wherever it is said (the guide, Next runs, the Map): the start grid, or what
 *  `start.pick` takes from the envelope (counted by the server). */
export function Round1Count() {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const study = useSweeps((s) => s.common.study)!;
  const path = useSweeps((s) => s.common.path);
  const pick = pickOf(study);
  const { pool } = usePool(study, path, pick);
  const r = readiness(study);
  const took = pick ? pool?.pick : null;
  // MC: per run, each set x scenario runs once per seed - said as a factor of its own (the server's pool counts them)
  const samples = mcSamples(study, pool?.scenarios);
  const c = took ? round1Parts(took.sets, pool?.combos ?? 1, samples, true) : pick ? null : r.runs > 0 ? round1Parts(r.sets, r.combos, samples, false) : null;
  if (!c) return null;
  const n = { sets: fmtInt(c.sets, lang), combos: fmtInt(c.combos, lang), runs: fmtInt(c.runs, lang) };
  return <span className="card-meta rc-round1" data-runs={c.runs} data-samples={c.samples}>
    {c.samples > 1 ? t("rcRound1Mc", { ...n, samples: fmtInt(c.samples, lang) }) : t("rcRound1", n)}</span>;
}

/** A table opened alone: to run its next sets from the app it needs a study file - made from the table (its
 *  columns' roles and goal), the problem definition then says what is still missing. */
function RunOffer() {
  const t = useT();
  const make = async () => {
    try { if (await setupFromOpenTable()) useSweeps.setState({ part: "run" }); } catch (e) { notifyError(e); }
  };
  return (
    <div className="card rc-offer">
      <p className="card-meta">{t("rcOfferHint")}</p>
      <div className="card-next"><button className="btn outline sm rc-make" onClick={() => { void make(); }}>{t("rcOffer")}</button></div>
    </div>
  );
}

/** W15 / W17 (C9: the one place a round is written or run by hand) - the ways to run that are not
 *  the main button. */
function OtherWays({ table }: { table: TableState }) {
  const t = useT();
  const study = useSweeps((s) => s.common.study)!;
  const path = useSweeps((s) => s.common.path);
  const [busy, setBusy] = useState(false);
  const write = async () => {
    if (!path || isUnsaved()) { if (!(await saveStudyDialog(t, "run"))) { notify(t("cpSaveFirst"), "error"); return; } }
    setBusy(true);
    try {
      const n = await suggestNext(table.next.busy ? undefined : table.next.t?.proposal);          // the round the table shows, or nothing
      notify(n.exhausted ? t("cpExhausted") : t("cpNextDone", { k: n.round, c: n.counts.candidates, r: n.counts.runs, f: n.files.join(", ") }), n.exhausted ? "error" : "info");
    } catch (e) { notifyError(e); } finally { setBusy(false); }
  };
  // W17 (C9: was *Send to launcher* above the ranking): the written round run with the study's command - once
  // per session the exact command is shown first
  const hasCmd = !!study.launcher?.submit?.length;
  const written = writtenRound(study);
  const runThem = async () => {
    if (!path || isUnsaved()) { if (!(await saveStudyDialog(t, "run"))) return; }
    const k = writtenRound(useSweeps.getState().common.study)?.round;          // that round, by its number: never another
    if (k === undefined) return;
    try {
      const cmd = await launcherCommand(k);
      // A1: what the app noticed in the command (a column named like a built-in placeholder), above the command - asked
      // again whenever there is one
      const warn = cmd.warnings?.length ? t("cpSendWarnings", { list: cmd.warnings.join(" ") }) : undefined;
      if (!confirmedThisSession || warn) {
        if (!(await confirmAsk(t("cpSendTitle", { k }), t("cpSendText", { cwd: cmd.cwd, out: cmd.results_dir || cmd.cwd, n: cmd.submitted, cmd: cmd.command_text ?? cmd.command.join(" ") }), t("cpSendOk"), false, warn))) return;
        confirmedThisSession = true;
      }
      const clean = await askClean(t, false, k);
      if (clean === null) return;
      table.setView("sent");
      await sendToLauncher(clean, k);
      table.again();
    } catch (e) { notifyError(e); }
  };
  return (
    <section className="rc-other" aria-label={t("rcOther")}>
      <h4>{t("rcOther")}</h4>
      <div className="rc-other-row">
        {/* W15: the next runs written to the round's folder, for a launcher of your own - nothing runs */}
        <button className="btn outline sm rc-write" disabled={busy || !study.tables.length} onClick={() => { void write(); }}>{t("rcWrite")}</button>
        <span className="card-meta">{t("rcWriteHint")}</span>
      </div>
      <div className="rc-other-row">
        <button className="btn outline sm rc-send" disabled={!hasCmd || !written} onClick={() => { void runThem(); }}>{t("rcRunThem")}</button>
        <span className="card-meta">{hasCmd ? t("rcRunThemHint") : t("rsNoCommand")}</span>
      </div>
    </section>
  );
}

/** The answer: which round and how many runs, what they are, the best so far - and what is missing for it, each a link to
 *  where it is given. */
function NextRound({ table, stop, tried, onTried, more }: { table: TableState; stop: Stop; tried: TryRun | null; onTried: (r: TryRun | "running" | null) => void; more: MoreState }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const study = useSweeps((s) => s.common.study)!;
  const { k, first, again, running } = useRound();
  const p = useSweeps((s) => s.common.loopProgress);
  const outdated = !!p?.outdated;
  const r = readiness(study, useSweeps((s) => s.common.guess));
  const { miss, elsewhere, stopped, quiet } = stop;
  const report = useLastReport(p);
  const unmatched = report?.match?.state === "unmatched" && !roundChoice(study, "left_out").includes(report.round);
  // one black button at a time, the next thing to do: try one run -> add what it wrote -> say what is best -> run
  const goal = hasGoal(study), outputsKnown = knowsOutputs(study), toAdd = !!tried?.rows && newOutputs(tried, study).length > 0;
  const tryFirst = first && !running && !miss.length && !goal && !outputsKnown && !toAdd;
  const goalFirst = !running && !miss.length && !goal && outputsKnown && !toAdd;
  const setup = miss.filter((m) => m !== "command");
  const nx = table.next.t, c = nx?.counts;
  const known = !!nx && !table.next.busy && nx.total > 0;
  const cut = running ? null : p?.interrupted ?? null, left = nx?.kind === "resend" || !!cut;
  const now = running ? p?.now ?? null : null, sent = useSentRound();
  const typed = !running && !left && (!first && !again || outdated) ? nx?.typed : null;
  const runs = nx && nx.total > 0 && !running ? c!.runs : null, round = nx?.round || k;
  const title = running ? (p?.starting ? t("rvTitleStarting") : t("rvTitleNow", { k })) : miss.length ? t("rcMissingTitle", { k }) : left ? t(cut?.why === "closed" ? "rvTitleClosed" : cut?.why === "not_started" ? "rvTitleNotStarted" : cut?.why === "disk_full" ? "rvTitleDisk" : "rvTitleStopped", { k: cut?.round ?? round })
    : !runs ? t("rcRoundN", { k: round }) : runs === 1 ? t("rvTitleOne", { k: round }) : t("rvTitleRuns", { k: round, n: fmtInt(runs, lang) });
  const time = before(t, nx?.estimate);
  const back = cut ? { n: cut.back, of: cut.sent } : left && report?.round === round ? { n: report.back, of: report.sent } : null;
  return (
    <section className="rc-next" data-missing={miss.join(" ")} data-round={k}>
      <div className="rn-top">
        <div className="rn-said">
          <h1 className="rn-answer">{title}</h1>
          {running ? now && <NowLine now={now} />
            : left && cut?.why === "not_started" ? <p className="rn-why rn-not-started" role="alert">{cut.said}</p>
            : left ? back && <p className="rn-why rn-came-back">{t("rvBack", { n: fmtInt(back.n, lang), of: fmtInt(back.of, lang) })}{cut?.why === "disk_full" ? `. ${t("rvMakeRoom")}` : time && ` · ${time}`}</p>
              : !setup.length && !!c?.runs && <RoundMath nx={nx!} all={!stopped && (first || goal) && !tryFirst ? first || !!nx!.start ? "start" : "left" : null} />}
        </div>
        <RunButtons k={k} first={first} stopped={stopped} runs={runs} left={left} shown={known ? nx.proposal : undefined} quiet={tryFirst || goalFirst || toAdd}
          tryOne={<TryOne table={table} missing={miss.length > 0} main={tryFirst} onTried={onTried} />}
          more={<MoreMenu s={more} table={table} running={running} sent={sent} any={!!study.history?.length || !!p?.points.length || !!p?.error} />} />
      </div>
      <RoundNotices table={table} report={report} unmatched={unmatched} />
      {!!p?.slept && <p className="card-meta rc-slept" role="note">{t("rvSlept", { a: atTime(p.slept.from, lang), b: atTime(p.slept.to, lang) })}</p>}
      {now?.paused && <Paused now={now} onGoOn={() => { void loopAct(t, "go_on"); }} onStop={() => { void loopAct(t, "stop_now"); }} />}
      {again && !left && !miss.length && !unmatched && (outdated || !p?.failed_round) && <p className="card-meta rc-again" data-outdated={outdated ? "1" : "0"}>{t(outdated ? "rcOutdated" : "rcAgain", { k })}</p>}
      {miss.length > 0 && <p className="card-meta rc-missing">{t("rcMissingList")}{" "}
        {setup.length > 0 && <button className="linklike rc-setup" onClick={() => goFlow("columns")}>{setup.map((m) => (m === "params" ? t("rcMissParams") : t("rcMissRange", { list: r.noValues.params.join(", ") }))).join(", ")}</button>}
        {setup.length > 0 && miss.includes("command") && ", "}
        {miss.includes("command") && <button className="linklike rc-to-command" onClick={() => toRunField(".su-program")}>{t("rcMissCommand")}</button>}</p>}
      {elsewhere.slice(0, 3).map((x) => <div key={`${x.code}${x.where?.column ?? ""}`} className="rc-check"><ReadLine check={x} onFix={(y, choice) => { void fixCheck(y, choice); }} />
        <button className="linklike rc-check-go" onClick={() => goFlow("columns")}>{t("rxToColumns")}</button></div>)}
      {r.noValues.scenarios.length > 0 && <p className="card-meta sw-warn rc-no-values">{t("rcNoValues", { list: r.noValues.scenarios.join(", ") })}{" "}
        <button className="linklike" onClick={() => goFlow("columns")}>{t("rcNoValuesGo")}</button></p>}
      {!goal && !toAdd && <GoalNeeded first={first} outputs={!tryFirst} main={goalFirst} />}
      <LoopSection k={k} stopped={stopped} missing={quiet} unmatched={unmatched} />
      {typed && <TypedSaid typed={typed} />}
      {!running && <TableChanges />}
    </section>
  );
}

/** "6 new combinations near the best × 2 values of wind · 7 at a time: about 57 hours" - as the table holds it: what is sent. */
function RoundMath({ nx, all }: { nx: NextTable; all: "start" | "left" | null }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const study = useSweeps((s) => s.common.study)!;
  const path = useSweeps((s) => s.common.path);
  const { pool } = usePool(study, path, pickOf(study));
  // the runs that complete earlier combinations have a line of their own, above the table
  const extra = nx.complete?.ticked && !nx.counts.off && !nx.counts.added && nx.counts.sets > nx.complete.n ? nx.complete : null;
  const c = { ...nx.counts, sets: nx.counts.sets - (extra?.n ?? 0) }, per = c.sets ? (nx.total - (extra?.runs ?? 0) - (nx.held?.runs ?? 0)) / c.sets : 0, seeds = mcSamples(study, pool?.scenarios), times = per / Math.max(1, seeds);
  const held = planColumns(study).filter((x) => (x.role === "hold" || x.role === "assume") && nx.columns.some((y) => y.name === x.name)).map((x) => x.name);
  const whole = Number.isInteger(times) && !c.added && !c.off;                 // runs unticked or added: the button's number says it
  const n = fmtInt(c.sets, lang), way = nx.kind === "new" && c.sets > 1 ? nx.way : "", a = nx.kind === "new" ? nx.around : null;
  // how much of everything typed it is, and all of it in one press beside it
  const of = pool && !pool.estimated ? pool.sets : null, sized = nx.kind === "new" && of !== null && !c.added && !c.off ? { n, of: fmtInt(of, lang) } : null;
  const pick = pickOf(study)?.how ?? "grid";
  const part = !sized ? "" : nx.way === "start" ? (c.sets >= of! ? t("rvAllOf", { n }) : t(pick === "spread" ? "rvSpreadOf" : pick === "first" ? "rvFirstOf" : pick === "where" ? "rvWhereOf" : "rvGridOf", sized))
    : "";
  const l = nx.left, mine = nx.way === "left";
  const rest = !all || nx.kind !== "new" || mine ? null : all === "start" ? (pool && !pool.estimated && pool.runs !== null && pool.runs <= MANY_RUNS ? { runs: pool.runs, all: true, of: 0, sets: 0 } : null) : l?.sets ? { runs: l.runs + (nx.complete?.ticked ? nx.complete.runs : 0), all: l.all, of: l.rest.sets, sets: l.sets } : null;
  // the ticks and changes are this list's: all of it is all of it, and that is said (the number is what starts)
  const own = c.changed || c.added ? t("rvNoChanges") : c.off ? t("rvUntickedToo") : "";
  const leftSaid = mine && l ? (l.all ? t("rvLeftOf", { n }) : t("rvLeftSome", { n, of: fmtInt(l.rest.sets, lang) })) : "";
  const said = [part || leftSaid ? part || leftSaid : a?.mode === "one" && a.values ? (!a.best ? t("rvAroundThis", { n, set: `\u2066${setWords(a.values)}\u2069` }) : c.sets === 1 ? t("rvAroundOne") : t("rvAround", { n }))
    : a?.mode === "several" && way === "near" && a.of.length + a.more > 1 ? t("rvAroundFew", { n, m: a.of.length + a.more }) : way === "near" ? t("rvNear", { n }) : way === "pool" ? t("rvPool", { n }) : way === "typed" ? t("rvTyped", { n }) : c.sets === 1 ? t("rxOneSet") : t("rxSets", { sets: n }),
    ...(whole && times > 1 && nx.tables.length > 1 ? [t("rxTimesTables", { n: fmtInt(times, lang), t: nx.tables.length })] : whole && times > 1 && held.length ? [held.length === 1 ? t("rxTimesCol", { n: fmtInt(times, lang), col: `\u2068${held[0]}\u2069` }) : t("rxTimesMany", { n: fmtInt(times, lang), cols: `\u2068${held.join(", ")}\u2069` })] : []),
    ...(whole && seeds > 1 ? [t("rxTimesSeeds", { n: fmtInt(seeds, lang) })] : [])];
  const time = before(t, nx.estimate);
  return <p className="rn-why rc-math" title={a?.mode === "several" && a.of.length ? t("rvAroundFewTip", { n: a.of.length + a.more, list: a.of.map((x) => setWords(x.values)).join(" · ") }) : undefined} data-runs={c.runs} data-sets={c.sets}>{said.join(" × ")}{time && <> · <span className="rn-time">{time}</span></>}
    {nx.held && <> · <span className="rn-held" data-n={nx.held.runs}>{t(nx.held.runs === 1 ? "rvHeldOne" : "rvHeld", { n: fmtInt(nx.held.runs, lang), k: nx.held.rounds.join(", ") })}</span></>}
    {rest && rest.runs > c.runs && <>{" · "}<button className="linklike rn-run-all" data-runs={rest.runs} onClick={() => {
      editStudy((x) => { const y = writeEdits(x, null); return all === "start" ? setPick(y, { how: "all" }) : chooseWay(y, "left", !!nx.typed); });
      void loopAct(t, "next");
    }}>{[rest.all ? t(all === "start" ? "rvRunAll" : "rvRunLeft", { runs: fmtInt(rest.runs, lang) }) : t("rvRunMore", { n: fmtInt(rest.sets, lang), of: fmtInt(rest.of, lang), runs: fmtInt(rest.runs, lang) }), own, timeOf(t, nx.estimate, rest.runs)].filter(Boolean).join(", ")}</button></>}</p>;
}

/** D1: what was typed since the last round, and whether this round runs it. */
function TypedSaid({ typed }: { typed: NonNullable<NextTable["typed"]> }) {
  const t = useT();
  const list = typed.changed.map((c) => t("rxFromTo", { col: `\u2068${c.column}\u2069`, was: `\u2066${c.was}\u2069`, now: `\u2066${c.now}\u2069` })).join(" · ");
  return <p className="rl rx-typed" role="status" data-on={typed.on ? "1" : "0"}>{t(typed.on ? "rxChanged" : "rxChangedNot", { list })}</p>;
}

/** Advanced, of the rounds: how the ones after round 1 are chosen, in which scenarios. */
function RoundsMore({ k, table }: { k: number; table: TableState }) {
  const t = useT();
  const { first } = useRound();
  const options = useSweeps((s) => !!s.common.study?.options);
  return (
    <>
      {first && <section className="rc-after" aria-label={t("rxAfterTitle")}><h4>{t("rxAfterTitle")}</h4>
        <div className="su-row"><StrategySelect /><PoolTake /></div><NextChoice all /></section>}
      {options && <section><Branches /></section>}
      <section className="rc-round-more" aria-label={t("rcWhich")}><h4>{t("rcWhich")}</h4><ScenarioChoice first={k === 1} /><SpaceSummary /></section>
      <OtherWays table={table} />
    </>
  );
}

const HOWS: { how: RoundPick["how"] | "grid"; key: "tkGrid" | "tkFirst" | "tkSpread" | "tkWhere" | "tkAll"; tip: "tkGridTip" | "tkFirstTip" | "tkSpreadTip" | "tkWhereTip" | "tkAllTip" }[] = [
  { how: "grid", key: "tkGrid", tip: "tkGridTip" }, { how: "first", key: "tkFirst", tip: "tkFirstTip" }, { how: "spread", key: "tkSpread", tip: "tkSpreadTip" },
  { how: "where", key: "tkWhere", tip: "tkWhereTip" }, { how: "all", key: "tkAll", tip: "tkAllTip" },
];
const setTake = (p: RoundPick | null) => editStudy((x) => setPick(x, p));

/** EV1: what round 1 takes from the envelope - the start grid (as before), or the first n / a spread n / where a
 *  condition holds / all of it; the count of what that is comes from the server (the envelope is never listed here). */
function TakeFromEnvelope() {
  const t = useT();
  const pick = pickOf(useSweeps((s) => s.common.study)!);
  const how = pick?.how ?? "grid";
  const choose = (h: RoundPick["how"] | "grid") => setTake(h === "grid" ? null : { how: h, n: h === "where" ? null : pick?.n ?? 20, where: pick?.where ?? "" });
  return (
    <span className="tk" data-how={how}>
      <select className="tk-how" value={how} aria-label={t("tkTake")} title={t(HOWS.find((h) => h.how === how)!.tip)} onChange={(e) => choose(e.target.value as RoundPick["how"] | "grid")}>
        {HOWS.map((h) => <option key={h.key} value={h.how}>{t(h.key)}</option>)}</select>
      {how === "where" && <Field num value={pick?.where ?? ""} label={t("tkWhere")} className="tk-where" onDone={(v) => setTake({ ...pick!, where: v.trim() })} />}
      {how === "where" && <Example say="where" field="conditions" />}
      {how === "where" && <FieldHelp field="conditions" />}
      {pick && how !== "all" && <Field num value={pick.n ? String(pick.n) : ""} label={t("tkN")} className="tk-n" ph={how === "where" ? "∞" : undefined}
        onDone={(v) => setTake({ ...pick, n: v.trim() && Number.isFinite(+v) ? Math.max(1, Math.round(+v)) : null })} />}
      {pick && how !== "all" && how !== "where" && <Example say="howMany" text="20" />}
      {pick && how !== "all" && how !== "where" && <FieldHelp field="round_size" onPut={(v) => setTake({ ...pick, n: Number(v) })} />}
    </span>
  );
}

/** What is worth saying about round 1's choice: too many runs, a condition that matches few, a range with no step. */
function TakeNotes() {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const study = useSweeps((s) => s.common.study)!;
  const path = useSweeps((s) => s.common.path);
  const pick = pickOf(study);
  const { pool, error } = usePool(study, path, pick);
  const took = pool?.pick;
  return (
    <>
      {pick && took && took.runs > MANY_RUNS && <p className="sw-warn tk-many">{t("tkMany")}</p>}
      {pick && took?.capped && <p className="hint tk-capped">{t("tkCapped", { n: fmtInt(took.checked, lang) })}</p>}
      {!!pool?.continuous.length && pick?.how !== "spread" && <p className="hint tk-cont">{t("tkContinuous", { names: pool.continuous.join(", ") })}</p>}
      {pick && error && <p className="sw-warn tk-error" role="alert">{error}</p>}
    </>
  );
}

/** SF1 / EV0d: the loop ranks the sets, so it needs a goal - said in Columns and goal; here one line of the round's card
 *  while there is none. D6: before the outputs are known there is nothing to say a goal of - one run shows them first. */
function GoalNeeded({ first, outputs, main }: { first: boolean; outputs: boolean; main: boolean }) {
  const t = useT();
  return (
    <section className="rc-goal" data-goal="0" data-outputs={outputs ? "1" : "0"}>
      <span className="card-meta">{t(!outputs ? "rxNoOutputs" : first ? "glNeedFirst" : "glNeed")}</span>{" "}
      {outputs && (main ? <button className="btn primary sm rc-to-goal" onClick={() => goFlow("columns")}>{t("rxSetGoal")}</button>
        : <button className="linklike rc-to-goal" onClick={() => goFlow("columns")}>{t("suOpenGoal")} →</button>)}
    </section>
  );
}

/** The demo's loop: Run round N / Until converged / Stop / Start over, its live strip and the convergence chart. */
function DemoControls() {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const p = useSweeps((s) => s.common.demoProgress);
  const running = !!p?.running;
  return (
    <section className="lp" aria-label={t("lpTitle")}>
      <div className="rc-buttons">
        <button className={`btn ${p?.converged ? "outline" : "primary"} sm dm-next`} disabled={running || !p || p.exhausted} onClick={() => { void demoAction("next"); }}>{t("rcRun", { k: (p?.round ?? 0) + 1 })}</button>
        <button className="btn outline sm dm-run" disabled={running || !p || p.exhausted || p.converged} onClick={() => { void demoAction("run"); }}>{t("dmRun")}</button>
        {running ? <button className="btn outline sm" onClick={() => { void demoAction("stop"); }}>{t("dmStop")}</button>
          : <button className="btn ghost sm dm-reset" disabled={!p?.round} onClick={() => { void confirmAsk(t("dmResetTitle"), t("dmResetText", { n: p?.round ?? 0 }), t("dmResetYes")).then((yes) => { if (yes) void demoAction("reset"); }); }}><Icon.Reset /> {t("dmReset")}</button>}
      </div>
      {p && (
        <div className={`dm-strip${running ? " busy" : ""}`} role="status" data-done={p.runs.done} data-round={p.round}>
          <b>{t("dmRound", { k: p.round })}</b>
          <span>{t("dmRuns", { d: fmtInt(p.runs.done, lang), r: fmtInt(p.runs.running, lang), f: fmtInt(p.runs.failed, lang) })}</span>
          {p.converged ? <span className="dm-ok">{t("dmConverged")}</span> : <LoopAnswer p={p} />}
        </div>
      )}
      {p?.converged && <LoopAnswer p={p} />}
      {p && <ConvergenceChart p={p} />}
    </section>
  );
}
