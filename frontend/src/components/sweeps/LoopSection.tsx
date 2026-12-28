/* Owner (2026-11-13): Signal Viewer as the manager of the runs - propose the next ones, start them, wait for their results,
   read them, rank, propose again. Here: the answer's buttons - ONE main button (*Run N runs*: round 1 and every next round
   are the same call; *Go on with the missing N* after a stop), *Try one*, *Advanced*, *More*, or *Stop* while it runs (rule T2) -, the
   line of the round that runs, its pause (rules U4, U6), and why the rounds ended. The backend runs the loop
   (svcore/loop.py), the store polls it. */
import { fmtInt, useT } from "../../i18n";
import { useApp } from "../../store";
import { useStudyPanel } from "../../sweeps/studyStore";
import { hasGoal } from "../../sweeps/setup";
import { loopAct } from "../../sweeps/loopAct";
import { unproven } from "../../sweeps/coverage";
import { nowLine } from "../../sweeps/roundNow";
import { iso } from "../../sweeps/runWhy";
import type { RoundNow } from "../../sweeps/studyTypes";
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

/** first: round 1 of a study from nothing (it needs no goal); stopped: why the round cannot be sent now ("": it can); runs: how
 *  many runs the table holds (null: not known yet); left: they are what a stop left of the last round; shown: the proposal the
 *  table shows; tryOne: *Try one*; quiet: something else is the next thing to do (D6: to try one run, to add what it wrote, to
 *  say what is best). */
export function RunButtons({ k, first, stopped, runs, left, shown, tryOne, advanced, more, quiet, none }: { /** nothing to run but a written round, which has its own button */ none?: boolean; k: number; first: boolean; stopped: string; runs: number | null; left: boolean;
  shown?: string; tryOne: React.ReactNode; advanced: React.ReactNode; more: React.ReactNode; quiet: boolean }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const p = useStudyPanel((s) => s.loopProgress);
  const { noLoop, why } = useGoal();
  // SWP-1: the plan line says *until it converges* - the button runs that; a round that was cut off is gone on with first
  const until = useStudyPanel((s) => s.study?.next?.run === "converge") && !left;
  const needsGoal = (until || (!first && !left)) && noLoop;
  const n = runs ? fmtInt(runs, lang) : "";
  return (
    <div className="rn-go">
      {p?.running ? <button className="btn outline lp-stop-now" title={t("rvStopTip")} onClick={() => { void loopAct(t, "stop_now"); }}>{t("rvStop")}</button> : <>
        {/* the classes of the two buttons this one was (Send round 1, Next round): the tests and the guide's links know them */}
        {!none && <button className={`btn ${p?.converged || quiet ? "outline" : "primary"} rc-run ${until ? "lp-run" : "lp-next"}${first ? " su-send-btn" : ""}`} disabled={!!stopped || needsGoal}
          data-runs={runs ?? ""} aria-keyshortcuts="Control+Enter" title={stopped || (needsGoal ? why : "Ctrl+Enter")} onClick={() => { void loopAct(t, until ? "run" : "next", until ? undefined : shown); }}>
          {until ? t("plRunUntil") : !runs ? t("rcRun", { k }) : left ? (runs === 1 ? t("rvGoOnOne") : t("rvGoOn", { n })) : runs === 1 ? t("rnRunOne") : t("rnRunN", { n })}</button>}
        {tryOne}
      </>}
      {advanced}
      {more}
    </div>
  );
}

/** U4: "212 of 600 done, 7 running, about 31 hours left (Sunday 14:00)" */
export function NowLine({ now }: { now: RoundNow }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  return <p className="rn-why lp-now" role="status" data-done={now.done} data-of={now.sent}>{nowLine(t, now, lang)}</p>;
}

/** U6: the round waits - its first runs all failed the same way. */
export function Paused({ now, onGoOn, onStop }: { now: RoundNow; onGoOn: () => void; onStop: () => void }) {
  const t = useT();
  const x = now.paused!;
  return (
    <div className="rl warning lp-paused" role="alert">
      <b>{t(x.differ ? "rvPausedAlike" : "rvPaused", { n: x.runs })}</b> {t("rxWhy_exit", { exit: x.exit, said: iso(x.said) })}
      <span className="hint rv-waits"> {t("pausedWaits")}</span>
      <p><button className="btn outline sm lp-go-anyway" onClick={onGoOn}>{t("rvGoAnyway")}</button>{" "}
        <button className="btn outline sm lp-pause-stop" onClick={onStop}>{t("rvStop")}</button></p>
    </div>
  );
}

/** Under the answer: why the round cannot run, what a change did to the rounds before, how the loop ended.
 *  missing: what the round lacks is said above already; unmatched: the last round's own card says it, not the error. */
export default function LoopSection({ k, stopped, missing, unmatched }: { k: number; stopped: string; missing: boolean; unmatched: boolean }) {
  const t = useT();
  const p = useStudyPanel((s) => s.loopProgress);
  const running = !!p?.running, state = p?.state ?? "";
  const failedSaid = !!p?.again && !!p.failed_round;                    // nothing came back: the failed runs' own line says why
  // converged, in words: how many rounds since the best was found
  const on = p?.points.filter((x) => x.counted !== false) ?? [], best = on.map((x) => x.best), same = best.length - 1 - best.findIndex((_, i) => best.slice(i).every((v) => v === best.at(-1)));
  const not = p?.points.filter((x) => x.counted === false).map((x) => x.round) ?? [];
  // waiting for the next press says nothing the button does not
  // (no solution: said with the nearest combination, under the title - ReachSaid)
  const said = !!state && state !== "stopped" && state !== "running" && state !== "no_solution" && !unmatched && !failedSaid;
  return (
    <section className="lp" aria-label={t("rcRoundN", { k })} data-state={state} data-round={p?.round ?? 0} data-points={p?.points.length ?? 0}>
      {p && !running && <MidStudyNotes p={p} />}
      {said && <span className={`lp-state ${state}`}>{state === "converged" ? `${same > 1 ? t("rvNoBetter", { n: same }) : t("rvNoBetterPct")}${not.length ? ` (${t(not.length === 1 ? "rvNotCounted" : "rvNotCountedMany", { k: not.join(", ") })})` : ""}` : t(`lpState_${state}` as never)}</span>}
      {!running && !missing && stopped && <p className="rl lp-why" data-stopped="1">{t("rxFixFirst", { why: stopped })}</p>}
      {p?.converged && !unproven(p.warnings) && <LoopAnswer p={p} edge />}
      {/* SX8: why the loop stopped by an error, said where its buttons are (round 1 included) */}
      {p?.error && !running && !unmatched && !failedSaid && <p className="sw-error lp-error" role="alert">{p.error}</p>}
    </section>
  );
}
