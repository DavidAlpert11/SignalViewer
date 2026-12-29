/* KB-1: the Sweeps area's keys, apart from its Undo (SweepsArea.tsx registers both with areaCommands.ts).
 *   Alt+1 - 4    the steps, in the order on screen (Columns and goal, Run, Data, Results). Never the bare digits: numbers are
 *                typed here, and one typed beside a field that had just closed took the page away (people test, round 2)
 *   PgDn / PgUp  the next / previous view of the step (its row of tabs)
 *   Space        the chart's zoom back to everything (its Reset zoom button)
 *   Ctrl+Enter   the step's main button (Run round N, Plan round N, Set the goal ...)
 * A key presses the control that is on screen - the same click, with its confirmations and its disabled state -
 * so nothing here knows what a step does. */
import { showRunsPage } from "./runsPage";
import { keyOf, OVERLAY } from "../keys";
import { goFlow, stepsNow } from "./goFlow";

const shown = (el: HTMLElement) => el.offsetParent !== null && !el.closest(OVERLAY);
const first = (sel: string): HTMLElement | null =>
  Array.from(document.querySelectorAll<HTMLElement>(sel)).find((el) => shown(el) && !(el as HTMLButtonElement).disabled) ?? null;

/** The step's main button: the round's Run button, the one a step names (sw-main-act), else the first primary button of the step. */
export const mainButton = (): HTMLElement | null => first(".sw-flow .rc-run") ?? first(".sw-flow .rb-main") ?? first(".sw-flow .sw-main-act") ?? first(".sw-flow .btn.primary");

/** A key pressed in the Sweeps area (nothing typed into, nothing open over it); true when it was used. */
export function sweepsKey(e: KeyboardEvent): boolean {
  const k = keyOf(e), mod = e.ctrlKey || e.metaKey;
  if (mod && !e.shiftKey && !e.altKey && k === "Enter") {
    const b = mainButton();
    if (b) b.click();
    return !!b;
  }
  // by the key's place: Alt with a digit types something else on a Mac
  const digit = e.altKey && !mod && !e.shiftKey ? /^Digit([1-4])$/.exec(e.code)?.[1] : undefined;
  if (digit) {
    const to = stepsNow()[Number(digit) - 1];
    if (!to) return false;
    showRunsPage(false);
    goFlow(to);
    return true;
  }
  if (mod || e.altKey) return false;
  if (k === "PageDown" || k === "PageUp") {
    const list = first('.sw-flow [role="tablist"]');
    const tabs = list ? Array.from(list.querySelectorAll<HTMLElement>('[role="tab"]')).filter((x) => !(x as HTMLButtonElement).disabled) : [];
    if (tabs.length < 2) return false;
    const at = tabs.findIndex((x) => x.getAttribute("aria-selected") === "true");
    tabs[(Math.max(0, at) + (k === "PageDown" ? 1 : -1) + tabs.length) % tabs.length].click();
    return true;
  }
  if (k === " ") {
    const fit = first(".sw-flow .sw-zoom > .btn");
    if (fit) fit.click();
    return !!fit;
  }
  return false;
}
