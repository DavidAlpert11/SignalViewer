/* SM-E17 (owner, 2026-12-22: "the goal should be in the same place as the columns - each column gets its requirements,
   its optimisation, its weight"): the cells of a column's row, the same in both screens of the Columns step - a table
   opened (RolesStep) and the definition before any run (PlanColumns). The role is one list, so there is room for what is
   asked of the column beside it. */
import { Fragment, useCallback, useEffect, useLayoutEffect, useRef } from "react";
import { useT } from "../../i18n";
import { useSweeps } from "../../sweeps/state";
import { afterPress } from "../../sweeps/afterPress";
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
        <option className="sw-role-say" value={`?${r}`} disabled>{`\u2003${t(where === "table" && r === "output" ? "ecSayTable_output" : `ecSay_${r}`)}`}</option></Fragment>)}
    </select>
  );
}

/** Marks what only the results on screen use: a study's next rounds cannot (G). */
export function ResultsOnly() {
  const t = useT();
  return <span className="pill ec-results-only" title={t("ecResultsOnlyTip")}>{t("ecResultsOnly")}</span>;
}

/** how many meet a limit; where: counted where each was measured, for none ran in every scenario */
export interface Met { n: number; where?: boolean }
const MetSay = ({ met }: { met: Met }) => { const t = useT(); return <span className="hint sw-limit-met" title={t("swLimitMetHint")}>{t(met.where ? "ecMetWhere" : "swLimitMet", { n: met.n })}</span>; };

/** At least / at most: a filter on the column. A component of its own, so an answer arriving while it is typed in does
 *  not make a new box and lose what was typed. */
export function LimitBox({ col, op, value, met, className, onSet }: { col: string; op: ">=" | "<="; value: number | null; met?: Met; className?: string; onSet: (text: string) => void }) {
  const t = useT();
  return (
    <span className="sw-limit">
      <input key={`${col}${op}${value ?? ""}`} className={`sw-limit-in mono${className ? " " + className : ""}`} inputMode="decimal" dir="ltr"
        data-op={op} aria-label={t(op === ">=" ? "swAtLeastOf" : "swAtMostOf", { c: col })} placeholder="–"
        defaultValue={value !== null ? String(value) : ""}
        onBlur={(e) => { const v = e.target.value.trim(); if (v !== (value !== null ? String(value) : "")) afterPress(() => onSet(v)); }}
        onKeyDown={(e) => { if (e.key === "Enter") (e.target as HTMLInputElement).blur(); if (e.key === "Escape") { (e.target as HTMLInputElement).value = value !== null ? String(value) : ""; (e.target as HTMLInputElement).blur(); } }} />
      {met && <MetSay met={met} />}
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
      onBlur={(e) => { const w = Math.max(0, Number(e.target.value) || 0); if (w !== weight) afterPress(() => onSet(w)); }}
      onKeyDown={(e) => { if (e.key === "Enter") (e.target as HTMLInputElement).blur(); }} />
      <span className="hint">{Math.round(share * 100)}%</span></span>
  );
}

/** *Good when*: what is asked of a column, in words; a press opens its fields over the cell (nothing on the page moves) -
 *  at least, at most, smallest or largest, the weight. An input has the limits only (from its row's menu): it judges, it
 *  does not change what runs. */
export function GoodCell({ col, ask, input, weights, met, onLimit, onDirection, onWeight, onDrop }: { col: string; ask: Asked; input?: boolean; weights?: number[]; met: (op: ">=" | "<=") => Met | undefined;
  onLimit: (op: ">=" | "<=", text: string) => void; onDirection: (d: "" | "min" | "max") => void; onWeight: (w: number) => void; onDrop: (i: number) => void }) {
  const t = useT();
  const open = useSweeps((x) => x.goodOpen === col), home = useRef<HTMLSpanElement>(null), box = useRef<HTMLDivElement>(null);
  const words = goodWords(t, ask), small = ask.direction === "min";
  const shut = useCallback((back = false) => {
    if (box.current?.contains(document.activeElement)) (document.activeElement as HTMLElement).blur();
    if (useSweeps.getState().goodOpen === col) useSweeps.setState({ goodOpen: null });
    if (back) home.current?.parentElement?.querySelector<HTMLElement>(".gw-open")?.focus();
  }, [col]);
  useEffect(() => {
    if (!open) return;
    // where a limit is most likely typed: at most, of what is better small; else nowhere - which of the two is not guessed
    const at = small ? box.current?.querySelector<HTMLElement>("input[data-op='<=']") : null;
    (at ?? box.current)?.focus({ preventScroll: true });
    const since = performance.now();                       // (the press that opened it is still on its way up to the window)
    const away = (e: Event) => { if (e.timeStamp > since && e.target instanceof Node && e.target.isConnected && !box.current?.contains(e.target)) shut(); };          // (what is typed is written first)
    window.addEventListener("click", away);
    return () => window.removeEventListener("click", away);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- where the cursor starts is asked once, on opening
  }, [open, shut]);
  // over its cell, wherever that is now
  useLayoutEffect(() => {
    if (!open) return;
    const put = () => {
      const cell = home.current?.closest("td")?.getBoundingClientRect(), b = box.current;
      if (!cell || !b) return;
      const rtl = document.documentElement.dir === "rtl", w = b.offsetWidth, x = rtl ? cell.right - w : cell.left;
      b.style.left = `${Math.max(8, Math.min(x, window.innerWidth - w - 8))}px`;
      b.style.top = `${Math.max(8, Math.min(cell.top, window.innerHeight - b.offsetHeight - 8))}px`;
    };
    put();
    const o = new ResizeObserver(put);
    if (box.current) o.observe(box.current);
    window.addEventListener("scroll", put, true); window.addEventListener("resize", put);
    return () => { o.disconnect(); window.removeEventListener("scroll", put, true); window.removeEventListener("resize", put); };
  });
  const n = (["<=", ">="] as const).map(met).find((x) => x !== undefined), many = !!weights && weights.length > 1 && ask.weight !== undefined;
  return (
    <>
      <span ref={home} hidden />
      {(words || !input) && <button type="button" className={`gw-open${words ? "" : " none"}`} aria-expanded={open} aria-label={`${t("ecGoodOf", { c: col })}: ${words || t("ecGoodAdd")}`} onClick={() => useSweeps.setState({ goodOpen: open ? null : col })}>{words || t("ecGoodAdd")}</button>}
      {n && !open && <MetSay met={n} />}
      {n && open && <span className="hint sw-limit-held" aria-hidden="true">{"\u00a0"}</span>}
      {/* (preventDefault: the same Enter would press the button the focus goes back to, and open it again) */}
      {open && <div className="gw-box" ref={box} tabIndex={-1} role="group" aria-label={t("ecGoodOf", { c: col })}
        onKeyDown={(e) => {
          // a number typed while no field has the cursor is not lost: the key goes on into At most (over what it held)
          if (e.target === box.current && /^[\d.-]$/.test(e.key) && !e.ctrlKey && !e.metaKey && !e.altKey) box.current.querySelector<HTMLInputElement>("input[data-op='<=']")?.select();
          if (e.key === "Escape" || (e.key === "Enter" && e.target instanceof HTMLInputElement)) { e.preventDefault(); e.stopPropagation(); shut(true); }
        }}>
        {([">=", "<="] as const).map((op) => <label key={op}>{t(op === ">=" ? "swLimitMin" : "swLimitMax")} <LimitBox col={col} op={op} value={ask.limits[op] ?? null} met={met(op)} className="pg-limit" onSet={(v) => onLimit(op, v)} /></label>)}
        {!input && <label>{t("ecGoodBetter")} <OptimizeSelect col={col} value={ask.direction ?? ""} onChange={onDirection} /></label>}
        {!input && many && <label>{t("swWeight")} <WeightBox col={col} weight={ask.weight!} share={ask.share ?? 0} onSet={onWeight} /></label>}
        {/* what these fields cannot hold ("below 4"): said here all the same; it is written under More on the goal */}
        {ask.also?.map((x) => <span key={x.i} className="gw-also">{x.words} <button type="button" className="iconbtn sm" aria-label={t("swRemove")} title={t("swRemove")} onClick={() => onDrop(x.i)}>×</button></span>)}
      </div>}
    </>
  );
}
