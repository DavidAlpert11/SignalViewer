/* SM-E17 (owner, 2026-12-22: "the goal should be in the same place as the columns - each column gets its requirements,
   its optimisation, its weight"): the cells of a column's row, the same in both screens of the Columns step - a table
   opened (RolesStep) and the definition before any run (PlanColumns). The role is one list, so there is room for what is
   asked of the column beside it. */
import { Fragment } from "react";
import { useT } from "../../i18n";
import { baseOf, roleList, type RoleChoice } from "../../sweeps/columnRoles";

/** What the column is; under each kind, one line that says what it means (a line of the list that cannot be chosen).
 *  asked (D5): nobody said it yet - the list shows a question, and any choice is an answer. */
export function RoleSelect<R extends RoleChoice>({ name, value, where, disabled, asked, onChange }: { name: string; value: R; where: "table" | "plan"; disabled?: boolean; asked?: boolean; onChange: (r: R) => void }) {
  const t = useT();
  const list = roleList(where);
  return (
    <select className={`sw-role sw-role-${baseOf(value)}`} aria-label={t("swRoleOf", { c: name })} value={asked ? "?" : value} disabled={disabled} data-role={value} data-asked={asked ? "1" : undefined}
      title={t(list.find((x) => x.r === value)!.tip)} onChange={(e) => onChange(e.target.value as R)}>
      {asked && <option value="?" disabled>{t("ecKindWhich")}</option>}
      {list.map(({ r, one, tip }) => <Fragment key={r}><option value={r} title={t(tip)}>{t(one)}</option>
        <option className="sw-role-say" value={`?${r}`} disabled>{`\u2003${t(`ecSay_${r}`)}`}</option></Fragment>)}
    </select>
  );
}

/** Marks what only the results on screen use: a study's next rounds cannot (G). */
export function ResultsOnly() {
  const t = useT();
  return <span className="pill ec-results-only" title={t("ecResultsOnlyTip")}>{t("ecResultsOnly")}</span>;
}

/** At least / at most: a filter on the column. A component of its own, so an answer arriving while it is typed in does
 *  not make a new box and lose what was typed. */
export function LimitBox({ col, op, value, met, className, onSet }: { col: string; op: ">=" | "<="; value: number | null; met?: number; className?: string; onSet: (text: string) => void }) {
  const t = useT();
  return (
    <span className="sw-limit">
      <input key={`${col}${op}${value ?? ""}`} className={`sw-limit-in mono${className ? " " + className : ""}`} inputMode="decimal" dir="ltr"
        aria-label={t(op === ">=" ? "swAtLeastOf" : "swAtMostOf", { c: col })} placeholder="–"
        defaultValue={value !== null ? String(value) : ""}
        onBlur={(e) => { if (e.target.value.trim() !== (value !== null ? String(value) : "")) onSet(e.target.value.trim()); }}
        onKeyDown={(e) => { if (e.key === "Enter") (e.target as HTMLInputElement).blur(); if (e.key === "Escape") { (e.target as HTMLInputElement).value = value !== null ? String(value) : ""; (e.target as HTMLInputElement).blur(); } }} />
      {met !== undefined && <span className="hint sw-limit-met" title={t("swLimitMetHint")}>{t("swLimitMet", { n: met })}</span>}
    </span>
  );
}

/** Smaller or larger is better, or not optimised. */
export function OptimizeSelect({ col, value, onChange }: { col: string; value: "" | "min" | "max"; onChange: (d: "" | "min" | "max") => void }) {
  const t = useT();
  return (
    <select aria-label={t("swOptimizeOf", { c: col })} value={value} className="pg-opt" onChange={(e) => onChange(e.target.value as "" | "min" | "max")}>
      <option value="">–</option><option value="min">{t("swMinimize")}</option><option value="max">{t("swMaximize")}</option>
    </select>
  );
}

/** How much the output counts beside the others that are optimised; its share of the score beside it. */
export function WeightBox({ col, weight, share, onSet }: { col: string; weight: number; share: number; onSet: (w: number) => void }) {
  const t = useT();
  return (
    <span className="sw-weight"><input type="number" min={0} step={0.5} aria-label={t("swWeightOf", { c: col })} defaultValue={weight} key={weight}
      onBlur={(e) => { const w = Math.max(0, Number(e.target.value) || 0); if (w !== weight) onSet(w); }}
      onKeyDown={(e) => { if (e.key === "Enter") (e.target as HTMLInputElement).blur(); }} />
      <span className="hint">{Math.round(share * 100)}%</span></span>
  );
}
