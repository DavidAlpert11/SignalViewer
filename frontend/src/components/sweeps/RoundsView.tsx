/* EV0e (owner, 2026-12-12: "everything about running in Next runs") / RN-2: under the round's bar - three tabs. *This
   round*: the table of its runs, before it is sent and while it runs, with the command of the row selected (RunTable,
   CommandPreview). *Rounds*: one row per round sent (chosen by, sent, back, failed, the best so far), its runs opened in
   Data (the system's one table, filtered to that round - EV0f), and the convergence chart. *Map*: the suggested sets
   and the maps they are marked on (a table open), or what round 1 will run. */
import { useEffect, useState } from "react";
import { fmtInt, fmtNum, useT, type TKey } from "../../i18n";
import { useApp } from "../../store";
import { useStudy, useSweeps } from "../../sweeps/state";
import { showStudyTable, useStudyPanel } from "../../sweeps/studyStore";
import { studyApi } from "../../sweeps/studyApi";
import { notifyError } from "../../sweeps/notify";
import { termsOf } from "../../sweeps/objective";
import type { StudyRound, TryRun } from "../../sweeps/studyTypes";
import ConvergenceChart from "./ConvergenceChart";
import { ProposeMain, ProposeSide } from "./NextRunsView";
import { Round1Count } from "./RunPanel";
import BestRun from "./BestRun";
import RunTable, { type TableState } from "./RunTable";
import { CommandPreview } from "./CommandPreview";

type Tab = "rounds" | "runs" | "map";

export default function NextTabs({ k, table, tried }: { k: number; table: TableState; tried: TryRun | null }) {
  const t = useT();
  const [on, setTab] = useState<Tab>("runs");
  const tabs: [Tab, TKey][] = [["runs", "nrTabRuns"], ["rounds", "nrTabRounds"], ["map", "nrTabMap"]];
  return (
    <div className="nr-tabs" data-tab={on}>
      <div className="sw-center-tabs" role="tablist">
        {tabs.map(([id, key]) => <button key={id} role="tab" data-tab={id} aria-selected={on === id} className={on === id ? "on" : ""} onClick={() => setTab(id)}>{t(key)}</button>)}
      </div>
      {on === "rounds" ? <><BestRun /><Rounds /></> : on === "runs" ? <ThisRound k={k} s={table} tried={tried} /> : <NextMap />}
    </div>
  );
}

/** The round's table, and the command of its selected row (the first one when none is). */
function ThisRound({ k, s, tried }: { k: number; s: TableState; tried: TryRun | null }) {
  const t = useT();
  const nx = s.next.t, next = s.view === "next";
  const row = (next ? nx?.rows : s.sent.t?.rows)?.find((r) => r.n === s.sel);
  const wrong = row?.problem && row.problem.code !== "same";
  // nothing to show the command of: said in the table above; here only that it follows
  const none = next && nx && ["none", "exhausted", "ask", "running"].includes(nx.kind);
  const tag = next ? `${nx?.proposal ?? ""}|${JSON.stringify(row?.values ?? nx?.counts ?? "")}` : `${s.sent.t?.round ?? ""}`;
  return (
    <>
      <RunTable s={s} />
      <CommandPreview k={k} view={s.view} n={row?.n} off={!!row?.off} tag={tag} tried={tried}
        say={none ? t("rnCmdNoRun") : wrong ? t("rnCmdBadRow", { n: row!.n }) : undefined} />
    </>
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

/** The maps with the suggested sets (a table of the study open), or what round 1 will run. */
function NextMap() {
  const t = useT();
  const table = useStudy();
  const study = useStudyPanel((s) => s.study);
  const err = useSweeps((s) => s.studies[s.active]?.evalError);
  if (table?.answer) return <div className="sw-next"><div className="sw-next-side nx-suggest"><ProposeSide study={table} /></div><div className="sw-next-main"><ProposeMain study={table} /></div></div>;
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
