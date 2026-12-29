/* Columns, leaner (T2 10-11, T3 9 and 12; owner, 2026-12-23): the shape of the step, one for a study's own editor
   (PlanColumns) and a ready table (RolesStep). On top the answer in large - how many runs - with its reason and what is good,
   and one black button. SWP-4 (owner, 2026-12-28: "would it not be better that they are already laid out, in order?"): the
   parts are cards in a grid under the table, all in sight - one in use shows its content, another its name, what it is for
   and the one button that opens it in its place. No row of buttons and no menu. No side panel. */
import { useEffect, useRef, useState, type ReactNode } from "react";
import { useT } from "../../i18n";
import type { MenuItem } from "../../store";
import { useSweeps, type ColumnsPart } from "../../sweeps/state";
import { openPart, type PagePart } from "../../sweeps/columnsPage";
import { openUnder } from "./exportMenus";
import { openSetup, saveTemplate } from "../../sweeps/setups";
import { onStudy } from "../../sweeps/keptStudies";
import { Icon } from "../../icons";

/** answer: the largest text; lead: its reason; good: the goal in words, or that there is none. */
export function PageHead({ answer, lead, good, primary }: { answer: ReactNode; lead?: ReactNode; good?: ReactNode; primary: ReactNode }) {
  return (
    <header className="ec-head">
      <div className="ec-say">
        <h1 className="ec-answer">{answer}</h1>
        {lead && <p className="ec-lead">{lead}</p>}
        {good}
      </div>
      <div className="ec-acts">{primary}</div>
    </header>
  );
}

/** The keyboard kept in a card whose button came or went, once it is drawn. */
const inCard = (id: ColumnsPart, ...what: string[]) => requestAnimationFrame(() => what.map((w) => document.querySelector<HTMLElement>(`.ec-part[data-part="${id}"] ${w}`)).find(Boolean)?.focus());

/** The cards of the step, in the order given. Open: the part is in use, or it was asked for (its button, a row's menu,
 *  a formula's way here) - and it stays open while the step is, until its ✕ or Esc (one not in use). */
export function PartCards({ parts }: { parts: PagePart[] }) {
  const t = useT();
  const asked = useSweeps((x) => x.columnsPart);
  const [open, setOpen] = useState<ReadonlySet<ColumnsPart>>(new Set());
  const more = parts.filter((p) => (p.used || p.id === asked) && !open.has(p.id));
  if (more.length) setOpen(new Set([...open, ...more.map((p) => p.id)]));
  useEffect(() => () => openPart(null), []);             // leaving the step closes what was asked for
  useEffect(() => { if (asked) document.querySelector(`.ec-part[data-part="${asked}"]`)?.scrollIntoView({ block: "nearest" }); }, [asked]);
  const close = (id: ColumnsPart) => {
    (document.activeElement as HTMLElement | null)?.blur();              // what is being typed there is written first
    setOpen((was) => new Set([...was].filter((x) => x !== id)));
    if (useSweeps.getState().columnsPart === id) openPart(null);
    // (what was typed may have put it in use: then it stays, and the keyboard is on its name)
    inCard(id, ".ec-part-btn", "h2");
  };
  return (
    <div className="ec-cards-room">
      <div className="ec-cards">
        {parts.map((p) => <PartCard key={p.id} part={p} open={open.has(p.id) || !!p.used || p.id === asked} close={p.used ? undefined : () => close(p.id)} closeLabel={t("close")} />)}
      </div>
    </div>
  );
}

/** One card. The parts are folds of their own in other places: here open, with the card's title in place of theirs. */
function PartCard({ part, open, close, closeLabel }: { part: PagePart; open: boolean; close?: () => void; closeLabel: string }) {
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const all = () => el.querySelectorAll<HTMLDetailsElement>(":scope > details:not([open])").forEach((d) => { d.open = true; });
    all();
    const o = new MutationObserver(all);
    o.observe(el, { attributes: true, subtree: true, childList: true, attributeFilter: ["open"] });
    return () => o.disconnect();
  }, [open]);
  const esc = (e: React.KeyboardEvent) => { if (e.key === "Escape" && !e.defaultPrevented && open && close) { e.preventDefault(); e.stopPropagation(); close(); } };
  return (
    <section className="ec-part" data-part={part.id} data-open={open ? "1" : "0"} data-used={part.used ? "1" : undefined} aria-label={part.title} onKeyDown={esc}>
      <div className="ec-part-head"><h2 tabIndex={-1} title={part.used || part.tip}>{part.title}</h2>{part.mark}
        {open && close && <button className="iconbtn ec-part-close" aria-label={closeLabel} title={closeLabel} onClick={close}><Icon.X width={14} height={14} /></button>}</div>
      {open ? <div className="ec-part-body" ref={box}>{part.body()}</div> : <>
        <p className="hint ec-part-for">{part.tip}</p>
        <button type="button" className="btn outline sm ec-part-btn" onClick={() => { openPart(part.id); inCard(part.id, "h2"); }}>{part.add}</button>
      </>}
    </section>
  );
}

/** A ready table's *Save / Load columns* (FIN-1 A4): the table's roles and goal kept by name, and put on another - the
 *  set-ups of a study run from the app where this table is that study's. */
export function KeepColumns() {
  const t = useT();
  const whole = useSweeps((s) => onStudy(s) && !!s.common.study && !s.common.demo);
  return <>
    <button type="button" className="btn outline sm pl-save-columns" onClick={() => { if (whole) openSetup("save"); else void saveTemplate(t); }}>{t("plSaveColumns")}</button>
    <button type="button" className="btn outline sm pl-load-columns" onClick={() => openSetup("load")}>{t("plLoadColumns")}</button>
  </>;
}

/** The menu at the end of a row: what is set once for a column. */
export function RowMenu({ name, items }: { name: string; items: (MenuItem | false | null | undefined)[] }) {
  const t = useT();
  const all = items.filter((x): x is MenuItem => !!x);
  if (!all.length) return null;
  return <button className="iconbtn sm pl-row-menu" aria-haspopup="menu" aria-label={t("ecRowMenu", { c: name })} title={t("ecRowMenu", { c: name })}
    onClick={(e) => openUnder(e, all)}>⋯</button>;
}
