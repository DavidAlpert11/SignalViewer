/* How what stands open closes: Escape (the last opened first) and a press outside. */
import { useEffect, useRef } from "react";

/** Escape closes a dialog wherever the keyboard focus is (not only inside the dialog). */
// Esc closes only the LAST opened of the open dialogs: a dialog opened from another one (ƒ beside a
// signal opens the change dialog over the map-object dialog) used to close both at once
const escStack: { current: () => void; first: boolean }[] = [];
let escListening = false;
// the one this press is for, known before anyone has had it: a dialog that closed by its own field's Escape is gone by the time the window hears of it, and what stood under it is not this press's
let due: (typeof escStack)[number] | undefined;
function onEscape(e: KeyboardEvent) {
  if (e.key !== "Escape" || !escStack.length || escStack[escStack.length - 1] !== due) return;
  e.stopPropagation();
  escStack[escStack.length - 1].current();
}
/** An open menu or list has Escape before anything the page does with it (a field in a dialog keeps its own first). */
function onEscapeFirst(e: KeyboardEvent) {
  if (e.key === "Escape") due = escStack[escStack.length - 1];
  if (escStack[escStack.length - 1]?.first) onEscape(e);
}

/** true while a dialog takes Escape - the app's own Escape (notices, selection) then waits */
export const escapeTaken = () => escStack.length > 0;

export function useEscape(close: () => void, active = true, first = false) {
  const ref = useRef(close);
  useEffect(() => { ref.current = close; }, [close]);   // the newest close, without re-stacking
  useEffect(() => {
    if (!active) return;
    const entry = { current: () => ref.current(), first };
    escStack.push(entry);
    if (!escListening) { window.addEventListener("keydown", onEscapeFirst, true); window.addEventListener("keydown", onEscape); escListening = true; }
    return () => {
      const i = escStack.indexOf(entry);
      if (i >= 0) escStack.splice(i, 1);
    };
  }, [active, first]);
}

/* ------------------------------------------------------------ closed by a press outside (MENU-1) */
const LAYER = ".scrim, .menu.ctx, .popover";

/** What stands open over the page - a menu, a list, a small box - closes at a press anywhere outside `inside` (itself, and
 *  the button that shuts it). The press is `pointerdown`, before anyone has it: the 3D map cancels it, so the browser never
 *  sends `mousedown` from there, and a dialog keeps its own `mousedown` to itself. The press goes on to what it was for.
 *  A press in what was opened from it (a dialog, a menu) is no press outside. `menu`: over the plots and gone as easily -
 *  the wheel outside it closes it too, and so does Escape. */
export function useAway(inside: () => (Element | null | undefined)[], close: (e?: Event) => void, active = true, menu = false) {
  const now = useRef({ inside, close });
  useEffect(() => { now.current = { inside, close }; });
  useEffect(() => {
    if (!active) return;
    const under = new Set(document.querySelectorAll(LAYER));
    const away = (e: Event) => {
      const at = e.target;
      if (!(at instanceof Element) || now.current.inside().some((x) => x?.contains(at))) return;
      const layer = at.closest(LAYER);
      if (!layer || under.has(layer)) now.current.close(e);
    };
    window.addEventListener("pointerdown", away, true);
    if (menu) window.addEventListener("wheel", away, { capture: true, passive: true });
    return () => { window.removeEventListener("pointerdown", away, true); window.removeEventListener("wheel", away, true); };
  }, [active, menu]);
  useEscape(close, active && menu, true);
}
