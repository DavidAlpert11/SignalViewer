/* Columns, leaner (T2 10-11, T3 9 and 12; owner, 2026-12-23): the shape of the step, one for a study's own editor
   (PlanColumns) and a ready table (RolesStep). On top the answer in large - how many runs - with its reason and what is good,
   and one black button. SWP-1 (owner, 2026-12-28: "the screen is almost empty - why is everything behind *More*?"): the
   parts are a row of buttons under the table, each with its state; a press opens one right under the row, another closes it.
   Only what few need is behind *All tools…*, the row's last button. No side panel. */
import { useEffect, useRef, type ReactNode } from "react";
import { useT } from "../../i18n";
import type { MenuItem } from "../../store";
import { useSweeps } from "../../sweeps/state";
import { openPart, type PagePart } from "../../sweeps/columnsPage";
import { openUnder } from "./exportMenus";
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

/** The part closed by its ✕ or Esc: the keyboard is back on the button that opened it (a part few need has none once
 *  closed: on *All tools…*). */
function closePart() {
  const id = useSweeps.getState().columnsPart;
  (document.activeElement as HTMLElement | null)?.blur();              // what is being typed there is written first
  openPart(null);
  if (id) requestAnimationFrame(() => (document.querySelector<HTMLElement>(`.ec-part-btn[data-part="${id}"]`) ?? document.querySelector<HTMLElement>(".ec-tools"))?.focus());
}
const onEsc = (e: React.KeyboardEvent) => { if (e.key === "Escape" && !e.defaultPrevented && useSweeps.getState().columnsPart) { e.preventDefault(); e.stopPropagation(); closePart(); } };

/** The parts in sight. A part few need (`tool`) has a button only while it is in use or open; else it is a line of *All tools…*.
 *  more: lines of *All tools…* that are no part (the guessed roles back). */
export function PartsRow({ parts, more = [] }: { parts: PagePart[]; more?: MenuItem[] }) {
  const t = useT();
  const open = useSweeps((x) => x.columnsPart);
  const shown = (p: PagePart) => !p.tool || !!p.used || p.id === open;
  const rest: MenuItem[] = [...parts.filter((p) => !shown(p)).map((p) => ({ label: p.title, title: p.tip, run: () => openPart(p.id) })), ...more];
  return (
    <div className="ec-parts" role="group" aria-label={t("ecParts")} onKeyDown={onEsc}>
      {parts.filter(shown).map((p) => (
        <button key={p.id} className="btn outline sm ec-part-btn" data-part={p.id} data-used={p.used ? "1" : undefined} aria-expanded={p.id === open}
          title={p.used ? `${p.tip}\n${p.used}` : p.tip} onClick={() => openPart(p.id === open ? null : p.id)}>
          {p.used && p.state ? `${p.title}: ${p.state}` : p.title}</button>
      ))}
      {rest.length > 0 && <button className="btn ghost sm ec-tools" aria-haspopup="menu" onClick={(e) => openUnder(e, rest)}>{t("frAllTools")} ▾</button>}
    </div>
  );
}

/** The part open now, under the row of parts. The parts are folds of their own in other places: here open, with
 *  the card's title in place of theirs. */
export function PartCard({ parts }: { parts: PagePart[] }) {
  const t = useT();
  const id = useSweeps((x) => x.columnsPart);
  const part = parts.find((p) => p.id === id);
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const all = () => el.querySelectorAll<HTMLDetailsElement>(":scope > details:not([open])").forEach((d) => { d.open = true; });
    all();
    const o = new MutationObserver(all);
    o.observe(el, { attributes: true, subtree: true, childList: true, attributeFilter: ["open"] });
    el.closest(".ec-part")?.scrollIntoView({ block: "nearest" });
    return () => o.disconnect();
  }, [id]);
  useEffect(() => () => openPart(null), []);             // leaving the step closes it
  if (!part) return null;
  return (
    <section className="ec-part" data-part={part.id} aria-label={part.title} onKeyDown={onEsc}>
      <div className="ec-part-head"><h2>{part.title}</h2>{part.mark}
        <button className="iconbtn ec-part-close" aria-label={t("close")} title={t("close")} onClick={closePart}><Icon.X width={14} height={14} /></button></div>
      <div className="ec-part-body" ref={box}>{part.body()}</div>
    </section>
  );
}

/** The menu at the end of a row: what is set once for a column. */
export function RowMenu({ name, items }: { name: string; items: (MenuItem | false | null | undefined)[] }) {
  const t = useT();
  const all = items.filter((x): x is MenuItem => !!x);
  if (!all.length) return null;
  return <button className="iconbtn sm pl-row-menu" aria-haspopup="menu" aria-label={t("ecRowMenu", { c: name })} title={t("ecRowMenu", { c: name })}
    onClick={(e) => openUnder(e, all)}>⋯</button>;
}
