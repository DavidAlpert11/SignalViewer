/* The goal's parts of the Columns step (SM-E17: one screen, owner 2026-12-22; 2026-11-01's redesign before it): a limit
   on a column is a filter on it (at least / at most; an output in every scenario), what to optimize and how much it
   counts - cells of the column's own row (`useGoalCells`, shown by RolesStep). Beside the table: the goals (Goal 1, 2...
   to try what happens when a limit moves), how a set is judged, and under "More options" the rest (conditions in some
   scenarios, expressions, robustness). Under it: what blocks, what ranks; the goals side by side are Results'. */
import { goFlow } from "../../sweeps/goFlow";
import { showPareto } from "../../sweeps/showPareto";
import { Fragment, useEffect, useState, type ReactNode } from "react";
import { useT, type TFn } from "../../i18n";
import { sweepApi, type VariantResult } from "../../sweeps/api";
import { JUDGES, MC_STATISTICS, condText, type GoalVariant, type Judge, type McStatistic } from "../../sweeps/model";
import { fmtValue, roundOutward } from "../../sweeps/scales";
import { heldOf, judgeText, missedText, noScenario, partOf } from "../../sweeps/coverage";
import { blockers, simpleLimit } from "../../sweeps/limits";
import { useSweeps, wireQuestion, type Study } from "../../sweeps/state";
import ConditionRow from "./ConditionRow";
import RobustEditor from "./RobustEditor";
import { GoalLine } from "./BestSet";
import { ResultsOnly } from "./ColumnCells";
import { FieldHelp } from "./FieldHelp";
import { goalToStudy } from "../../sweeps/studyRoles";
import { Example } from "./Example";

export const goalName = (t: TFn, g: GoalVariant, i: number) => (g.name && Number.isNaN(Number(g.name)) ? g.name : t("swGoalN", { n: i + 1 }));

/** The goal in one line; each limit is its own left-to-right piece, so Hebrew text around it cannot turn "a <= 5" into "5 => a". */
export const goalSummary = (t: TFn, g: GoalVariant): ReactNode => {
  const sep = g.combine === "or" ? ` ${t("swOr")} ` : ` ${t("swAnd")} `;
  const opt = g.optimize.map((o) => `${o.direction === "max" ? "↑" : "↓"} ${o.column}`).join(", ");
  const conds = g.conditions.map((c, i) => <Fragment key={i}>{i > 0 && sep}<bdi dir="ltr" className="sw-nowrap">{condText(c)}</bdi></Fragment>);
  if (!conds.length && !opt) return t("swGoalEmpty");
  return <>{conds}{conds.length > 0 && opt ? " · " : ""}{opt && <bdi dir="ltr">{opt}</bdi>}</>;
};

/** What the optimization does now, in a sentence: by what the sets that hold are ranked. */
function optimizeNow(t: TFn, g: GoalVariant, s: Study): string {
  const a = s.answer;
  // C4: no set ran in every scenario - none is ranked over all, and Results has the best of each scenario
  if (partOf(s) && g.optimize.length) return missedText(t, s);
  const n = (a?.counts.holding ?? 0).toLocaleString();
  // robust to some parameters: only the sets that hold robustly are ranked
  const rh = a?.sets.find((c) => c.name === "#robustHolds")?.values;
  let r = 0;
  if (rh) for (let i = 0; i < rh.length; i++) r += rh[i] === 1 ? 1 : 0;
  const robust = rh ? ` ${t("swOptimizeRobust", { n: r.toLocaleString() })}` : "";
  return optimizeLine(t, g, s, n) + (g.optimize.length ? robust : "");
}

function optimizeLine(t: TFn, g: GoalVariant, s: Study, n: string): string {
  const a = s.answer;
  if (!g.optimize.length) return t("swOptimizeNone");
  if (g.optimize.length === 1) {
    const o = g.optimize[0];
    const j = judgeText(t, s, g.judge);
    return t(j ? "swOptimizeNow1" : "swOptimizeNowFlat", { n, c: o.column, j, dir: t(o.direction === "max" ? "swLargest" : "swSmallest") });
  }
  const pareto = a?.sets.find((c) => c.name === "#pareto")?.values;
  let p = 0;
  if (pareto) for (let i = 0; i < pareto.length; i++) p += pareto[i] === 1 ? 1 : 0;
  const list = g.optimize.map((o) => `${o.direction === "max" ? "↑" : "↓"}${o.column} ×${o.weight}`).join(", ");
  return t(g.rankBy === "pareto" ? "swOptimizeNowPareto" : "swOptimizeNowN", { n, list, p });
}

const JUDGE_WORDS = { worst: "swJudge_worst", mean: "swJudge_mean", median: "swJudge_median", p90: "swJudge_p90", best: "swJudge_best" } as const;

/** SX5: how the goal judges each set over its runs (the scenarios) - said on screen, never only implied. */
function JudgeSelect({ study, mc }: { study: Study; mc: boolean }) {
  const t = useT();
  const g = study.question.goals[study.question.active];
  const cur: Judge = g?.judge ?? "worst";
  // C4: no scenario - the runs of a set are its repeats; with one run each there is nothing to judge over
  const flat = noScenario(study);
  if (flat && !judgeText(t, study, cur)) return null;
  return (
    <label className="sw-field sw-judge" title={t("swJudgeHint")}>{t(mc ? "mcAcross" : "swJudgeBy")}
      <select value={cur} data-testid="sw-judge" onChange={(e) => {
        const j = e.target.value as Judge;
        useSweeps.getState().updateGoal(j === "worst" ? { judge: undefined } : { judge: j });
      }}>
        {JUDGES.map((j) => <option key={j} value={j}>{flat ? judgeText(t, study, j) : t(JUDGE_WORDS[j])}</option>)}
      </select>
    </label>
  );
}

/** MC (C7): with a Monte Carlo seed column, the first of the two levels - how a set's samples in one scenario are
 *  judged - beside the judge across the scenarios (the second). The one place the statistic is chosen; a table of a
 *  study writes it to the study's `monte_carlo.statistic` (studyStore.followTableGoals). */
export function McStatSelect({ value, onChange }: { value: McStatistic; onChange: (s: McStatistic) => void }) {
  const t = useT();
  return (
    <label className="sw-field mc-stat-select">{t("mcStatistic")}
      <select value={value} data-testid="mc-statistic" onChange={(e) => onChange(e.target.value as McStatistic)}>
        {MC_STATISTICS.map((s) => <option key={s} value={s}>{t(`mcStat_${s}`)}</option>)}
      </select>
    </label>
  );
}

/** Beside the table: which goal, how many sets hold, how a set is judged (`own`: in a study's own editor that is asked
 *  with the study's goal). */
export function GoalTop({ study, own }: { study: Study; own?: boolean }) {
  const t = useT();
  const st = useSweeps.getState();
  const q = study.question;
  const g = q.goals[q.active];
  const removed = new Set(q.removed);
  const mc = study.columns.some((c) => c.role === "mc_seed" && !removed.has(c.name));
  return (
    <section className="sw-goal-side">
      <div className="sw-goal-tabs" role="tablist">
        {q.goals.map((x, i) => (
          <span key={i} className={`sw-goal-tab${i === q.active ? " on" : ""}`}>
            <button role="tab" aria-selected={i === q.active} onClick={() => st.setActiveGoal(i)}>{goalName(t, x, i)}</button>
            <button className="sw-tag-x" aria-label={t("swGoalDeleteN", { n: goalName(t, x, i) })} title={t("swGoalDeleteN", { n: goalName(t, x, i) })}
              onClick={() => st.removeGoal(i)}>×</button>
          </span>
        ))}
        <button className="linklike" onClick={() => st.addGoal(true)} title={t("swGoalCopyHint")}>{t("swGoalCopy")}</button>
        <button className="linklike" onClick={() => st.addGoal(false)}>{t("swGoalNew")}</button>
      </div>
      {/* SX6: the answer in one live line; the best set itself is Results' */}
      <GoalLine study={study} />
      {mc && !own && <McStatSelect value={q.monteCarlo?.statistic ?? "mean"} onChange={(s) => st.setQuestion({ monteCarlo: { statistic: s } })} />}
      {!own && g.optimize.length > 0 && <JudgeSelect study={study} mc={mc} />}
    </section>
  );
}

/** The goal's rarer parts: its name, conditions of other forms, robustness. `own`: in a study's own editor - only what
 *  the study has no words for (a condition in some scenarios), so all of it is the results' alone. */
export function GoalMore({ study, own }: { study: Study; own?: boolean }) {
  const t = useT();
  const st = useSweeps.getState();
  const q = study.question;
  const g = q.goals[q.active];
  const removed = new Set(q.removed);
  const outputs = [...study.columns.filter((c) => c.role === "output" && !removed.has(c.name)).map((c) => c.name), ...q.derived.map((d) => d.name)];
  const a = study.answer;
  const inStudy = new Set(own ? goalToStudy(q).written : []);
  const more = useSweeps((x) => x.goalMore);
  const setMore = (v: boolean) => useSweeps.setState({ goalMore: v });
  return (
    <details className="sw-more" open={more} onToggle={(e) => setMore((e.target as HTMLDetailsElement).open)}>
    <summary>{t("swGoalMore")}{own && <> <ResultsOnly /></>}</summary>
    <label className="sw-field">{t("swGoalName")}
      <input value={g.name && Number.isNaN(Number(g.name)) ? g.name : ""} onChange={(e) => st.updateGoal({ name: e.target.value })} />
      <Example say="goalName" text={goalName(t, g, q.active)} />
    </label>
    <section className="sw-goal-part">
      <h3>{t("swGoalMust")}</h3>
      {g.conditions.map((c, i) => (inStudy.has(i) ? null :
        <div key={i}>
          {i > 0 && !own && (
            <div className="sw-seg sw-andor" role="radiogroup" aria-label={t("swCombine")}>
              <button className={g.combine === "and" ? "on" : ""} onClick={() => st.updateGoal({ combine: "and" })}>{t("swAnd")}</button>
              <button className={g.combine === "or" ? "on" : ""} onClick={() => st.updateGoal({ combine: "or" })}>{t("swOr")}</button>
            </div>
          )}
          <ConditionRow study={study} i={i} c={c} outputs={outputs} met={a?.conditions[i]?.met} />
        </div>
      ))}
      <button className="btn outline sw-add-btn" disabled={!outputs.length}
        onClick={() => st.addCondition({ column: outputs[0], op: "<=", value: 0, ...(own ? { mode: "share", pct: 90 } : { mode: "all" }) })}>{t("swAddCondition")}</button>
    </section>
    <RobustEditor study={study} />
    <button className="linklike sw-danger" onClick={() => st.removeGoal(q.active)}>{q.goals.length > 1 ? t("swGoalDelete") : t("swGoalClear")}</button>
    </details>
  );
}

/** The goal's column headers - the same in the definition before any run. help: the column the "?" speaks of. */
export function GoalHead({ weights, help }: { weights: boolean; help?: string }) {
  const t = useT();
  const study = useSweeps((s) => s.studies[s.active]);
  const ask = (field: string) => help !== undefined && <> <FieldHelp field={field} column={help || undefined} /></>;
  const hint = t(study && noScenario(study) ? "swGoalTableHintFlat" : "swGoalTableHint");
  return (
    <>
      <th className="sw-th-goal" title={hint}>{t("swLimitMin")}{ask("at_least")}<small className="ec-under">{t("ecUnderLimits")}</small></th>
      <th className="sw-th-goal" title={hint}>{t("swLimitMax")}{ask("at_most")}<small className="ec-under">{t("ecUnderLimits")}</small></th>
      <th className="sw-th-goal" title={t("swOptimizeMoreHint")}>{t("swGoalOptimize")}{ask("optimize")}</th>
      {weights && <th className="sw-th-goal" title={t("swWeightHint")}>{t("swWeight")}{ask("weight")}</th>}
    </>
  );
}

/** Under the table: what the goal does now - what blocks, what ranks the sets, the goals side by side. */
export function GoalUnder({ study }: { study: Study }) {
  const t = useT();
  const st = useSweeps.getState();
  const q = study.question, g = q.goals[q.active];
  const others = g.conditions.filter((c) => !simpleLimit(c)).length;
  const frozen = g.optimize.some((o) => o.lo !== undefined);
  return (
    <div className="sw-goals-center">
      {unusedInGoals(study).map((u) => (
        <p key={`${u.goal}:${u.column}`} className="sw-warn" role="status">{t("swGoalUnused", { g: goalName(t, q.goals[u.goal], u.goal), c: u.column })}</p>
      ))}
      {others > 0 && <p className="hint">{t("swGoalOthers", { n: others })}</p>}
      <Blockers study={study} />
      <p className="hint sw-optimize-now" aria-live="polite">{optimizeNow(t, g, study)}
        {/* what the next runs are proposed by: this goal, the score with these weights (svcore/objective.py) */}
        {study.studyTable && g.optimize.length > 0 && <> {t(g.optimize.length > 1 ? "swDrivesNextScore" : "swDrivesNext")}</>}
        {study.studyTable && frozen && <> <button className="linklike sw-rescale" title={t("swRescaleHint")}
          onClick={() => st.updateGoal({ optimize: g.optimize.map(({ lo: _l, hi: _h, ...o }) => o) })}>{t("swRescale")}</button></>}</p>
      {g.optimize.length >= 2 && (
        // several to optimize (owner, 2026-11-03): how they are ranked together, and their trade-off
        <div className="sw-row sw-rankby">
          <label>{t("swRankBy")}{" "}
            <select value={g.rankBy ?? "score"} aria-label={t("swRankBy")} onChange={(e) => st.updateGoal({ rankBy: e.target.value === "pareto" ? "pareto" : undefined })}>
              <option value="score">{t("swRankScore")}</option>
              <option value="pareto">{t("swRankPareto")}</option>
            </select></label>
          <button className="btn sm" onClick={() => showPareto(study)}>{t("swShowPareto")} →</button>
        </div>
      )}
      {q.goals.length > 1 && <p className="hint"><button className="linklike sw-to-compare" onClick={() => goFlow("results")}>{t("sfGoalsInResults")}</button></p>}
    </div>
  );
}

/** R48-A3: the limits that block, when no set holds them together (sweeps/limits.ts blockers) - the value at which
 *  the first set holds is a button that moves the limit there (one Undo step). */
const BLOCKERS_SHOWN = 3;

export function Blockers({ study }: { study: Study }) {
  const t = useT();
  const a = study.answer, g = study.question.goals[study.question.active];
  if (!a || !g.conditions.length || heldOf(study) > 0 || g.combine === "or") return null;
  const list = blockers(g, a);
  if (!list.length) return <p className="sw-blockers" role="status" data-testid="sw-blockers">{t("swBlockNone")}</p>;
  const shown = list.slice(0, BLOCKERS_SHOWN), more = list.slice(BLOCKERS_SHOWN);
  return (
    <p className="sw-blockers" role="status" data-testid="sw-blockers">
      <b>{t("swBlockLead")}</b>{" "}
      {shown.map((b, k) => {
        const v = b.at !== null && b.op ? roundOutward(b.at, b.op) : null;
        return (
          <span key={b.i} className="sw-blocker" data-cond={b.i}>{k > 0 && " · "}
            <bdi dir="ltr">{b.label}</bdi>: {t("swBlockItem", { n: b.drop.toLocaleString() })}
            {v !== null && <>{" "}<button className="linklike" title={t("swBlockMoveHint", { v: fmtValue(v) })}
              onClick={() => useSweeps.getState().updateCondition(b.i, { value: v })}>{t("swBlockMove", { v: fmtValue(v) })}</button></>}
          </span>
        );
      })}
      {more.length > 0 && <span className="hint" title={more.map((b) => `${b.label}: ${t("swBlockItem", { n: b.drop.toLocaleString() })}`).join("\n")}> · {t("swNMore", { n: more.length })}</span>}
    </p>
  );
}

/** Limits and objectives of the goals on columns no longer in use (deleted, or Not used): left out. */
function unusedInGoals(study: Study): { goal: number; column: string }[] {
  const removed = new Set(study.question.removed);
  const live = new Set([...study.columns.filter((c) => (c.role === "output" || c.role === "param") && !removed.has(c.name)).map((c) => c.name),
    ...study.question.derived.map((d) => d.name)]);
  const out: { goal: number; column: string }[] = [];
  study.question.goals.forEach((g, i) => {
    for (const col of new Set([...g.conditions.map((c) => c.column), ...g.optimize.map((o) => o.column)])) if (!live.has(col)) out.push({ goal: i, column: col });
  });
  return out;
}

/** The goals side by side. */
export function GoalsCompare({ study }: { study: Study }) {
  const t = useT();
  const st = useSweeps.getState();
  const q = study.question;
  const [res, setRes] = useState<VariantResult[] | null>(null);
  const [err, setErr] = useState("");
  const key = JSON.stringify([wireQuestion(study).roles, q.holdValues, q.derived, q.exclude, q.removed, q.goals]);
  useEffect(() => {
    let live = true;
    const t0 = window.setTimeout(() => {
      const vs = q.goals.map((g) => ({ goal: g.optimize[0] ? { column: g.optimize[0].column, direction: g.optimize[0].direction } : null,
        conditions: g.conditions, combine: g.combine, objectives: g.optimize.length >= 2 ? g.optimize : [] }));
      sweepApi.variants(study.tableId, wireQuestion(study), vs).then((r) => { if (live) { setRes(r.variants); setErr(""); } }).catch((e) => live && setErr((e as Error).message));
    }, 250);
    return () => { live = false; window.clearTimeout(t0); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [study.tableId, key]);
  return (
    <div className="sw-goals-center">
      <p className="hint">{t("swGoalsCompareHint")}</p>
      {err && <p className="sw-error">{err}</p>}
      <div className="sw-table-wrap">
        <table className="sw-table sw-variants">
          <thead><tr><th>{t("swGoal")}</th><th>{t("swGoalWhat")}</th><th className="num">{t("swRepHolding")}</th><th className="num">{t("swBestValue")}</th>
            <th>{t("swBestSet")}</th><th className="num" title={t("swNeighboursHint")}>{t("swRobust")}</th><th className="num" title={t("swToleranceHint")}>{t("swToleranceCol")}</th><th /></tr></thead>
          <tbody>{q.goals.map((g, i) => {
            const r = res?.[i];
            return (
              <tr key={i} className={i === q.active ? "pinned" : ""} onClick={() => st.setActiveGoal(i)}>
                <td><b>{goalName(t, g, i)}</b></td>
                <td className="sw-wrap">{goalSummary(t, g)}</td>
                <td className="num">{r?.error ? <span className="sw-error">{r.error}</span> : r ? `${r.holding} / ${r.sets}` : "…"}</td>
                <td className="num">{r?.best ? fmtValue(r.best.value) : "–"}{r?.best?.score != null && <span className="hint"> · {t("swScoreCol")} {fmtValue(r.best.score)}</span>}</td>
                <td className="hint">{r?.best ? Object.values(r.best.params).join(" · ") : ""}</td>
                <td className="num">{r?.robust != null ? `${Math.round(r.robust * 100)}%` : "–"}</td>
                <td className="num">{r?.tolerance != null ? r.tolerance : "–"}</td>
                <td onClick={(e) => e.stopPropagation()}><button className="iconbtn" aria-label={t("swGoalDeleteN", { n: goalName(t, g, i) })}
                  title={t("swGoalDeleteN", { n: goalName(t, g, i) })} onClick={() => st.removeGoal(i)}>×</button></td>
              </tr>
            );
          })}</tbody>
        </table>
      </div>
    </div>
  );
}
