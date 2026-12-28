/* SM-E17 (owner, 2026-12-22: "the goal should be in the same place as the columns - each column gets its requirements,
   its optimisation, its weight"): the cells of a column's row, the same in both screens of the Columns step - a table
   opened (RolesStep) and the definition before any run (PlanColumns). The role is one list, so there is room for what is
   asked of the column beside it. */
import { Fragment, useCallback, useEffect, useId, useLayoutEffect, useRef, type ReactNode } from "react";
import { useT, type TKey } from "../../i18n";
import { useSweeps } from "../../sweeps/state";
import { afterPress } from "../../sweeps/afterPress";
import { goodWords, type Asked } from "../../sweeps/goodWords";
import { baseOf, kindColumns, roleList, type RoleChoice } from "../../sweeps/columnRoles";
import { FieldHelp } from "./FieldHelp";
import "../../styles/sweeps_columns.css";

/** What the column is; under each kind, one line that says what it means (a line of the list that cannot be chosen).
 *  said: the chosen kind with its value ("assumed 100, may turn out otherwise"). asked (D5): nobody said it yet - the list shows a question, and any choice is an answer. */
export function RoleSelect<R extends RoleChoice>({ name, value, where, disabled, asked, said, onChange }: { name: string; value: R; where: "table" | "plan"; disabled?: boolean; asked?: boolean; said?: string; onChange: (r: R) => void }) {
  const t = useT();
  const list = roleList(where);
  return (
    <select className={`sw-role sw-role-${baseOf(value)}`} aria-label={t("swRoleOf", { c: name })} value={asked ? "?" : value} disabled={disabled} data-role={value} data-asked={asked ? "1" : undefined}
      title={t(list.find((x) => x.r === value)!.tip)} onChange={(e) => onChange(e.target.value as R)}>
      {asked && <option value="?" disabled>{t("ecKindWhich")}</option>}
      {/* the chosen one in short: the closed list is a narrow cell; in the open list the others are said in full */}
      {list.map(({ r, one, short, tip }) => <Fragment key={r}><option value={r} title={t(tip)}>{r !== value || asked ? t(one) : said ?? t(short)}</option>
        <option className="sw-role-say" value={`?${r}`} disabled>{`\u2003${t(where === "table" && r === "output" ? "ecSayTable_output" : `ecSay_${r}`)}`}</option></Fragment>)}
    </select>
  );
}

/** A kind said in full, with when to choose it (its column's tooltip and the "?"). */
function useMeaning(where: "table" | "plan") {
  const t = useT();
  return (r: RoleChoice) => { const x = roleList(where).find((k) => k.r === r)!; return `${t(x.one)}: ${t(where === "table" && r === "output" ? "ecSayTable_output" : `ecSay_${r}`)}. ${t(`ecWhen_${r}` as TKey)}`; };
}

/** The head of the kinds: the group's title with its "?", over one column per kind. `after`: the head's other cells. */
export function KindHead({ where, wide, column, before, after }: { where: "table" | "plan"; wide: boolean; column?: string; before: ReactNode; after: ReactNode }) {
  const t = useT();
  const kinds = kindColumns(where), meaning = useMeaning(where);
  const help = <FieldHelp field="role" column={column} more={<dl className="pl-kinds-help" aria-label={t("ecKindsHelp")}>{kinds.map((k) => <dd key={k.r}>{meaning(k.r)}</dd>)}</dl>} />;
  if (!wide) return <tr>{before}<th>{t("swRole")} {help}</th>{after}</tr>;
  return (
    <>
      <tr>{before}<th className="pl-kinds-title" colSpan={kinds.length}>{t("swRole")} {help}</th>{after}</tr>
      <tr className="pl-kinds-head">{kinds.map((k) => <th key={k.r} scope="col" className="pl-kind" data-kind={k.r} title={meaning(k.r)}>{t(k.short)}</th>)}</tr>
    </>
  );
}

/** The row's cells of *What it is*: a circle per kind (one radio group a row, the arrows move in it), or in a narrow table
 *  the list. asked: nobody confirmed the kind - no circle is on, the guess is drawn dashed, and pressing it answers. */
export function KindCells<R extends RoleChoice>({ name, value, where, wide, asked, said, why, onChange, children }:
  { name: string; value: R; where: "table" | "plan"; wide: boolean; asked?: boolean; said?: string; why?: string; onChange: (r: R) => void; children?: ReactNode }) {
  const t = useT();
  const group = useId(), meaning = useMeaning(where);
  if (!wide) return <td className="sw-role-cell" title={why}><RoleSelect name={name} value={value} where={where} asked={asked} said={said} onChange={onChange} />{children}</td>;
  return (
    <>
      {kindColumns(where).map((k) => {
        const on = k.r === value, title = [meaning(k.r), on && asked ? t("ecKindGuess") : "", on ? why : ""].filter(Boolean).join("\n");
        return (
          <td key={k.r} className="pl-kind" data-kind={k.r}><label title={title}>
            <input type="radio" name={group} data-kind={k.r} data-guess={on && asked ? "1" : undefined} className={`sw-role-${k.base}`}
              checked={on && !asked} onChange={() => onChange(k.r as R)} aria-label={`${t("swRoleOf", { c: name })}: ${t(k.one)}`} />
          </label></td>
        );
      })}
    </>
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
      <option value="">–</option><option value="min">{t("gwSmaller")}</option><option value="max">{t("gwLarger")}</option>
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

type GoodProps = { col: string; ask: Asked; input?: boolean; weights?: number[]; met: (op: ">=" | "<=") => Met | undefined;
  onLimit: (op: ">=" | "<=", text: string) => void; onDirection: (d: "" | "min" | "max") => void; onWeight: (w: number) => void; onDrop: (i: number) => void };

/** *Good when*: a result has its fields in the row, in sight - at least, at most, better smaller or larger, and the weight
 *  once two results or more have a better. An input has the limits only, rarely set (from its row's menu): in words. */
export function GoodCell(p: GoodProps) { return p.input ? <GoodWords {...p} /> : <GoodFields {...p} />; }

/** what the fields cannot hold ("below 4"): said here all the same; it is written under More on the goal */
function AlsoSaid({ ask, onDrop }: Pick<GoodProps, "ask" | "onDrop">) {
  const t = useT();
  return <>{ask.also?.map((x) => <span key={x.i} className="gw-also">{x.words} <button type="button" className="iconbtn sm" aria-label={t("swRemove")} title={t("swRemove")} onClick={() => onDrop(x.i)}>×</button></span>)}</>;
}

function Limits({ col, ask, met, onLimit }: Pick<GoodProps, "col" | "ask" | "met" | "onLimit">) {
  const t = useT();
  return <>{([">=", "<="] as const).map((op) => <label key={op}><span>{t(op === ">=" ? "gwLeast" : "gwMost")}</span> <LimitBox col={col} op={op} value={ask.limits[op] ?? null} met={met(op)} className="pg-limit" onSet={(v) => onLimit(op, v)} /></label>)}</>;
}

function GoodFields({ col, ask, weights, met, onLimit, onDirection, onWeight, onDrop }: GoodProps) {
  const t = useT();
  const open = useSweeps((x) => x.goodOpen === col), box = useRef<HTMLDivElement>(null);
  // *Limit or goal…* of a row's menu: the cursor goes to the row's own fields
  useEffect(() => {
    if (!open) return;
    box.current?.querySelector<HTMLElement>("input[data-op='<=']")?.focus();
    useSweeps.setState({ goodOpen: null });
  }, [open]);
  const many = !!weights && weights.length > 1 && ask.weight !== undefined;
  return (
    <div className="gw-inline" ref={box} role="group" aria-label={t("ecGoodOf", { c: col })}>
      <Limits col={col} ask={ask} met={met} onLimit={onLimit} />
      <label><span>{t("gwBetter")}</span> <OptimizeSelect col={col} value={ask.direction ?? ""} onChange={onDirection} /></label>
      {many && <label><span>{t("swWeight")}</span> <WeightBox col={col} weight={ask.weight!} share={ask.share ?? 0} onSet={onWeight} /></label>}
      <AlsoSaid ask={ask} onDrop={onDrop} />
    </div>
  );
}

/** An input's limit: a press on its words opens its two fields over the cell (nothing on the page moves). */
function GoodWords({ col, ask, met, onLimit, onDrop }: GoodProps) {
  const t = useT();
  const open = useSweeps((x) => x.goodOpen === col), home = useRef<HTMLSpanElement>(null), box = useRef<HTMLDivElement>(null);
  const words = goodWords(t, ask);
  const shut = useCallback((back = false) => {
    if (box.current?.contains(document.activeElement)) (document.activeElement as HTMLElement).blur();
    if (useSweeps.getState().goodOpen === col) useSweeps.setState({ goodOpen: null });
    // back to what opened it: the words, or - nothing to say yet - the row's menu
    if (back) (home.current?.parentElement?.querySelector<HTMLElement>(".gw-open") ?? home.current?.closest("tr")?.querySelector<HTMLElement>(".pl-row-menu"))?.focus();
  }, [col]);
  useEffect(() => {
    if (!open) return;
    box.current?.focus({ preventScroll: true });           // which of the two is not guessed
    const since = performance.now();                       // (the press that opened it is still on its way up to the window)
    const away = (e: Event) => { if (e.timeStamp > since && e.target instanceof Node && e.target.isConnected && !box.current?.contains(e.target)) shut(); };          // (what is typed is written first)
    window.addEventListener("click", away);
    return () => window.removeEventListener("click", away);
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
  const n = (["<=", ">="] as const).map(met).find((x) => x !== undefined);
  return (
    <>
      <span ref={home} hidden />
      {words && <button type="button" className="gw-open" aria-expanded={open} aria-label={`${t("ecGoodOf", { c: col })}: ${words}`} onClick={() => useSweeps.setState({ goodOpen: open ? null : col })}>{words}</button>}
      {n && !open && <MetSay met={n} />}
      {n && open && <span className="hint sw-limit-held" aria-hidden="true">{"\u00a0"}</span>}
      {/* (preventDefault: the same Enter would press the button the focus goes back to, and open it again) */}
      {open && <div className="gw-box" ref={box} tabIndex={-1} role="group" aria-label={t("ecGoodOf", { c: col })}
        onKeyDown={(e) => {
          // a number typed while no field has the cursor is not lost: the key goes on into At most (over what it held)
          if (e.target === box.current && /^[\d.-]$/.test(e.key) && !e.ctrlKey && !e.metaKey && !e.altKey) box.current.querySelector<HTMLInputElement>("input[data-op='<=']")?.select();
          if (e.key === "Escape" || (e.key === "Enter" && e.target instanceof HTMLInputElement)) { e.preventDefault(); e.stopPropagation(); shut(true); }
        }}>
        <Limits col={col} ask={ask} met={met} onLimit={onLimit} />
        <AlsoSaid ask={ask} onDrop={onDrop} />
      </div>}
    </>
  );
}
