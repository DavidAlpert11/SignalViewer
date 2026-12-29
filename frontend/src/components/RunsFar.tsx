/* RMT-1: the Runs page's other computers - a line of cores for each, and the studies started on it from here, as this page has its own:
   seen through the study's folder. Stop, Show and Results work from here; the rest is changed there. */
import type { ComponentType, ReactNode } from "react";
import { fmtInt, useT } from "../i18n";
import { useApp } from "../store";
import { Icon } from "../icons";
import { SILENT_SAID_S, takeBack, type FarJob, type FarView } from "../far";
import { dismissRun, endedWhy, goOnAnyway, nameOf, showStudy, stopRun, useRunning, type Job } from "../running";
import { stateWord, stoppingWords } from "../sweeps/jobWords";
import { howLong } from "../sweeps/roundNow";
import { confirmAsk } from "./Overlays";

/** The page's own parts of a line. */
export interface LineParts {
  Head: ComponentType<{ j: Job; m: undefined; state: ReactNode }>;
  Act: ComponentType<{ cls: string; label: string; icon: typeof Icon.Play; onClick: () => void }>;
}

function FarLine({ j, now, Head, Act }: { j: FarJob; now: number } & LineParts) {
  const t = useT();
  const min = Math.max(1, Math.round(j.silent_s / 60));
  const silent = !j.ended_at && !j.away && j.silent_s >= SILENT_SAID_S;
  const left = !j.ended_at && !silent && !j.away && j.ends_at ? Math.max(0, j.ends_at - now / 1000) : null;
  const sure = async () => {
    if (await confirmAsk(t("rnwFarTakeTitle", { name: j.on }), t("rnwFarTakeText", { name: j.on }), t("rnwFarTake"))) await takeBack(j, t);
  };
  return (
    <li className={`rq-row rnw-row${j.ended_at ? " ended" : ""}`} data-id={j.id} data-state={j.ended_at ? "ended" : j.state} data-how={j.how ?? undefined} data-name={nameOf(j as Job)} data-on={j.on}>
      <div className="rq-line">
        <span className="rq-twist" />
        <Head j={j as Job} m={undefined} state={<span className={`rq-badge ${j.ended_at ? "ended" : silent || j.away ? "stuck" : j.state}`}>
          {j.ended_at ? t("rnwEnded", { why: endedWhy(j as Job) }) : silent || j.away ? t("rnwFarUnknown") : j.state === "starting" ? t("rnwFarStarting") : stateWord(t, j as Job)}</span>} />
        <span className="rq-cell rq-time">{left !== null && t("rnwLeft", { time: howLong(t, left) })}</span>
        <span className="rq-cell rq-acts rq-far-acts">
          {!j.ended_at && <>
            <button className="btn outline sm rnw-stop" onClick={() => { void stopRun(j as Job, false); }}>{t("rnwStopAfter")}</button>
            <button className="btn outline sm rnw-stop-now" onClick={() => { void stopRun(j as Job, true); }}>{t("rnwStopNow")}</button></>}
          <Act cls="rnw-show" label={t("rnwShow")} icon={Icon.Eye} onClick={() => { void showStudy(j as Job, "next"); }} />
          <Act cls="rnw-results" label={t("rnwResults")} icon={Icon.Star} onClick={() => { void showStudy(j as Job, "results"); }} />
          {(j.ended_at || j.away) && <Act cls="rnw-dismiss" label={t("rnwDismiss")} icon={Icon.X} onClick={() => { void dismissRun(j as Job); }} />}
        </span>
      </div>
      {j.error && <p className="rq-note" dir="auto">{j.error.split("\n")[0]}</p>}
      {j.away && !j.ended_at && <p className="rq-note rq-far-away">{t("rnwFarAway")}</p>}
      {(silent || (j.can_take_back && !j.ended_at)) && <p className="rq-note rq-far-silent" role="status">{t("rnwFarSilent", { name: j.on, m: min })}{" "}
        {j.can_take_back ? <button className="btn outline sm rq-far-take" onClick={() => { void sure(); }}>{t("rnwFarTake")}</button> : t("rnwFarSoon")}</p>}
      {!j.ended_at && j.stopping && <p className="rq-note rnw-stopping">{stoppingWords(t, j as Job)}</p>}
      {!j.ended_at && j.state === "stuck" && <p className="rq-note rnw-waits">{t("pausedWaits")}{" "}<button className="btn outline sm rnw-anyway" onClick={() => { void goOnAnyway(j as Job); }}>{t("rnwGoAnyway")}</button></p>}
    </li>
  );
}

function Far({ c, now, ...parts }: { c: FarView; now: number } & LineParts) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const n = (x: number | null) => fmtInt(x ?? 0, lang);
  return (
    <section className="rq-far" data-computer={c.name} aria-label={c.name}>
      <p className="rq-far-head"><b><bdi>{c.name}</bdi></b>{" "}
        <span className="rq-used">{c.known ? t(c.set ? "rnwFarCoresSet" : "rnwFarCores", { used: n(c.used), of: n(c.of), cores: n(c.cores) }) : c.running.length ? "" : t("rnwFarNothing")}</span></p>
      {c.running.length + c.ended.length > 0 && <div className="rq-line rq-titles" aria-hidden="true">
        <span className="rq-twist" /><span className="rq-cell rq-name">{t("rnwColStudy")}</span><span className="rq-cell rq-state">{t("rnwColState")}</span>
        <span className="rq-cell rq-progress">{t("rnwColDone")}</span><span className="rq-cell rq-round">{t("rnwColRound")}</span><span className="rq-cell rq-time">{t("rnwColTime")}</span>
        <span className="rq-cell rq-acts rq-far-acts" />
      </div>}
      <ul className="rq-list">{[...c.running, ...c.ended].map((j) => <FarLine key={j.id} j={j} now={now} {...parts} />)}</ul>
    </section>
  );
}

export function RunsFar({ now, ...parts }: { now: number } & LineParts) {
  const t = useT();
  const all = useRunning((s) => s.data?.computers) ?? [];
  if (!all.length) return null;
  return (
    <div className="rq-fars">
      <h2>{t("rnwFarTitle")}</h2>
      {all.map((c) => <Far key={c.name} c={c} now={now} {...parts} />)}
      {all.some((c) => c.running.length > 0) && <p className="hint">{t("rnwFarOnlyThere")}</p>}
    </div>
  );
}
