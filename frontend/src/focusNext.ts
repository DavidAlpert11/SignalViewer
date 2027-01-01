/* After a file or a view opened, the keyboard goes where the person goes on, not to the page's body: the sentence's
   button over the empty plot, else the first choice there; once a view is on screen, its plot. */

import { overlayOpen } from "./keys";

interface Focused { tagName: string; isContentEditable?: boolean }

/** May the focus be moved from `at`? Only when nobody has it, or it is still where it was put here: never from a
 *  field somebody types in, nor from anything the person went to. */
export function mayMove(at: Focused | null, placed: Focused | null, body: Focused | null, overlay: boolean): boolean {
  return !overlay && (!at || at === body || at === placed);          // (an open dialog or menu has the keyboard)
}

function target(): HTMLElement | null {
  const empty = document.querySelector(".stage .plot-empty-start");
  // (while the view is on its way the empty plot has no button: wait for the plot)
  return empty ? empty.querySelector<HTMLElement>("button") : document.querySelector<HTMLElement>('.stage .plot[tabindex="0"]');
}

let stop: (() => void) | null = null;

/** Follows what comes on the screen (the views that fit, the run's own judged answer, a view being made) until the
 *  person does anything. */
export function focusWhereNext(): void {
  stop?.();
  let placed: HTMLElement | null = null;
  const move = () => {
    const at = document.activeElement as HTMLElement | null;
    // (a button put here and then taken off the screen leaves the body: nobody's)
    if (!mayMove(at, placed, document.body, overlayOpen(at))) return;
    const next = target();
    if (!next || next === at) return;
    next.focus({ preventScroll: true });
    if (document.activeElement === next) placed = next;
  };
  const obs = new MutationObserver(move);
  const done = () => {
    obs.disconnect();
    window.removeEventListener("keydown", done, true);
    window.removeEventListener("pointerdown", done, true);
    window.clearTimeout(late);
    stop = null;
  };
  // (the checks of a long recording come last; after this the screen is the person's)
  const late = window.setTimeout(done, 30000);
  obs.observe(document.body, { childList: true, subtree: true });
  window.addEventListener("keydown", done, true);
  window.addEventListener("pointerdown", done, true);
  stop = done;
  move();
}
