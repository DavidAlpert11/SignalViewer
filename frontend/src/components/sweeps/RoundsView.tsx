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
import { readiness } from "../../sweeps/setup";
import { notifyError } from "../../sweeps/notify";
import type { StudyRound } from "../../sweeps/studyTypes";
import ConvergenceChart from "./ConvergenceChart";
import { ProposeMain } from "./NextRunsView";

type Tab = "rounds" | "runs" | "map";

export default function NextTabs() {
  const t = useT();
  const rounds = useStudyPanel((s) => (s.study?.history?.length ?? 0) + (s.loopProgress?.points.length ?? 0));
  const [tab, setTab] = useState<Tab | null>(null);
  const on: Tab = tab ?? (rounds ? "rounds" : "map");          // nothing run yet: what round 1 will run
  const tabs: [Tab, TKey][] = [["rounds", "nrTabRounds"], ["runs", "nrTabRuns"], ["map", "nrTabMap"]];
  return (
    <div className="nr-tabs" data-tab={on}>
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
  if (s === "pool" || s === "manual" || s === "genetic" || s === "external" || s === "near") return `nrBy_${s}` as TKey;
  return k === 1 ? "nrBy_start" : "nrBy_near";
}

function Rounds() {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const study = useStudyPanel((s) => s.study);
  const path = useStudyPanel((s) => s.path);
  const p = useStudyPanel((s) => s.loopProgress);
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
            <th className="num">{t("nrFailed")}</th><th className="num">{t("lpBest")}</th><th className="num">{t("lpChange")}</th><th /></tr></thead>
          <tbody>{ks.map((k, i) => {
            const h = study.history?.find((x) => x.round === k);
            const pt = p?.points.find((x) => x.round === k);
            const prev = i ? p?.points.find((x) => x.round === ks[i - 1])?.best ?? null : null;
            const best = pt?.best ?? null;
            const d = prev !== null && best !== null ? best - prev : null;
            const props = h?.proposals ?? [];
            const back = props.filter((x) => x.state === "done" || x.state === "partly done").length;
            const failed = props.filter((x) => x.state === "failed").length;
            const f = files[k];
            return (
              <tr key={k} data-round={k}>
                <td>{k}</td>
                <td>{t(chosenBy(h, k))}</td>
                <td className="num">{h ? fmtInt(props.length, lang) : pt ? fmtInt(pt.runs, lang) : "–"}</td>
                <td className="num">{h ? fmtInt(back, lang) : "–"}</td>
                <td className={`num${failed ? " sw-error" : ""}`}>{h ? fmtInt(failed, lang) : "–"}</td>
                <td className="num">{best === null ? "–" : fmtNum(best, lang, 5)}</td>
                <td className={`num${d !== null && d < 0 ? " lp-better" : ""}`}>{d === null ? "" : d === 0 ? t("lpSame") : fmtNum(d, lang, 3)}</td>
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

/** The last round's runs and their states (the launcher's status, polled while a round runs). */
function RoundRuns() {
  const t = useT();
  const status = useStudyPanel((s) => s.status);
  if (!status?.runs.length) return <p className="empty-note nr-none">{t("nrNoStatus")}</p>;
  return (
    <div className="nr-runs" data-round={status.round}>
      <p className="hint cp-run-states" role="status">{t("cpRunsCount", { k: status.round, done: status.counts.done, sub: status.counts.submitted, failed: status.counts.failed, missing: status.counts.missing })}</p>
      {!!status.unmatched && <p className="hint nr-unmatched" role="status">{t("nrUnmatched", { n: status.unmatched })}</p>}
      <div className="sw-table-wrap">
        <table className="sw-table">
          <thead><tr><th>{t("nrRun")}</th><th>{t("nrTable")}</th><th>{t("nrState")}</th><th>{t("nrResult")}</th></tr></thead>
          <tbody>{status.runs.map((r) => (
            <tr key={`${r.table}/${r.run_id}`} data-state={r.state}>
              <td className="mono">{r.run_id}</td><td>{r.table}</td>
              <td className={r.state === "failed" ? "sw-error" : ""}>{t(`nrState_${r.state}` as TKey)}</td>
              <td className="hint mono"><bdi dir="ltr">{r.result ?? ""}</bdi></td>
            </tr>
          ))}</tbody>
        </table>
      </div>
    </div>
  );
}

/** The maps with the suggested sets (a table of the study open), or what round 1 will run. */
function NextMap() {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const table = useStudy();
  const study = useStudyPanel((s) => s.study);
  const err = useSweeps((s) => s.studies[s.active]?.evalError);
  if (table?.answer) return <ProposeMain study={table} />;
  if (table) return <p className="empty-note">{err || t("swReading")}</p>;
  if (!study) return null;
  const r = readiness(study);
  if (study.history?.length) return <p className="hint nx-round1">{t("nxRound1Hint")}</p>;
  return (
    <div className="card nx-round1">
      <span className="card-title">{t("nxRound1Title")}</span>
      {r.runs > 0 && <span className="card-meta">{t("rcRound1", { sets: fmtInt(r.sets, lang), combos: fmtInt(r.combos, lang), runs: fmtInt(r.runs, lang) })}</span>}
      <p className="card-meta">{t("nxRound1Hint")}</p>
    </div>
  );
}
