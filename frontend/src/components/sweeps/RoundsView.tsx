/* EV0e (owner, 2026-12-12: "everything about running in Next runs"): the middle of a study's Next runs - three tabs.
   *Rounds*: one row per round sent (chosen by, sent, back, failed, the best so far), its runs opened in Data (the
   system's one table, filtered to that round - EV0f), and the
   convergence chart. *This round's runs*: the last round's runs and their state as the launcher's status reads them
   (EV4 adds the time, the log and Re-run failed). *Map*: the maps with the suggested sets marked (a table open), or
   what round 1 will run. */
import { useEffect, useState } from "react";
import { fmtInt, fmtNum, useT, type TKey } from "../../i18n";
import { useApp } from "../../store";
import { useStudy, useSweeps } from "../../sweeps/state";
import { showStudyTable, useStudyPanel } from "../../sweeps/studyStore";
import { studyApi } from "../../sweeps/studyApi";
import { notify, notifyError } from "../../sweeps/notify";
import { termsOf } from "../../sweeps/objective";
import type { StudyRound } from "../../sweeps/studyTypes";
import ConvergenceChart from "./ConvergenceChart";
import { ProposeMain } from "./NextRunsView";
import { Round1Count } from "./RunPanel";
import BestRun from "./BestRun";

type Tab = "rounds" | "runs" | "map";

export default function NextTabs() {
  const t = useT();
  const rounds = useStudyPanel((s) => (s.study?.history?.length ?? 0) + (s.loopProgress?.points.length ?? 0));
  const [tab, setTab] = useState<Tab | null>(null);
  const on: Tab = tab ?? (rounds ? "rounds" : "map");          // nothing run yet: what round 1 will run
  const tabs: [Tab, TKey][] = [["rounds", "nrTabRounds"], ["runs", "nrTabRuns"], ["map", "nrTabMap"]];
  return (
    <div className="nr-tabs" data-tab={on}>
      <BestRun />
      <div className="sw-center-tabs" role="tablist">
        {tabs.map(([k, key]) => <button key={k} role="tab" data-tab={k} aria-selected={on === k} className={on === k ? "on" : ""} onClick={() => setTab(k)}>{t(key)}</button>)}
      </div>
      {on === "rounds" ? <Rounds /> : on === "runs" ? <RoundRuns /> : <NextMap />}
    </div>
  );
}

/** How a round's sets were chosen: its record (EV5 writes `strategy`), else round 1 = the start grid, later = the loop. */
function chosenBy(h: StudyRound | undefined, k: number): TKey {
  const s = typeof h?.strategy === "string" ? h.strategy : "";
  if (s === "manual" && typeof h?.sets === "number") return "nrBy_sets";          // the suggested sets, run as they were
  if (s === "pool" || s === "manual" || s === "genetic" || s === "external" || s === "near" || s === "missing" || s === "samples") return `nrBy_${s}` as TKey;
  return k === 1 ? "nrBy_start" : "nrBy_near";
}

function Rounds() {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const study = useStudyPanel((s) => s.study);
  const path = useStudyPanel((s) => s.path);
  const p = useStudyPanel((s) => s.loopProgress);
  const weighted = termsOf(study?.tables[0]?.objective).length > 0;
  const [files, setFiles] = useState<Record<number, { file: string; table: string }>>({});
  const n = study?.history?.length ?? 0;
  useEffect(() => {
    if (!path) return;
    let live = true;
    studyApi.tables(path).then((r) => {
      const out: Record<number, { file: string; table: string }> = {};
      for (const ft of r.tables) for (const rd of ft.rounds) {
        const f = rd.files.find((x) => x.rows);
        if (rd.round !== null && f && !out[rd.round]) out[rd.round] = { file: f.path, table: ft.id };
      }
      if (live) setFiles(out);
    }).catch(() => {});
    return () => { live = false; };
  }, [path, n, p?.points.length]);
  if (!study) return null;
  const ks = [...new Set([...(study.history ?? []).map((h) => h.round), ...(p?.points ?? []).map((x) => x.round)])].sort((a, b) => a - b);
  if (!ks.length) return <p className="empty-note nr-none">{t("nrNone")}</p>;
  return (
    <div className="nr-rounds">
      <div className="sw-table-wrap">
        <table className="sw-table lp-rounds">
          <thead><tr><th>{t("nrRound")}</th><th>{t("nrChosen")}</th><th className="num">{t("nrSent")}</th><th className="num">{t("nrBack")}</th>
            <th className="num">{t("nrFailed")}</th><th className="num">{weighted ? t("swScoreOne") : t("lpBest")}</th><th className="num">{t("lpChange")}</th><th /></tr></thead>
          <tbody>{ks.map((k, i) => {
            const h = study.history?.find((x) => x.round === k);
            const pt = p?.points.find((x) => x.round === k);
            const before = i ? p?.points.find((x) => x.round === ks[i - 1]) : undefined;
            // the goal changed between the two rounds: their bests measure different things - no change, a mark
            // (MS-1: the server says it - a goal string written before it grew, or a renamed column, is the same goal)
            const newGoal = pt?.new_goal ?? !!(before && pt && before.goal && pt.goal && before.goal !== pt.goal);
            const prev = before && !newGoal ? before.best : null;
            const best = pt?.best ?? null;
            const d = prev !== null && best !== null ? best - prev : null;
            const say = (v: number) => (weighted ? 1 - v : v);          // SM-E18: a weighted goal - the score as Results says it (1 = best)
            const props = h?.proposals ?? [];
            const back = props.filter((x) => x.state === "done" || x.state === "partly done").length;
            const failed = props.filter((x) => x.state === "failed").length;
            const f = files[k];
            return (
              <tr key={k} data-round={k} data-samples={pt?.samples || h?.strategy === "samples" ? "1" : undefined}
                className={pt?.samples || h?.strategy === "samples" ? "nr-samples" : undefined}>
                <td>{k}</td>
                <td>{t(chosenBy(h, k))}</td>
                <td className="num">{h ? fmtInt(props.length, lang) : pt ? fmtInt(pt.runs, lang) : "–"}</td>
                <td className="num">{h ? fmtInt(back, lang) : "–"}</td>
                <td className={`num${failed ? " sw-error" : ""}`}>{h ? fmtInt(failed, lang) : "–"}</td>
                <td className="num">{best === null ? "–" : fmtNum(say(best), lang, weighted ? 4 : 5)}</td>
                <td className={`num${d !== null && d < 0 ? " lp-better" : ""}`}>{newGoal ? <span className="hint" title={t("nrNewGoalHint")}>{t("nrNewGoal")}</span> : d === null ? "" : d === 0 ? t("lpSame") : fmtNum(weighted ? -d : d, lang, 3)}</td>
                <td><button className="linklike nr-open" disabled={!f} onClick={() => { if (f) void showStudyTable(f.table, k).catch(notifyError); }}>{t("nrOpen")}</button></td>
              </tr>
            );
          })}</tbody>
        </table>
      </div>
      {p && p.points.length > 0 && <ConvergenceChart p={p} />}
    </div>
  );
}

/** EV4: the last round's runs, live - each one's state (queued / running / done / failed / timed out / no results),
 *  its time and its own log; the round's check (sent, back, failed, rows of no run, duplicates, outputs no row has);
 *  *Re-run failed* and *Merge again*. Polled while the round runs (the status read only: nothing written). */
function RoundRuns() {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const status = useStudyPanel((s) => s.status);
  const path = useStudyPanel((s) => s.path);
  const running = useStudyPanel((s) => !!s.loopProgress?.running);
  const [log, setLog] = useState<{ run: string; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const live = running || (!!status && !status.finished);
  useEffect(() => {
    if (!path) return;
    let gone = false;
    const tick = async () => {
      try { const st = await studyApi.status(path, false); if (!gone) useStudyPanel.setState({ status: st }); } catch { /* no round yet */ }
    };
    void tick();
    const id = live ? window.setInterval(() => { void tick(); }, 1500) : 0;
    return () => { gone = true; window.clearInterval(id); };
  }, [path, live]);
  if (!status?.runs.length) return <p className="empty-note nr-none">{t("nrNoStatus")}</p>;
  const rep = status.report;
  const again = status.runs.filter((r) => r.state === "failed" || r.state === "missing").length;
  const act = async (what: "rerun" | "merge") => {
    setBusy(true);
    try {
      if (what === "rerun") notify(t("nrRerunSent", { n: (await studyApi.rerunFailed(path)).again }));
      else { const r = await studyApi.merge(path); notify(t(r.partial ? "nrMergedNow" : "nrMerged", { back: r.back, sent: r.sent })); }
      useStudyPanel.setState({ status: await studyApi.status(path, what === "merge") });
    } catch (e) { notifyError(e); } finally { setBusy(false); }
  };
  const showLog = async (run: string) => {
    if (log?.run === run) { setLog(null); return; }
    try { setLog({ run, text: (await studyApi.runLog(path, run)).text }); } catch (e) { notifyError(e); }
  };
  return (
    <div className="nr-runs" data-round={status.round} data-live={live ? "1" : "0"}>
      {rep ? <p className="hint nr-report" role="status">{t("nrReport", { k: rep.round, sent: rep.sent, back: rep.back, failed: rep.failed.length, timed: rep.timed_out, missing: rep.missing, running: rep.running })}
        {!!rep.unmatched && <> · {t("nrUnmatched", { n: rep.unmatched })}</>}
        {!!rep.duplicates && <> · {t("nrDuplicates", { n: rep.duplicates })}</>}
        {rep.outputs_missing.length > 0 && <> · <span className="sw-error">{t("nrOutputsMissing", { list: rep.outputs_missing.join(", ") })}</span></>}
        {!!rep.merge_error && <span className="sw-error nr-merge-error"> · {t("nrMergeError")} <bdi dir="ltr">{rep.merge_error}</bdi></span>}
        {rep.ended && <span className="nr-ended" data-reason={rep.ended.reason}> · {t(`nrEnded_${rep.ended.reason}` as TKey)}</span>}
        {!!rep.no_result_count && !live && <span className="nr-no-result"> · {t("nrNoResult", { n: rep.no_result_count })} <bdi dir="ltr" className="mono">{(rep.no_result ?? []).join(", ")}{(rep.no_result?.length ?? 0) < rep.no_result_count ? ", …" : ""}</bdi></span>}
        {!!rep.skipped?.rows && <span className="nr-skipped"> · {t("nrSkipped", { n: rep.skipped.rows })} <bdi dir="ltr" className="mono">{rep.skipped.where.map((w) => `${w.file.split(/[\\/]/).pop() ?? w.file}: ${w.lines.join(", ")}`).join("; ")}</bdi></span>}</p>
        : <p className="hint cp-run-states" role="status">{t("cpRunsCount", { k: status.round, done: status.counts.done, sub: status.counts.submitted, failed: status.counts.failed, missing: status.counts.missing })}</p>}
      <div className="card-next">
        <button className="btn outline sm nr-rerun" disabled={busy || live || !again} onClick={() => { void act("rerun"); }}>{t("nrRerun", { n: again })}</button>
        {/* B2: one button - Merge now while the round runs (a snapshot), Merge again once it has ended */}
        <button className="btn outline sm nr-merge" data-now={live ? "1" : "0"} disabled={busy} title={t(live ? "nrMergeNowTip" : "nrMergeTip")} onClick={() => { void act("merge"); }}>{t(live ? "nrMergeNow" : "nrMergeAgain")}</button>
      </div>
      <div className="sw-table-wrap">
        <table className="sw-table">
          <thead><tr><th>{t("nrRun")}</th><th>{t("nrTable")}</th><th>{t("nrState")}</th><th>{t("nrTime")}</th><th>{t("nrLog")}</th><th>{t("nrResult")}</th></tr></thead>
          <tbody>{status.runs.flatMap((r) => {
            const st = r.live ?? r.state;
            const row = (
              <tr key={`${r.table}/${r.run_id}`} data-run={r.run_id} data-state={r.state} data-live={st}>
                <td className="mono">{r.run_id}</td><td>{r.table}</td>
                <td className={st === "failed" || st === "timed_out" ? "sw-error" : ""}>{t(`nrState_${st}` as TKey)}{r.code ? ` (${r.code})` : ""}{r.reason ? <span className="nr-reason" dir="auto">: {r.reason}</span> : null}</td>
                <td className="num">{r.seconds != null ? `${fmtNum(r.seconds, lang, 3)} s` : ""}</td>
                <td>{r.log && <button className="linklike nr-log" aria-expanded={log?.run === r.run_id} onClick={() => { void showLog(r.run_id); }}>{t("nrShowLog")}</button>}</td>
                <td className="hint mono"><bdi dir="ltr">{r.result ?? ""}</bdi></td>
              </tr>);
            return log?.run === r.run_id
              ? [row, <tr key={`${r.run_id}/log`} className="nr-log-row"><td colSpan={6}><pre dir="ltr" className="nr-log-text">{log.text || "-"}</pre></td></tr>]
              : [row];
          })}</tbody>
        </table>
      </div>
    </div>
  );
}

/** The maps with the suggested sets (a table of the study open), or what round 1 will run. */
function NextMap() {
  const t = useT();
  const table = useStudy();
  const study = useStudyPanel((s) => s.study);
  const err = useSweeps((s) => s.studies[s.active]?.evalError);
  if (table?.answer) return <ProposeMain study={table} />;
  if (table) return <p className="empty-note">{err || t("swReading")}</p>;
  if (!study) return null;
  if (study.history?.length) return <p className="hint nx-round1">{t("nxRound1Hint")}</p>;
  return (
    <div className="card nx-round1">
      <span className="card-title">{t("nxRound1Title")}</span>
      <Round1Count />
      <p className="card-meta">{t("nxRound1Hint")}</p>
    </div>
  );
}
