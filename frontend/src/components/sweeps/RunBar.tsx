/* SWP-5 (owner, 2026-12-28: "is a button like Play not right, in a clear place, not up there at the top?"): the run bar,
   always at the bottom of the Run step. In its middle one round button - run, or while rounds run stop (a round held after
   its first failures: go on) -, before it in words what the press will do, after it *Try one*, *Advanced*, *More* and,
   while it runs, how far. A button that cannot run is dimmed, not disabled: its press goes to what is missing. */
import { useState } from "react";
import { fmtInt, useT } from "../../i18n";
import { useApp } from "../../store";
import { Icon } from "../../icons";
import { editStudy, useStudyPanel } from "../../sweeps/studyStore";
import { defaultWorkers, hasGoal, runWhere, setNext } from "../../sweeps/setup";
import { loopAct } from "../../sweeps/loopAct";
import { howLong, nowLine } from "../../sweeps/roundNow";
import { playWord } from "../../sweeps/runBar";
import type { Estimate } from "../../sweeps/studyTypes";
import { openUnder } from "./exportMenus";
import "./runbar.css";

export interface RunBarProps {
  k: number;
  /** round 1 of a study from nothing (it needs no goal) */ first: boolean;
  /** what the press does, in a few words: the screen's title */ said: string;
  /** why the round cannot be sent now ("": it can), and the way to what is missing */ stopped: string; go: () => void;
  /** said on the page already: not repeated as a "cannot run yet" line */ quiet: boolean;
  /** how many runs the table holds (null: not known yet) */ runs: number | null;
  /** they are what a stop left of the last round */ left: boolean;
  /** the proposal the table shows */ shown?: string;
  /** something else is the next thing to do (D6): the button is not the black one */ outline: boolean;
  /** there is nothing to run from here (a written round has its own button; results are looked for) */ idle?: string;
  estimate: Estimate | null | undefined;
  tryOne: React.ReactNode; advanced: React.ReactNode; more: React.ReactNode;
}

export default function RunBar(p: RunBarProps) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const study = useStudyPanel((s) => s.study)!;
  const loop = useStudyPanel((s) => s.loopProgress);
  const running = !!loop?.running, now = running ? loop.now ?? null : null;
  const next = study.next ?? {};
  // SWP-1: the plan says *until it converges* - the button runs that; a round that was cut off is gone on with first
  const goesOn = next.run === "converge";
  const until = goesOn && !p.left;
  const noLoop = !study.launcher?.submit?.length || !hasGoal(study);
  const needsGoal = (until || (!p.first && !p.left)) && noLoop && !p.idle;
  const needsSaid = needsGoal && study.launcher?.submit?.length ? t("lpNeedsGoal") : "";
  const why = p.idle ?? (p.stopped || needsSaid);
  const shownSaid = why && why !== p.said;
  const blocked = !!p.idle || !!p.stopped || needsGoal;
  const word = playWord(t, { idle: p.idle !== undefined, until, left: p.left, runs: p.runs, k: p.k }, lang);
  const atOnce = runWhere(study) === "pc" ? p.estimate?.at_once ?? study.launcher?.local_workers ?? (loop?.launcher ? defaultWorkers(loop.launcher.default_workers) : 0) : p.estimate?.at_once ?? 0;
  const time = p.estimate?.left_s ? howLong(t, p.estimate.left_s) : "";
  const workers = atOnce ? t("rbAtOnce", { n: fmtInt(atOnce, lang) }) : "";
  // *after this round*, asked for and not yet come
  const [asked, setAsked] = useState(false);
  if (asked && !running) setAsked(false);
  const stop = (nowToo: boolean) => { if (!nowToo) setAsked(true); void loopAct(t, nowToo ? "stop_now" : "stop"); };
  const press = () => { if (blocked) p.go(); else void loopAct(t, until ? "run" : "next", until ? undefined : p.shown); };
  const disc = (icon: React.ReactNode) => <span className="rb-disc">{icon}</span>;
  const done = now?.sent ? Math.min(100, (100 * now.done) / now.sent) : 0;
  return (
    // the classes of the row of buttons this one was (rn-go): the tests and the guide's links know them
    <div className="rb rn-go" role="region" aria-label={t("rbBar")} data-running={running ? "1" : "0"}>
      {running && <span className="rb-progress" role="progressbar" aria-valuemin={0} aria-valuemax={now?.sent ?? 0} aria-valuenow={now?.done ?? 0}><i style={{ width: `${done}%` }} /></span>}
      <div className="rb-words">
        <span className="rb-said">{p.said}</span>
        <span className="rb-sub">
          {running ? <>{workers && <span>{workers}</span>}<span className="rb-stop-said">{t(asked ? "rbAsked" : goesOn ? "rbStopsAfter" : "rbStopsNow")}</span></>
            : blocked ? shownSaid && <button type="button" className={`linklike rb-why${p.stopped && !p.quiet ? " lp-why" : ""}`} data-stopped={p.stopped && !p.quiet ? "1" : undefined} onClick={p.go}>{why}</button>
              : <>{time && <span className="rb-time">{time}</span>}{workers && <span className="rb-at-once">{workers}</span>}</>}
          {!running && p.idle === undefined && <label className="rb-mode"><span className="rb-long">{t("plRun")}</span>
            <select className="lp-run-mode" value={goesOn ? "converge" : "round"} aria-label={t("plRun")} onChange={(e) => editStudy((s) => setNext(s, { run: e.target.value as "round" | "converge" }))}>
              <option value="round">{t(p.first ? "plThisRound" : "plOneRound")}</option><option value="converge">{t("plUntil")}</option></select></label>}
        </span>
      </div>
      <div className="rb-mid">
        {running ? <>
          {/* (where *Pause* goes, once the server has it: before *Stop*) */}
          {now?.paused && <button type="button" className="btn primary rb-play rb-go lp-go-anyway" aria-keyshortcuts="Control+Enter" title={`${t("rvGoAnyway")} (Ctrl+Enter)`} onClick={() => { void loopAct(t, "go_on"); }}>
            {disc(<Icon.Play />)}<span className="rb-word">{t("rvGoAnyway")}</span></button>}
          {goesOn && !now?.paused ? <span className="rb-stop-both">
            <button type="button" className="btn outline rb-play lp-stop-after" title={t("lpStopAfterHint")} onClick={() => stop(false)}>{disc(<Icon.Stop />)}<span className="rb-word">{t("rvStop")}</span></button>
            <button type="button" className="btn ghost rb-stop-menu" aria-haspopup="menu" aria-label={t("rbStopHow")} title={t("rbStopHow")}
              onClick={(e) => openUnder(e, [{ label: t("lpStopAfter"), title: t("lpStopAfterHint"), run: () => stop(false) }, { label: t("rbStopNow"), title: t("rvStopTip"), run: () => stop(true) }])}><Icon.Chevron /></button>
          </span>
            // one round alone: "after this round" would be no stop at all
            : <button type="button" className={`btn outline rb-play lp-stop-now${now?.paused ? " lp-pause-stop" : ""}`} title={t("rvStopTip")} onClick={() => stop(true)}>{disc(<Icon.Stop />)}<span className="rb-word">{t("rvStop")}</span></button>}
        </> : <button type="button" className={`btn ${loop?.converged || p.outline ? "outline" : "primary"} rb-play${p.idle === undefined ? ` rc-run ${until ? "lp-run" : "lp-next"}${p.first ? " su-send-btn" : ""}` : " rb-idle"}`}
          aria-disabled={blocked} data-runs={p.runs ?? ""} aria-keyshortcuts="Control+Enter" title={blocked ? why : `${word} (Ctrl+Enter)`}
          aria-label={blocked ? [word, why].filter(Boolean).join(". ") : [word, p.said, workers, time].filter(Boolean).join(". ")} onClick={press}>
          {disc(<Icon.Play />)}<span className="rb-word">{word}</span></button>}
      </div>
      <div className="rb-side">
        {now && <span className="rb-far lp-now" role="status" data-done={now.done} data-of={now.sent}>{nowLine(t, now, lang)}</span>}
        {!running && p.tryOne}
        {p.advanced}
        {p.more}
      </div>
    </div>
  );
}
