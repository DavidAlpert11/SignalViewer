import { marked } from "./i18n/drawn";
import { fmtNum } from "./i18n";

/* LM-1: the words of a live link's numbers - used by the links' popover and pills (components/LiveLinks.tsx). */

/** A number with its unit, kept left to right inside a Hebrew line ("19 kB", not "kB 19"); `Bidi` draws it as `<bdi dir="ltr">`. */
export const ltr = (v: string) => marked`\u2066${v}\u2069`;

export function fmtBytes(n: number, lang: "en" | "he"): string {
  if (n < 1000) return `${Math.round(n)} B`;
  if (n < 1e6) return `${fmtNum(n / 1000, lang, 3)} kB`;
  return `${fmtNum(n / 1e6, lang, 3)} MB`;
}

/** no data yet, or none in the last seconds */
export const linkQuiet = (s: { sinceData?: number | null }) => s.sinceData == null || s.sinceData > 3;
