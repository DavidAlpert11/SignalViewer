/* The best set (S10). SX6 (owner, 2026-12-13: "the best set is a result - Results is where it belongs"): the first line of
   Results - the set ranked first with every input, its goal, each limit's margin, and what to do with it (its line in
   Data, open it, run near it, export, the page to send, the next round); Data and the Columns step keep one line that
   leads here. Shown once in full. */
import { fmtInt, useT } from "../../i18n";
import { useApp } from "../../store";
import { goFlow, runStepOf } from "../../sweeps/goFlow";
import { BossPage, ExportBest } from "./Places";
import { labelOf } from "../../sweeps/scales";
import { useSweeps, type Study } from "../../sweeps/state";
import { colLabel, setColumns } from "../../sweeps/view";
import { heldOf, leftOutText, noScenario, noStar, partOf } from "../../sweeps/coverage";
import MissedCard from "./MissedCard";
import HowSure from "./HowSure";
import { bestIndex, runNear, showInData } from "../../sweeps/best";
import { fmtValue } from "../../sweeps/scales";
import { moreSamples, runsFromApp } from "../../sweeps/missing";
import { mcOf } from "../../sweeps/setup";
import { useStudyPanel } from "../../sweeps/studyStore";
import { saveStudyDialog } from "./StudyPanel";

/** MC (C7): is the best really better? The paired verdict against the runner-up in one sentence, *More samples for the
 *  leaders* beside it while they cannot be told apart (a study run from the app, one run per seed - the loop's other
 *  rounds are sent from Next runs; this one is asked where the doubt is read, as *Run the missing scenarios* is), and
 *  the leading sets' 95 % intervals over their samples. */
function McVerdict({ study }: { study: Study }) {
  const t = useT();
  const mc = study.answer!.monteCarlo!;
  const cs = useStudyPanel((x) => (x.open && !x.demo ? x.study : null));
  const cols = setColumns(study);
  const params = study.answer!.sets.filter((c) => c.group === "param").map((c) => c.name);
  const label = (i: number) => params.map((p) => { const c = cols.get(p); return `${p} = ${c ? labelOf(c, c.values[i]) : "–"}`; }).join(", ");
  const c = mc.compare;
  const canMore = !!c && c.verdict !== "better" && !!cs && mcOf(cs)?.mode === "per_run" && runsFromApp();
  const key = c ? ({ better: "mcBetter", cannot_tell: "mcCannotTell", too_few: "mcTooFew" } as const)[c.verdict] : null;
  return (
    <div className="sw-best-mc" data-verdict={c?.verdict ?? ""}>
      {mc.note === "pareto" ? <p className="hint">{t("mcPareto")}</p> : c && key && (
        <p className={`mc-verdict ${c.verdict}`} role="status">
          <b>{t(key, { n: c.n })}</b>
          {c.ci_low !== null && c.ci_high !== null && <span className="hint"> <bdi dir="ltr">{t("mcDiff", { lo: fmtValue(c.ci_low), hi: fmtValue(c.ci_high) })}</bdi></span>}
          {canMore && <> <button className="btn outline sm mc-more" title={t("mcMoreHint")}
            onClick={() => { void moreSamples(t, () => saveStudyDialog(t)); }}>{t("mcMore")}</button></>}
        </p>
      )}
      {mc.sets.length > 0 && (
        <table className="sw-table mc-leaders" aria-label={t("mcLeaders")}>
          <caption className="hint">{t("mcLeaders")}</caption>
          <tbody>{mc.sets.slice(0, 5).map((x) => (
            <tr key={x.set} data-rank={x.rank}>
              <td className="num">{x.rank}</td><td><bdi dir="ltr" className="sw-ellipsis">{label(x.set)}</bdi></td>
              <td className="num mc-ci"><bdi dir="ltr">{x.ci_low !== null && x.ci_high !== null ? t("mcInterval", { lo: fmtValue(x.ci_low), hi: fmtValue(x.ci_high) }) : "–"}</bdi></td>
              <td className="hint">{t("mcN", { n: x.n })}</td>
            </tr>
          ))}</tbody>
        </table>
      )}
    </div>
  );
}

export default function BestSet({ study }: { study: Study }) {
  const t = useT();
  const st = useSweeps.getState();
  const cols = setColumns(study);
  const a = study.answer;
  if (a && partOf(study)) return <><MissedCard study={study} /><ResultsActs study={study} /></>;
  if (!a) return null;
  const q = study.question;
  if (!cols.get("#rank") || !q.goal) return (
    <section className="sw-best-card sw-best" data-testid="sw-best-no-goal">
      <span>{t(q.conditions.length ? "sfNoOptimize" : "sfNoGoalYet")}</span>
      <ResultsActs study={study} />
    </section>
  );
  const holdsLine = q.conditions.length
    ? <span className="sw-best-holds">{a.counts.holding.toLocaleString()} {t("swOfSetsHold", { n: a.counts.sets.toLocaleString() })}</span> : null;
  const best = bestIndex(study);
  // sets hold but the ranking has not arrived yet: the card's place kept (nothing below jumps twice)
  if (best < 0 && a.counts.holding > 0) return <section className="sw-best-card sw-best" aria-busy="true"><div className="sw-best-head"><b>{!noStar(study) && "★ "}{t("sfBest")}</b>{holdsLine}</div></section>;
  if (best < 0) return (
    // R48-J2 / A6: not a dead end - what blocks (*Why the others fail* below says the limits), and what it would take
    <section className="sw-best-card sw-best" data-testid="sw-best-none">
      <b>{t("sfNoneHolds")}</b>
      <button className="linklike" data-go="decide" onClick={() => st.setView({ step: "results", center: "across" })}>{t("swNoneWhatItTakes")}</button>
      <ResultsActs study={study} />
    </section>
  );
  const show = (name: string) => { const c = cols.get(name); return c ? labelOf(c, c.values[best]) : "–"; };
  const params = a.sets.filter((c) => c.group === "param").map((c) => c.name);
  const extra = ["#robustGoal", "#score"].filter((n) => cols.has(n));
  const margins = a.sets.filter((c) => c.part === "margin");
  const runs = runStepOf(st);
  return (
    <section className="sw-best-card sw-best" data-testid="sw-best">
      {/* the first line: every input of the best set, its result, how many hold (H4) */}
      <div className="sw-best-head"><b className={`sw-best-line1${noStar(study) ? " no-star" : ""}`}>{!noStar(study) && "★ "}<span className="sw-best-params">{params.map((p) => <span key={p}><bdi dir="ltr">{p} = <b>{show(p)}</b></bdi></span>)}</span></b>{holdsLine}</div>
      <div className="sw-best-goal"><span>{colLabel(t, study, "#goal")}</span><b>{show("#goal")}</b></div>
      {extra.map((n) => <div key={n} className="sw-best-goal"><span>{colLabel(t, study, n)}</span><b>{show(n)}</b></div>)}
      {leftOutText(t, study).map((x) => <p key={x} className="hint sw-left-out">{x}</p>)}
      {margins.length > 0 && (
        <div className="sw-best-margins" title={t(noScenario(study) ? "swBestMarginsHintFlat" : "swBestMarginsHint")}>
          <span className="hint">{t("swBestMargins")}</span>
          {margins.map((c) => {
            const v = c.values[best];
            return <span key={c.name} className={Number.isFinite(v) && v < 0 ? "bad" : ""}><bdi dir="ltr">{c.label}</bdi>: <b>{labelOf(c, v)}</b></span>;
          })}
        </div>
      )}
      <HowSure study={study} />
      {a.monteCarlo && <McVerdict study={study} />}
      <ResultsActs study={study}>
        <button className="btn outline sw-show-in-data" onClick={() => showInData(study, best)}>{t("sfShowInData")}</button>
        <button className="btn outline" onClick={() => st.setView({ pinned: best, step: "results" })}>{t("swOpenBestSet")}</button>
        {runs && <button className="btn outline" data-act="near" title={t("swRunNearHint")} onClick={() => runNear(study)}>{t("swRunNear")}</button>}
      </ResultsActs>
    </section>
  );
}

/** What to do with the answer: the best set's own buttons, its export, the page to send - and the one main button: the
 *  goal while there is none, else the study's next round. */
function ResultsActs({ study, children }: { study: Study; children?: React.ReactNode }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const rounds = useStudyPanel((s) => (!s.open ? null : s.demo ? s.demoProgress?.round ?? 0 : s.study?.history?.length ?? 0));
  const runs = useSweeps(runStepOf);
  const g = study.question.goals[study.question.active], asked = !!g && (g.optimize.length > 0 || g.conditions.length > 0);
  return (
    <div className="sw-best-acts">
      {children}
      <ExportBest study={study} />
      <BossPage study={study} main={asked && !(runs && rounds !== null)} />
      {!asked ? <button className="btn primary sw-main-act" onClick={() => goFlow("columns")}>{t("sfSetGoal")}</button>
        : runs && rounds !== null && <button className="btn primary sw-main-act sw-plan-round" onClick={() => goFlow("next")}>{t("sfPlanRound", { n: fmtInt(rounds + 1, lang) })}</button>}
    </div>
  );
}

/** The Goal step's live answer, one line: how many hold, the best goal, and the way to Results (SX6). */
export function GoalLine({ study, link = true }: { study: Study; link?: boolean }) {
  const t = useT();
  const a = study.answer, q = study.question;
  if (!a) return null;
  const best = bestIndex(study);
  const g = setColumns(study).get("#goal");
  return (
    <div className="sw-answer sw-goal-count sw-best-line" aria-live="polite" data-testid="sw-best-line">
      {q.conditions.length
        ? <span className="sw-answer-n">{heldOf(study).toLocaleString()} <span>{t("swOfSetsHold", { n: a.counts.sets.toLocaleString() })}</span></span>
        : <span className="sw-no-goal hint" data-testid="sw-no-goal" data-n={a.counts.sets}>{t("swNoGoalYet", { n: a.counts.sets.toLocaleString() })}</span>}
      {best >= 0 && g && q.goal && <span className="sw-best-val"> · {t("swBestIs", { c: q.goal.column })} <b>{labelOf(g, g.values[best])}</b></span>}
      {link && <>{" "}<button className="linklike" data-go="results" onClick={() => useSweeps.getState().setView({ step: "results" })}>{t("swToResults")}</button></>}
    </div>
  );
}
