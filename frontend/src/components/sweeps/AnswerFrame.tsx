/* The top of the four steps (rules T, T3): what was asked (`above`, one closed line), the answer - the largest text on the
   page - its reason, small notes, and at the end of the line the step's buttons: one black, the rest white, *More* last.
   Layout only: each step fills it. `children` are what lies under it (a grid of cards: .fr-card, .fr-side). */
import type { ReactNode } from "react";
import { useT } from "../../i18n";
import type { MenuItem } from "../../store";
import { allTools, moreItems, type MoreGroup } from "../../sweeps/more";
import { openUnder } from "./exportMenus";
import "./frame.css";

/** wait: its place is kept, so that nothing moves when it comes; ok: it holds, a green star; luck: may be chance, a grey one; open: nothing to star yet (none holds, runs missing); circle: the best so far, not proven */
export type Mark = "ok" | "luck" | "open" | "circle" | "wait" | /** the chosen one, when another is the best (W1) */ "check" | null;

export function MoreButton({ groups, tools, label, className = "" }: { groups: () => MoreGroup[]; tools?: () => MenuItem[]; label?: string; className?: string }) {
  const t = useT();
  return <button className={`btn outline fr-more ${className}`} data-act="more" aria-haspopup="menu" onClick={(e) => openUnder(e, [...moreItems(groups()), ...allTools(t, tools?.() ?? [])])}>{label ?? t("frMore")} ▾</button>;
}

export default function AnswerFrame({ step, testId, above, below, banner, mark = null, title, tone, lead, notes = [], acts, more, tools, children }: {
  /** the step's own class and test hook */
  step: string;
  testId?: string;
  /** row A: what was looked for, beside the buttons */
  above?: ReactNode;
  /** row B: what is computed on, when there is something to choose or to know */
  below?: ReactNode;
  /** over the headline: what has happened that a person should see first */
  banner?: ReactNode;
  mark?: Mark;
  title: ReactNode;
  /** warn: the answer itself is a warning (runs did not come back) */
  tone?: "warn";
  lead?: ReactNode;
  notes?: ReactNode[];
  acts?: ReactNode;
  more?: () => MoreGroup[];
  /** the last line of *More*: the rest of the tools */
  tools?: () => MenuItem[];
  children?: ReactNode;
}) {
  const said = notes.filter((x) => x !== null && x !== undefined && x !== false && x !== "");
  return (
    <div className={`fr fr-${step}`} data-frame={step}>
      <header className="fr-head">
        <div className="fr-top">
          <div className="fr-above">{above}</div>
          {(acts || more) && <div className="fr-acts">{acts}{more && <MoreButton groups={more} tools={tools} />}</div>}
        </div>
        {below}
        {banner}
        <div className="fr-say" data-testid={testId}>
          <h1 className={`fr-answer${tone ? ` ${tone}` : ""}`} data-mark={mark ?? undefined}>
            {mark === "circle" && <span className="fr-star open" aria-hidden="true">○</span>}
            {mark === "check" && <span className="fr-star check" aria-hidden="true">✓</span>}
            {(mark === "ok" || mark === "luck" || mark === "wait") && <span className={`fr-star ${mark}`} aria-hidden="true">★</span>}{title}</h1>
          {lead && <p className="fr-lead">{lead}</p>}
          {said.map((x, i) => <div key={i} className="fr-note">{x}</div>)}
        </div>
      </header>
      {children}
    </div>
  );
}
