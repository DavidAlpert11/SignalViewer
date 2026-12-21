/* Step 3 - the goal (2026-11-01, the owner's redesign): one table, a row per column - a limit on a
   column is a filter on it (at least / at most; an output in every scenario), and what to optimize.
   The rest (conditions in some scenarios, expressions, how an output shows per set, robustness,
   several goals) is under "More options".
   Before: conditions the outputs must meet in every scenario (all of them, or any one),
   and what to optimize. A study keeps several goals - Goal 1, Goal 2... - to try what happens when
   a limit moves: the table in the middle sets them side by side (how many sets hold, the best,
   how robust), and a click makes one the goal the results show. */
import { deskOf } from "./Desk";
import { Fragment, useEffect, useState, type ReactNode } from "react";
import type { Condition } from "../../sweeps/model";
import { useT, type TFn } from "../../i18n";
import { sweepApi, type VariantResult } from "../../sweeps/api";
import { JUDGES, MC_STATISTICS, condText, type GoalVariant, type Judge, type McStatistic } from "../../sweeps/model";
import { fmtValue, roundOutward } from "../../sweeps/scales";
import DistSpark from "./DistSpark";
import { blockers } from "../../sweeps/limits";
import { useSweeps, wireQuestion, type Study } from "../../sweeps/state";
import ConditionRow from "./ConditionRow";
import RobustEditor from "./RobustEditor";
import { GoalLine } from "./BestSet";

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
function optimizeNow(t: TFn, g: GoalVariant, a: Study["answer"]): string {
  const n = (a?.counts.holding ?? 0).toLocaleString();
  // robust to some parameters: only the sets that hold robustly are ranked
  const rh = a?.sets.find((c) => c.name === "#robustHolds")?.values;
  let r = 0;
  if (rh) for (let i = 0; i < rh.length; i++) r += rh[i] === 1 ? 1 : 0;
  const robust = rh ? ` ${t("swOptimizeRobust", { n: r.toLocaleString() })}` : "";
  return optimizeLine(t, g, a, n) + (g.optimize.length ? robust : "");
}

function optimizeLine(t: TFn, g: GoalVariant, a: Study["answer"], n: string): string {
  if (!g.optimize.length) return t("swOptimizeNone");
  if (g.optimize.length === 1) {
    const o = g.optimize[0];
    return t("swOptimizeNow1", { n, c: o.column, j: t(`swJudgeIn_${g.judge ?? "worst"}` as const), dir: t(o.direction === "max" ? "swLargest" : "swSmallest") });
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
  return (
    <label className="sw-field sw-judge" title={t("swJudgeHint")}>{t(mc ? "mcAcross" : "swJudgeBy")}
      <select value={cur} data-testid="sw-judge" onChange={(e) => {
        const j = e.target.value as Judge;
        useSweeps.getState().updateGoal(j === "worst" ? { judge: undefined } : { judge: j });
      }}>
        {JUDGES.map((j) => <option key={j} value={j}>{t(JUDGE_WORDS[j])}</option>)}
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

export function GoalsSide({ study }: { study: Study }) {
  const t = useT();
  const st = useSweeps.getState();
  const q = study.question;
  const g = q.goals[q.active];
  const removed = new Set(q.removed);
  const outputs = [...study.columns.filter((c) => c.role === "output" && !removed.has(c.name)).map((c) => c.name), ...q.derived.map((d) => d.name)];
  const a = study.answer;
  const more = useSweeps((x) => x.goalMore);
  const mc = study.columns.some((c) => c.role === "mc_seed" && !removed.has(c.name));
  const setMore = (v: boolean) => useSweeps.setState({ goalMore: v });
  return (
    <div className="sw-side-step">
      <p className="sw-step-intro" title={t("swGoalIntro2")}>{t("swGoalIntro2")}</p>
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
      {mc && <McStatSelect value={q.monteCarlo?.statistic ?? "mean"} onChange={(s) => st.setQuestion({ monteCarlo: { statistic: s } })} />}
      {g.optimize.length > 0 && <JudgeSelect study={study} mc={mc} />}
      <details className="sw-more" open={more} onToggle={(e) => setMore((e.target as HTMLDetailsElement).open)}>
      <summary>{t("swGoalMore")}</summary>
      <label className="sw-field">{t("swGoalName")}
        <input value={g.name && Number.isNaN(Number(g.name)) ? g.name : ""} placeholder={goalName(t, g, q.active)} onChange={(e) => st.updateGoal({ name: e.target.value })} />
      </label>
      <section className="sw-goal-part">
        <h3>{t("swGoalMust")}</h3>
        {g.conditions.map((c, i) => (
          <div key={i}>
            {i > 0 && (
              <div className="sw-seg sw-andor" role="radiogroup" aria-label={t("swCombine")}>
                <button className={g.combine === "and" ? "on" : ""} onClick={() => st.updateGoal({ combine: "and" })}>{t("swAnd")}</button>
                <button className={g.combine === "or" ? "on" : ""} onClick={() => st.updateGoal({ combine: "or" })}>{t("swOr")}</button>
              </div>
            )}
            <ConditionRow study={study} i={i} c={c} outputs={outputs} met={a?.conditions[i]?.met} />
          </div>
        ))}
        <button className="btn outline sw-add-btn" disabled={!outputs.length}
          onClick={() => st.addCondition({ column: outputs[0], op: "<=", value: 0, mode: "all" })}>{t("swAddCondition")}</button>
      </section>
      <RobustEditor study={study} />
      <button className="linklike sw-danger" onClick={() => st.removeGoal(q.active)}>{q.goals.length > 1 ? t("swGoalDelete") : t("swGoalClear")}</button>
      </details>
    </div>
  );
}

/** The goal as one table: a row per parameter and output - at least / at most (a filter on that
 *  column; an output in every scenario) and what to optimize. Conditions of other forms are kept
 *  and edited under "More options". With two goals or more, they are compared below. */
export function GoalsCenter({ study }: { study: Study }) {
  const t = useT();
  const q = study.question;
  return (
    <div className="sw-goals-center">
      {unusedInGoals(study).map((u) => (
        <p key={`${u.goal}:${u.column}`} className="sw-warn" role="status">{t("swGoalUnused", { g: goalName(t, q.goals[u.goal], u.goal), c: u.column })}</p>
      ))}
      <GoalTable study={study} />
      {q.goals.length > 1 && <><h3 className="sw-sub">{t("swGoalsCompare")}</h3><GoalsCompare study={study} /></>}
    </div>
  );
}

/** a condition the table shows: at least / at most, in every scenario, nothing else */
const simple = (c: Condition) => c.mode === "all" && !c.where && !c.in && (c.op === ">=" || c.op === "<=");

function GoalTable({ study }: { study: Study }) {
  const t = useT();
  const st = useSweeps.getState();
  const q = study.question;
  const g = q.goals[q.active];
  const a = study.answer;
  const removed = new Set(q.removed);
  const params = study.columns.filter((c) => c.role === "param" && c.kind === "number" && !removed.has(c.name));
  const outputs = [...study.columns.filter((c) => c.role === "output" && c.kind === "number" && !removed.has(c.name)),
    ...q.derived.map((d) => ({ name: d.name, min: undefined as number | undefined, max: undefined as number | undefined }))];
  const others = g.conditions.filter((c) => !simple(c)).length;
  const derivedNames = new Set(q.derived.map((d) => d.name));
  const seen = new Set(study.goalSeen ?? []);
  // several rows chosen (Ctrl adds one, Shift a range) - edited together in the bar above the table
  const order = [...outputs.map((c) => c.name), ...params.map((c) => c.name)];
  const [sel, setSel] = useState<string[]>([]);
  const [anchor, setAnchor] = useState<string | null>(null);
  const pick = (name: string, e: React.MouseEvent) => {
    if (e.shiftKey && anchor && order.includes(anchor)) {
      const [a, b] = [order.indexOf(anchor), order.indexOf(name)].sort((x, y) => x - y);
      setSel([...new Set([...sel, ...order.slice(a, b + 1)])]);
    } else if (e.ctrlKey || e.metaKey) {
      setSel(sel.includes(name) ? sel.filter((x) => x !== name) : [...sel, name]); setAnchor(name);
    } else { setSel(sel.length === 1 && sel[0] === name ? [] : [name]); setAnchor(name); }
  };
  const idx = (col: string, op: ">=" | "<=") => g.conditions.findIndex((c) => simple(c) && c.column === col && c.op === op);
  const setLimit = (col: string, op: ">=" | "<=", text: string) => {
    const i = idx(col, op);
    const v = Number(text.trim().replace(/,/g, ""));
    if (!text.trim()) { if (i >= 0) st.removeCondition(i); return; }
    if (!Number.isFinite(v)) return;
    if (i >= 0) st.updateCondition(i, { value: v }); else st.addCondition({ column: col, op, value: v, mode: "all" });
    st.seeInGoal([col]);
  };
  const opt = (col: string) => g.optimize.find((o) => o.column === col);
  const setOpt = (col: string, dir: "" | "min" | "max") => {
    const rest = g.optimize.filter((o) => o.column !== col);
    st.updateGoal({ optimize: dir ? [...g.optimize.map((o) => (o.column === col ? { ...o, direction: dir } : o)), ...(opt(col) ? [] : [{ column: col, direction: dir, weight: 1 }])] : rest });
    st.seeInGoal([col]);
  };
  const met = (col: string, op: ">=" | "<=") => { const i = idx(col, op); return i >= 0 ? a?.conditions[i]?.met : undefined; };
  // a limit's box (LimitBox, below: a component of its own, so a new answer arriving while it is
  // typed in does not make a new box and lose what was typed)
  const Limit = ({ col, op }: { col: string; op: ">=" | "<=" }) => {
    const i = idx(col, op);
    return <LimitBox col={col} op={op} value={i >= 0 ? g.conditions[i].value : null} met={met(col, op)} onSet={(text) => setLimit(col, op, text)} />;
  };
  const row = (c: { name: string; min?: number; max?: number }, out: boolean) => {
    const o = opt(c.name);
    return (
      <tr key={c.name} data-col={c.name} aria-selected={sel.includes(c.name)}
        className={`${(idx(c.name, ">=") >= 0 || idx(c.name, "<=") >= 0 || o) ? "sw-goal-on" : ""}${sel.includes(c.name) ? " sw-sel" : ""}`}>
        <td className="sw-col-name sw-pickable" title={`${c.name} - ${t("swGoalPickHint")}`} onClick={(e) => pick(c.name, e)}>
          <span className="sw-ellipsis">{c.name}</span>
          {derivedNames.has(c.name) && !seen.has(c.name) && <span className="sw-new" onClick={() => st.seeInGoal([c.name])}>{t("swNewBadge")}</span>}</td>
        <td className="hint sw-range-cell">{a?.dist?.[c.name] && <DistSpark dist={a.dist[c.name]} col={c.name}
          atLeast={idx(c.name, ">=") >= 0 ? g.conditions[idx(c.name, ">=")].value : null} atMost={idx(c.name, "<=") >= 0 ? g.conditions[idx(c.name, "<=")].value : null} />}
          <span>{c.min !== undefined && c.max !== undefined ? `${fmtValue(c.min)} – ${fmtValue(c.max)}` : ""}</span></td>
        <td>{Limit({ col: c.name, op: ">=" })}</td>
        <td>{Limit({ col: c.name, op: "<=" })}</td>
        <td>{out && (
          <select aria-label={t("swOptimizeOf", { c: c.name })} value={o?.direction ?? ""} onChange={(e) => setOpt(c.name, e.target.value as "" | "min" | "max")}>
            <option value="">–</option><option value="min">{t("swMinimize")}</option><option value="max">{t("swMaximize")}</option>
          </select>)}</td>
        <td>{out && o && g.optimize.length > 1 && (
          <input type="number" min={0} step={0.5} aria-label={t("swWeightOf", { c: c.name })} defaultValue={o.weight} key={`w${q.active}:${c.name}:${o.weight}`} style={{ width: 56 }}
            onBlur={(e) => st.updateGoal({ optimize: g.optimize.map((x) => (x.column === c.name ? { ...x, weight: Math.max(0, Number(e.target.value) || 0) } : x)) })} />)}</td>
      </tr>
    );
  };
  return (
    <>
      {/* CC3: the step's intro already says it - the table's explanation is the limit columns' tooltip */}
      {sel.length > 1 && <BulkBar study={study} cols={sel} outputs={outputs.map((c) => c.name)} onClear={() => setSel([])} />}
      <div className="sw-table-wrap">
        <table className="sw-table sw-goal-table sw-sticky-first">
          <thead><tr><th>{t("swColumn")}</th><th>{t("swRange")}</th><th title={t("swGoalTableHint")}>{t("swLimitMin")}</th><th title={t("swGoalTableHint")}>{t("swLimitMax")}</th><th title={t("swOptimizeMoreHint")}>{t("swGoalOptimize")}</th><th>{g.optimize.length > 1 ? t("swWeight") : ""}</th></tr></thead>
          <tbody>
            {outputs.length > 0 && <tr className="sw-goal-group"><td colSpan={6}>{t("swGoalOutputs")}</td></tr>}
            {outputs.map((c) => row(c, true))}
            {params.length > 0 && <tr className="sw-goal-group"><td colSpan={6}>{t("swGoalParams")}</td></tr>}
            {params.map((c) => row(c, false))}
          </tbody>
        </table>
      </div>
      {others > 0 && <p className="hint">{t("swGoalOthers", { n: others })}</p>}
      <Blockers study={study} />
      <p className="hint sw-optimize-now" aria-live="polite">{optimizeNow(t, g, a)}</p>
      {/* CC3: "More than one to optimize?" - the Optimize column's tooltip (its header), not a paragraph */}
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
      {/* CC2: one way on - the side panel's "See the results →" (StepFoot) and the step cards */}
    </>
  );
}

/** R48-A3: the limits that block, when no set holds them together (sweeps/limits.ts blockers) - the value at which
 *  the first set holds is a button that moves the limit there (one Undo step). */
const BLOCKERS_SHOWN = 3;

function Blockers({ study }: { study: Study }) {
  const t = useT();
  const a = study.answer, g = study.question.goals[study.question.active];
  if (!a || !g.conditions.length || a.counts.holding > 0 || g.combine === "or") return null;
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

function LimitBox({ col, op, value, met, onSet }: { col: string; op: ">=" | "<="; value: number | null; met?: number; onSet: (text: string) => void }) {
  const t = useT();
  return (
    <span className="sw-limit">
      <input key={`${col}${op}${value ?? ""}`} className="sw-limit-in mono" inputMode="decimal"
        aria-label={t(op === ">=" ? "swAtLeastOf" : "swAtMostOf", { c: col })} placeholder="–"
        defaultValue={value !== null ? String(value) : ""}
        onBlur={(e) => onSet(e.target.value)}
        onKeyDown={(e) => { if (e.key === "Enter") (e.target as HTMLInputElement).blur(); if (e.key === "Escape") { (e.target as HTMLInputElement).value = value !== null ? String(value) : ""; (e.target as HTMLInputElement).blur(); } }} />
      {met !== undefined && <span className="hint sw-limit-met" title={t("swLimitMetHint")}>{t("swLimitMet", { n: met })}</span>}
    </span>
  );
}

/** Several rows at once: at least / at most - a value, or a percentage of each column's own range
 *  (the columns differ) - and what to optimize. */
function BulkBar({ study, cols, outputs, onClear }: { study: Study; cols: string[]; outputs: string[]; onClear: () => void }) {
  const t = useT();
  const [lo, setLo] = useState("");
  const [hi, setHi] = useState("");
  const [pct, setPct] = useState(false);
  const [optimize, setOptimize] = useState<"" | "min" | "max" | "keep">("keep");
  const range = new Map(study.columns.map((c) => [c.name, [c.min, c.max] as const]));
  const apply = () => {
    const num = (x: string) => (x.trim() === "" ? undefined : Number(x.replace(/,/g, "")));
    const a = num(lo), b = num(hi);
    if ((a !== undefined && !Number.isFinite(a)) || (b !== undefined && !Number.isFinite(b))) return;
    const st = useSweeps.getState();
    // a percentage is of each column's range: one call per column
    const groups: [string[], number | undefined, number | undefined][] = pct
      ? cols.map((c) => {
        const [mn, mx] = range.get(c) ?? [undefined, undefined];
        const at = (p?: number) => (p === undefined || mn === undefined || mx === undefined ? undefined : mn + ((mx - mn) * p) / 100);
        return [[c], at(a), at(b)];
      })
      : [[cols, a, b]];
    for (const [cs, x, y] of groups) st.setLimits(cs, { atLeast: x, atMost: y, ...(optimize === "keep" ? {} : { optimize }) }, outputs);
  };
  return (
    <div className="sw-bulk" role="toolbar" aria-label={t("swNSelected", { n: cols.length })}>
      <b>{t("swNSelected", { n: cols.length })}</b>
      <label>{t("swLimitMin")}<input className="sw-limit-in mono" inputMode="decimal" value={lo} onChange={(e) => setLo(e.target.value)} aria-label={t("swBulkAtLeast")} /></label>
      <label>{t("swLimitMax")}<input className="sw-limit-in mono" inputMode="decimal" value={hi} onChange={(e) => setHi(e.target.value)} aria-label={t("swBulkAtMost")} /></label>
      <select value={pct ? "pct" : "abs"} onChange={(e) => setPct(e.target.value === "pct")} aria-label={t("swBulkMode")} title={t("swBulkModeHint")}>
        <option value="abs">{t("swBulkAbs")}</option><option value="pct">{t("swBulkPct")}</option>
      </select>
      <label>{t("swGoalOptimize")}<select value={optimize} onChange={(e) => setOptimize(e.target.value as typeof optimize)} aria-label={t("swBulkOptimize")}>
        <option value="keep">{t("swBulkKeep")}</option><option value="">–</option><option value="min">{t("swMinimize")}</option><option value="max">{t("swMaximize")}</option>
      </select></label>
      <button className="btn primary" onClick={apply}>{t("swApply")}</button>
      <button className="btn" onClick={onClear}>{t("swBulkClear")}</button>
    </div>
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
function GoalsCompare({ study }: { study: Study }) {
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

/** The Results' charts with a Pareto chart (added when there is none): the objectives' trade-off. */
function showPareto(study: Study) {
  const st = useSweeps.getState();
  const desk = deskOf(study);
  const has = desk.panes.findIndex((p) => p.kind === "pareto");
  const panes = has >= 0 ? desk.panes : [{ kind: "pareto" as const }, ...desk.panes];
  st.setView({ step: "results", center: "charts", desk: { ...desk, panes } });
}
