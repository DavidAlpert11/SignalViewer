/* SM-E19: a fold of Next runs' side - closed until the user opens it; the app may open it (never closes it under the
   user). The open state is the component's own, kept in step with the element (a test or a link opens the element). */
import { useState } from "react";

export function Fold({ className, title, said, open: first = false, children }: { className: string; title: string; said?: React.ReactNode; open?: boolean; children: React.ReactNode }) {
  const [open, setOpen] = useState(first);
  return (
    <details className={`rc-fold ${className}`} open={open} onToggle={(e) => setOpen((e.currentTarget as HTMLDetailsElement).open)}>
      <summary><span className="rc-fold-title">{title}</span>{said ? <span className="card-meta rc-fold-said"> {said}</span> : null}</summary>
      <div className="rc-fold-body">{children}</div>
    </details>
  );
}

/** Every fold around an element opened (a command or a link that brings the user to a control inside one). */
export function openFolds(el: Element | null | undefined): void {
  for (let d = el?.closest("details") ?? null; d; d = d.parentElement?.closest("details") ?? null) d.open = true;
}

/** Run settings opened and one of its fields focused (Next runs' "Missing: the command"). */
export function toRunSettings(field: string): void {
  const card = document.querySelector<HTMLDetailsElement>(".sw-run .rc-how");
  if (!card) return;
  card.open = true;
  window.setTimeout(() => {
    const el = card.querySelector<HTMLElement>(field);
    openFolds(el);
    el?.scrollIntoView({ block: "center" });
    el?.focus();
  }, 50);
}
