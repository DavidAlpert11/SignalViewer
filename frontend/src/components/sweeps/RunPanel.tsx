/* Next runs of a study run from the app. RN-2 (the owner, 2026-12-23: "it was hard to find where each thing goes ... I did
   not see how the command would look ... show a table of the parameters that are about to run in the round"): over the
   whole width - 1 The program, 2 The command, 3 The results (RunSettings, with the rest in Advanced options); the
   round's bar - what it takes, how many runs that is, and ONE main button - with what is missing just above it; and the
   table of the runs about to be sent with the command of the row selected (RoundsView, RunTable). The demo's controls
   are here too, and a table opened alone gets its study file here, with *Run from the app*. */
import LoopAnswer from "./LoopAnswer";
import { useState } from "react";
import { fmtInt, useT } from "../../i18n";
import { useApp } from "../../store";
import { Icon } from "../../icons";
import { useSweeps } from "../../sweeps/state";
import { hasGoal, mcSamples, pickOf, planColumns, readiness, round1Parts, setPick } from "../../sweeps/setup";
import { MANY_RUNS, usePool } from "../../sweeps/pool";
import type { RoundPick } from "../../sweeps/studyTypes";
import { demoAction, editStudy, isUnsaved, launcherCommand, sendToLauncher, setupFromOpenTable, suggestNext } from "../../sweeps/studyStore";
import { Field } from "./Field";
import { Fold } from "./Fold";
import { toRunField } from "../../sweeps/folds";
import { RunHow } from "./RunSettings";
import NextTabs from "./RoundsView";
import { useNextTable, useSentRound, useSentTable, type View } from "../../sweeps/roundTable";
import { studyApi } from "../../sweeps/studyApi";
import type { TryRun } from "../../sweeps/studyTypes";
import type { TableState } from "./RunTable";
import { askClean } from "../../sweeps/askClean";
import { useCommands } from "../../sweeps/commands";
import { goFlow } from "../../sweeps/goFlow";
import { confirmAsk } from "../Overlays";
import { notify, notifyError } from "../../sweeps/notify";
import { saveStudyDialog } from "./StudyPanel";
import ConvergenceChart from "./ConvergenceChart";
import LoopSection from "./LoopSection";
import { loopAct } from "../../sweeps/loopAct";
import NextChoice, { PoolTake, StopWhen, StrategySelect } from "./NextChoice";
import ScenarioChoice from "./ScenarioChoice";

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
  const own = common.open && !!common.study && !common.demo;
  return (
    <section className="sw-run" aria-label={t("rcTitle")}>
      {!own && <h3 className="sw-run-title">{t("rcTitle")}</h3>}
      {common.open && common.study ? (common.demo ? <DemoControls /> : <OwnRounds />) : table ? <RunOffer /> : null}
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
  const view: View = !sentAny ? "next" : picked ?? (k.running || (k.again && !k.outdated) ? "sent" : "next");
  const setView = (v: View) => { setPicked(v); setSel(null); setPage(0); setOnly(""); };
  const [was, setWas] = useState(k.running);
  if (was !== k.running) { setWas(k.running); if (k.running) setView("sent"); }        // a round starts: its runs, live
  const next = useNextTable(view === "next" ? page : 0);
  const sent = useSentTable(view === "sent", view === "sent" ? page : 0, only, n);
  return { view, setView, sel, setSel, page, setPage, next, sent, only, setOnly, again: () => setN(n + 1) };
}

function OwnRounds() {
  const { k, running, again } = useRound();
  const outdated = useSweeps((s) => !!s.common.loopProgress?.outdated);
  const table = useTable({ running, again, outdated });
  const [tried, setTried] = useState<TryRun | null>(null);
  return <><RunHow k={k} /><NextRound table={table} onTried={setTried} /><NextTabs k={k} table={table} tried={tried} /></>;
}

/** SM-E4: one run started now, apart from every round - the row selected, else the first. What it did is said under its
 *  command. */
function TryOne({ table, missing, onTried }: { table: TableState; missing: boolean; onTried: (r: TryRun | null) => void }) {
  const t = useT();
  const [busy, setBusy] = useState(false);
  const go = async () => {
    if (isUnsaved() || !useSweeps.getState().common.path) { if (!(await saveStudyDialog(t))) return; }
    const path = useSweeps.getState().common.path;
    if (!path) return;
    setBusy(true); onTried(null);
    try { onTried(await studyApi.tryRun(path, table.view, table.sel ?? undefined)); } catch (e) { notifyError(e); } finally { setBusy(false); }
  };
  return <button className="btn outline su-try" disabled={busy || missing} title={t("suTryTip")} onClick={() => { void go(); }}>{t(busy ? "suTryBusy" : "rnTry")}</button>;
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
        <button className="linklike rc-space-edit" onClick={() => useSweeps.setState({ part: "setup", narrowOpen: false })}>{t("rcSpaceEdit")} →</button></span>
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

/** The rounds this study already has, with *Start over…* beside them - in sight (the owner, 2026-12-23: a study of the
 *  day before came back with its failed round, and he did not find how to be rid of it: the button was in a fold). */
function RoundsSoFar() {
  const t = useT();
  const study = useSweeps((s) => s.common.study)!;
  const p = useSweeps((s) => s.common.loopProgress);
  const n = study.history?.length ?? 0;
  if (!n && !p?.points.length && !p?.error) return null;
  const back = study.history?.reduce((a, r) => a + r.proposals.filter((x) => x.state === "done").length, 0) ?? 0;
  return (
    <div className="rc-sofar" data-rounds={n}>
      <span className="card-meta">{t("rcSoFar", { n, back })}</span>
      {p && !p.running && !p.converged && <LoopAnswer p={p} />}
      <span className="spacer" />
      <button className="btn outline sm lp-reset" disabled={!!p?.running} title={t("lpResetHint")} onClick={() => { void loopAct(t, "reset"); }}><Icon.Reset /> {t("lpStartOverBtn")}</button>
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
    if (!path || isUnsaved()) { if (!(await saveStudyDialog(t))) { notify(t("cpSaveFirst"), "error"); return; } }
    setBusy(true);
    try {
      const n = await suggestNext(table.next.busy ? undefined : table.next.t?.proposal);          // the round the table shows, or nothing
      notify(n.exhausted ? t("cpExhausted") : t("cpNextDone", { k: n.round, c: n.counts.candidates, r: n.counts.runs, f: n.files.join(", ") }), n.exhausted ? "error" : "info");
    } catch (e) { notifyError(e); } finally { setBusy(false); }
  };
  // W17 (C9: was *Send to launcher* above the ranking): the written round run with the study's command - once
  // per session the exact command is shown first
  const hasCmd = !!study.launcher?.submit?.length;
  const written = !!study.history?.some((h) => h.proposals.some((x) => x.state === "pending"));
  const runThem = async () => {
    if (!path || isUnsaved()) { if (!(await saveStudyDialog(t))) return; }
    try {
      const cmd = await launcherCommand();
      // A1: what the app noticed in the command (a column named like a built-in placeholder), above the command - asked
      // again whenever there is one
      const warn = cmd.warnings?.length ? t("cpSendWarnings", { list: cmd.warnings.join(" ") }) : undefined;
      if (!confirmedThisSession || warn) {
        if (!(await confirmAsk(t("cpSendTitle"), t("cpSendText", { cwd: cmd.cwd, out: cmd.results_dir || cmd.cwd, n: cmd.submitted, cmd: cmd.command_text ?? cmd.command.join(" ") }), t("cpSendOk"), false, warn))) return;
        confirmedThisSession = true;
      }
      const clean = await askClean(t, false);
      if (clean === null) return;
      table.setView("sent");
      await sendToLauncher(clean);
      table.again();
    } catch (e) { notifyError(e); }
  };
  return (
    <Fold className="rc-other" title={t("rcOther")}>
      <div className="rc-other-row">
        {/* W15: the next runs written to the round's folder, for a launcher of your own - nothing runs */}
        <button className="btn outline sm rc-write" disabled={busy || !study.tables.length} onClick={() => { void write(); }}>{t("rcWrite")}</button>
        <span className="card-meta">{t("rcWriteHint")}</span>
      </div>
      <div className="rc-other-row">
        <button className="btn outline sm rc-send" disabled={!hasCmd || !written} onClick={() => { void runThem(); }}>{t("rcRunThem")}</button>
        <span className="card-meta">{hasCmd ? t("rcRunThemHint") : t("rsNoCommand")}</span>
      </div>
    </Fold>
  );
}

/** The round the main button runs: what is missing for it (each a link to where it is given) and what an earlier round
 *  left, then the bar, and what else can be set for it, folded. */
function NextRound({ table, onTried }: { table: TableState; onTried: (r: TryRun | null) => void }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const study = useSweeps((s) => s.common.study)!;
  const path = useSweeps((s) => s.common.path);
  const { k, first, again, running } = useRound();
  const outdated = useSweeps((s) => !!s.common.loopProgress?.outdated);
  const r = readiness(study, useSweeps((s) => s.common.guess));
  const miss = r.missing;
  const noGoal = !hasGoal(study);
  const setup = miss.filter((m) => m !== "command");
  const strategy = study.next?.strategy ?? "near";
  const nx = table.next.t, c = nx?.counts;
  const place = useCommands(true, k).p?.one_place;              // D4: said at the command, with its fix
  const known = !!nx && !table.next.busy && nx.total > 0;
  const { pool } = usePool(study, path);
  const mode = study.next?.scenarios?.mode ?? "all";
  const resend = nx?.kind === "resend";
  const takes = running ? <b className="card-title">{t("rcRoundN", { k })}</b> : (
    <>
      <span className="card-title rn-round">{t(first && !setup.length ? "rnTakes" : first ? "rcRoundN" : again || resend ? "rcRoundN" : "rnChosenBy", { k: nx?.round || k })}</span>
      {first ? !setup.length && <TakeFromEnvelope /> : !again && !resend && <><StrategySelect /><PoolTake /></>}
      {first ? !setup.length && <Round1Count />
        : !!c?.runs && <span className="card-meta rc-math" data-runs={nx!.total}>{t("rnMath", { sets: fmtInt(c.sets, lang), runs: fmtInt(nx!.total, lang) })}</span>}
      {!setup.length && !resend && pool?.runs != null && <span className="card-meta rc-of" title={t("rcSpaceHint")}>{t("rnOf", { n: fmtInt(pool.runs, lang) })}</span>}
    </>);
  return (
    <section className={`card rc-next${miss.length ? " warn" : ""}`} data-missing={miss.join(" ")} data-round={k}>
      <RoundsSoFar />
      {again && !miss.length && <p className="card-meta rc-again" data-outdated={outdated ? "1" : "0"}>{t(outdated ? "rcOutdated" : "rcAgain", { k })}</p>}
      {miss.length > 0 && <p className="card-meta rc-missing"><b>{t("rcMissingTitle", { k })}</b> · {t("rcMissingList")}{" "}
        {setup.length > 0 && <button className="linklike rc-setup" onClick={() => goFlow("columns")}>{setup.map((m) => (m === "params" ? t("rcMissParams") : t("rcMissRange", { list: r.noValues.params.join(", ") }))).join(", ")}</button>}
        {setup.length > 0 && miss.includes("command") && ", "}
        {miss.includes("command") && <button className="linklike rc-to-command" onClick={() => toRunField(".su-program")}>{t("rcMissCommand")}</button>}</p>}
      {r.noValues.scenarios.length > 0 && <p className="card-meta sw-warn rc-no-values">{t("rcNoValues", { list: r.noValues.scenarios.join(", ") })}{" "}
        <button className="linklike" onClick={() => goFlow("columns")}>{t("rcNoValuesGo")}</button></p>}
      {noGoal && <GoalNeeded first={first} />}
      <LoopSection k={k} first={first} missing={miss.length > 0 || !!place} runs={nx && nx.total > 0 && !running ? c!.runs : null} blocked={known && (nx.problem_count > 0 || !c!.runs)}
        shown={known ? nx.proposal : undefined} takes={takes} tryOne={<TryOne table={table} missing={miss.length > 0} onTried={onTried} />} />
      {first && !setup.length && <TakeNotes />}
      {!first && !running && !again && !resend && <NextChoice />}
      <div className="rn-folds">
        <StopWhen />
        {first && <Fold className="rc-after" title={t("rcAfter")} said={t(`lpBy_${strategy}`)}><div className="su-row">{t("lpChosenBy")} <StrategySelect /><PoolTake /></div><NextChoice /></Fold>}
        <Fold className="rc-round-more" title={t("rcWhich")} said={t(mode === "sample" ? "scSample" : mode === "chosen" ? "scChosen" : "scAll")}>
          <ScenarioChoice first={k === 1} />
          <SpaceSummary />
        </Fold>
        <OtherWays table={table} />
      </div>
    </section>
  );
}

const HOWS: { how: RoundPick["how"] | "grid"; key: "tkGrid" | "tkFirst" | "tkSpread" | "tkWhere" | "tkAll"; tip: "tkGridTip" | "tkFirstTip" | "tkSpreadTip" | "tkWhereTip" | "tkAllTip" }[] = [
  { how: "grid", key: "tkGrid", tip: "tkGridTip" }, { how: "first", key: "tkFirst", tip: "tkFirstTip" }, { how: "spread", key: "tkSpread", tip: "tkSpreadTip" },
  { how: "where", key: "tkWhere", tip: "tkWhereTip" }, { how: "all", key: "tkAll", tip: "tkAllTip" },
];
const SMALL_ENVELOPE = 200;          // runs: a small envelope is usually meant to be run whole
const setTake = (p: RoundPick | null) => editStudy((x) => setPick(x, p));
const takeAll = () => setTake({ how: "all" });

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
      {how === "where" && <Field num value={pick?.where ?? ""} label={t("tkWhere")} ph={t("tkWherePh")} className="tk-where" onDone={(v) => setTake({ ...pick!, where: v.trim() })} />}
      {pick && how !== "all" && <Field num value={pick.n ? String(pick.n) : ""} label={t("tkN")} className="tk-n" ph={how === "where" ? "∞" : "20"}
        onDone={(v) => setTake({ ...pick, n: v.trim() && Number.isFinite(+v) ? Math.max(1, Math.round(+v)) : null })} />}
    </span>
  );
}

/** What is worth saying about round 1's choice: too many runs, a condition that matches few, a range with no step, a small
 *  envelope not taken whole. */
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
      {/* the student's review: the start grid skipped values of a small envelope typed in full - say it, offer all */}
      {!pick && pool?.runs != null && pool.runs <= SMALL_ENVELOPE && <p className="hint tk-small">{t("tkSmall", { total: fmtInt(pool.runs, lang) })}{" "}
        <button className="linklike tk-take-all" onClick={takeAll}>{t("tkTakeAll")}</button></p>}
    </>
  );
}

/** SF1 / EV0d: the loop ranks the sets, so it needs a goal - said in the Columns and goal step (the study's, or the
 *  open table's: one goal, C11); here one line of the round's card that points to it while there is none. */
function GoalNeeded({ first }: { first: boolean }) {
  const t = useT();
  return (
    <section className="rc-goal" data-goal="0">
      <span className="card-meta">{t(first ? "glNeedFirst" : "glNeed")}</span>{" "}
      <button className="linklike rc-to-goal" onClick={() => goFlow("columns")}>{t("suOpenGoal")} →</button>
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
          : <button className="btn ghost sm dm-reset" disabled={!p?.round} onClick={() => { void demoAction("reset"); }}><Icon.Reset /> {t("dmReset")}</button>}
      </div>
      {p && (
        <div className={`dm-strip${running ? " busy" : ""}`} role="status" data-done={p.runs.done} data-round={p.round}>
          <b>{t("dmRound", { k: p.round })}</b>
          <span>{t("dmRuns", { d: fmtInt(p.runs.done, lang), r: fmtInt(p.runs.running, lang), f: fmtInt(p.runs.failed, lang) })}</span>
          <span className="dm-workers" aria-hidden="true">{Array.from({ length: 8 }, (_, i) => <i key={i} className={i < Math.min(8, p.runs.running) ? "on" : ""} />)}</span>
          {p.converged ? <span className="dm-ok">{t("dmConverged")}</span> : <LoopAnswer p={p} />}
        </div>
      )}
      {p?.converged && <LoopAnswer p={p} />}
      {p && <ConvergenceChart p={p} />}
    </section>
  );
}
