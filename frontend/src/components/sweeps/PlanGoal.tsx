/* EV0d (owner, 2026-12-12: "constraints and goal can be given before round 1"): the Goal step of a study with no table
   open - the same table as the Goal of a table (a row per output and input: at least / at most, what to optimise), on
   the study file's own fields: the first table's `constraints` and `objective`. With a table of the study open, its
   Goal step edits these same fields (C11), so the goal is said in one place. Ranges: the inputs' envelope as typed,
   the outputs "no runs yet". Every edit is editStudy - one Undo with the tables. */
import { useT } from "../../i18n";
import { editStudy, useStudyPanel } from "../../sweeps/studyStore";
import { goFlow } from "../../sweeps/goFlow";
import { mcOf, planColumns, planGoal, setMonteCarlo, setPlanLimit, setPlanObjective, setPlanOther } from "../../sweeps/setup";
import { McStatSelect } from "./GoalsStep";

/** A text field written when it is left; the stored value shown again after an undo (key = the value). */
function Box({ value, onDone, label, className, ph }: { value: string; onDone: (v: string) => void; label: string; className: string; ph?: string }) {
  return <input key={value} className={className} defaultValue={value} aria-label={label} placeholder={ph ?? "–"} dir="ltr" inputMode="decimal"
    onBlur={(e) => { if (e.target.value.trim() !== value) onDone(e.target.value.trim()); }}
    onKeyDown={(e) => { if (e.key === "Enter") (e.target as HTMLInputElement).blur(); }} />;
}

export default function PlanGoal() {
  const t = useT();
  const study = useStudyPanel((x) => x.study);
  if (!study) return null;
  const g = planGoal(study);
  const mc = mcOf(study);
  const cols = planColumns(study);
  const outs = cols.filter((c) => c.role === "output"), ins = cols.filter((c) => c.role === "param");
  const names = new Set(cols.map((c) => c.name));
  const exprOwn = g.expr && !names.has(g.expr) ? g.expr : "";       // an expression, not one column
  const limit = (col: string, op: ">=" | "<=", text: string) => {
    const v = Number(text.replace(/,/g, ""));
    if (text && !Number.isFinite(v)) return;
    editStudy((x) => setPlanLimit(x, col, op, text ? v : null));
  };
  const row = (c: { name: string; text: string }, out: boolean) => {
    const lim = g.limits[c.name] ?? {};
    const opt = g.expr === c.name ? g.sense : "";
    return (
      <tr key={c.name} data-col={c.name} className={lim[">="] !== undefined || lim["<="] !== undefined || opt ? "sw-goal-on" : ""}>
        <td className="sw-col-name"><span className="sw-ellipsis">{c.name}</span></td>
        <td className="hint sw-range-cell"><bdi dir={out ? undefined : "ltr"}>{out ? t("pgNoRuns") : c.text}</bdi></td>
        {([">=", "<="] as const).map((op) => (
          <td key={op}><Box value={lim[op] !== undefined ? String(lim[op]) : ""} className="sw-limit-in mono pg-limit" label={t(op === ">=" ? "swAtLeastOf" : "swAtMostOf", { c: c.name })}
            onDone={(v) => limit(c.name, op, v)} /></td>
        ))}
        <td>{out && (
          <select aria-label={t("swOptimizeOf", { c: c.name })} value={opt} className="pg-opt"
            onChange={(e) => editStudy((x) => setPlanObjective(x, e.target.value ? c.name : "", (e.target.value || g.sense) as "min" | "max"))}>
            <option value="">–</option><option value="min">{t("swMinimize")}</option><option value="max">{t("swMaximize")}</option>
          </select>)}</td>
      </tr>
    );
  };
  return (
    <div className="sw-study sw-plan sw-plan-goal" data-part="goal" data-goal={g.expr ? "1" : "0"} style={{ gridTemplateColumns: "280px minmax(0, 1fr)" }}>
      <aside className="side sw-left" aria-label={t("swStepGoal")}><div className="sw-left-body"><div className="sw-side-step">
        <p className="sw-step-intro">{t("pgLead")}</p>
        {/* MC: the two levels - over a set's samples (chosen here), then across the scenarios (the table's judge) */}
        {mc && <>
          <McStatSelect value={mc.statistic} onChange={(s) => editStudy((x) => setMonteCarlo(x, { statistic: s }))} />
          <p className="hint pg-mc-across">{t("mcAcross")}: {t(`swJudge_${study.tables[0]?.aggregate ?? "worst"}` as never)}</p>
        </>}
        <details className="sw-fold pg-more" open={g.other.length > 0 || !!exprOwn}>
          <summary><b>{t("swGoalMore")}</b></summary>
          <label className="sw-field">{t("pgOther")}
            <textarea key={g.other.join("\n")} className="su-in pg-other" dir="ltr" rows={3} spellCheck={false} defaultValue={g.other.join("\n")}
              aria-label={t("pgOther")} placeholder="overshoot < 5"
              onBlur={(e) => { const v = e.target.value.split("\n").map((x) => x.trim()).filter(Boolean); if (v.join("\n") !== g.other.join("\n")) editStudy((x) => setPlanOther(x, v)); }} />
          </label>
          <p className="hint">{t("pgOtherHint")}</p>
          <label className="sw-field">{t("pgExpr")}
            <Box value={exprOwn} className="su-in pg-expr" label={t("pgExpr")} ph="energy + 10 * overshoot"
              onDone={(v) => editStudy((x) => setPlanObjective(x, v, g.sense))} />
          </label>
          {exprOwn && <div className="seg">{(["min", "max"] as const).map((d) => <button key={d} className={g.sense === d ? "on" : ""} aria-pressed={g.sense === d}
            onClick={() => editStudy((x) => setPlanObjective(x, exprOwn, d))}>{t(d === "min" ? "swMinimize" : "swMaximize")}</button>)}</div>}
          <p className="hint">{t("pgExprHint")}</p>
        </details>
      </div></div></aside>
      <main className="sw-center sw-plan-center">
        {!outs.length && <p className="sw-warn pg-no-outputs" role="status">{t("pgNoColumns")}</p>}
        <div className="sw-table-wrap">
          <table className="sw-table sw-goal-table sw-sticky-first pg-table">
            <thead><tr><th>{t("swColumn")}</th><th>{t("swRange")}</th><th title={t("swGoalTableHint")}>{t("swLimitMin")}</th>
              <th title={t("swGoalTableHint")}>{t("swLimitMax")}</th><th>{t("swGoalOptimize")}</th></tr></thead>
            <tbody>
              {outs.length > 0 && <tr className="sw-goal-group"><td colSpan={5}>{t("swGoalOutputs")}</td></tr>}
              {outs.map((c) => row(c, true))}
              {ins.length > 0 && <tr className="sw-goal-group"><td colSpan={5}>{t("swGoalParams")}</td></tr>}
              {ins.map((c) => row(c, false))}
            </tbody>
          </table>
        </div>
        <p className="hint">{t("flGoalBefore")}</p>
        <div className="card-next pl-next"><button className="btn outline pg-to-next" onClick={() => goFlow("next")}>{t("pgToNext")} →</button></div>
      </main>
    </div>
  );
}
