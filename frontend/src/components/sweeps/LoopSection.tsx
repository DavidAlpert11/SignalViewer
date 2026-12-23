/* Owner (2026-11-13): Signal Viewer as the manager of the runs - for any study with a launcher command:
   propose the next runs, start them (your program on this PC, or your launcher), wait for their results to
   appear in the results folder, read them, rank, propose again - until it converges. This is the round's bar - what the
   round takes, then *Try one run* and ONE main button (*Run N runs*: round 1 and every next round are the same call), or
   the stops while it runs - with the reason in one line while the button is grey, and under it the live strip. *Run until
   a stop condition* (RunUntil) is in Advanced, beside when it stops. The rounds so far and the convergence chart are the
   Rounds tab (RoundsView); the backend runs the loop (svcore/loop.py), this polls it. */
import { fmtInt, useT } from "../../i18n";
import { useApp } from "../../store";
import { Icon } from "../../icons";
import { useStudyPanel } from "../../sweeps/studyStore";
import { hasGoal } from "../../sweeps/setup";
import { loopAct } from "../../sweeps/loopAct";
import LoopAnswer from "./LoopAnswer";
import MidStudyNotes from "./MidStudyNotes";

/** Whether the loop can go on by itself, and why not. */
function useGoal(): { noLoop: boolean; why?: string } {
  const t = useT();
  const study = useStudyPanel((s) => s.study);
  const cmd = study?.launcher?.submit ?? [];
  // SF1: the loop ranks the sets - no goal, no loop (round 1 alone runs without one)
  const goal = !!study && hasGoal(study);
  return { noLoop: !cmd.length || !goal, why: cmd.length && !goal ? t("lpNeedsGoal") : undefined };
}

/** Rounds one after another until a stop condition. stopped: why no round can be sent now ("": one can). */
export function RunUntil({ stopped }: { stopped: string }) {
  const t = useT();
  const { noLoop, why } = useGoal();
  const running = useStudyPanel((s) => !!s.loopProgress?.running);
  return <button className="btn outline sm lp-run" disabled={!!stopped || noLoop || running} title={stopped || why} onClick={() => { void loopAct(t, "run"); }}><Icon.Reload /> {t("lpRunUntil")}</button>;
}

/** k: the round the main button runs; first: round 1 of a study from nothing (it needs no goal); stopped: why it cannot
 *  be sent now, in one line ("": it can); missing: what it still lacks is said above already; runs: how many runs the
 *  table holds (null: not known yet); shown: the proposal the table shows; takes: what the round takes, tryOne: *Try one run*;
 *  quietRun: something else is the next thing to do (D6: to try one run, to add what it wrote, to say what is best);
 *  unmatched: the last round does not match its runs - its own card says it, not the error. */
export default function LoopSection({ k, first, stopped, missing, runs, shown, takes, tryOne, quietRun, unmatched }: { k: number; first: boolean; stopped: string; missing: boolean; runs: number | null;
  shown?: string; takes: React.ReactNode; tryOne: React.ReactNode; quietRun: boolean; unmatched: boolean }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const p = useStudyPanel((s) => s.loopProgress);
  const running = !!p?.running;
  const { noLoop, why: goalWhy } = useGoal();
  const why = missing ? "" : stopped || (first ? "" : goalWhy ?? "");
  const state = p?.state ?? "";
  return (
    <section className="lp" aria-label={t("rcRoundN", { k })} data-state={state} data-round={p?.round ?? 0} data-points={p?.points.length ?? 0}>
      {p && !running && <MidStudyNotes p={p} />}
      <div className="lp-head rn-bar">
        {takes}
        <span className="spacer" />
        {/* waiting for the next press says nothing the button does not */}
        {state && state !== "stopped" && !unmatched && <span className={`lp-state ${state}`}>{t(`lpState_${state}` as never)}</span>}
        <span className="rn-go">
          {running ? <>
            <button className="btn outline lp-stop" title={t("lpStopAfterHint")} onClick={() => { void loopAct(t, "stop"); }}>{t("lpStopAfter")}</button>
            <button className="btn outline lp-stop-now" title={t("lpStopNowHint")} onClick={() => { void loopAct(t, "stop_now"); }}>{t("lpStopNow")}</button>
          </> : <>
            {tryOne}
            {/* the classes of the two buttons this one was (Send round 1, Next round): the tests and the guide's links know them */}
            <button className={`btn ${p?.converged || quietRun ? "outline" : "primary"} rc-run lp-next${first ? " su-send-btn" : ""}`} disabled={!!stopped || (!first && noLoop)}
              data-runs={runs ?? ""} title={why || undefined} onClick={() => { void loopAct(t, "next", shown); }}>
              {runs ? (runs === 1 ? t("rnRunOne") : t("rnRunN", { n: fmtInt(runs, lang) })) : t("rcRun", { k })}</button>
          </>}
        </span>
      </div>
      {!running && why && <p className="rl lp-why" data-stopped={stopped ? "1" : undefined}>{stopped ? t("rxFixFirst", { why }) : why}</p>}
      {p && running && (
        <div className="dm-strip busy" role="status">
          <b>{t("dmRound", { k: p.round })}</b>
          <span>{t("dmRuns", { d: fmtInt(p.runs.done, lang), r: fmtInt(p.runs.running, lang), f: fmtInt(p.runs.failed, lang) })}</span>
          <span className="dm-workers" aria-hidden="true">{Array.from({ length: 8 }, (_, i) => <i key={i} className={i < Math.min(8, p.runs.running) ? "on" : ""} />)}</span>
          {!p.converged && <LoopAnswer p={p} />}
        </div>
      )}
      {p?.converged && !p.warnings?.some((w) => w.code === "runs_missing") && <LoopAnswer p={p} />}
      {/* SX8: why the loop stopped by an error, said where its buttons are (round 1 included) */}
      {p?.error && !running && !unmatched && <p className="sw-error lp-error" role="alert">{p.error}</p>}
    </section>
  );
}
