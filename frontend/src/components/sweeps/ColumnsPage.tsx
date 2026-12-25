/* Columns, leaner (T2 10-11, T3 9 and 12; owner, 2026-12-23): the shape of the step, one for a study's own editor
   (PlanColumns) and a ready table (RolesStep). On top the answer in large - how many runs - with its reason and what is good;
   one black button; everything rarer under *More*, each part on the page only while it is open. A part that is in use says
   so in one line, so nothing that changes the runs or the answer is out of sight. No side panel. */
import { useEffect, useRef, type ReactNode } from "react";
import { useT } from "../../i18n";
import type { MenuItem } from "../../store";
import { useSweeps } from "../../sweeps/state";
import { openPart, type PagePart } from "../../sweeps/columnsPage";
import { allTools } from "../../sweeps/more";
import { openUnder } from "./exportMenus";
import { Icon } from "../../icons";

/** answer: the largest text; lead: its reason; good: the goal in words, or that there is none; more: *More*'s own lines that
 *  are no part (a header pasted, a template). */
export function PageHead({ answer, lead, good, primary, parts, more = [] }: { answer: ReactNode; lead?: ReactNode; good: ReactNode; primary: ReactNode; parts: PagePart[]; more?: { group: PagePart["group"]; item: MenuItem; /** rarely needed: under *All tools…* */ tool?: boolean }[] }) {
  const t = useT();
  const line = (p: PagePart): MenuItem => ({ label: p.title, run: () => openPart(p.id) });
  const items = (): MenuItem[] => [...(["goal", "inputs", "table"] as const).flatMap((g) => {
    const mine = [...more.filter((x) => x.group === g && !x.tool).map((x) => x.item), ...parts.filter((p) => p.group === g && !p.tool).map(line)];
    return mine.length ? [{ label: t(g === "goal" ? "ecMoreGoal" : g === "inputs" ? "ecMoreInputs" : "ecMoreTable"), heading: true, run: () => {} }, ...mine] : [];
  }), ...allTools(t, [...parts.filter((p) => p.tool).map(line), ...more.filter((x) => x.tool).map((x) => x.item)])];
  const used = parts.filter((p) => p.used);
  return (
    <header className="ec-head">
      <div className="ec-say">
        <h1 className="ec-answer">{answer}</h1>
        {lead && <p className="ec-lead">{lead}</p>}
        {good}
        {used.map((p) => <p key={p.id} className="ec-used" data-part={p.id}><button className="linklike" onClick={() => openPart(p.id)}>{p.used}</button></p>)}
      </div>
      <div className="ec-acts">{primary}
        <button className="btn outline ec-more" aria-haspopup="menu" onClick={(e) => openUnder(e, items())}>{t("ecMore")} ▾</button></div>
    </header>
  );
}

/** The part open now, between the answer and the table. The parts are folds of their own in other places: here open, with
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
    <section className="ec-part" data-part={part.id} aria-label={part.title} onKeyDown={(e) => { if (e.key === "Escape" && !e.defaultPrevented) openPart(null); }}>
      <div className="ec-part-head"><h2>{part.title}</h2>{part.mark}
        <button className="iconbtn ec-part-close" aria-label={t("close")} title={t("close")} onClick={() => openPart(null)}><Icon.X width={14} height={14} /></button></div>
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
