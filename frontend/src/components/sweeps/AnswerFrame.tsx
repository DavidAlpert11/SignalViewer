/* The top of the four steps (rules T, T3): what was asked (`above`, one closed line), the answer - the largest text on the
   page - its reason, small notes, and at the end of the line the step's buttons: one black, the rest white, *More* last.
   Layout only: each step fills it. `children` are what lies under it (a grid of cards: .fr-card, .fr-side). */
import type { ReactNode } from "react";
import { useT } from "../../i18n";
import type { MenuItem } from "../../store";
import { openUnder } from "./exportMenus";
import "./frame.css";

/** wait: its place is kept, so that nothing moves when it comes; ok: it holds, a green star; luck: may be chance, a grey one; open: nothing to star yet (none holds, runs missing); circle: the best so far, not proven */
export type Mark = "ok" | "luck" | "open" | "circle" | "wait" | null;

export interface MoreGroup { title?: string; items: (MenuItem | false | null | undefined)[] }
/** The most lines *More* may have: what does not fit has no place here (T2.11). */
export const MORE_LINES = 12;
/** The groups as one menu; an empty group has no title. */
export function moreItems(groups: MoreGroup[]): MenuItem[] {
  return groups.flatMap((g) => {
    const items = g.items.filter((x): x is MenuItem => !!x);
    return items.length ? [...(g.title ? [{ label: g.title, heading: true, run: () => {} }] : []), ...items] : [];
  });
}

export function MoreButton({ groups, label, className = "" }: { groups: () => MoreGroup[]; label?: string; className?: string }) {
  const t = useT();
  return <button className={`btn outline fr-more ${className}`} data-act="more" aria-haspopup="menu" onClick={(e) => openUnder(e, moreItems(groups()))}>{label ?? t("frMore")} ▾</button>;
}

export default function AnswerFrame({ step, testId, above, mark = null, title, tone, lead, notes = [], acts, more, children }: {
  /** the step's own class and test hook */
  step: string;
  testId?: string;
  above?: ReactNode;
  mark?: Mark;
  title: ReactNode;
  /** warn: the answer itself is a warning (runs did not come back) */
  tone?: "warn";
  lead?: ReactNode;
  notes?: ReactNode[];
  acts?: ReactNode;
  more?: () => MoreGroup[];
  children?: ReactNode;
}) {
  const said = notes.filter((x) => x !== null && x !== undefined && x !== false && x !== "");
  return (
    <div className={`fr fr-${step}`} data-frame={step}>
      <header className="fr-head">
        <div className="fr-say" data-testid={testId}>
          {above}
          <h1 className={`fr-answer${tone ? ` ${tone}` : ""}`} data-mark={mark ?? undefined}>
            {mark === "circle" && <span className="fr-star open" aria-hidden="true">○</span>}
            {(mark === "ok" || mark === "luck" || mark === "wait") && <span className={`fr-star ${mark}`} aria-hidden="true">★</span>}{title}</h1>
          {lead && <p className="fr-lead">{lead}</p>}
          {said.map((x, i) => <div key={i} className="fr-note">{x}</div>)}
        </div>
        {(acts || more) && <div className="fr-acts">{acts}{more && <MoreButton groups={more} />}</div>}
      </header>
      {children}
    </div>
  );
}
