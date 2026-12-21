/* Owner (2026-11-13): Signal Viewer as the manager of the runs - for any study with a launcher command:
   propose the next runs, start them (your program on this PC, or your launcher), wait for their results to
   appear in the results folder, read them, rank, propose again - until it converges. This section shows what
   runs (the exact command, where the results are read from), the buttons, the live strip, the convergence
   chart and the rounds are Next runs' Rounds tab (EV0e, RoundsView); the backend runs the loop (svcore/loop.py), this polls it. */
import { fmtInt, useT } from "../../i18n";
import { useApp } from "../../store";
import { Icon } from "../../icons";
import { isUnsaved, loopAction, startOver, useStudyPanel } from "../../sweeps/studyStore";
import { choose } from "../Overlays";
import { defaultWorkers, hasGoal, resultsRead, runWhere } from "../../sweeps/setup";
import { notify, notifyError } from "../../sweeps/notify";
import { askClean } from "../../sweeps/askClean";
import NextChoice from "./NextChoice";
import LoopAnswer from "./LoopAnswer";
import { saveStudyDialog } from "./StudyPanel";

export default function LoopSection() {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const p = useStudyPanel((s) => s.loopProgress);
  const study = useStudyPanel((s) => s.study);
  const path = useStudyPanel((s) => s.path);
  const cmd = study?.launcher?.submit ?? [];
  const running = !!p?.running;
  // SF1: the loop ranks the sets - no goal, no loop (round 1 alone is sent from Send runs)
  const goal = !!study && hasGoal(study);
  const off = running || !cmd.length || !goal;
  const why = !goal ? t("lpNeedsGoal") : undefined;
  const act = async (a: "next" | "run" | "stop" | "stop_now" | "reset") => {
    if ((a === "next" || a === "run") && (isUnsaved() || !path)) { if (!(await saveStudyDialog(t))) return; }
    // the owner (2026-12-14): "to run anew I had to delete the whole folder" - Reset asks: round 1 again (the rounds'
    // folders moved aside, kept), or only the progress chart forgotten (the rounds stay; the next round goes on)
    if (a === "reset") {
      const sent = study?.history?.length ?? 0;
      const v = sent ? await choose(t("lpResetTitle"), t("lpResetText", { n: sent }),
        [{ value: "over", label: t("lpStartOver") }, { value: "progress", label: t("lpForgetProgress") }], "over") : "progress";
      if (v === null) return;
      if (v === "over") {
        try { const to = await startOver(); notify(to ? t("lpStartedOverTo", { path: to }) : t("lpStartedOver")); }
        catch (e) { notifyError(e); }
        return;
      }
    }
    let clean: boolean | null | undefined;
    // SX2: a round by hand takes the envelope edited above (next.manual) - the server reads it from the saved study
    if (a === "next" || a === "run") {
      try { clean = await askClean(t, true); } catch (e) { notifyError(e); return; }
      if (clean === null) return;
    }
    try { await loopAction(a, clean ?? undefined); } catch { /* saved first above */ }
  };
  const state = p?.state ?? "";
  return (
    <section className="lp" aria-label={t("lpTitle")} data-state={state} data-round={p?.round ?? 0} data-points={p?.points.length ?? 0}>
      <div className="lp-head">
        <h3>{t("lpTitle")}</h3>
        {state && <span className={`lp-state ${state}`}>{t(`lpState_${state}` as never)}</span>}
        <span className="spacer" />
        <button className={`btn ${p?.converged ? "outline" : "primary"} lp-next`} disabled={off} title={why} onClick={() => act("next")}>{t("dmNext")}</button>
        <button className="btn outline lp-run" disabled={off} title={why} onClick={() => act("run")}><Icon.Reload /> {t("lpRunUntil")}</button>
        {running && <button className="btn outline lp-stop-now" title={t("lpStopNowHint")} onClick={() => act("stop_now")}>{t("lpStopNow")}</button>}
        {running ? <button className="btn outline lp-stop" title={t("lpStopAfterHint")} onClick={() => act("stop")}>{t("lpStopAfter")}</button>
          : <button className="btn outline lp-reset" disabled={!p?.points.length && !p?.error && !study?.history?.length} onClick={() => act("reset")} title={t("lpResetHint")}>{t("dmReset")}</button>}
      </div>
      <NextChoice />
      {!cmd.length ? <p className="hint">{t("lpNoCommand")}</p> : (
        <dl className="lp-what">
          <dt>{t("lpRuns")}</dt><dd><code dir="ltr">{cmd.join(" ")}</code>
            <span className="hint"> · {study && runWhere(study) === "pc" ? t("lpLocal", { n: study.launcher?.local_workers || defaultWorkers(p?.launcher?.default_workers) }) : study?.launcher?.run_as === "wrapper" ? t("lpWrapper") : t("lpFarm")}</span></dd>
          <dt>{t("lpReads")}</dt><dd><code dir="ltr">{study ? resultsRead(study) : ""}</code></dd>
        </dl>
      )}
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
