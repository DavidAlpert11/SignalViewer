import { saidKeys } from "../keymap";
import { createContext, useCallback, useContext } from "react";
import { CLOCK_TEXT, SECONDS_UNIT } from "../clock";
import { useApp } from "../store/state";
import { drawnAs, ltrIn, pieceOf } from "./drawn";
import { held } from "./held";
import { swEn } from "../sweeps/i18n";
import * as templates from "./templates";
import * as flightlog from "./flightlog";
import * as investigate from "./investigate";
import * as compare from "./compare";
import * as mapsAnd3d from "./mapsAnd3d";
import * as files from "./files";
import * as live from "./live";
import * as report from "./report";
import * as app from "./app";
import * as signals from "./signals";
import * as plots from "./plots";
import * as common from "./common";
// the welcome / first minute, and Sweeps -> Common parameters (merged from the 2026-11-13 round's lane modules)
import * as welcome from "./welcome";
import * as study from "./study";
// SF-2: what the server's readers and checks say, and the help beside a field
import * as sweepsStart from "./sweepsStart";
import * as sweepsHelp from "./sweepsHelp";
import * as sweepsColumns from "./sweepsColumns";
import * as sweepsRun from "./sweepsRun";
import * as sweepsStrip from "./sweepsStrip";
import * as sweepsExample from "./sweepsExample";
import * as sweepsFlow from "./sweepsFlow";
import * as sweepsConclude from "./sweepsConclude";
import * as sweepsResults from "./sweepsResults";
// DS1: the command registry's words, the tips, How do I…? and What's new
import * as commands from "./commands";
// FINB: Ctrl+K's keywords and help lines, How do I…? and What's new - a chunk of their own (loadWords)
import type * as commandWords from "./commandWords";

export type Lang = "en" | "he";

/* A2: the texts live by area in i18n/*.ts (each with en and he); here they are merged - the Sweeps
   area's own (sweeps/i18n.ts) first, as before. */
const base = { ...swEn, ...templates.en, ...flightlog.en, ...investigate.en, ...compare.en, ...mapsAnd3d.en, ...files.en, ...live.en, ...report.en, ...app.en, ...signals.en, ...plots.en, ...common.en,
  ...welcome.en, ...study.en, ...sweepsStart.en, ...sweepsHelp.en, ...sweepsColumns.en, ...sweepsRun.en, ...sweepsExample.en, ...sweepsFlow.en, ...sweepsConclude.en, ...sweepsResults.en, ...sweepsStrip.en, ...commands.en };
const en = base as typeof base & typeof commandWords.en;     // the words' keys are known to the type before they load
export type Dict = typeof en;

/* UR23: start-up loads one language. English is in the main bundle (every key's fallback); the Hebrew words (i18n/he/)
   are a chunk of their own - fetched before the first paint when the app starts in Hebrew, at once when the language
   is switched to Hebrew, and otherwise a few seconds after the start (a report or an export can be written in Hebrew
   while the app is in English - translate("he", ...) must have them). */
export const dictionaries: { en: Dict; he?: Dict } = { en };
let heLoading: Promise<void> | null = null;
let heWords: Record<string, string> | null = null;
export function loadLang(lang: Lang): Promise<void> {
  if (lang === "en" || dictionaries.he) return Promise.resolve();
  heLoading ??= import("./he").then((m) => { dictionaries.he = heWords ? { ...m.he, ...heWords } as Dict : m.he; useApp.setState({ heLoaded: true }); });
  return heLoading;
}

/* FINB: the words only Ctrl+K and Help's How do I… / What's new read (commandWords.ts, both languages) - loaded before
   either first opens (their lazyPreload loaders wait for it) and on idle after the start, not before the first paint. */
let wordsLoading: Promise<void> | null = null;
export function loadWords(): Promise<void> {
  wordsLoading ??= Promise.all([import("./commandWords"), import("./he/commandWords")]).then(([e, h]) => {
    Object.assign(dictionaries.en, e.en);
    heWords = h.he;
    if (dictionaries.he) Object.assign(dictionaries.he, h.he);
  });
  return wordsLoading;
}

export type TKey = keyof typeof en;

/** Phase 3 (a first user read "1 files", "1 plots"): in English a count of 1 takes the singular of the plain plural
 *  right after it - only these words, so nothing else is cut. UX-3: also after up to two describing words ("1 derived
 *  signal", "1 command / response pair"), never across a little word ("1 of their runs" stays). */
const PLURALS: Record<string, string> = { files: "file", plots: "plot", runs: "run", signals: "signal", tabs: "tab", sets: "set",
  recordings: "recording", requirements: "requirement", streams: "stream", messages: "message", samples: "sample",
  stretches: "stretch", changes: "change", times: "time", steps: "step", rows: "row", columns: "column", conditions: "condition", pairs: "pair", objects: "object",
  values: "value", parts: "part", bytes: "byte", flags: "flag", events: "event", stamps: "stamp", gaps: "gap", points: "point", frames: "frame", lines: "line", checks: "check", rounds: "round",
  scenarios: "scenario", combinations: "combination", parameters: "parameter", outputs: "output", inputs: "input" };

/* Hebrew: "1 קבצים" reads wrong - a count of 1 before a known plural becomes the singular and "one" after it */
const HE_ONE: Record<string, string> = { "סבבים": "סבב אחד", "סיגנלים": "סיגנל אחד", "סטים": "סט אחד", "קבצים": "קובץ אחד", "ריצות": "ריצה אחת",
  "ערכים": "ערך אחד", "עמודות": "עמודה אחת", "הודעות": "הודעה אחת", "דגימות": "דגימה אחת", "שורות": "שורה אחת", "הרצות": "הרצה אחת",
  "גרפים": "גרף אחד", "פעמים": "פעם אחת", "הקלטות": "הקלטה אחת", "בתים": "בית אחד", "צירופים": "צירוף אחד", "פרמטרים": "פרמטר אחד",
  "פערים": "פער אחד", "זוגות": "זוג אחד", "אובייקטים": "אובייקט אחד", "שינויים": "שינוי אחד", "שגיאות": "שגיאה אחת", "מקטעים": "מקטע אחד",
  "לשוניות": "לשונית אחת", "תבניות": "תבנית אחת", "קטעים": "קטע אחד", "קווים": "קו אחד", "צעדים": "צעד אחד", "משתנים": "משתנה אחד",
  "מקומות": "מקום אחד", "מסלולים": "מסלול אחד", "מדרגות": "מדרגה אחת", "אזהרות": "אזהרה אחת", "מצבים": "מצב אחד", "תרחישים": "תרחיש אחד", "תנאים": "תנאי אחד",
  "קבוצות": "קבוצה אחת", "בדיקות": "בדיקה אחת", "אירועים": "אירוע אחד", "נקודות": "נקודה אחת", "דרישות": "דרישה אחת" };

/* the words that end a count's noun phrase: a plural after one of them is not the counted thing */
const LITTLE = new Set(["of", "the", "their", "its", "a", "an", "in", "on", "at", "to", "from", "with", "by", "for", "and", "or", "but",
  "vs", "is", "are", "was", "has", "have", "be", "s", "ms", "hz", "than", "per", "each", "every", "all", "both"]);

/** " derived signals ..." after a count of 1: the first known plural within three words, its words before it describing it. */
function singularTail(k: string, tail: string): string | null {
  const ws = tail.slice(1).split(" ");
  for (let i = 0; i < Math.min(ws.length, 4); i++) {
    const w = ws[i];
    if (PLURALS[w]) { ws[i] = PLURALS[w]; return `{${k}} ${ws.join(" ")}`; }
    if (LITTLE.has(w) || i === 3) return null;
  }
  return null;
}

const HE_LETTER = /[\u05d0-\u05ea]/, HE_FIRST = /^[^A-Za-z0-9\u05d0-\u05ea]*[\u05d0-\u05ea]/;
export const translate = (lang: Lang, key: TKey, vars?: Record<string, string | number>): string =>
  say(lang, saidKeys(key, (dictionaries[lang] ?? dictionaries.en)[key] ?? dictionaries.en[key] ?? key), vars);
/** A text of the app's that is not in the dictionaries (an operation's card has its own words) drawn by the same rules. */
export function say(lang: Lang, s: string, vars?: Record<string, string | number>): string {
  // a menu path in Hebrew reads right to left: its step points left (◂), as the submenus open (WC; "▸" is not
  // mirrored by the bidi algorithm). Before the {vars}: a signal's or file's own name keeps its characters.
  if (lang === "he") s = s.replaceAll("▸", "◂");
  let look = s;                                          // as it is drawn in Hebrew: with the names and values in it held apart
  if (lang === "he") s = s.replace(/[\u200e\u200f\u2066-\u2069]/g, "");
  const tpl = s;                                         // (the arrows' neighbours are looked for before any {var} is filled)
  if (vars) for (const [k, v] of Object.entries(vars)) {
    const both = (f: (x: string) => string) => { s = f(s); look = f(look); };
    if (lang === "en" && (v === 1 || v === "1")) both((x) => x.replace(new RegExp(`\\{${k}\\}((?: (?:[a-z]+|/)){1,5})(?![\\w-])`, "g"), (m, tail: string) => singularTail(k, tail) ?? m));
    if (lang === "he" && (v === 1 || v === "1")) both((x) => x.replace(new RegExp(`\\{${k}\\} ([\\u05d0-\\u05ea]+)(?![\\u05d0-\\u05ea\\u05f3\\u05f4'"])`, "g"), (m, w: string) => HE_ONE[w] ?? m));
    // a one-letter word joined to a name or a number takes a hyphen ("ל־INS1"), to a Hebrew name none ("לניווט")
    if (lang === "he" && !HE_FIRST.test(String(v))) both((x) => x.replace(new RegExp(`(^|[\\s("'׳״])([ובלמהכש]{1,2})\\{${k}\\}`, "g"), (_m, a: string, w: string) => `${a}${w}־{${k}}`));
    // a clock's time ("09:31:29.5", moment.ts) takes no unit: the "s" written for seconds after it goes
    if (typeof v === "string" && CLOCK_TEXT.test(v)) both((x) => x.replace(new RegExp(`\\{${k}\\}${SECONDS_UNIT}`, "g"), () => `{${k}}`));
    // B3 (lecturer's review): every occurrence - a placeholder used twice showed the raw "{folder}" the second time;
    // a function, so a "$&" in a file name is not read as a pattern
    // Drawn, a path ("/tmp/a.html" showed as "tmp/a.html/"), two names around an arrow ("Roll ← Pitch" read backwards) and any name in
    // a Hebrew sentence are held in their own direction (held.ts) - in the drawn form alone: what is returned is also kept, in names and files
    const text = String(v);
    const piece = pieceOf(text), arrow = lang === "he" && new RegExp(`\\{${k}\\}\\s*[←→]\\s*\\{|\\}\\s*[←→]\\s*\\{${k}\\}`).test(tpl);   // (a name and a Hebrew word read right as they are)
    const shown = lang !== "he" || !text ? piece : k === "path" || k === "folder" ? `\u2066${text}\u2069` : arrow ? `\u2068${text}\u2069` : HE_LETTER.test(tpl) ? held(piece) : piece;
    look = look.replaceAll(`{${k}}`, () => shown);
    s = s.replaceAll(`{${k}}`, () => text);
  }
  return lang === "he" || s !== look ? drawnAs(s, look) : s;
}

/** What useT() returns: a key (and its {vars}) to text in the current language. */
export type TFn = (key: TKey, vars?: Record<string, string | number>) => string;

/** FR5: a part of the screen can speak its own words for some keys (a table of recordings says "recordings" where a
 *  sweep says "parameter sets"): a map of key -> the key to use instead, given to the part with <Words.Provider>. */
export const Words = createContext<Partial<Record<TKey, TKey>> | null>(null);

/** The same function while the language and the words stay (BC2: a new one on every render made every memo that
 *  lists `t` run again on each render - Ctrl+K rebuilt its whole list, 5000 signals and every command's need, on each
 *  key typed). */
export function useT(): TFn {
  const lang = useApp((s) => s.lang);
  const he = useApp((s) => s.heLoaded);         // UR23: drawn again once the Hebrew words have arrived
  const words = useContext(Words), keys = useApp((s) => s.keymap);          // (KB-2: a sentence that names a key)
  // eslint-disable-next-line react-hooks/exhaustive-deps
  return useCallback((key: TKey, vars?: Record<string, string | number>) => translate(lang, words?.[key] ?? key, vars), [lang, words, he, keys]);
}

/** MSG-1: hex, a signal's or a recording's name, a number with its unit inside Hebrew text where a `<bdi dir="ltr">`
 *  cannot go (a menu's label, a notice, a part of a translated sentence): held left-to-right by the Unicode isolates
 *  (U+2066 … U+2069) - "00 04" was shown as "04 00". English text is left exactly as it is. */
export const ltr = (s: string | number, lang: Lang) => (lang === "he" ? ltrIn(s) : String(s));

export function fmtNum(v: number | null | undefined, lang: Lang, digits = 5): string {
  if (v === null || v === undefined || !Number.isFinite(v)) return "—";
  const a = Math.abs(v);
  if (a !== 0 && (a >= 1e6 || a < 1e-3)) return v.toExponential(3);
  return v.toLocaleString(lang === "he" ? "he-IL" : "en-US", { maximumSignificantDigits: digits });
}

export function fmtInt(v: number, lang: Lang): string {
  return v.toLocaleString(lang === "he" ? "he-IL" : "en-US");
}
