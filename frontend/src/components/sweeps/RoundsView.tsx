/* EV0e (owner, 2026-12-12: "everything about running in Next runs") / SWP-1: under the answer - tabs above the runs: *Next
   runs* and *The runs of round N* (RunTable), *Rounds so far*, one row per round sent (chosen by, sent, back, failed, the best
   so far), its runs opened in Data (the system's one table, filtered to that round - EV0f), and the convergence chart; *Map*:
   the suggested sets and the maps they are marked on (a table open), or what round 1 will run. */
import { noResultSaid } from "../../sweeps/stripText";
import { useEffect, useState, type ReactNode } from "react";
import { fmtInt, fmtNum, useT, type TFn, type TKey } from "../../i18n";
import type { Tab } from "./RunMore";
import { useApp } from "../../store";
import { useStudy, useSweeps } from "../../sweeps/state";
import { setRoundNote, showStudyTable, starredOf, useStudyPanel } from "../../sweeps/studyStore";
import { studyApi } from "../../sweeps/studyApi";
import { notifyError } from "../../sweeps/notify";
import { termsOf } from "../../sweeps/objective";
import { onlyWritten, writtenRound } from "../../sweeps/writtenRound";
import { useSentRound, type View } from "../../sweeps/roundTable";
import type { StudyRound } from "../../sweeps/studyTypes";
import ConvergenceChart from "./ConvergenceChart";
import { ProposeMain, ProposeSide } from "./NextRunsView";
import { Round1Count } from "./RunPanel";
import { Field } from "./Field";
import BestRun from "./BestRun";
import RunTable, { Star, type TableState } from "./RunTable";

/** onLimit: to a run's time limit; how: how the round is chosen, above its runs. */
export default function NextTabs({ table, tab, setTab, onLimit, how }: { table: TableState; tab: Tab; setTab: (t: Tab) => void; onLimit: () => void; how: ReactNode }) {
  const t = useT();
  const study = useStudyPanel((x) => x.study);
  const sent = useSentRound();
  const running = useStudyPanel((x) => !!x.loopProgress?.running);
  const any = useStudyPanel((x) => !!x.study?.history?.length || !!x.loopProgress?.points.length);
  const runs = (view: View) => () => { setTab("runs"); if (table.view !== view) table.setView(view); else if (view === "sent") table.stay(); };
  const on = (view: View) => tab === "runs" && table.view === view;
  const tabs = [
    // (while a round runs there is no next one to compose yet)
    ...(!running || table.view === "next" ? [{ id: "next", on: on("next"), label: t("rvNext"), go: runs("next") }] : []),
    ...(sent ? [{ id: "sent", on: on("sent"), label: study && writtenRound(study)?.round === sent ? t("rtWritten", { k: sent }) : t("rvSentRuns", { k: sent }), go: runs("sent") }] : []),
    ...(any ? [{ id: "rounds", on: tab === "rounds", label: t("rvRounds"), go: () => setTab("rounds") }] : []),
    { id: "map", on: tab === "map", label: t("rvMap"), title: t("nrTabMap"), go: () => setTab("map") },
  ];
  return (
    <div className="nr-tabs card" data-tab={tab}>
      <div className="sw-center-tabs nr-tabbar" role="tablist" onKeyDown={tabKeys}>
        {tabs.map((x) => <button key={x.id} type="button" role="tab" data-tab={x.id} aria-selected={x.on} tabIndex={x.on ? 0 : -1} className={x.on ? "on" : ""} title={"title" in x ? x.title : undefined} onClick={x.go}>{x.label}</button>)}
      </div>
      {tab === "rounds" ? <><BestRun /><Rounds /></> : tab === "runs" ? <RunTable s={table} how={how} onLimit={onLimit} /> : <NextMap />}
    </div>
  );
}

/** The arrows, Home and End move along the tabs, and show the one moved to (right to left in Hebrew). */
function tabKeys(e: React.KeyboardEvent<HTMLElement>) {
  const all = [...e.currentTarget.querySelectorAll<HTMLElement>('[role="tab"]')], at = all.indexOf(e.target as HTMLElement);
  const ahead = document.documentElement.dir === "rtl" ? "ArrowLeft" : "ArrowRight";
  const to = e.key === "Home" ? 0 : e.key === "End" ? all.length - 1 : e.key === "ArrowLeft" || e.key === "ArrowRight" ? (at + (e.key === ahead ? 1 : -1) + all.length) % all.length : -1;
  if (at < 0 || to < 0) return;
  e.preventDefault(); e.stopPropagation();
  all[to].focus(); all[to].click();
}

/** How a round's sets were chosen: its record (EV5 writes `strategy`), else round 1 = the start grid, later = the loop. */
function chosenBy(h: StudyRound | undefined, k: number): TKey {
  const s = typeof h?.strategy === "string" ? h.strategy : "";
  if (s === "manual" && typeof h?.sets === "number") return "nrBy_sets";          // the suggested sets, run as they were
  if (s === "typed") return "rxTyped";
  if (s === "complete") return "nrBy_complete";
  if (s === "steady") return "nrBy_steady";                                       // beside the best: is it steady?
  if (s === "near" && h?.check) return "nrBy_check";                              // ... is another place better?
  if (s === "near" && (h?.around as { mode?: string } | undefined)?.mode === "one") return "nrBy_around";      // *Look closer around*
  if (s === "manual" && typeof h?.given === "number") return "nrBy_hand";         // rows changed by hand
  // the start's own pick (*All* ...) is not the next of the values typed (svcore/sweep/strip.py how_chosen)
  if (s === "pool" && h?.pick && h.proposals[0]?.reason === "start") return `nrBy_start_${h.pick.how ?? "first"}` as TKey;
  if (s === "again") return "nrBy_again";
  if (s === "pool" || s === "left" || s === "manual" || s === "genetic" || s === "external" || s === "near" || s === "missing" || s === "samples") return `nrBy_${s}` as TKey;
  return k === 1 ? "nrBy_start" : "nrBy_near";
}

/** FIN-1 B2: a run tried before the round and asked to be counted in it - it was, or it was run again, and why. */
function trialSaid(t: TFn, x: NonNullable<StudyRound["trial"]>[number]): string {
  const n = String(x.run);
  if (x.counted) return t("ctWas", { n });
  if (!Array.isArray(x.why)) return t(x.why === "not_in_round" ? "ctNotInRound" : x.why === "gone" ? "ctGone" : "ctPlace", { n });
  return t("ctAgain", { n, what: x.why.map((w) => t(`ctWhat_${w}` as TKey)).join(", ") });
}

/** A change, short and with no powers of ten: -0.00024. */
const shortNum = (v: number): string => (Math.abs(v) >= 1e-6 && Math.abs(v) < 1e6 ? String(+v.toPrecision(3)) : v.toExponential(1));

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
          <thead><tr><th>{t("nrRound")}</th><th>{t("nrChosen")}</th><th className="num">{t("nrCame")}</th>
            <th className="num">{t("tpDtFailed")}</th><th className="num">{t(weighted ? "nrScoreThen" : "nrBestThen")}</th><th className="num">{t("lpChange")}</th><th>{t("ctNote")}</th><th /></tr></thead>
          <tbody>{ks.map((k) => {
            const h = study.history?.find((x) => x.round === k);
            const pt = p?.points.find((x) => x.round === k);
            const before = p?.points.filter((x) => x.round < k).at(-1);          // (a round that was only written has none)
            // the goal changed between the two rounds: their bests measure different things - no change, a mark
            // (MS-1: the server says it - a goal string written before it grew, or a renamed column, is the same goal)
            const newGoal = pt?.new_goal ?? !!(before && pt && before.goal && pt.goal && before.goal !== pt.goal);
            const prev = before && !newGoal ? before.best : null;
            const best = pt?.best ?? null;
            const d = prev !== null && best !== null ? best - prev : null;
            const say = (v: number) => (weighted ? 1 - v : v);          // SM-E18: a weighted goal - the score as Results says it (1 = best)
            const props = h?.proposals ?? [];
            const back = props.filter((x) => x.state === "done" || x.state === "partly done").length;
            // (each run's state is the server's, the same count as Data's)
            const on = p?.computed_on?.per_round?.find((x) => x.round === k), out = on ?? { failed: props.filter((x) => x.state === "failed").length, not_run: 0 };
            const f = files[k];
            return (
              <tr key={k} data-round={k} data-samples={pt?.samples || h?.strategy === "samples" ? "1" : undefined}
                className={pt?.samples || h?.strategy === "samples" ? "nr-samples" : undefined}>
                <td>{k}{pt?.counted === false && <span className="hint nr-not-counted"> · {t("tpNotCounted")}</span>}</td>
                <td>{t(chosenBy(h, k))}{h?.trial?.map((x) => <span key={x.run} className="hint nr-trial" data-counted={x.counted ? "1" : "0"}>{trialSaid(t, x)}</span>)}</td>
                <td className="num">{h && onlyWritten(h) ? <span className="hint">{t("nrOnlyWritten", { n: fmtInt(props.length, lang) })}</span> : h ? t("rvBack", { n: fmtInt(on?.back ?? back, lang), of: fmtInt(props.length, lang) }) : pt ? fmtInt(pt.runs, lang) : "–"}</td>
                <td className={`num${out.failed ? " sw-error" : ""}`}>{h ? noResultSaid(t, out) : "–"}</td>
                <td className="num">{best === null ? "–" : fmtNum(say(best), lang, weighted ? 4 : 5)}</td>
                <td className={`num${d !== null && d < 0 ? " lp-better" : ""}`}>{newGoal ? <span className="hint" title={t("nrNewGoalHint")}>{t("nrNewGoal")}</span> : d === null ? "" : d === 0 ? t("lpSame") : shortNum(weighted ? -d : d)}</td>
                <td className="nr-note"><Field value={typeof study.round_notes?.[k] === "string" ? study.round_notes[k] : ""} label={t("ctNoteOf", { k: String(k) })} ph={t("ctNotePh")} onDone={(v) => setRoundNote(k, v)} /></td>
                <td><button className="linklike nr-open" disabled={!f} onClick={() => { if (f) void showStudyTable(f.table, k).catch(notifyError); }}>{t("nrOpen")}</button></td>
              </tr>
            );
          })}</tbody>
        </table>
      </div>
      <Starred open={(k) => { const f = files[k]; return f ? () => { void showStudyTable(f.table, k).catch(notifyError); } : undefined; }} />
      {p && p.points.length > 0 && <ConvergenceChart p={p} />}
    </div>
  );
}

/** FIN-1 C6: the starred runs of every round, with their values: found again however many rounds came since. */
function Starred({ open }: { open: (round: number) => (() => void) | undefined }) {
  const t = useT();
  const study = useStudyPanel((s) => s.study);
  const runs = (study?.history ?? []).flatMap((h) => starredOf(study, h.round).map((n) => ({ k: h.round, n, values: h.proposals.find((x) => x.run_index === n)?.values })).filter((x) => x.values));
  if (!runs.length) return null;
  return (
    <div className="nr-starred"><b>{t("ctStarred")}</b>
      <ul>{runs.map((x) => {
        const go = open(x.k);
        return <li key={`${x.k}|${x.n}`} data-run={x.n}><Star round={x.k} run={x.n} on /> {t("ctRunOf", { n: String(x.n), k: String(x.k) })}: <bdi dir="ltr">{Object.entries(x.values!).filter(([, v]) => v !== null).map(([c, v]) => `${c} = ${String(v)}`).join(", ")}</bdi>
          {go && <> <button className="linklike" onClick={go}>{t("nrOpen")}</button></>}</li>;
      })}</ul></div>);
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
