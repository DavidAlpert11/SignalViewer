/* Rule U4: how long - the server's estimate and the counts of the round that runs (svcore/night.py), said in words. An
   estimate without a basis is not made there, and nothing is said here. */
import type { TFn } from "../i18n";
import type { Estimate, RoundNow } from "./studyTypes";

/** "about 57 hours": rounded so that it promises no more than it knows. */
export function howLong(t: TFn, seconds: number): string {
  if (seconds < 10) return t("rvFewSeconds");
  if (seconds < 100) return t("rvSeconds", { n: Math.round(seconds / 5) * 5 });
  if (seconds < 100 * 60) return t("rvMinutes", { n: Math.max(2, Math.round(seconds / 60)) });
  if (seconds < 100 * 3600) return t("rvHours", { n: Math.round(seconds / 3600) });
  return t("rvDays", { n: Math.round(seconds / 86400) });
}

/** "14:00", with the day when it is not today: "Sunday 14:00". at: seconds since 1970. */
export function atTime(at: number, lang: string, now = new Date()): string {
  const d = new Date(at * 1000), today = d.toDateString() === now.toDateString();
  const far = Math.abs(d.getTime() - now.getTime()) > 6 * 86400_000;
  return new Intl.DateTimeFormat(lang === "he" ? "he" : "en-GB", { hour: "2-digit", minute: "2-digit", ...(today ? {} : { weekday: "long" }),
    ...(far ? { day: "numeric", month: "long" } : {}) }).format(d);
}

/** So many runs, by what one takes: "about 2 minutes" ("" without a basis, and for less than a minute). */
export function timeOf(t: TFn, e: Estimate | null | undefined, runs: number): string {
  const s = e?.per_run_s ? (e.per_run_s * runs) / Math.max(1, Math.min(runs, e.at_once ?? 1)) : 0;
  return s < 60 ? "" : howLong(t, s);
}
/** Before the button: "7 at a time: about 57 hours" ("" without a basis, and for less than a minute: nothing to plan for). */
export const before = (t: TFn, e: Estimate | null | undefined): string =>
  ((e?.left_s ?? 0) < 60 || !e?.left_s ? "" : e.at_once ? t("rvBefore", { n: e.at_once, time: howLong(t, e.left_s) }) : howLong(t, e.left_s));

/** "212 of 600 done, 7 running, about 31 hours left (Sunday 14:00)" */
export function nowLine(t: TFn, n: RoundNow, lang: string): string {
  const e = n.estimate;
  return [t("rvDone", { n: n.done, of: n.sent }), n.failed ? t("rvFailed", { n: n.failed }) : "", n.running ? t("rvRunning", { n: n.running }) : "",
    e?.left_s != null ? (e.ends_at ? t("rvLeftAt", { time: howLong(t, e.left_s), at: atTime(e.ends_at, lang) }) : t("rvLeft", { time: howLong(t, e.left_s) })) : ""].filter(Boolean).join(", ");
}
