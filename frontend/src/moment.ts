/* ONE way to say a moment of a recording, wherever it is written - a panel, a menu, a box, a message - and to read it
   back. A recording whose time is a clock's (seconds since 1970 that fall in 2000 .. 2100: a column of dates, a Unix time)
   says the time of day as its axis does: "09:31:29.5"; any other says seconds. A recording that goes over midnight - or
   recordings of different days - say the date too. A clock time takes no unit: `translate` leaves out the "s" a
   sentence writes after a number of seconds (i18n/index.ts).
   No zone is claimed: a file that states none is shown as it is written. */
import { fmtNum, type Lang } from "./i18n";
import type { RunInfo } from "./api";
import { CLOCK_HI, CLOCK_LO, CLOCK_TEXT } from "./clock";

/** Is this moment a clock's (seconds since 1970)? */
export const isClockTime = (t: number | null | undefined): boolean =>
  t !== null && t !== undefined && t >= CLOCK_LO && t < CLOCK_HI;

/** What the open recordings need: how many decimals their samples are apart by, and whether they cover more than one day. */
let open = { dec: 3, days: false };
export function noteRecordings(runs: Pick<RunInfo, "start" | "end" | "samples" | "format">[]) {
  let dt = Infinity, a = Infinity, b = -Infinity;
  for (const r of runs) {
    if (r.format === "derived" || r.format === "group" || !isClockTime(r.start) || !(r.end >= r.start)) continue;
    a = Math.min(a, r.start); b = Math.max(b, r.end);
    if (r.samples > 1 && r.end > r.start) dt = Math.min(dt, (r.end - r.start) / (r.samples - 1));
  }
  open = { dec: Number.isFinite(dt) ? Math.min(3, Math.max(0, Math.ceil(-Math.log10(dt) - 1e-9))) : 3,
    days: Math.floor(a / 86400) !== Math.floor(b / 86400) && b > a };
}

/** The clock's text: `dec` decimals at most (all of them kept when `fixed`: a place that must not change its width). */
export function clockOf(t: number, dec = open.dec, fixed = false): string {
  const d = Math.min(3, Math.max(0, dec));
  const iso = new Date(Math.round(t * 10 ** d) / 10 ** d * 1000 + 1e-3).toISOString();
  let s = iso.slice(11, d ? 20 + d : 19);
  if (!fixed && s.includes(".")) s = s.replace(/\.?0+$/, "");
  return open.days ? `${iso.slice(0, 10)} ${s}` : s;
}

/** Seconds - of any size, with no exponent and no grouping: `sig` significant digits, never fewer decimals than a time of
 *  10^(sig-1) s gets. For a length of time or a shift; a moment is `momentText`. */
export function secondsText(t: number, lang: Lang, sig = 4): string {
  const at = lang === "he" ? "he-IL" : "en-US";
  // below a thousandth of a second: `sig - 1` decimals, never an exponent ("3.000e-4"), never "-0"
  if (Number.isFinite(t) && t !== 0 && Math.abs(t) < 1e-3)
    return (Number(t.toFixed(sig - 1)) || 0).toLocaleString(at, { maximumFractionDigits: sig - 1 });
  if (!Number.isFinite(t) || Math.abs(t) < 10 ** (sig - 1)) return fmtNum(t, lang, sig);
  return t.toLocaleString(at, { maximumFractionDigits: Math.floor(sig / 2), useGrouping: false });
}

/** A moment: "09:31:29.5", or its seconds as a number (a sentence of `translate` writes the unit). */
export const momentText = (t: number | null | undefined, lang: Lang, sig = 6): string =>
  t === null || t === undefined ? "—" : isClockTime(t) ? clockOf(t) : secondsText(t, lang, sig);

const unitOfSeconds = (lang: Lang) => (lang === "he" ? "שנ׳" : "s");
/** A moment that stands by itself: "09:31:29.5", "12.4 s". */
export const momentFull = (t: number | null | undefined, lang: Lang, sig = 6): string =>
  t === null || t === undefined ? "—" : isClockTime(t) ? clockOf(t) : `${secondsText(t, lang, sig)} ${unitOfSeconds(lang)}`;
/** From one moment to another: "09:31:29.5 – 09:31:35.5", "12.4 – 18 s". One moment when they are the same. */
export const stretchText = (a: number, b: number, lang: Lang, sig = 6): string =>
  a === b ? momentFull(a, lang, sig) : `${momentText(a, lang, sig)} – ${momentFull(b, lang, sig)}`;

export { CLOCK_HI, CLOCK_LO, CLOCK_TEXT };
