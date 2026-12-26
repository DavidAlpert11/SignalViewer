/* T18: the user's settings - theme, text size, language, how time is written, the Inspector, live
   mode's defaults. Kept with prefs.ts (in ~/.signalviewer), so they stay from one start to the next
   and a session file opened later does not change them. */
import { useApp } from "./store";
import { inspectorPref } from "./store/inspector";
import { getPrefValue, offlineForcedByEnv, setPref } from "./prefs";
import { NO_KEYMAP, applyKeymap, validKeymap, type Keymap } from "./keymap";
import { validAuto, withAutoDefaults, type AutoSettings } from "./autoSettings";

const KEYS = [
  "theme", "lang", "uiScale", "timeFormat", "liveAutoStop", "liveNewFiles", "tplTabChoice", "offlineOnly", "smoothFollow", "lineWidth", "lineStyle",
  "clickPlacesCursor", "addNewFiles",
  "askBeforeClose", "bandInCard", "runLineAs", "sweepLines", "sweepOver", "confluenceMacro", "byteShow", "copyScale", "reportPaths",
  "diffTop", "diffSmall", "reportBrand", "reportOrg", "reportAuthor", "reportFooter", "reportMadeLine", "autoEvents",
  "presenter", "spaceDoes", "keymap",
] as const;
type Key = (typeof KEYS)[number];

const VALID: Record<Key, (v: unknown) => boolean> = {
  theme: (v) => v === "light" || v === "dark",
  lang: (v) => v === "en" || v === "he",
  uiScale: (v) => v === 1 || v === 1.12 || v === 1.25 || v === 1.5 || v === 2,
  timeFormat: (v) => v === "seconds" || v === "clock",
  liveAutoStop: (v) => v === null || typeof v === "number",
  liveNewFiles: (v) => v === "ask" || v === "auto" || v === "ignore",
  tplTabChoice: (v) => v === "ask" || v === "defaults",
  offlineOnly: (v) => typeof v === "boolean",
  smoothFollow: (v) => typeof v === "boolean",
  lineWidth: (v) => typeof v === "number" && v >= 0.5 && v <= 6,
  lineStyle: (v) => v === "solid" || v === "dash" || v === "dot" || v === "dashdot" || v === "longdash",
  clickPlacesCursor: (v) => typeof v === "boolean",
  addNewFiles: (v) => typeof v === "boolean",
  askBeforeClose: (v) => typeof v === "boolean",
  bandInCard: (v) => typeof v === "boolean",
  runLineAs: (v) => v === "full" || v === "short" || v === "none",
  sweepLines: (v) => typeof v === "number" && Number.isInteger(v) && v >= 0,
  sweepOver: (v) => v === "density" || v === "sample",
  confluenceMacro: (v) => v === "html" || v === "user",
  byteShow: (v) => v === "hex" || v === "dec" || v === "ascii" || v === "both",
  copyScale: (v) => v === 1 || v === 2 || v === 3,
  reportPaths: (v) => typeof v === "boolean",
  diffTop: (v) => typeof v === "number" && Number.isInteger(v) && v >= 1 && v <= 100,
  diffSmall: (v) => typeof v === "number" && v > 0 && v <= 100,
  reportBrand: (v) => typeof v === "boolean",
  reportMadeLine: (v) => typeof v === "boolean",
  reportOrg: (v) => typeof v === "string" && v.length <= 200,
  reportAuthor: (v) => typeof v === "string" && v.length <= 200,
  reportFooter: (v) => typeof v === "string" && v.length <= 200,
  autoEvents: validAuto,
  presenter: (v) => typeof v === "boolean",
  spaceDoes: (v) => v === "fit" || v === "cursor",
  keymap: validKeymap,
};

/** True when the user has chosen this setting (a session file then leaves it alone). */
export function hasSetting(key: Key): boolean {
  return getPrefValue(key) !== undefined;
}

/** After loadPrefs: the saved settings into the app, and every later change back into them. */
export function applySettings(): void {
  const set: Record<string, unknown> = {};
  for (const k of KEYS) {
    const v = getPrefValue(k);
    if (v !== undefined && VALID[k](v)) set[k] = k === "autoEvents" ? withAutoDefaults(v as AutoSettings) : v;
  }
  set.offlineForced = offlineForcedByEnv();
  const insp = inspectorPref();
  if (insp) set.inspectorOpen = insp === "open";
  applyKeymap((set.keymap as Keymap | undefined) ?? NO_KEYMAP);
  useApp.setState(set);
  useApp.subscribe((s, prev) => {
    if (s.keymap !== prev.keymap) applyKeymap(s.keymap);
    for (const k of KEYS) if (s[k] !== prev[k]) setPref(k, s[k] as unknown);
  });
}
