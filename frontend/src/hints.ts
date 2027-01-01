/* DS1 (d): a notice said once (prefs `hintsSeen`, as the tour's `tourDone`), with *Show me* where the place can be
   shown, and *No more tips*: where a thing went, for one who knew it there; the real photo's question on the map.
   Settings ▸ *Show the tips again* (and Ctrl+K) resets them. Never under automation (navigator.webdriver: the e2e
   tests, the picture tool), as the tour. Started from main.tsx. */
import { translate, type TKey } from "./i18n";
import { getPrefValue, setPref } from "./prefs";
import { useApp, type AppState } from "./store";
import { wantsInstruments, wantsMatrix } from "./fewer";

const SEEN = "hintsSeen", OFF = "hintsOff";
export type HintId = "mvTop" | "mvRuns" | "mvLine" | "mvInst" | "photo";

// (also a page made headless by `signalviewer-cli render`)
const automated = () => (typeof navigator !== "undefined" && !!(navigator as { webdriver?: boolean }).webdriver)
  || (typeof window.location?.search === "string" && new URLSearchParams(window.location.search).has("render"));
const seen = (): string[] => { const v = getPrefValue<unknown>(SEEN); return Array.isArray(v) ? v.filter((x): x is string => typeof x === "string") : []; };

/** The tip `id` once: false when it was shown before, tips are off, or under automation. */
export function hintOnce(id: HintId, textKey: TKey, action?: { labelKey: TKey; run: () => void }): boolean {
  if (automated() || getPrefValue(OFF) || seen().includes(id)) return false;
  setPref(SEEN, [...seen(), id]);
  const L = useApp.getState().lang;
  // UAT: one tip at a time - two actions in a row stacked two tips over the plot (with the action's own notice)
  for (const m of useApp.getState().toasts) if (m.cls === "hint-toast") useApp.getState().dismiss(m.id);
  useApp.getState().toast({
    kind: "info", key: `hint-${id}`, text: translate(L, textKey), ms: 15000, cls: "hint-toast",
    action: action && { label: translate(L, action.labelKey), run: action.run },
    action2: { label: translate(L, "hintNever"), run: () => setPref(OFF, true) },
  });
  return true;
}

/** Settings ▸ Show the tips again */
export function resetHints(): void {
  setPref(SEEN, null);
  setPref(OFF, null);
  useApp.getState().toast({ kind: "info", text: translate(useApp.getState().lang, "tipsAgainDone") });
}

const filesOf = (s: AppState) => s.runs.filter((r) => r.format !== "derived" && r.format !== "group").length;

/** H (2026-12-25): what left its place says once where it went, when a person stands where it was - to one who had seen it
 *  there (tips shown or the tour taken before this start), not to a new user. */
function watchMoved(): () => void {
  if (!getPrefValue("tourDone") && !seen().length) return () => {};
  const moved = (s: AppState, p: AppState) => {
    if (filesOf(s) > 0 && filesOf(p) === 0) hintOnce("mvTop", "mvTop");
    else if (s.panel === "investigate" && p.panel !== "investigate" && s.runs.length && !wantsMatrix(s)) hintOnce("mvRuns", "mvRuns");
    else if (s.panel === "log" && p.panel !== "log" && s.runs.length && !s.runs.some((r) => r.format !== "derived" && wantsInstruments(r, s))) hintOnce("mvInst", "mvInst");
    else if (s.inspectorOpen && s.selected && s.selected !== p.selected) hintOnce("mvLine", "mvLine");
  };
  return useApp.subscribe((s, p) => { if (s.area === "recordings") moved(s, p); });
}

/** What is watched for (LEAP: no tip about a first click - what it told of is on screen beside the click). */
export const watchHints = (): (() => void) => watchMoved();

/** What a drag does on the map, said once for each camera (pointing at the map's bar says it again): true when it was said before
 *  this page was opened, or already in it. */
const camSaid = new Map<string, boolean>();
export function camHintSeen(hint: string): boolean {
  let was = camSaid.get(hint);
  if (was === undefined) {
    const k = `cam:${hint}`;
    was = seen().includes(k);
    camSaid.set(hint, was);
    if (!was) { setPref(SEEN, [...seen(), k]); window.setTimeout(() => camSaid.set(hint, true), 5000); }
  }
  return was;
}
