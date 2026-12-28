/* KEY-1 (the owner, 2026-12-28: "as much as possible with the keyboard alone"): one key puts a letter on every control in sight;
   the letters typed press it. Nothing to remember, and a new control has its letter by itself. Which controls and which letters
   is here; the picture is components/LettersLayer.tsx, the key (Ctrl+J, Settings ▸ Keyboard) in keymap.ts / shortcuts.ts. */
import { OVERLAY } from "./keys";

// the right order to give them in: the keys under the fingers first (as printed on the key, whatever the layout types)
const ORDER = "asdfghjklewruiopqtycvnmxbz";
const PRESSED = 'button, a[href], input:not([type="hidden"]), select, textarea, summary, [role="button"], [role="tab"], [role="menuitem"], [role="menuitemradio"], [role="menuitemcheckbox"], '
  + '[role="option"], [role="radio"], [role="checkbox"], [role="switch"], [contenteditable="true"]';

/** n labels, none the beginning of another: single letters while they last, the last ones of them begin the pairs. */
export function labelsFor(n: number, letters = ORDER): string[] {
  const k = letters.length;
  if (n <= k) return letters.slice(0, n).split("");
  const first = Math.min(k, Math.ceil((n - k) / (k - 1)));                   // so many letters begin a pair instead of standing alone
  const one = letters.slice(0, k - first).split(""), two: string[] = [];
  for (const a of letters.slice(k - first)) for (const b of letters) two.push(a + b);
  return [...one, ...two].slice(0, n);
}

/** One control as the letters see it. rank: 0 the screen's main button, 1 the ways about the app (tabs, the top row), 2 buttons, 3 fields, 4 rows of a
 *  list. id: what it is, the same each time it is seen; words: its name, for a letter that reminds of it. */
export interface Wanted { id: string; words: string; rank: number }
const kept = new Map<string, string>();                   // the letter a control had: it has it again (as Office's key tips - fingers learn them)

/** A label for each, in the order given. The important ones have a single letter - the one they had, else one of their name's (Run: R), else the
 *  nearest under the fingers; the last ones, rows of a list first, have two. */
export function assign(all: Wanted[], had: Map<string, string> = kept): string[] {
  const labels = labelsFor(Math.max(all.length, ORDER.length)), one = new Set(labels.filter((x) => x.length === 1)), two = labels.filter((x) => x.length === 2);
  const out: string[] = all.map(() => ""), order = all.map((_, i) => i).sort((a, b) => all[a].rank - all[b].rank || a - b).slice(0, one.size);
  const take = (i: number, x: string | undefined) => { if (!x || !one.has(x)) return; one.delete(x); out[i] = x; had.set(all[i].id, x); };
  for (const i of order) take(i, had.get(all[i].id));
  for (const i of order) if (!out[i]) {
    const words = all[i].words.toLowerCase().match(/[a-z]+/g) ?? [];
    take(i, [...words.map((w) => w[0]), ...words.join("")].find((x) => one.has(x)));
  }
  for (const i of order) if (!out[i]) take(i, one.values().next().value);
  return out.map((x) => x || two.shift()!);
}

const LIST = "table, ul, ol, [role=listbox], [role=tree], [role=grid], .menu-list";
/** What a control on the screen is, for `assign`. */
export function wanted(el: HTMLElement): Wanted {
  const box = el as HTMLInputElement, words = (el.getAttribute("aria-label") || el.textContent?.trim() || el.title || box.placeholder || box.name || "").slice(0, 60);
  const field = el.matches("input, select, textarea, [contenteditable=true]");
  const rank = el.matches(".btn.primary") ? 0 : el.closest(LIST) && !el.closest("[role=tablist], nav, [role=menu]") ? 4 : el.matches("[role=tab]") || el.closest("nav, header") ? 1 : field ? 3 : 2;
  // (its class says what it is when its words change - "Run 12 runs"; a row of a list is its words)
  const cls = Array.from(el.classList).find((c) => /-/.test(c)) ?? "";
  return { id: `${el.tagName}|${cls}|${cls && rank < 4 ? el.dataset.name ?? el.dataset.flow ?? "" : words}`, words, rank };
}

/** What typing `typed` means: the one label it is, how many it may still be. */
export function typedTo(labels: string[], typed: string): { at: number; left: number } {
  return { at: labels.indexOf(typed), left: labels.filter((x) => x.startsWith(typed)).length };
}

/** The controls a person sees and can press now: of the dialog or the menu on top when one is open, else of the whole window. */
export function controls(): HTMLElement[] {
  const over = Array.from(document.querySelectorAll<HTMLElement>(OVERLAY)).filter((x) => x.getClientRects().length > 0);
  const root: ParentNode = over.length ? over[over.length - 1] : document;
  const seen = (el: HTMLElement) => {
    if ((el as HTMLButtonElement).disabled || el.getAttribute("aria-disabled") === "true" || el.closest("[inert]")) return false;
    const r = el.getBoundingClientRect();
    if (r.width < 4 || r.height < 4 || r.bottom <= 0 || r.right <= 0 || r.top >= innerHeight || r.left >= innerWidth) return false;
    // (a small box is drawn by its label; what lies under something else is not in sight)
    const x = Math.min(innerWidth - 1, Math.max(0, (Math.max(0, r.left) + Math.min(innerWidth, r.right)) / 2)), y = Math.min(innerHeight - 1, Math.max(0, (Math.max(0, r.top) + Math.min(innerHeight, r.bottom)) / 2));
    const top = document.elementFromPoint(x, y);
    return !!top && (el.contains(top) || top.contains(el) && !top.matches(OVERLAY) || el.closest("label") === top.closest("label") && !!top.closest("label"));
  };
  const all = Array.from(root.querySelectorAll<HTMLElement>(PRESSED)).filter(seen);
  return all.filter((el) => !all.some((x) => x !== el && x.contains(el) && !x.matches("summary, [role=option], [role=tab]")));      // (an icon inside its button is the button)
}

/** Pressed as a click would: a field gets the caret, anything else is clicked and has the focus, so Tab goes on from it. */
export function press(el: HTMLElement): void {
  el.focus();
  const box = el as HTMLInputElement;
  const typed = el.matches("textarea, select, [contenteditable=true]") || el.tagName === "INPUT" && !["checkbox", "radio", "button", "submit", "file", "color"].includes(box.type);
  if (!typed) { el.click(); return; }
  if (el.matches("input, textarea")) try { box.select(); } catch { /* a number or a date has no selection */ }
}

/** The parts of the window, for F6 (as in VS Code and Office): each with something in it that Tab reaches, in the order they are read. */
export function parts(): HTMLElement[] {
  const all = Array.from(document.querySelectorAll<HTMLElement>("header, nav, main, aside, footer, [role=region], [data-part-of-window]")).filter((x) => x.getClientRects().length > 0 && firstIn(x));
  return all.filter((x) => !all.some((y) => y !== x && x.contains(y) && firstIn(x) === firstIn(y)));      // (of two that begin at one place, the inner one)
}
const firstIn = (x: HTMLElement): HTMLElement | null =>
  Array.from(x.querySelectorAll<HTMLElement>(`${PRESSED}, [tabindex="0"]`)).find((e) => e.tabIndex >= 0 && !(e as HTMLButtonElement).disabled && e.getClientRects().length > 0) ?? null;
/** F6 / Shift+F6: the keyboard goes to the next / previous part. */
export function nextPart(by: 1 | -1): void {
  const all = parts();
  if (!all.length) return;
  const now = all.reduce((at, x, i) => (x.contains(document.activeElement) ? i : at), -1);
  firstIn(all[(now < 0 ? (by > 0 ? 0 : all.length - 1) : now + by + all.length) % all.length])?.focus();
}

let open = false;
const heard = new Set<() => void>();
export const lettersOpen = (): boolean => open;
export function showLetters(on: boolean): void { if (on === open) return; open = on; heard.forEach((f) => f()); }
export function onLetters(f: () => void): () => void { heard.add(f); return () => { heard.delete(f); }; }
