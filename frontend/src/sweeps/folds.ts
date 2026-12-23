/* SM-E19: the folds of Next runs opened by the app - for a command or a link that brings the user to a control
   inside one (the folds themselves: components/sweeps/Fold.tsx). */

/** Every fold around an element opened (a command or a link that brings the user to a control inside one). */
export function openFolds(el: Element | null | undefined): void {
  for (let d = el?.closest("details") ?? null; d; d = d.parentElement?.closest("details") ?? null) d.open = true;
}

/** One of Next runs' fields brought into view and focused (*Missing: the command*). */
export function toRunField(field: string): void {
  const el = document.querySelector<HTMLElement>(`.sw-run ${field}`);
  openFolds(el);
  el?.scrollIntoView({ block: "center" });
  el?.focus();
}
