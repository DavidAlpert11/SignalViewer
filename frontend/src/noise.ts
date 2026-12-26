/* A signal's difference against what two samples of it differ by (the backend's svcore/against_noise.py): beyond its own
   noise, within it, or it cannot be told - said here in the app's words, the same as the report's table
   (app/reportparts_investigate.py `noise_said`). No share of a range decides it. */
import { marked } from "./i18n/drawn";
import { fmtNum, type Lang, type TKey } from "./i18n";

export interface NoiseVerdict {
  verdict: "different" | "usual" | "same" | "unknown"; why: string;
  /** how many times its noise ("digits": its last written digit - a noise-free pair) */
  times?: number | null; of?: "noise" | "digits"; t?: number; tUncertainty?: number;
  /** five runs or more: this run's distance in times the usual distance of the others from each other */
  repeats?: { times: number; limit: number; n: number };
}
export type NoiseBucket = "diff" | "usual" | "unsure" | "same";
const BUCKET = { different: "diff", usual: "usual", unknown: "unsure", same: "same" } as const;
const RANK = { diff: 0, unsure: 1, usual: 2, same: 3 };

export const bucketOf = (v: NoiseVerdict | null | undefined): NoiseBucket => (v ? BUCKET[v.verdict] : "unsure");
/** the list's order: differences first (the caller breaks a tie by their size), then what cannot be told */
export const rankOf = (v: NoiseVerdict | null | undefined): number => RANK[bucketOf(v)];

/** Two digits (a noise is not known better), whole from ten up - the report's `_times_said`. */
export const timesText = (x: number, lang: Lang): string => fmtNum(x >= 10 ? Math.round(Number(x.toPrecision(2))) : Number(x.toPrecision(2)), lang, 6);

const WHY: Record<string, TKey> = {
  different_constant: "nzConstant", different_brief: "nzBrief", different_digits: "nzDigits", same_digits: "nzEqual", same_step: "nzStep", same_level: "nzLevel", same_constant: "nzEqual",
  unknown_short: "nzShort", unknown_unrelated: "nzUnrelated", unknown_wanders: "nzWanders", unknown_clock: "nzClock", unknown_nodata: "nzNoData",
};

/** The verdict in a few words; `full`: with its reason, and with several runs how far the others are apart. */
export function noiseText(t: (k: TKey, p?: Record<string, string | number>) => string, lang: Lang, v: NoiseVerdict | null | undefined, full = false): string {
  if (!v) return t("nzUnknown");
  const why = WHY[`${v.verdict}_${v.why}`];
  if (v.verdict === "different" || v.verdict === "usual") {
    const said = v.times && v.of === "noise" ? t("nzTimes", { x: marked`\u2066${timesText(v.times, lang)}\u2069` }) : t(why ?? "nzDigits");
    return full && v.repeats ? `${said} · ${t("nzRepeats", { x: marked`\u2066${timesText(v.repeats.times, lang)}\u2069`, n: v.repeats.n })}` : said;
  }
  if (v.verdict === "same") return t(why ?? "nzWithin");
  return full && why ? t(why) : t("nzUnknown");
}
