/* SM-E19: the folds of Next runs' side opened by the app - for a command or a link that brings the user to a control
   inside one (the folds themselves: components/sweeps/Fold.tsx). */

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
