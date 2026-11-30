import { createContext, useContext } from "react";
import { useApp } from "../store";
import { swEn } from "../sweeps/i18n";
import * as templates from "./templates";
import * as flightlog from "./flightlog";
import * as investigate from "./investigate";
import * as compare from "./compare";
import * as mapsAnd3d from "./mapsAnd3d";
import * as files from "./files";
import * as live from "./live";
import * as app from "./app";
import * as signals from "./signals";
import * as plots from "./plots";
import * as common from "./common";
// the welcome / first minute, and Sweeps -> Common parameters (merged from the 2026-11-13 round's lane modules)
import * as welcome from "./welcome";
import * as study from "./study";

export type Lang = "en" | "he";

/* A2: the texts live by area in i18n/*.ts (each with en and he); here they are merged - the Sweeps
   area's own (sweeps/i18n.ts) first, as before. */
const en = { ...swEn, ...templates.en, ...flightlog.en, ...investigate.en, ...compare.en, ...mapsAnd3d.en, ...files.en, ...live.en, ...app.en, ...signals.en, ...plots.en, ...common.en,
  ...welcome.en, ...study.en };
export type Dict = typeof en;

/* UR23: start-up loads one language. English is in the main bundle (every key's fallback); the Hebrew words (i18n/he/)
   are a chunk of their own - fetched before the first paint when the app starts in Hebrew, at once when the language
   is switched to Hebrew, and otherwise a few seconds after the start (a report or an export can be written in Hebrew
   while the app is in English - translate("he", ...) must have them). */
export const dictionaries: { en: Dict; he?: Dict } = { en };
let heLoading: Promise<void> | null = null;
export function loadLang(lang: Lang): Promise<void> {
  if (lang === "en" || dictionaries.he) return Promise.resolve();
  heLoading ??= import("./he").then((m) => { dictionaries.he = m.he; useApp.setState({ heLoaded: true }); });
  return heLoading;
}

export type TKey = keyof typeof en;

/** Phase 3 (a first user read "1 files", "1 plots"): in English a count of 1 takes the singular of the plain plural
 *  right after it - only these words, so nothing else is cut. */
const PLURALS: Record<string, string> = { files: "file", plots: "plot", runs: "run", signals: "signal", tabs: "tab", sets: "set",
  recordings: "recording", requirements: "requirement", streams: "stream", messages: "message", samples: "sample",
  stretches: "stretch", changes: "change", times: "time", steps: "step", rows: "row", columns: "column", conditions: "condition", pairs: "pair", objects: "object" };

export function translate(lang: Lang, key: TKey, vars?: Record<string, string | number>): string {
  let s = (dictionaries[lang] ?? dictionaries.en)[key] ?? dictionaries.en[key] ?? key;
  if (vars) for (const [k, v] of Object.entries(vars)) {
    if (lang === "en" && (v === 1 || v === "1")) s = s.replace(new RegExp(`\\{${k}\\} (\\w+)\\b`, "g"), (m, w: string) => (PLURALS[w] ? `{${k}} ${PLURALS[w]}` : m));
    s = s.replace(`{${k}}`, String(v));
  }
  return s;
}

/** What useT() returns: a key (and its {vars}) to text in the current language. */
export type TFn = (key: TKey, vars?: Record<string, string | number>) => string;

/** FR5: a part of the screen can speak its own words for some keys (a table of recordings says "recordings" where a
 *  sweep says "parameter sets"): a map of key -> the key to use instead, given to the part with <Words.Provider>. */
export const Words = createContext<Partial<Record<TKey, TKey>> | null>(null);

export function useT(): TFn {
  const lang = useApp((s) => s.lang);
  useApp((s) => s.heLoaded);                    // UR23: drawn again once the Hebrew words have arrived
  const words = useContext(Words);
  return (key: TKey, vars?: Record<string, string | number>) => translate(lang, words?.[key] ?? key, vars);
}

export function fmtNum(v: number | null | undefined, lang: Lang, digits = 5): string {
  if (v === null || v === undefined || !Number.isFinite(v)) return "—";
  const a = Math.abs(v);
  if (a !== 0 && (a >= 1e6 || a < 1e-3)) return v.toExponential(3);
  return v.toLocaleString(lang === "he" ? "he-IL" : "en-US", { maximumSignificantDigits: digits });
}

export function fmtInt(v: number, lang: Lang): string {
  return v.toLocaleString(lang === "he" ? "he-IL" : "en-US");
}
