/* Owner (2026-11-13): Signal Viewer as the manager of the runs - for any study with a launcher command:
   propose the next runs, start them (your program on this PC, or your launcher), wait for their results to
   appear in the results folder, read them, rank, propose again - until it converges. This section shows what
   runs (the exact command, where the results are read from), the buttons, the live strip, the convergence
   chart and the rounds are Next runs' Rounds tab (EV0e, RoundsView); the backend runs the loop (svcore/loop.py), this polls it. */
import { fmtInt, useT } from "../../i18n";
import { useApp } from "../../store";
import { Icon } from "../../icons";
import { isUnsaved, loopAction, useStudyPanel } from "../../sweeps/studyStore";
import { handEnvelope, hasGoal, paramNames, resultsRead } from "../../sweeps/setup";
import { notifyError } from "../../sweeps/notify";
import { askClean } from "../../sweeps/askClean";
import type { LoopMore, RoundPick } from "../../sweeps/studyTypes";
import { choose, prompt } from "../Overlays";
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
    let clean: boolean | null | undefined;
    let more: LoopMore | undefined;
    if (a === "next" && study?.next?.strategy === "manual") {             // EV5: the round's envelope, typed by hand
      const names = paramNames(study);
      const text = await prompt(t("lpManualTitle"), t("lpManualText", { names: names.join(", ") }),
        names.map((n) => `${n}: ${study.search?.params?.[n]?.text ?? ""}`).join("\n"), true);
      if (text === null) return;
      const envelope = handEnvelope(text, names);
      if (!envelope) { notifyError(new Error(t("lpManualNone", { names: names.join(", ") }))); return; }
      const how = await choose(t("lpManualTitle"), t("lpTake"), (["all", "first", "spread"] as const).map((h) => ({ value: h, label: t(h === "all" ? "lpTakeAll" : h === "first" ? "tkFirst" : "tkSpread") })), "all");
      if (how === null) return;
      let pick: RoundPick = { how: how as RoundPick["how"] };
      if (how !== "all") {
        const n = await prompt(t("lpManualTitle"), t("lpTakeHowMany"), String(study.next?.batch ?? 20));
        if (n === null) return;
        pick = { ...pick, n: Math.max(1, Math.round(Number(n) || 20)) };
      }
      more = { manual: { envelope, pick } };
    }
    if (a === "next" || a === "run") {
      try { clean = await askClean(t, true); } catch (e) { notifyError(e); return; }
      if (clean === null) return;
    }
    try { await loopAction(a, clean ?? undefined, more); } catch { /* saved first above */ }
  };
  const state = p?.state ?? "";
  return (
    <section className="lp" aria-label={t("lpTitle")} data-state={state} data-round={p?.round ?? 0} data-points={p?.points.length ?? 0}>
      <div className="lp-head">
        <h3>{t("lpTitle")}</h3>
        {state && <span className={`lp-state ${state}`}>{t(`lpState_${state}` as never)}</span>}
        <span className="spacer" />
        <button className="btn primary lp-next" disabled={off} title={why} onClick={() => act("next")}>{t("dmNext")}</button>
        <button className="btn outline lp-run" disabled={off} title={why} onClick={() => act("run")}><Icon.Reload /> {t("lpRunUntil")}</button>
        {running && <button className="btn outline lp-stop-now" title={t("lpStopNowHint")} onClick={() => act("stop_now")}>{t("lpStopNow")}</button>}
        {running ? <button className="btn outline lp-stop" title={t("lpStopAfterHint")} onClick={() => act("stop")}>{t("lpStopAfter")}</button>
          : <button className="btn outline lp-reset" disabled={!p?.points.length} onClick={() => act("reset")} title={t("lpResetHint")}>{t("dmReset")}</button>}
      </div>
      <NextChoice />
      {!cmd.length ? <p className="hint">{t("lpNoCommand")}</p> : (
        <dl className="lp-what">
          <dt>{t("lpRuns")}</dt><dd><code dir="ltr">{cmd.join(" ")}</code>
            <span className="hint"> · {study?.launcher?.local_workers ? t("lpLocal", { n: study.launcher.local_workers }) : study?.launcher?.run_as === "wrapper" ? t("lpWrapper") : t("lpFarm")}</span></dd>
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
    </section>
  );
}
