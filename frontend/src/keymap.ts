/* KB-2 (owner, 2026-12-26): the keys a person can change. One table - a command, the key it has - and over it a ready set and the person's
   own keys (Settings ▸ Keyboard, kept with the settings, never in a session). shortcuts.ts goes on reading the table's own keys: a key
   pressed is first turned into the one the command has here (`asBuilt`), and a key a command gave up does nothing. Every place that names a
   key asks `shownKeys`, so what is said is what is pressed. No import of the store: the words (i18n) read it too. */
import { keyOf, isTyping } from "./keys";
import type { TKey } from "./i18n";

export type KeySet = "own" | "matlab" | "left";
export interface Keymap { set: KeySet; keys: Record<string, string> }
export const NO_KEYMAP: Keymap = { set: "own", keys: {} };

/** The commands whose key may change, in the order they are shown: [id, its words, the key it is built with]. */
export const KEY_COMMANDS: readonly [string, TKey, string][] = [
  ["fitView", "hFitView", "Space"], ["fitView2", "setKeyFitAgain", "R"], ["fitValues", "hFitValues", "Y"], ["fitTime", "hFitTime", "T"], ["zoomBack", "zoomBack", "Backspace"],
  ["cursor", "hCursor", "C"], ["dual", "dualCursor", "D"], ["play", "hPlay", "P"], ["note", "noteAdd", "N"], ["noteSpan", "noteAddSpan", "Shift+N"],
  ["evNext", "evNext", "]"], ["evPrev", "evPrev", "["],
  ["solo", "soloPlot", "M"], ["link", "linkX", "L"], ["inspector", "hInspectorKey", "I"], ["data", "hDataPanel", "Ctrl+B"],
  ["undo", "undo", "Ctrl+Z"], ["redo", "redo", "Ctrl+Y"],
  ["open", "openFiles", "Ctrl+O"], ["quickOpen", "quickOpen", "Ctrl+P"], ["save", "saveSession", "Ctrl+S"], ["openSession", "openSession", "Ctrl+Shift+O"],
  ["letters", "hLetters", "Ctrl+J"], ["refresh", "refreshAll", "F5"], ["settings", "settings", "Ctrl+,"],
];
const BUILT = new Map(KEY_COMMANDS.map(([id, , key]) => [id, key]));

/** The ready sets, over the keys the app is built with. `matlab`: only keys the Simulation Data Inspector's own page gives (Space fits in both). */
export const KEY_SETS: Record<KeySet, Record<string, string>> = {
  own: {},
  matlab: { cursor: "Ctrl+I", fitTime: "Ctrl+Alt+T", fitValues: "Ctrl+Alt+Y" },
  // the right hand stays on the mouse
  left: { fitValues: "V", zoomBack: "Z", play: "G", note: "E", noteSpan: "Shift+E", evNext: "S", evPrev: "A", solo: "W", link: "B" },
};

/** Keys that keep their meaning: the browser's, the lists', the map's own and the ones that open help. */
const FIXED = new Set(["Esc", "Enter", "Tab", "Delete", "Home", "End", "PageUp", "PageDown", "ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown", "?", "+", "-", "=", "_", "0", "F1", "F11", "F12",
  "Ctrl+K", "Ctrl+R", "Ctrl+Shift+Z", "Ctrl+W", "Ctrl+T", "Ctrl+N", "Ctrl+Shift+N", "Ctrl+Shift+T", "Ctrl+Shift+W", "Ctrl+C", "Ctrl+V", "Ctrl+X", "Ctrl+A", "Ctrl+F", "Alt+F4", "Q", "Shift+Q", "X", "F"]);
const NAMED = /^(Esc|Enter|Tab|Delete|Home|End|Page(Up|Down)|Arrow(Left|Right|Up|Down))$/;
export const isFixedKey = (chord: string): boolean => FIXED.has(chord) || NAMED.test(last(chord)) || /^(Ctrl\+|Alt\+)?[0-9+\-=_]$/.test(chord);

const last = (chord: string) => (chord.endsWith("+") ? "+" : chord.slice(chord.lastIndexOf("+") + 1));
type Pressed = Pick<KeyboardEvent, "key" | "code" | "ctrlKey" | "metaKey" | "altKey" | "shiftKey">;
/** The key pressed, as it is written ("Ctrl+Shift+O", "]", "F5"); "" for a modifier alone. The Shift that a sign needs ("?") is not said. */
export function chordOf(e: Pressed): string {
  const k = keyOf(e.altKey && /^(Key[A-Z]|Digit\d)$/.test(e.code) ? { key: e.code.slice(-1), code: e.code, shiftKey: e.shiftKey } : e);      // (Alt types another letter on a Mac)
  if (!k || ["Control", "Shift", "Alt", "Meta", "AltGraph", "CapsLock", "Dead", "Unidentified", "Process"].includes(k)) return "";
  const name = k === " " ? "Space" : k === "Escape" ? "Esc" : /^[a-z]$/.test(k) ? k.toUpperCase() : k;
  return `${e.ctrlKey || e.metaKey ? "Ctrl+" : ""}${e.altKey ? "Alt+" : ""}${e.shiftKey && (name.length > 1 || /[A-Z]/.test(name)) ? "Shift+" : ""}${name}`;
}

let now = new Map(BUILT), changed = false;
/** Each command's key now: the person's own, else the set's, else the one it is built with. */
export function keysNow(m: Keymap): Map<string, string> {
  const set = KEY_SETS[m.set] ?? {};
  return new Map([...BUILT].map(([id, key]) => [id, m.keys[id] ?? set[id] ?? key]));
}
export function applyKeymap(m: Keymap): void { now = keysNow(m); changed = [...now].some(([id, k]) => BUILT.get(id) !== k); }

/** A command given a key: the command that had it takes the one given up, so no key means two things and none is left without. */
export function withKey(m: Keymap, id: string, key: string): Keymap {
  const all = keysNow(m), was = all.get(id)!, other = [...all].find(([x, k]) => k === key && x !== id)?.[0];
  all.set(id, key);
  if (other) all.set(other, was);
  return only(m.set, all);
}
/** Which command has this key now, but for `id`. */
export const takenBy = (m: Keymap, id: string, key: string): string | undefined => [...keysNow(m)].find(([x, k]) => k === key && x !== id)?.[0];
/** The key a command has in the ready set. */
export const setKey = (m: Keymap, id: string): string => KEY_SETS[m.set][id] ?? BUILT.get(id)!;
function only(set: KeySet, all: Map<string, string>): Keymap {
  const base = keysNow({ set, keys: {} });
  return { set, keys: Object.fromEntries([...all].filter(([id, k]) => base.get(id) !== k)) };
}
/** What was saved is used only whole: known commands, keys that may be given, none twice. */
export function validKeymap(v: unknown): boolean {
  const m = v as Keymap;
  if (!m || typeof m !== "object" || !(m.set in KEY_SETS) || !m.keys || typeof m.keys !== "object") return false;
  if (!Object.entries(m.keys).every(([id, k]) => BUILT.has(id) && typeof k === "string" && (!isFixedKey(k) || k === BUILT.get(id)))) return false;
  const all = [...keysNow(m).values()].filter(Boolean);                     // ("": a command left with no key)
  return new Set(all).size === all.length;
}

/** The event as shortcuts.ts knows it: the key pressed turned into the one its command is built with; null: a key its command gave up. */
export function asBuilt(e: KeyboardEvent): KeyboardEvent | null {
  if (!changed) return e;
  const chord = chordOf(e), typing = isTyping(e.target);
  if (!chord || typing && !e.ctrlKey && !e.metaKey && !e.altKey && !/^F\d+$/.test(chord)) return e;          // (a letter typed into a field is a letter)
  const id = [...now].find(([, k]) => k === chord)?.[0];
  if (id && BUILT.get(id) === chord) return e;
  if (!id) {
    const bare = chord.replace("Shift+", "");                    // (Shift+C was C too)
    const gaveUp = (c: string) => [...BUILT].some(([x, k]) => k === c && now.get(x) !== c);
    if (!gaveUp(chord) && !(bare !== chord && !chord.includes("Ctrl+") && gaveUp(bare))) return e;
    // not the browser's print, save or reload either; in a field Ctrl+Z, Y and B are the text's own
    if (/^(Ctrl\+|F\d)/.test(chord) && !(typing && /^Ctrl\+[ZYB]$/.test(chord))) e.preventDefault();
    return null;
  }
  const key = BUILT.get(id)!, name = last(key);
  if (!typing || e.ctrlKey || e.metaKey || e.altKey) e.preventDefault();
  return { key: name === "Space" ? " " : /^[A-Z]$/.test(name) ? name.toLowerCase() : name, code: "", ctrlKey: key.includes("Ctrl+"), metaKey: false, altKey: false, shiftKey: key.includes("Shift+"),
    target: e.target, defaultPrevented: false, preventDefault: () => e.preventDefault() } as unknown as KeyboardEvent;
}

/** Settings until 1.62 had one choice of keys, *Space does*: the cursor, as before that version. The same here; R fits the view. */
export const SPACE_IS_CURSOR: Keymap = { set: "own", keys: { cursor: "Space", fitView: "" } };
export const keyIs = (id: string, key: string): boolean => now.get(id) === key;

/** Keys as they are written in the app ("Space · R", "] / [") with those that were changed. */
export function shownKeys(text: string): string {
  return changed ? text.split(/( · | \/ )/).map((x) => built(x)).join("") : text;
}
const built = (x: string): string => { const id = [...BUILT].find(([, k]) => k === x)?.[0]; return id ? now.get(id) || "–" : x; };

/** The sentences that name a key ("Turn the cursor on (C)"): said with the key it has now. */
const SAY = new Set<string>(["noteNeedsSpan", "noteNeedsCursor", "tooManyPlotsSolo", "how_spectrum-span_s", "how_before-after_s", "how_note-span_s", "how_compare-cursors_s", "hp_note",
  "need_file", "need_span", "need_cursor", "mnSpanTeachWhy", "notesEmpty", "anbOverSpanNone", "xrTimeCursorsNone", "bsFill", "msgpNoFile", "rdToMdAsk", "cursorOff", "baNeeds", "limitsHint"]);
export function saidKeys(key: string, text: string): string {
  return changed && SAY.has(key) ? text.replace(/(?<![\w+])(Ctrl\+[OZ]|F5|[CDMNR])(?![\w+'])/g, (x) => built(x)) : text;
}
