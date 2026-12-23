/* Owner (2026-11-13): Signal Viewer as the manager of the runs - for any study with a launcher command:
   propose the next runs, start them (your program on this PC, or your launcher), wait for their results to
   appear in the results folder, read them, rank, propose again - until it converges. RN-2: this is the round's bar - what
   the round takes, then ONE main button (*Run N runs*: round 1 and every next round are the same call) with *Try one
   run* and *Run until a stop condition* beside it, or the stops while it runs - and under it the live strip. The rounds
   so far and the convergence chart are the Rounds tab (RoundsView); the backend runs the loop (svcore/loop.py), this
   polls it. */
import { fmtInt, useT } from "../../i18n";
import { useApp } from "../../store";
import { Icon } from "../../icons";
import { useStudyPanel } from "../../sweeps/studyStore";
import { hasGoal } from "../../sweeps/setup";
import { loopAct } from "../../sweeps/loopAct";
import LoopAnswer from "./LoopAnswer";
import MidStudyNotes from "./MidStudyNotes";

/** k: the round the main button runs; first: round 1 of a study from nothing (it needs no goal); missing: what the round
 *  still lacks (said above); runs: how many runs the table holds (null: not known yet); blocked: a run of the table
 *  cannot be sent as it is; shown: the proposal the table shows; takes: what the round takes, tryOne: *Try one run*. */
export default function LoopSection({ k, first, missing, runs, blocked, shown, takes, tryOne }: { k: number; first: boolean; missing: boolean; runs: number | null; blocked: boolean;
  shown?: string; takes: React.ReactNode; tryOne: React.ReactNode }) {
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
  const bad = blocked ? t("rnBlocked") : undefined;
  const state = p?.state ?? "";
  return (
    <section className="lp" aria-label={t("rcRoundN", { k })} data-state={state} data-round={p?.round ?? 0} data-points={p?.points.length ?? 0}>
      {p && !running && <MidStudyNotes p={p} />}
      <div className="lp-head rn-bar">
        {takes}
        <span className="spacer" />
        {/* waiting for the next press says nothing the button does not */}
        {state && state !== "stopped" && <span className={`lp-state ${state}`}>{t(`lpState_${state}` as never)}</span>}
        <span className="rn-go">
          {running ? <>
            <button className="btn outline lp-stop" title={t("lpStopAfterHint")} onClick={() => { void loopAct(t, "stop"); }}>{t("lpStopAfter")}</button>
            <button className="btn outline lp-stop-now" title={t("lpStopNowHint")} onClick={() => { void loopAct(t, "stop_now"); }}>{t("lpStopNow")}</button>
          </> : <>
            {tryOne}
            <button className="btn outline lp-run" disabled={missing || noLoop || blocked} title={why ?? bad} onClick={() => { void loopAct(t, "run"); }}><Icon.Reload /> {t("lpRunUntil")}</button>
            {/* the classes of the two buttons this one was (Send round 1, Next round): the tests and the guide's links know them */}
            <button className={`btn ${p?.converged ? "outline" : "primary"} rc-run lp-next${first ? " su-send-btn" : ""}`} disabled={missing || (!first && noLoop) || blocked}
              data-runs={runs ?? ""} title={bad ?? (first ? undefined : why)} onClick={() => { void loopAct(t, "next", shown); }}>
              {runs ? (runs === 1 ? t("rnRunOne") : t("rnRunN", { n: fmtInt(runs, lang) })) : t("rcRun", { k })}</button>
          </>}
        </span>
      </div>
      {!running && !first && why && <p className="card-meta lp-why">{why}</p>}
      {p && running && (
        <div className="dm-strip busy" role="status">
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
