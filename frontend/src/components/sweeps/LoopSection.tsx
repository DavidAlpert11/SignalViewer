/* Owner (2026-11-13): Signal Viewer as the manager of the runs - for any study with a launcher command:
   propose the next runs, start them (your program on this PC, or your launcher), wait for their results to
   appear in the results folder, read them, rank, propose again - until it converges. SM-E19: this is the round's
   buttons - ONE main button (*Run round N*: round 1 and every next round are the same call) with *Run until a stop
   condition* beside it, the stops while it runs, when it stops in one line, and the live strip. What runs (the
   command, the folders) is Run settings' summary above; the convergence chart and the rounds are Next runs' Rounds
   tab (EV0e, RoundsView); the backend runs the loop (svcore/loop.py), this polls it. */
import { fmtInt, useT } from "../../i18n";
import { useApp } from "../../store";
import { Icon } from "../../icons";
import { useStudyPanel } from "../../sweeps/studyStore";
import { hasGoal } from "../../sweeps/setup";
import { loopAct } from "../../sweeps/loopAct";
import { StopWhen } from "./NextChoice";
import LoopAnswer from "./LoopAnswer";
import MidStudyNotes from "./MidStudyNotes";

/** k: the round the main button runs; first: round 1 of a study from nothing (it needs no goal); missing: what the
 *  round still lacks (said above the buttons, each with its link). */
export default function LoopSection({ k, first, missing }: { k: number; first: boolean; missing: boolean }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const p = useStudyPanel((s) => s.loopProgress);
  const study = useStudyPanel((s) => s.study);
  const cmd = study?.launcher?.submit ?? [];
  const running = !!p?.running;
  // SF1: the loop ranks the sets - no goal, no loop (round 1 alone runs without one)
  const goal = !!study && hasGoal(study);
  const noLoop = !cmd.length || !goal;
  const why = missing || !cmd.length ? undefined : !goal ? t("lpNeedsGoal") : undefined;
  const state = p?.state ?? "";
  return (
    <section className="lp" aria-label={t("rcRoundN", { k })} data-state={state} data-round={p?.round ?? 0} data-points={p?.points.length ?? 0}>
      <div className="lp-head">
        {running ? <>
          <button className="btn outline lp-stop" title={t("lpStopAfterHint")} onClick={() => { void loopAct(t, "stop"); }}>{t("lpStopAfter")}</button>
          <button className="btn outline lp-stop-now" title={t("lpStopNowHint")} onClick={() => { void loopAct(t, "stop_now"); }}>{t("lpStopNow")}</button>
        </> : <>
          {/* the classes of the two buttons this one was (Send round 1, Next round): the tests and the guide's links know them */}
          <button className={`btn ${p?.converged ? "outline" : "primary"} rc-run lp-next${first ? " su-send-btn" : ""}`} disabled={missing || (!first && noLoop)}
            title={first ? undefined : why} onClick={() => { void loopAct(t, "next"); }}>{t("rcRun", { k })}</button>
          <button className="btn outline lp-run" disabled={missing || noLoop} title={why} onClick={() => { void loopAct(t, "run"); }}><Icon.Reload /> {t("lpRunUntil")}</button>
        </>}
        {state && <span className={`lp-state ${state}`}>{t(`lpState_${state}` as never)}</span>}
      </div>
      {!running && !first && why && <p className="card-meta lp-why">{why}</p>}
      {p && !running && <MidStudyNotes p={p} />}
      <StopWhen />
      {p && (p.round > 0 || running) && (
        <div className={`dm-strip${running ? " busy" : ""}`} role="status">
          <b>{t("dmRound", { k: p.round })}</b>
          <span>{t("dmRuns", { d: fmtInt(p.runs.done, lang), r: fmtInt(p.runs.running, lang), f: fmtInt(p.runs.failed, lang) })}</span>
          <span className="dm-workers" aria-hidden="true">{Array.from({ length: 8 }, (_, i) => <i key={i} className={i < Math.min(8, p.runs.running) ? "on" : ""} />)}</span>
          {!p.converged && <LoopAnswer p={p} />}
        </div>
      )}
      {p?.converged && <LoopAnswer p={p} />}
      {/* SX8: why the loop stopped by an error, said where its buttons are (round 1 included) */}
      {p?.error && !running && <p className="sw-error lp-error" role="alert">{p.error}</p>}
    </section>
  );
}
