/* SM-E17 (owner, 2026-12-22: "the goal should be in the same place as the columns - each column gets its requirements,
   its optimisation, its weight"): the cells of a column's row, the same in both screens of the Columns step - a table
   opened (RolesStep) and the definition before any run (PlanColumns). The role is one list, so there is room for what is
   asked of the column beside it. */
import { Fragment, useEffect, useRef } from "react";
import { useT } from "../../i18n";
import { useSweeps } from "../../sweeps/state";
import { goodWords, type Asked } from "../../sweeps/goodWords";
import { baseOf, roleList, type RoleChoice } from "../../sweeps/columnRoles";

/** What the column is; under each kind, one line that says what it means (a line of the list that cannot be chosen).
 *  said: the chosen kind with its value ("assumed 100, may turn out otherwise"). asked (D5): nobody said it yet - the list shows a question, and any choice is an answer. */
export function RoleSelect<R extends RoleChoice>({ name, value, where, disabled, asked, said, onChange }: { name: string; value: R; where: "table" | "plan"; disabled?: boolean; asked?: boolean; said?: string; onChange: (r: R) => void }) {
  const t = useT();
  const list = roleList(where);
  return (
    <select className={`sw-role sw-role-${baseOf(value)}`} aria-label={t("swRoleOf", { c: name })} value={asked ? "?" : value} disabled={disabled} data-role={value} data-asked={asked ? "1" : undefined}
      title={t(list.find((x) => x.r === value)!.tip)} onChange={(e) => onChange(e.target.value as R)}>
      {asked && <option value="?" disabled>{t("ecKindWhich")}</option>}
      {list.map(({ r, one, tip }) => <Fragment key={r}><option value={r} title={t(tip)}>{said && r === value ? said : t(one)}</option>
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

/** *Good when*: what is asked of a column, in words; a press opens its fields in the row - at least, at most, smallest or
 *  largest, the weight. An input has the limits only (from its row's menu): it judges, it does not change what runs. */
export function GoodCell({ col, ask, input, weights, met, onLimit, onDirection, onWeight, onDrop }: { col: string; ask: Asked; input?: boolean; weights?: number[]; met: (op: ">=" | "<=") => number | undefined;
  onLimit: (op: ">=" | "<=", text: string) => void; onDirection: (d: "" | "min" | "max") => void; onWeight: (w: number) => void; onDrop: (i: number) => void }) {
  const t = useT();
  const open = useSweeps((x) => x.goodOpen === col), box = useRef<HTMLDivElement>(null);
  const words = goodWords(t, ask);
  useEffect(() => {
    if (!open) return;
    box.current?.querySelector<HTMLElement>("input")?.focus();
    const shut = () => { if (box.current?.contains(document.activeElement)) (document.activeElement as HTMLElement).blur(); if (useSweeps.getState().goodOpen === col) useSweeps.setState({ goodOpen: null }); };
    const away = (e: Event) => { if (e.target instanceof Node && e.target.isConnected && !box.current?.contains(e.target)) shut(); };          // (what is typed is written first)
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape" && box.current?.contains(e.target as Node)) { e.stopPropagation(); shut(); } };
    // (on the click, not the press: a row that shrinks under the pointer would take the target of the press away)
    window.addEventListener("click", away); window.addEventListener("keydown", esc);
    return () => { window.removeEventListener("click", away); window.removeEventListener("keydown", esc); };
  }, [open, col]);
  if (!open) {
    if (!words && input) return null;
    const n = (["<=", ">="] as const).map(met).find((x) => x !== undefined);
    return <>
      <button type="button" className={`gw-open${words ? "" : " none"}`} aria-label={`${t("ecGoodOf", { c: col })}: ${words || t("ecGoodAdd")}`} onClick={() => useSweeps.setState({ goodOpen: col })}>{words || t("ecGoodAdd")}</button>
      {n !== undefined && <span className="hint sw-limit-met" title={t("swLimitMetHint")}>{t("swLimitMet", { n })}</span>}
    </>;
  }
  const i = weights ? weights.length > 1 && ask.weight !== undefined : false;
  return (
    <div className="gw-box" ref={box}>
      {([">=", "<="] as const).map((op) => <label key={op}>{t(op === ">=" ? "swLimitMin" : "swLimitMax")} <LimitBox col={col} op={op} value={ask.limits[op] ?? null} met={met(op)} className="pg-limit" onSet={(v) => onLimit(op, v)} /></label>)}
      {!input && <OptimizeSelect col={col} value={ask.direction ?? ""} onChange={onDirection} />}
      {!input && i && <label>{t("swWeight")} <WeightBox col={col} weight={ask.weight!} share={ask.share ?? 0} onSet={onWeight} /></label>}
      {/* what these fields cannot hold ("below 4"): said here all the same; it is written under More on the goal */}
      {ask.also?.map((x) => <span key={x.i} className="gw-also">{x.words} <button type="button" className="iconbtn sm" aria-label={t("swRemove")} title={t("swRemove")} onClick={() => onDrop(x.i)}>×</button></span>)}
    </div>
  );
}
