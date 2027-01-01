/* Owner (2026-11-13): Signal Viewer as the manager of the runs - propose the next ones, start them, wait for their results,
   read them, rank, propose again. Here: the pause of the round that runs (rules U4, U6), what a change did to the rounds
   before, and why the rounds ended; the buttons are the run bar's (RunBar). The backend runs the loop (svcore/loop.py),
   the store polls it. */
import { useT, type TKey } from "../../i18n";
import { useStudyPanel } from "../../sweeps/studyStore";
import { unproven } from "../../sweeps/coverage";
import { iso } from "../../sweeps/runWhy";
import type { RoundNow } from "../../sweeps/studyTypes";
import LoopAnswer from "./LoopAnswer";
import MidStudyNotes from "./MidStudyNotes";

/** U6: the round waits - its first runs all failed the same way. *Go on anyway* and *Stop* are the run bar's. */
export function Paused({ now }: { now: RoundNow }) {
  const t = useT();
  const x = now.paused!;
  return (
    <div className="rl warning lp-paused" role="alert">
      <b>{t(x.differ ? "rvPausedAlike" : "rvPaused", { n: x.runs })}</b> {x.start ? t(`rxWhy_${x.start.code}` as TKey, { program: iso(x.start.program), name: iso(x.start.name) }) : t("rxWhy_exit", { exit: x.exit, said: iso(x.said) })}
      <span className="hint rv-waits"> {t("pausedWaits")}</span>
    </div>
  );
}

/** Under the answer: what a change did to the rounds before, how the loop ended.
 *  unmatched: the last round's own card says it, not the error. */
export default function LoopSection({ k, unmatched }: { k: number; unmatched: boolean }) {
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
      {p?.converged && !unproven(p.warnings) && <LoopAnswer p={p} edge />}
      {/* SX8: why the loop stopped by an error, said where its buttons are (round 1 included) */}
      {p?.error && !running && !unmatched && !failedSaid && <p className="sw-error lp-error" role="alert">{p.error}</p>}
    </section>
  );
}
