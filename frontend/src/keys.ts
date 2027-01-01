/* KB-1: the one way to read a pressed key for a shortcut.
 *
 * `e.key` is the character the keyboard LAYOUT types, so on a Hebrew (Russian, Arabic, Greek ...) layout the key
 * marked R gives "ר" and no letter shortcut fired. `keyOf` answers the Latin key instead:
 *   - a Latin letter typed: that letter, lower case (so AZERTY / Dvorak keep the letter printed on their key, and
 *     Caps Lock changes nothing);
 *   - a letter key that typed something else (another script, or the Hebrew layout's "/" on Q and "'" on W): the
 *     key by its place (`e.code`: KeyR -> "r");
 *   - the brackets by their place when the layout mirrors them (Hebrew: the left key types "]"), so "the right key
 *     is next" holds everywhere; the comma and the slash keys by their place when the layout types something else;
 *   - everything else (Enter, ArrowLeft, F5, digits, "+", "?") as `e.key` gives it.
 * Only for shortcuts: text typed into a field is never read through here. */

export interface KeyLike { key: string; code?: string; shiftKey?: boolean }

const LATIN = /^[a-zA-Z]$/;
const ASCII = /^[\x20-\x7e]$/;
// the Hebrew layout's two letter keys that type an ASCII character
const HEBREW_ASCII: Record<string, string> = { KeyQ: "/", KeyW: "'" };

export function keyOf(e: KeyLike): string {
  const key = e.key ?? "", code = e.code ?? "";
  if (LATIN.test(key)) return key.toLowerCase();
  if (/^Key[A-Z]$/.test(code) && (!ASCII.test(key) || HEBREW_ASCII[code] === key)) return code[3].toLowerCase();
  if (code === "BracketLeft" && (key === "]" || !ASCII.test(key)) && key.length === 1) return "[";
  if (code === "BracketRight" && (key === "[" || !ASCII.test(key)) && key.length === 1) return "]";
  if (code === "Comma" && key.length === 1 && !ASCII.test(key)) return ",";
  // the Hebrew layout types "." on the slash key (Shift gives "?" there as everywhere)
  if (code === "Slash" && !e.shiftKey && key.length === 1 && (key === "." || !ASCII.test(key))) return "/";
  return key;
}

/** The focus is on something that takes typed text: a shortcut made of a plain key must not fire. */
export function isTyping(target: unknown): boolean {
  const el = target as { tagName?: string; isContentEditable?: boolean } | null;
  const tag = el?.tagName;
  return tag === "INPUT" || tag === "SELECT" || tag === "TEXTAREA" || !!el?.isContentEditable;
}

/** The focus is on a control that Space (and Enter) press by themselves - a button, a link, a tab, a menu item, a
 *  checkbox: the app's own Space must leave it alone (KB-1 item 3). */
export function isPressable(target: unknown): boolean {
  const el = target as { closest?: (sel: string) => unknown } | null;
  return !!el?.closest?.('button, a[href], summary, [role="button"], [role="tab"], [role="radio"], [role="checkbox"], [role="switch"], [role="menuitem"], [role="menuitemradio"], [role="option"]');
}

/** A dialog, a menu or a popover is open (or holds the focus): no shortcut reaches the plots behind it (KB-1 item 4).
 *  A card that stays beside the work (the start card, the tour) says `aria-modal="false"` and does not count. */
export const OVERLAY = '[role="dialog"]:not([aria-modal="false"]), [role="alertdialog"], [role="menu"]';
export function overlayOpen(target?: unknown): boolean {
  const el = target as { closest?: (sel: string) => unknown } | null;
  if (el?.closest?.(OVERLAY)) return true;
  return overlayCount() > 0;
}
/** The keyboard is somebody's: a dialog or a menu is open, or a field is being typed in. What takes the focus by itself
 *  (after an await, when something arrives) asks this first. */
export const handsBusy = (at: Element | null): boolean => overlayOpen(at) || isTyping(at);
/** How many of them are on screen (the command palette alone is a launcher: the file chords act from it). */
export function overlayCount(): number {
  if (typeof document === "undefined" || !document.querySelectorAll) return 0;
  // on screen only: a library may keep a hidden dialog in the page (the 3D view's credits box)
  return Array.from(document.querySelectorAll<HTMLElement>(OVERLAY)).filter((el) => el.getClientRects().length > 0).length;
}

/* Space = fit the view, also on a view that keeps its own camera (the map, 3D): the view on screen gives its "fit
   everything" here, and the app's Space calls the active plot's. */
const fitters = new Map<string, () => void>();
export function registerFit(plotId: string, fit: () => void): () => void {
  fitters.set(plotId, fit);
  return () => { if (fitters.get(plotId) === fit) fitters.delete(plotId); };
}
export const fitOf = (plotId: string): (() => void) | undefined => fitters.get(plotId);

/* Where the focus is, where it was, and whether the keyboard put it there (KB-1 items 3 and 6).
   - Space presses a button the keyboard reached (Tab, arrows); on one a click left the focus on, Space stays the
     plots' key (RV11: a second press of the clicked toolbar button was never meant).
   - A dialog or a menu that closes gives the focus back to what had it before it opened - found here, because an
     autoFocus field has already taken the focus by the time the dialog is seen. */
interface Focused { el: HTMLElement; kb: boolean }
const trail: (Focused | null)[] = [];          // null: the focus went to nothing (a click on the page's empty part)
let navAt = -1e9;
let kbFocus: Element | null = null;
const NAV = /^(Tab|Arrow|Home$|End$|Page)/;

/** The app's one watcher of the focus (mounted once, App); returns its undo. */
export function watchFocus(): () => void {
  const onKey = (e: KeyboardEvent) => { if (NAV.test(e.key)) navAt = performance.now(); };
  const onPointer = () => { navAt = -1e9; };
  const onFocus = (e: FocusEvent) => {
    const el = e.target as HTMLElement | null;
    if (!el || el === document.body) return;
    const kb = performance.now() - navAt < 500;
    kbFocus = kb ? el : null;
    const last = trail[trail.length - 1];
    if (last?.el === el) last.kb = kb;
    else { trail.push({ el, kb }); if (trail.length > 12) trail.shift(); }
  };
  // the focus left for nothing: what had it before is not "what had the focus" any more
  const onBlur = (e: FocusEvent) => { if (!e.relatedTarget && trail[trail.length - 1] !== null) trail.push(null); };
  window.addEventListener("keydown", onKey, true);
  window.addEventListener("pointerdown", onPointer, true);
  window.addEventListener("focusin", onFocus);
  window.addEventListener("focusout", onBlur);
  return () => {
    window.removeEventListener("keydown", onKey, true); window.removeEventListener("pointerdown", onPointer, true);
    window.removeEventListener("focusin", onFocus); window.removeEventListener("focusout", onBlur);
  };
}
/** The keyboard put the focus on this element (so Space / Enter are its own). */
export const keyboardFocused = (el: unknown): boolean => !!el && el === kbFocus;
/** For tests and for a focus given back: say how this element got the focus. */
export function markFocus(el: unknown, kb: boolean) { kbFocus = kb ? (el as Element) : kbFocus === el ? null : kbFocus; }
/** The last element that had the focus outside `inside` (a dialog or a menu that has just opened) and is still on the page. */
export function focusBefore(inside: Element | null): Focused | null {
  for (let i = trail.length - 1; i >= 0; i--) {
    const f = trail[i];
    if (!f) return null;
    if (document.contains(f.el) && !(inside && inside.contains(f.el))) return f;
  }
  return null;
}
/** Give the focus back as it was (reached by the keyboard, or left by a click) - unless something took it meanwhile. */
export function giveFocusBack(f: Focused | null) {
  const at = document.activeElement;
  if (!f || !document.contains(f.el) || (at && at !== document.body && document.contains(at))) return;
  f.el.focus({ preventScroll: true });
  if (document.activeElement === f.el) markFocus(f.el, f.kb);
}
