/* PLAN 2026-11-16 §7a: running the next sets from the app - in the Next runs step, beside the proposal of the
   next sets (it was the Run column on the right of every part, C8). What the next round will run (or what is still
   missing - Columns says it), a pointer to the Goal step while there is no goal (EV0d), the loop's
   controls (Next round / Until converged / Stop / Start over; *Only write the files* and *Run them* with the
   launcher - C9: the one place a round is written or run) and its progress. The demo's controls are here too.
   A table opened alone gets its study file here, with *Run from the app*. */
import LoopAnswer from "./LoopAnswer";
import { useState } from "react";
import { fmtInt, useT, type TFn } from "../../i18n";
import { useApp } from "../../store";
import { Icon } from "../../icons";
import { useSweeps } from "../../sweeps/state";
import { mcSamples, pickOf, planColumns, readiness, round1Parts, setPick, type Missing } from "../../sweeps/setup";
import { MANY_RUNS, usePool } from "../../sweeps/pool";
import type { RoundPick } from "../../sweeps/studyTypes";
import { demoAction, editStudy, isUnsaved, launcherCommand, loopAction, sendToLauncher, setupFromOpenTable, suggestNext } from "../../sweeps/studyStore";
import { Field } from "./Field";
import { RunHow } from "./RunSettings";
import { askClean } from "../../sweeps/askClean";
import { goFlow } from "../../sweeps/goFlow";
import { confirmAsk } from "../Overlays";
import { notify, notifyError } from "../../sweeps/notify";
import { saveStudyDialog } from "./StudyPanel";
import ConvergenceChart from "./ConvergenceChart";
import LoopSection from "./LoopSection";
import { ProposeSide } from "./NextRunsView";
import ScenarioChoice from "./ScenarioChoice";

let confirmedThisSession = false;                // W17: the launcher command is shown once per session
const MISSING: Record<Missing, string> = { params: "rcMissParams", range: "rcMissRange", command: "rcMissCommand" };
const missingText = (t: TFn, m: Missing[]) => m.map((x) => t(MISSING[x] as never)).join(", ");

/** EV0e: the side of a study's Next runs - *The next round* (round 1 or the loop's next, the suggested runs of the open
 *  table folded in it) and *Run settings*; the demo's controls; a table opened alone gets the offer of a study file. */
export default function RunPanel() {
  const t = useT();
  const common = useSweeps((s) => s.common);
  const table = useSweeps((s) => s.studies[s.active]);
  const answered = !!table?.answer;
  // the suggested runs open while the study has no round of its own (I have results); folded under the loop after
  const ownRounds = !!common.study?.history?.length;
  return (
    <section className="sw-run" aria-label={t("rcTitle")}>
      <h3 className="sw-run-title">{t("rcTitle")}</h3>
      {common.open && common.study ? (common.demo ? <DemoControls /> : <><SpaceSummary /><NextRound suggest={answered && table ? <details className="nx-suggest" open={!ownRounds}><summary>{t("swSuggestedRuns")}</summary><ProposeSide study={table} /></details> : null} /><RunSettings /></>)
        : table ? <RunOffer /> : null}
    </section>
  );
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
    <section className="card rc-space" aria-label={t("rcSpace")} title={t("rcSpaceHint")}>
      <span className="card-title">{t("rcSpace")}{runs !== null && runs !== undefined && <span className="card-meta rc-space-runs"> · {t("rcSpaceRuns", { runs: fmtInt(runs, lang) })}</span>}</span>
      <ul className="rc-space-list">
        {cols.map((c) => <li key={c.name} data-col={c.name} className={c.role === "hold" ? "hold" : ""}><bdi dir="ltr"><b>{c.name}</b>: <code>{c.text}</code></bdi></li>)}
      </ul>
      <div className="card-next"><button className="btn ghost sm rc-space-edit" onClick={() => useSweeps.setState({ part: "setup", narrowOpen: false })}>{t("rcSpaceEdit")} →</button></div>
    </section>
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

/** EV0c: how a run is started, folded under the next round (open while there is no command yet). */
function RunSettings() {
  const t = useT();
  const hasCmd = useSweeps((s) => !!s.common.study?.launcher?.submit?.length);
  return (
    <details className="card rc-how" open={!hasCmd}>
      <summary className="card-title">{t("rcRunSettings")}</summary>
      <RunHow />
    </details>
  );
}

/** What the next round will run - round 1's start grid, or what is missing for it (a click opens Columns). Round 1 of a
 *  study started from nothing is sent from here (EV0c: after Columns and Goal - it was Send runs' button). */
function NextRound({ suggest }: { suggest: React.ReactNode }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const study = useSweeps((s) => s.common.study)!;
  const p = useSweeps((s) => s.common.loopProgress);
  const path = useSweeps((s) => s.common.path);
  const status = useSweeps((s) => s.common.status);
  const [busy, setBusy] = useState(false);
  const guess = useSweeps((s) => !!s.common.guess);
  const r = readiness(study);
  const running = !!p?.running;
  const again = !!p?.again && !p.running;
  const k = (p?.round ?? study.history?.length ?? 0) + (again ? 0 : 1);
  const write = async () => {
    if (!path || isUnsaved()) { if (!(await saveStudyDialog(t))) { notify(t("cpSaveFirst"), "error"); return; } }
    setBusy(true);
    try {
      const n = await suggestNext();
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
      await sendToLauncher(clean);
    } catch (e) { notifyError(e); }
  };
  // round 1 of a study from nothing: the loop's first round (the start grid); later rounds are the loop's (below)
  const first = k === 1 && !guess;
  const send = async () => {
    if (isUnsaved() || !path) { if (!(await saveStudyDialog(t))) return; }
    try {
      const clean = await askClean(t, true);
      if (clean !== null) await loopAction("next", clean);
    } catch (e) { notifyError(e); }
  };
  return (
    <section className={`card rc-next${r.missing.length ? " warn" : " ok"}`} data-missing={r.missing.join(" ")} data-round={k}>
      <span className="card-title">{r.missing.length ? t("rcMissingTitle", { k }) : t(again ? "rcAgain" : "rcReady", { k })}</span>
      {k === 1 && r.runs > 0 && !pickOf(study) && <Round1Count />}
      {first && !r.missing.includes("params") && !r.missing.includes("range") && <TakeFromEnvelope />}
      <ScenarioChoice first={k === 1} />
      {r.missing.length > 0 && <span className="card-meta">{t("rcMissing", { list: missingText(t, r.missing) })}</span>}
      {first && running && p && (
        <div className="dm-strip busy" role="status">
          <b>{t("dmRound", { k: p.round })}</b>
          <span>{t("dmRuns", { d: fmtInt(p.runs.done, lang), r: fmtInt(p.runs.running, lang), f: fmtInt(p.runs.failed, lang) })}</span>
        </div>
      )}
      <div className="card-next">
        {first && <button className="btn primary sm su-send-btn" disabled={running || r.missing.length > 0} onClick={() => { void send(); }}>{t("suSend")}</button>}
        {r.missing.length > 0 && <button className="btn outline sm rc-setup" onClick={() => goFlow("columns")}>{t("rcDefine")}</button>}
        {/* W15: the next runs written to the round's folder, for a launcher of your own - nothing runs */}
        <button className="btn outline sm rc-write" disabled={busy || !study.tables.length} onClick={() => { void write(); }}
          title={t("rcWriteHint")}>{t("rcWrite")}</button>
        <button className="btn outline sm rc-send" disabled={!hasCmd || !written} onClick={() => { void runThem(); }}
          title={hasCmd ? t("rcRunThemHint") : t("cpNoLauncher")}>{t("rcRunThem")}</button>
      </div>
      {status && (
        <span className="card-meta cp-run-states" role="status" data-finished={status.finished ? "1" : "0"}>
          {t("cpRunsCount", { k: status.round, done: status.counts.done, sub: status.counts.submitted, failed: status.counts.failed, missing: status.counts.missing })}</span>
      )}
      <LoopSection />
      {suggest}
    </section>
  );
}

const HOWS: { how: RoundPick["how"] | null; key: "tkGrid" | "tkFirst" | "tkSpread" | "tkWhere" | "tkAll"; tip: "tkGridTip" | "tkFirstTip" | "tkSpreadTip" | "tkWhereTip" | "tkAllTip" }[] = [
  { how: null, key: "tkGrid", tip: "tkGridTip" }, { how: "first", key: "tkFirst", tip: "tkFirstTip" }, { how: "spread", key: "tkSpread", tip: "tkSpreadTip" },
  { how: "where", key: "tkWhere", tip: "tkWhereTip" }, { how: "all", key: "tkAll", tip: "tkAllTip" },
];

/** EV1: what round 1 takes from the envelope - the start grid (as before), or the first n / a spread n / where a
 *  condition holds / all of it; the count of what that is comes from the server (the envelope is never listed here). */
const SMALL_ENVELOPE = 200;          // runs: a small envelope is usually meant to be run whole

function TakeFromEnvelope() {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const study = useSweeps((s) => s.common.study)!;
  const path = useSweeps((s) => s.common.path);
  const pick = pickOf(study);
  const { pool, error } = usePool(study, path, pick);
  const set = (p: RoundPick | null) => editStudy((x) => setPick(x, p));
  const choose = (how: RoundPick["how"] | null) => set(how === null ? null : { how, n: how === "where" ? null : pick?.n ?? 20, where: pick?.where ?? "" });
  const took = pool?.pick;
  return (
    <div className="tk" data-how={pick?.how ?? "grid"}>
      <span className="card-meta">{t("tkTake")}</span>
      <div className="seg tk-how" role="group" aria-label={t("tkTake")}>
        {HOWS.map((h) => <button key={h.key} data-how={h.how ?? "grid"} className={(pick?.how ?? null) === h.how ? "on" : ""} aria-pressed={(pick?.how ?? null) === h.how}
          title={t(h.tip)} onClick={() => choose(h.how)}>{t(h.key)}</button>)}
      </div>
      {pick && pick.how !== "all" && <label className="su-row tk-n-row">{t("tkN")}
        <Field num value={pick.n ? String(pick.n) : ""} label={t("tkN")} className="tk-n" ph={pick.how === "where" ? "∞" : "20"}
          onDone={(v) => set({ ...pick, n: v.trim() && Number.isFinite(+v) ? Math.max(1, Math.round(+v)) : null })} /></label>}
      {pick?.how === "where" && <Field num value={pick.where ?? ""} label={t("tkWhere")} ph={t("tkWherePh")} className="tk-where"
        onDone={(v) => set({ ...pick, where: v.trim() })} />}
      {pick && took && <span className={`card-meta tk-of${took.runs > MANY_RUNS ? " warn" : ""}`} data-runs={took.runs}>
        {pool?.runs !== null && pool?.runs !== undefined
          ? t("tkOf", { runs: fmtInt(took.runs, lang), total: fmtInt(pool.runs, lang), sets: fmtInt(took.sets, lang), combos: fmtInt(pool.combos, lang) })
          : t("tkOfSets", { runs: fmtInt(took.runs, lang), sets: fmtInt(took.sets, lang), combos: fmtInt(pool?.combos ?? 1, lang) })}</span>}
      {pick && took && took.runs > MANY_RUNS && <p className="sw-warn tk-many">{t("tkMany")}</p>}
      {pick && took?.capped && <p className="hint tk-capped">{t("tkCapped", { n: fmtInt(took.checked, lang) })}</p>}
      {!!pool?.continuous.length && pick?.how !== "spread" && <p className="hint tk-cont">{t("tkContinuous", { names: pool.continuous.join(", ") })}</p>}
      {pick && error && <p className="sw-warn tk-error" role="alert">{error}</p>}
      {/* the student's review: the start grid skipped values of a small envelope typed in full - say it, offer all */}
      {!pick && pool?.runs != null && pool.runs <= SMALL_ENVELOPE && <p className="hint tk-small">{t("tkSmall", { total: fmtInt(pool.runs, lang) })}{" "}
        <button className="linklike tk-take-all" onClick={() => choose("all")}>{t("tkTakeAll")}</button></p>}
    </div>
  );
}

/** SF1 / EV0d: the loop ranks the sets, so it needs a goal - said in the Goal step (the study's, or the open table's:
 *  one goal, C11); here only a pointer to it while there is none. */
export function GoalNeeded() {
  const t = useT();
  return (
    <section className="card rc-goal warn" data-goal="0">
      <span className="card-title">{t("glTitle")}</span>
      <span className="card-meta">{t("glNeed")}</span>
      <div className="card-next"><button className="btn outline sm rc-to-goal" onClick={() => goFlow("columns")}>{t("suOpenGoal")}</button></div>
    </section>
  );
}

/** The demo's loop: Next round / Until converged / Stop / Start over, its live strip and the convergence chart. */
function DemoControls() {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const p = useSweeps((s) => s.common.demoProgress);
  const running = !!p?.running;
  return (
    <section className="lp" aria-label={t("lpTitle")}>
      <div className="rc-buttons">
        <button className={`btn ${p?.converged ? "outline" : "primary"} sm dm-next`} disabled={running || !p || p.exhausted} onClick={() => { void demoAction("next"); }}>{t("dmNext")}</button>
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
