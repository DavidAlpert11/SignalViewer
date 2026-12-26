/* T18: the user's settings - theme, text size, language, how time is written, the Inspector, live
   mode's defaults. Kept with prefs.ts (in ~/.signalviewer), so they stay from one start to the next
   and a session file opened later does not change them. */
import { useApp } from "./store";
import { inspectorPref } from "./store/inspectorPref";
import { getPrefValue, offlineForcedByEnv, prefNames, setPref } from "./prefs";
import { loadMapPrefs } from "./mapDefaults";
import { NO_KEYMAP, SPACE_IS_CURSOR, applyKeymap, validKeymap, type Keymap } from "./keymap";
import { validAuto, withAutoDefaults, type AutoSettings } from "./autoSettings";

const KEYS = [
  "theme", "lang", "uiScale", "timeFormat", "liveAutoStop", "liveNewFiles", "tplTabChoice", "offlineOnly", "smoothFollow", "lineWidth", "lineStyle",
  "clickPlacesCursor", "addNewFiles",
  "askBeforeClose", "bandInCard", "runLineAs", "sweepLines", "sweepOver", "confluenceMacro", "byteShow", "copyScale", "reportPaths",
  "diffTop", "diffSmall", "reportBrand", "reportOrg", "reportAuthor", "reportFooter", "reportMadeLine", "autoEvents",
  "presenter", "keymap",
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
  if (!set.keymap && getPrefValue("spaceDoes") === "cursor") set.keymap = SPACE_IS_CURSOR;          // (a choice of 1.62)
  applyKeymap((set.keymap as Keymap | undefined) ?? NO_KEYMAP);
  useApp.setState(set);
  useApp.subscribe((s, prev) => {
    if (s.keymap !== prev.keymap) applyKeymap(s.keymap);
    for (const k of KEYS) if (s[k] !== prev[k]) setPref(k, s[k] as unknown);
  });
}

/** Other settings of the dialog, kept beside these by their own files (mapDefaults.ts, smartStart.ts): the names they are kept under. */
const BESIDE = /^sv3\.(map\.[\w.]+|openView)$/;

/** What this person chose, as a file: the names and values a lab folder's settings.json has too. Not in it: what is of this computer or of one
 *  person alone (the updates' folder, Confluence's address and token, the logo, widths of panels). */
export function settingsAsFile(): Record<string, unknown> {
  const out: Record<string, unknown> = {};
  for (const k of KEYS) { const v = getPrefValue(k); if (v !== undefined && VALID[k](v)) out[k] = v; }
  return { ...out, ...Object.fromEntries(prefNames().filter((k) => BESIDE.test(k)).sort().map((k) => [k, getPrefValue(k)])) };
}
/** A file's settings taken - each one that is known and whole; `left`: the names of the others, `back`: as it was before. Throws: not such a file. */
export function takeSettings(text: string): { taken: number; left: string[]; back: () => void } {
  const got = JSON.parse(text) as Record<string, unknown>;
  if (!got || typeof got !== "object" || Array.isArray(got)) throw new Error("not a settings file");
  const st = useApp.getState() as unknown as Record<string, unknown>;
  const set: Record<string, unknown> = {}, was: Record<string, unknown> = {}, beside: Record<string, unknown> = {}, left: string[] = [];
  if (got.spaceDoes === "cursor" && !("keymap" in got)) got.keymap = SPACE_IS_CURSOR;          // (a file of 1.62)
  for (const [k, v] of Object.entries(got)) {
    if ((KEYS as readonly string[]).includes(k) && VALID[k as Key](v)) { set[k] = k === "autoEvents" ? withAutoDefaults(v as AutoSettings) : v; was[k] = st[k]; }
    else if (BESIDE.test(k) && ["string", "number", "boolean"].includes(typeof v)) { beside[k] = getPrefValue(k); setPref(k, v); }
    else if (k !== "spaceDoes") left.push(k);
  }
  if (!Object.keys(set).length && !Object.keys(beside).length) throw new Error("not a settings file");
  useApp.setState(set);
  loadMapPrefs();
  return { taken: Object.keys(set).length + Object.keys(beside).length, left, back: () => {
    useApp.setState(was);
    for (const [k, v] of Object.entries(beside)) setPref(k, v);
    loadMapPrefs();
  } };
}
