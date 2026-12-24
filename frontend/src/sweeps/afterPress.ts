/* W / people test 23: what is typed is written when its field is left - and the press that leaves it is on its way to
   something. Written at once, the page could grow a line or a row between the press and its release, and the release fell
   on something else: nothing was pressed. While the pointer is down it waits for the click - and is written just before
   anything hears that click, so *Save* or *Run* has it. */
let down = false;
const waiting: (() => void)[] = [];
const flush = (): void => { down = false; for (const f of waiting.splice(0)) f(); };

if (typeof window !== "undefined" && typeof window.addEventListener === "function") {
  window.addEventListener("pointerdown", () => { down = true; }, true);
  window.addEventListener("click", flush, true);
  window.addEventListener("pointercancel", flush, true);
  // a press released where no click follows (another element, a selection)
  window.addEventListener("pointerup", () => { window.setTimeout(flush, 0); }, true);
}

/** Done now, or - with the pointer down - when the press has reached what it was for. */
export function afterPress(f: () => void): void {
  if (down) waiting.push(f); else f();
}
