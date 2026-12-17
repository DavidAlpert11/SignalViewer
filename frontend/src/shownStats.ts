/* ANA (B1, F5, F6): numbers the Inspector shows, as the line is DRAWN (its scale and offset), and the cursor
   arithmetic - one place for the table and its copy (TSV). */
import type { Stats } from "./api";

export interface ShownStats { min: number; max: number; mean: number; rms: number; std: number; p2p: number;
  /** when the shown min / max happened (a negative scale swaps them); undefined from an older server */
  tMin?: number; tMax?: number; samples: number }

/** A line's statistics after y' = k·y + o. Min / max swap with a negative k; std and peak-to-peak scale by |k|;
 *  the RMS is sqrt(E[y'^2]) = sqrt(k^2·E[y^2] + 2·k·o·E[y] + o^2) - the offset counts (it was rms·|k|). */
export function shownStats(st: Stats, scale: number, offset: number): ShownStats {
  const k = scale, o = offset, tr = (v: number) => v * k + o;
  const flip = k < 0;
  const ms = k * k * st.rms * st.rms + 2 * k * o * st.mean + o * o;
  return {
    min: flip ? tr(st.max) : tr(st.min), max: flip ? tr(st.min) : tr(st.max),
    tMin: flip ? st.t_max : st.t_min, tMax: flip ? st.t_min : st.t_max,
    mean: tr(st.mean), rms: Math.sqrt(Math.max(0, ms)), std: st.std * Math.abs(k), p2p: st.peak_to_peak * Math.abs(k),
    samples: st.samples,
  };
}

/** The frequency of one period between the two cursors (1/ΔT), null when they meet. */
export function freqOf(t1: number | null, t2: number | null): number | null {
  if (t1 === null || t2 === null || t1 === t2) return null;
  return 1 / Math.abs(t2 - t1);
}

/** F12: a typed time - "12.5", "12.5s", "1:02.5" (m:ss), "1:02:03.5" (h:mm:ss); null when it is not one. */
export function parseTimeText(text: string): number | null {
  const s = text.trim().replace(",", ".").replace(/\s*(s|sec|secs|seconds)$/i, "");
  if (/^[+-]?(\d+\.?\d*|\.\d+)(e[+-]?\d+)?$/i.test(s)) return Number(s);
  const m = /^(-)?(\d+):(\d{1,2})(?::(\d{1,2}(?:\.\d*)?))?(?:\.(\d*))?$/.exec(s);
  if (!m) return null;
  const sign = m[1] ? -1 : 1;
  // m:ss(.f) or h:mm:ss(.f)
  const v = m[4] !== undefined
    ? Number(m[2]) * 3600 + Number(m[3]) * 60 + Number(m[4])
    : Number(m[2]) * 60 + Number(`${m[3]}${m[5] !== undefined ? `.${m[5]}` : ""}`);
  return Number.isFinite(v) ? sign * v : null;
}

const CLOCK_LO = 946684800, CLOCK_HI = 4102444800;           // 2000 .. 2100, as the time axis' clock ticks (chartUtil)
/** A recording whose time is a clock's (seconds since 1970): its axis shows the time of day in UTC. */
export const isClock = (extent: [number, number] | null): extent is [number, number] =>
  !!extent && extent[0] >= CLOCK_LO && extent[1] < CLOCK_HI;

/** F12: a typed time on the recordings' axis. A clock recording also takes its own format: "10:42:07(.5)" (the time of
 *  day in UTC, on the day it falls inside the recording), "2026-03-01 10:42:07", and a small number as seconds from its
 *  start. Otherwise as parseTimeText. */
export function parseTimeFor(text: string, extent: [number, number] | null): number | null {
  if (!isClock(extent)) return parseTimeText(text);
  const s = text.trim();
  const full = /^(\d{4}-\d{2}-\d{2})[ T](\d{1,2}:\d{2}(?::\d{2}(?:\.\d*)?)?)\s*(?:Z|UTC)?$/i.exec(s);
  if (full) {
    const v = Date.parse(`${full[1]}T${full[2].length < 6 ? `${full[2]}:00` : full[2]}Z`);
    return Number.isFinite(v) ? v / 1000 : null;
  }
  const tod = /^(\d{1,2}):(\d{2})(?::(\d{2}(?:\.\d*)?))?\s*(?:Z|UTC)?$/i.exec(s);
  if (tod) {
    const secs = Number(tod[1]) * 3600 + Number(tod[2]) * 60 + Number(tod[3] ?? 0);
    let v = Math.floor(extent[0] / 86400) * 86400 + secs;
    if (v < extent[0] - 1 && v + 86400 <= extent[1] + 1) v += 86400;      // after midnight in a recording that crosses it
    return v;
  }
  const n = parseTimeText(s);
  return n === null ? null : n >= CLOCK_LO ? n : extent[0] + n;
}

/** How a time is said on a clock recording ("2026-03-01 10:42:07.5 UTC"). */
export const clockText = (v: number) => `${new Date(Math.round(v * 1000)).toISOString().slice(0, 23).replace("T", " ").replace(/\.?0+$/, "")} UTC`;

/** UAT: how many leading characters every name shares, up to a separator ("q_euler321.roll", "q_euler321.pitch" -> 11);
 *  0 when fewer than two names, or nothing worth leaving out */
export function sharedStem(names: string[]): number {
  if (names.length < 2) return 0;
  let n = 0;
  while (names.every((x) => x.length > n && x[n] === names[0][n])) n++;
  const cut = Math.max(...[".", "_", "/", " "].map((c) => names[0].lastIndexOf(c, n - 1))) + 1;
  return cut >= 4 && names.every((x) => x.length > cut) ? cut : 0;
}
