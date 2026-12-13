/* The best set (S10). SX6 (owner, 2026-12-13: "the best set is a result - Results is where it belongs"): the card that
   opens Results - what holds, the set ranked first, its goal, each limit's margin, and what to do with it (open it,
   run near it, export its runs); the Goal step keeps one live line (GoalLine) that leads here. Shown once in full. */
import { useT } from "../../i18n";
import { pickPath } from "../../store";
import { sweepApi } from "../../sweeps/api";
import { labelOf } from "../../sweeps/scales";
import { useSweeps, wireQuestion, type Study } from "../../sweeps/state";
import { colLabel, setColumns } from "../../sweeps/view";
import { blockers } from "../../sweeps/limits";
import { notify, notifyError } from "../../sweeps/notify";
import { goFlow } from "../../sweeps/goFlow";
import { editStudy, useStudyPanel } from "../../sweeps/studyStore";
import { setNext } from "../../sweeps/setup";

/** the set ranked first (-1: none is ranked - none holds, or no goal) */
export function bestIndex(study: Study): number {
  const rank = setColumns(study).get("#rank")?.values;
  let best = -1;
  if (rank) for (let i = 0; i < rank.length; i++) if (Number.isFinite(rank[i]) && (best < 0 || rank[i] < rank[best])) best = i;
  return best;
}

/** Run near it: a study run from the app - its next round chosen near the best; a table alone - Next runs' *Near the
 *  best* suggestions. Either way Next runs opens. */
export function runNear(study: Study): void {
  const file = useStudyPanel.getState().study;
  if (file) editStudy((s) => setNext(s, { strategy: "near" }));
  else useSweeps.getState().setView({ next: { ...(study.view.next ?? {}), kinds: ["best"] } });
  goFlow("next");
}

export default function BestSet({ study }: { study: Study }) {
  const t = useT();
  const st = useSweeps.getState();
  const cols = setColumns(study);
  const a = study.answer;
  if (!a || !cols.get("#rank") || !study.question.goal) return null;
  const q = study.question;
  const holdsLine = q.conditions.length
    ? <span className="sw-best-holds">{a.counts.holding.toLocaleString()} {t("swOfSetsHold", { n: a.counts.sets.toLocaleString() })}</span> : null;
  const best = bestIndex(study);
  if (best < 0) {
    // R48-J2: the count says that none holds - said once; this box is the way out
    // R48-A6: not a dead end - the limit that blocks most, and the two places that show the way out: the Goal step's
    // line of what blocks (A3), and Decide's "what it would take"
    const top = blockers(q.goals[q.active], a)[0];
    return (
      <section className="sw-best-card sw-best" data-testid="sw-best-none">
        <b>★ {t("swBestSetTitle")}</b>
        {top && <span className="sw-best-block"><bdi dir="ltr">{top.label}</bdi>: {t("swNoneTopBlock", { n: top.drop.toLocaleString() })}</span>}
        <span className="sw-best-ways">
          <button className="linklike" data-go="goals" onClick={() => st.setView({ step: "goals" })}>{t("swNoneSeeBlocks")}</button>
          <button className="linklike" data-go="decide" onClick={() => st.setView({ step: "results", center: "across" })}>{t("swNoneWhatItTakes")}</button>
        </span>
      </section>
    );
  }
  const show = (name: string) => { const c = cols.get(name); return c ? labelOf(c, c.values[best]) : "–"; };
  const params = a.sets.filter((c) => c.group === "param").map((c) => c.name);
  const extra = ["#robustGoal", "#score"].filter((n) => cols.has(n));
  const margins = a.sets.filter((c) => c.part === "margin");
  const exportRuns = async () => {
    const p = await pickPath({ mode: "save", title: t("swExportSetRuns"), exts: [".csv"], defaultName: `${study.name.replace(/\.[^.]+$/, "")}_best_runs.csv` });
    if (!p) return;
    try {
      const r = await sweepApi.exportRows(study.tableId, wireQuestion(study), { sets: [best] }, p);
      notify(t("swExported", { n: r.rows, path: r.path }));
      st.journal("export", { path: r.path, n: r.rows });
    } catch (e) { notifyError(e); }
  };
  return (
    <section className="sw-best-card sw-best" data-testid="sw-best">
      <div className="sw-best-head"><b>★ {t("swBestSetTitle")}</b>{holdsLine}</div>
      <div className="sw-best-goal"><span>{colLabel(t, study, "#goal")}</span><b>{show("#goal")}</b></div>
      {extra.map((n) => <div key={n} className="sw-best-goal"><span>{colLabel(t, study, n)}</span><b>{show(n)}</b></div>)}
      <div className="sw-best-params">{params.map((p) => <span key={p}>{p} = <b>{show(p)}</b></span>)}</div>
      {margins.length > 0 && (
        <div className="sw-best-margins" title={t("swBestMarginsHint")}>
          <span className="hint">{t("swBestMargins")}</span>
          {margins.map((c) => {
            const v = c.values[best];
            return <span key={c.name} className={Number.isFinite(v) && v < 0 ? "bad" : ""}><bdi dir="ltr">{c.label}</bdi>: <b>{labelOf(c, v)}</b></span>;
          })}
        </div>
      )}
      <div className="sw-best-acts">
        <button className="btn outline" onClick={() => st.setView({ pinned: best, step: "results" })}>{t("swOpenBestSet")}</button>
        <button className="btn outline" data-act="near" title={t("swRunNearHint")} onClick={() => runNear(study)}>{t("swRunNear")}</button>
        <button className="btn outline" data-act="export" title={t("swExportSetRuns")} onClick={() => void exportRuns()}>{t("swExportTable")}</button>
      </div>
    </section>
  );
}

/** The Goal step's live answer, one line: how many hold, the best goal, and the way to Results (SX6). */
export function GoalLine({ study }: { study: Study }) {
  const t = useT();
  const a = study.answer, q = study.question;
  if (!a) return null;
  const best = bestIndex(study);
  const g = setColumns(study).get("#goal");
  return (
    <div className="sw-answer sw-goal-count sw-best-line" aria-live="polite" data-testid="sw-best-line">
      {q.conditions.length
        ? <span className="sw-answer-n">{a.counts.holding.toLocaleString()} <span>{t("swOfSetsHold", { n: a.counts.sets.toLocaleString() })}</span></span>
        : <span className="sw-no-goal hint" data-testid="sw-no-goal" data-n={a.counts.sets}>{t("swNoGoalYet", { n: a.counts.sets.toLocaleString() })}</span>}
      {best >= 0 && g && q.goal && <span className="sw-best-val"> · {t("swBestIs", { c: q.goal.column })} <b>{labelOf(g, g.values[best])}</b></span>}
      {" "}<button className="linklike" data-go="results" onClick={() => useSweeps.getState().setView({ step: "results" })}>{t("swToResults")}</button>
    </div>
  );
}
