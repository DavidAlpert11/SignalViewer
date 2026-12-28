/* WCH-1: what changed in a signal's behaviour, in a few words - the backend's `kind` (svcore/firstchange.py) in the app's words, the
   same as the report's (reportparts_investigate.py `change_said`): it rose, it climbs faster, it shakes more, it froze. */
import type { ComparedChange, FirstChange } from "./api";
import { marked } from "./i18n/drawn";
import { fmtNum, type Lang, type TKey } from "./i18n";

type T = (k: TKey, p?: Record<string, string | number>) => string;
type Change = Pick<FirstChange | ComparedChange, "kind" | "up" | "strength" | "times" | "seconds" | "slopes" | "of">;

/** What it did: "rose", "climbs faster", "shakes more", "froze". */
export function changeWord(t: T, x: Change): string {
  if (x.kind === "scatter") return t(x.up ? "wcShakesMore" : "wcShakesLess");
  if (x.kind === "frozen") return t("wcFroze");
  if (x.kind === "cycle") return t("wcLeftMotion");
  if (x.kind === "slope" && x.slopes) {
    const [a, b] = x.slopes, faster = Math.abs(b) > Math.abs(a);
    if (a * b < 0 && Math.abs(b) > 0.1 * Math.abs(a)) return t("wcTurned");
    return a > 0 ? t(faster ? "wcClimbsFaster" : "wcClimbsSlower") : t(faster ? "wcFallsFaster" : "wcFallsSlower");
  }
  return t(x.up ? "wcUp" : "wcDown");
}

/** How much, short: "23×" (its usual noise), "2.1×" (its usual scatter), "2.7 s" (still); nothing for one with no noise to count in. */
export function changeSize(t: T, lang: Lang, x: Change): string {
  const n = (v: number, d: number) => marked`\u2066${fmtNum(v, lang, d)}\u2069`;
  if (x.kind === "frozen") return x.seconds === undefined ? "" : t("wcStill", { s: n(x.seconds, 3) });
  if (x.kind === "scatter") return x.times ? t("occTimes", { x: n(x.times, 2) }) : "";
  return x.of === "steps" ? "" : t("occTimes", { x: n(Math.min(x.strength ?? 0, 999), 2) });
}

/** The arrow of a level, a sign of its own for the rest (a shake has no up). */
export const changeSign = (x: Change): string => (x.kind === "scatter" ? "≈" : x.kind === "frozen" ? "–" : x.up ? "↑" : "↓");
