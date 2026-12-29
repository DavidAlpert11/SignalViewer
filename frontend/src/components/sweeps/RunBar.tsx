/* SWP-5 (owner, 2026-12-28: "is a button like Play not right, in a clear place, not up there at the top?"): the run bar,
   always at the bottom of the Run step. In its middle one round button - run; while rounds run pause, go on - with *Finish
   this round* (only where more would follow) and *Stop now* beside it. Before it the plan read as a sentence (PlanLine) or,
   when the press cannot run, the one thing missing; after it how many rounds, *Try one*, *Advanced*, *More* and, while it
   runs, how far. A button that cannot run is dimmed, not disabled: its press goes to what is missing. */
import { useEffect, useRef, useState } from "react";
import { fmtInt, useT, type TKey } from "../../i18n";
import { useApp } from "../../store";
import { Icon } from "../../icons";
import { useStudyPanel } from "../../sweeps/studyStore";
import { hasGoal } from "../../sweeps/setup";
import { loopAct } from "../../sweeps/loopAct";
import { nowLine } from "../../sweeps/roundNow";
import { playWord } from "../../sweeps/runBar";
import { endOf, laterSize } from "../../sweeps/plan";
import { moreFollow, roundOf, stateWord, stoppingWords, waitsWords } from "../../sweeps/jobWords";
import { beginOf, NOW } from "../../sweeps/startWhen";
import { changeRun, refreshRunning, useRunning } from "../../running";
import { AtOnce, PlanSentence, RoundsChoice, StartWhen } from "./PlanLine";
import type { Estimate, RoundTable } from "../../sweeps/studyTypes";
import "./runbar.css";

export interface RunBarProps {
  k: number;
  /** round 1 of a study from nothing (it needs no goal) */ first: boolean;
  /** how big the round is, in words (the button's label) */ said: string;
  nx: RoundTable | null | undefined;
  /** a line above the plan: what is next and why the rounds stopped, when somebody has one to say */ whyNext?: React.ReactNode;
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
  const path = useStudyPanel((s) => s.path);
  const loop = useStudyPanel((s) => s.loopProgress);
  const running = !!loop?.running, now = running ? loop.now ?? null : null;
  // this study's line of what runs in the background (pause, *at once*, round 2 of 5): asked often while its round runs
  const job = useRunning((s) => (running ? s.data?.running.find((x) => samePath(x.study, path)) : undefined));
  useEffect(() => {
    if (!running) return;
    void refreshRunning();
    const h = window.setInterval(() => { void refreshRunning(); }, 1500);
    return () => window.clearInterval(h);
  }, [running]);
  const end = endOf(study);
  // the plan says more than one round - the button runs that; a round that was cut off is gone on with first
  const goesOn = end !== "round";
  const until = goesOn && !p.left;
  const noLoop = !study.launcher?.submit?.length || !hasGoal(study);
  const needsGoal = (until || (!p.first && !p.left)) && noLoop && !p.idle;
  const needsSaid = needsGoal && study.launcher?.submit?.length ? t("lpNeedsGoal") : "";
  // when it begins: chosen for one press
  const [when, setWhen] = useState(NOW);
  const listed = useRunning((s) => s.data?.running);
  const others = (listed ?? []).filter((x) => !samePath(x.study, path));
  const later = p.idle === undefined ? beginOf(when, others.map((x) => x.id)) : null;
  const noTime = later && "why" in later ? t(later.why as TKey) : "";
  const bar = useRef<HTMLDivElement>(null);
  const why = p.idle ?? (p.stopped || needsSaid || noTime);
  const cannot = !!p.idle || !!p.stopped || needsGoal, blocked = cannot || !!noTime;
  const waits = job?.begin;
  const spoken = playWord(t, { idle: p.idle !== undefined, until, left: p.left, runs: p.runs, k: p.k,
    rounds: end === "rounds" ? study.next?.rounds : undefined, inAll: end === "runs" ? study.next?.runs : undefined }, lang);
  // *Finish this round*, asked for and not yet come
  const [asked, setAsked] = useState(false);
  if (asked && !running) setAsked(false);
  // one that waits to begin: until when, *Start now*, *Cancel*
  if (running && job && waits) return (
    <div className="rb rn-go" role="region" aria-label={t("rbBar")} data-running="1" data-waits="1">
      <div className="rb-words"><span className="rb-line rb-waits" role="status" title={t("rnwWaitsTip")}>{waitsWords(t, waits, lang)}</span></div>
      <div className="rb-mid">
        <button type="button" className="btn outline rb-play rb-main rb-begin-now" onClick={() => { void loopAct(t, "go_on"); }}><span className="rb-disc"><Icon.Play /></span><span className="rb-word">{t("rnwStartNow")}</span></button>
        <span className="rb-beside"><button type="button" className="btn outline rb-cancel" title={t("rnwCancelTip")} onClick={() => { void loopAct(t, "stop_now"); }}>{t("rnwCancel")}</button></span>
      </div>
      <div className="rb-side"><span className="hint">{t("rnwWaitsTip")}</span></div>
    </div>);
  const press = () => {
    if (cannot) return p.go();
    if (noTime) return bar.current?.querySelector<HTMLElement>(".rb-when-time, .rb-when-which, .rb-when-kind")?.focus();
    // (cancelled or refused: the time chosen stays - the next press must not start at once in its place)
    void loopAct(t, until ? "run" : "next", until ? undefined : p.shown, undefined, later && "begin" in later ? later.begin : undefined).then((ok) => { if (ok) setWhen(NOW); });
  };
  const disc = (icon: React.ReactNode) => <span className="rb-disc">{icon}</span>;
  const done = now?.sent ? Math.min(100, (100 * now.done) / now.sent) : 0;
  const more = job ? moreFollow(job) : goesOn;
  // the middle button while a round runs: go on after its first failures, go on after a pause, else pause
  const held = now?.paused ? "failed" : job?.paused ? "paused" : "";
  const canPause = !!job?.here;
  const mid = held === "failed" ? { cls: "rb-go lp-go-anyway", icon: <Icon.Play />, word: t("rvGoAnyway"), tip: t("rvGoAnyway"), press: () => { void loopAct(t, "go_on"); } }
    : held ? { cls: "rb-go rb-resume", icon: <Icon.Play />, word: t("rbGoOn"), tip: t("rbGoOn"), press: () => { if (job) void changeRun(job, { paused: false }); } }
      : { cls: "rb-pause", icon: <Icon.Pause />, word: t("rbPause"), tip: canPause ? t("rnwPause") : t("rbNoPause"), press: () => { if (job && canPause) void changeRun(job, { paused: true }); } };
  const off = !held && !canPause;
  const size = now ? Math.round(now.sent / Math.max(1, (p.nx?.total && p.nx.counts.sets ? p.nx.total / p.nx.counts.sets : 1))) : laterSize(study);
  return (
    // the classes of the row of buttons this one was (rn-go): the tests and the guide's links know them
    <div className="rb rn-go" ref={bar} role="region" aria-label={t("rbBar")} data-running={running ? "1" : "0"}>
      {running && <span className="rb-progress" role="progressbar" aria-valuemin={0} aria-valuemax={now?.sent ?? 0} aria-valuenow={now?.done ?? 0}><i style={{ width: `${done}%` }} /></span>}
      {p.whyNext && <div className="rb-above">{p.whyNext}</div>}
      <div className="rb-words">
        {running ? <div className="rn-plan rb-plan">
          <span className="rb-line">{now && <><span className="rn-plan-head">{t("rbARound")}</span><span>{t("plComboCount", { n: fmtInt(size, lang) })}</span><span className="rb-said" data-runs={now.sent}>= {t("rbRunsN", { n: fmtInt(now.sent, lang) })}</span></>}</span>
          <span className="rb-line"><AtOnce job={job} running /></span>
        </div> : <>
          {p.idle === undefined && !p.left && <PlanSentence first={p.first} nx={p.nx} runs={p.runs} estimate={p.estimate} />}
          {(p.left || p.idle !== undefined) && <span className="rb-line"><AtOnce running={false} /></span>}
          {blocked && why && <button type="button" className={`linklike rb-why${p.stopped && !p.quiet ? " lp-why" : ""}`} data-stopped={p.stopped && !p.quiet ? "1" : undefined} onClick={cannot ? p.go : press}>{why}</button>}
        </>}
      </div>
      {/* the round button in the middle, its word under it, the same place whatever it says; beside it the two stops */}
      <div className="rb-mid">
        {running ? <>
          <button type="button" className={`btn ${held ? "primary" : "outline"} rb-play rb-main ${mid.cls}`} aria-disabled={off} aria-keyshortcuts="Control+Enter" title={off ? mid.tip : `${mid.tip} (Ctrl+Enter)`} onClick={mid.press}>
            {disc(mid.icon)}<span className="rb-word">{mid.word}</span></button>
          <span className="rb-beside">
            {/* only where more rounds would follow */}
            {more && held !== "failed" && <button type="button" className="btn outline lp-stop-after" title={t("lpStopAfterHint")} onClick={() => { setAsked(true); void loopAct(t, "stop"); }}>{t("rbFinish")}</button>}
            <button type="button" className={`btn outline lp-stop-now${held === "failed" ? " lp-pause-stop" : ""}`} title={t("rvStopTip")} onClick={() => { void loopAct(t, "stop_now"); }}><Icon.Stop /> {t("rbStopNow")}</button>
          </span>
        </> : <button type="button" className={`btn ${loop?.converged || p.outline ? "outline" : "primary"} rb-play rb-main${p.idle === undefined ? ` rc-run ${until ? "lp-run" : "lp-next"}${p.first ? " su-send-btn" : ""}` : " rb-idle"}`}
          aria-disabled={blocked} data-runs={p.runs ?? ""} aria-keyshortcuts="Control+Enter" title={blocked ? why : `${spoken} (Ctrl+Enter)`}
          aria-label={(blocked ? [spoken, why] : [spoken, p.said]).filter(Boolean).join(". ")} onClick={press}>
          {disc(<Icon.Play />)}<span className="rb-word">{p.left && p.idle === undefined ? spoken : t(when.kind === "now" ? "rbRun" : "rnwLater")}</span></button>}
      </div>
      <div className="rb-side">
        {running ? <span className="rb-far" role="status">
          {job && <span className="rb-round">{t("rbRoundOf", { k: roundOf(t, job) })}</span>}
          {now && <span className="lp-now" data-done={now.done} data-of={now.sent}>{nowLine(t, now, lang)}</span>}
          {job && job.state !== "running" && <span className="rb-state" data-state={job.state}>{stateWord(t, job)}</span>}
          {(job && stoppingWords(t, job)) || asked ? <span className="rb-stop-said">{(job && stoppingWords(t, job)) || t("rbAsked")}</span> : null}
        </span> : !p.idle && <RoundsChoice first={p.first} runs={p.runs} estimate={p.estimate} />}
        <span className="rb-tools">
          {!running && p.idle === undefined && <StartWhen when={when} onWhen={setWhen} others={others} />}
          {!running && p.tryOne}
          {p.advanced}
          {p.more}
        </span>
      </div>
    </div>
  );
}

const samePath = (a: string, b: string) => a.replace(/\\/g, "/").toLowerCase() === b.replace(/\\/g, "/").toLowerCase();
